from __future__ import annotations

import asyncio
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# MCP Python SDK client primitives
from mcp.client.stdio import stdio_client, StdioServerParameters
from mcp.client.session import ClientSession

# Student-implemented hooks (see src/agent/student_tasks.py)
from src.agent import student_tasks as st


PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class StdioServer:
    name: str
    params: StdioServerParameters


async def _call(session: ClientSession, tool: str, args: dict[str, Any]) -> Any:
    res = await session.call_tool(tool, args)

    def unwrap(x: Any) -> Any:
        # FastMCP json_response часто заворачивает в {"result": ...}
        if isinstance(x, dict) and "result" in x and len(x) == 1:
            return x["result"]
        return x

    # 1) structured content (разные версии SDK)
    sc = getattr(res, "structuredContent", None)
    if sc is None:
        sc = getattr(res, "structured_content", None)
    if sc is not None:
        return unwrap(sc)

    # 2) fallback: content[0].text
    if getattr(res, "content", None):
        txt = getattr(res.content[0], "text", None)
        if isinstance(txt, str):
            t = txt.strip()
            # пробуем распарсить JSON, даже если это {"result": ...}
            try:
                parsed = json.loads(t)
                return unwrap(parsed)
            except Exception:
                return txt
        return txt

    return None


async def run_pipeline(user_goal: str) -> int:
    print("=== MCP practice orchestrator ===")
    print("User goal:", user_goal)
    print()

    # Step 1: "Clarify" (in real life: LLM-based dialogue). Here: minimal deterministic checklist.
    clarifications = [
        "Какая версия поведения важнее: стабильная сортировка ошибок (v2) или total/price (v3)?",
        "Нужно ли нормализовать currency в верхний регистр?",
        "Насколько строгая проверка email нужна (просто '@' или regex)?",
    ]
    print("Clarifying questions (demo):")
    for q in clarifications:
        print(" -", q)
    print("\n(В этой демо-версии ответы берутся по умолчанию: берем самый 'полный' вариант по эвристике.)\n")

    # Step 2: Connect MCP servers (STDIO)
    servers = {
        "code": StdioServer(
            "code",
            StdioServerParameters(
                command=sys.executable,
                args=[str(PROJECT_ROOT / "mcp_servers/code_analyzer_server.py")],
            ),
        ),
        "rag": StdioServer(
            "rag",
            StdioServerParameters(
                command=sys.executable,
                args=[str(PROJECT_ROOT / "mcp_servers/rag_server.py")],
            ),
        ),
    }

    # Code server session
    async with stdio_client(servers["code"].params) as (r, w):
        async with ClientSession(r, w) as code_sess:
            await code_sess.initialize()
            variants_dir = PROJECT_ROOT / "src/variants"
            variant_files = await _call(code_sess, "list_variant_files", {"dir_path": str(variants_dir)})
            merge = await _call(code_sess, "heuristic_merge_order_validator", {"variant_paths": variant_files})

    merged_source = merge["merged_source"]
    base_used = merge["base_used"]
    features = merge["features"]

    build_file = PROJECT_ROOT / "build/order_validator.py"
    build_file.write_text(merged_source, encoding="utf-8")
    print(f"Merged source written: {build_file} (base_used={Path(base_used).name}, features={features})")

    # Step 3: RAG over testing docs to decide what to test
    async with stdio_client(servers["rag"].params) as (r, w):
        async with ClientSession(r, w) as rag_sess:
            await rag_sess.initialize()
            idx = await _call(rag_sess, "index_docs", {"dir_path": str(PROJECT_ROOT / "docs")})
            chunks = await _call(rag_sess, "search_docs", {"query": "boundary cases required fields currency email total price stable ordering", "k": 6})

    # === TODO(student-1): Cloud LLM -> generate pytest tests ===
    # Student code: ask cloud LLM to generate pytest tests and save them
    tests_code = await st.generate_tests_with_llm(
        user_goal=user_goal,
        features=features,
        rag_chunks=chunks,
        merged_source=merged_source,
    )
    tests_path = PROJECT_ROOT / "tests" / "test_order_validator.py"
    tests_path.parent.mkdir(parents=True, exist_ok=True)
    tests_path.write_text(tests_code, encoding="utf-8")
    print(f"Generated tests written: {tests_path}")
    # === END TODO(student-1) ===

    # === TODO(student-2): Preflight - verify tests are runnable/collectable ===
    # Student code: ensure tests can be collected (import/syntax sanity check)
    preflight = await st.preflight_tests(project_root=PROJECT_ROOT)
    pre_exit = int(preflight.get("exit_code", 1))
    pre_out = str(preflight.get("output", ""))
    if pre_exit != 0:
        print("Preflight failed (tests not runnable/collectable). Output:\n", pre_out)
        return 1
    if pre_exit == 5 or "no tests collected" in pre_out.lower():
        print("Preflight indicates no tests collected. Output:\n", pre_out)
        return 1
    # === END TODO(student-2) ===

    # === TODO(student-3): Evaluate test results ===
    # Student code: run full pytest and summarize results
    test_result = await st.run_tests(project_root=PROJECT_ROOT)
    exit_code = int(test_result.get("exit_code", 1))
    output = str(test_result.get("output", ""))
    status, findings = st.summarize_pytest_result(exit_code=exit_code, output=output)
    print(f"Test status: {status}")
    # === END TODO(student-3) ===

    # === TODO(student-4): Render user-facing test report ===
    # Student code: render a user-facing report (markdown) and write it to build/
    what_was_tested = st.build_what_was_tested(features=features, rag_chunks=chunks)
    report_md = st.render_test_report(
        user_goal=user_goal,
        status=status,
        findings=findings,
        pytest_output=output,
        what_was_tested=what_was_tested,
        template_path=PROJECT_ROOT / "docs" / "report_template.md",
    )
    report_path = PROJECT_ROOT / "build" / "test_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_md, encoding="utf-8")
    print(f"Report written: {report_path}")

    # Return non-zero if failed
    return 0 if status.upper() == "PASS" else 1
    # === END TODO(student-4) ===


def main() -> None:
    goal = os.environ.get("USER_GOAL", "Собрать лучший OrderValidator из нескольких вариантов и автоматически протестировать.")
    code = asyncio.run(run_pipeline(goal))
    raise SystemExit(code)


if __name__ == "__main__":
    main()  
