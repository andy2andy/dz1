from __future__ import annotations

import asyncio
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from src.agent.student_tasks import (
    build_what_was_tested,
    generate_tests_with_llm,
    preflight_tests,
    render_test_report,
    summarize_pytest_result,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class StdioServer:
    name: str
    params: StdioServerParameters


async def _call(session: ClientSession, tool: str, args: dict[str, Any]) -> Any:
    res = await session.call_tool(tool, args)

    def unwrap(x: Any) -> Any:
        if isinstance(x, dict) and "result" in x and len(x) == 1:
            return x["result"]
        return x

    sc = getattr(res, "structuredContent", None)
    if sc is None:
        sc = getattr(res, "structured_content", None)
    if sc is not None:
        return unwrap(sc)

    if getattr(res, "content", None):
        txt = getattr(res.content[0], "text", None)
        if isinstance(txt, str):
            t = txt.strip()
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

    clarifications = [
        "Цель объединения: сохранить обязательные проверки из всех вариантов и добавить недостающие полезные функции.",
        "По умолчанию выбрана безопасная политика: строгий email, uppercase currency, стабильный порядок ошибок.",
        "Если в коде есть поддержка total/price, она включается в merged-класс и покрывается тестами.",
    ]
    print("Clarification stage (deterministic demo):")
    for q in clarifications:
        print(" -", q)
    print()

    servers = {
        "code": StdioServer(
            "code",
            StdioServerParameters(command=sys.executable, args=[str(PROJECT_ROOT / "mcp_servers/code_analyzer_server.py")]),
        ),
        "rag": StdioServer(
            "rag",
            StdioServerParameters(command=sys.executable, args=[str(PROJECT_ROOT / "mcp_servers/rag_server.py")]),
        ),
        "test": StdioServer(
            "test",
            StdioServerParameters(command=sys.executable, args=[str(PROJECT_ROOT / "mcp_servers/test_runner_server.py")]),
        ),
        "report": StdioServer(
            "report",
            StdioServerParameters(command=sys.executable, args=[str(PROJECT_ROOT / "mcp_servers/report_server.py")]),
        ),
    }

    async with stdio_client(servers["code"].params) as (r, w):
        async with ClientSession(r, w) as code_sess:
            await code_sess.initialize()
            variants_dir = PROJECT_ROOT / "src/variants"
            variant_files = await _call(code_sess, "list_variant_files", {"dir_path": str(variants_dir)})
            merge = await _call(code_sess, "heuristic_merge_order_validator", {"variant_paths": variant_files})

    merged_source = merge["merged_source"]
    features = merge["features"]
    analysis = merge.get("analysis", {})
    build_file = PROJECT_ROOT / "build/order_validator.py"
    build_file.parent.mkdir(parents=True, exist_ok=True)
    build_file.write_text(merged_source, encoding="utf-8")
    print(f"Merged source written: {build_file}")
    print(f"Features: {features}")
    if analysis:
        print(f"Variant analysis: {analysis}")
    print()

    async with stdio_client(servers["rag"].params) as (r, w):
        async with ClientSession(r, w) as rag_sess:
            await rag_sess.initialize()
            idx = await _call(rag_sess, "index_docs", {"dir_path": str(PROJECT_ROOT / "docs")})
            chunks = await _call(
                rag_sess,
                "search_docs",
                {"query": "required fields boundary cases currency email total price stable ordering pytest report", "k": 8},
            )
    print(f"Indexed docs: {idx}")
    print(f"Retrieved chunks: {len(chunks)}")
    print()

    tests_code = await generate_tests_with_llm(user_goal, features, chunks, merged_source)
    tests_dir = PROJECT_ROOT / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    tests_file = tests_dir / "test_order_validator.py"
    tests_file.write_text(tests_code, encoding="utf-8")
    print(f"Generated tests written: {tests_file}")

    preflight = await preflight_tests(PROJECT_ROOT)
    print(f"Preflight exit_code={preflight['exit_code']}")
    if preflight["exit_code"] != 0:
        status, findings = summarize_pytest_result(preflight["exit_code"], preflight["output"])
        report_md = render_test_report(
            user_goal=user_goal,
            status=status,
            findings="Preflight failed.\n" + findings,
            pytest_output=preflight["output"],
            what_was_tested=build_what_was_tested(features, chunks),
            template_path=PROJECT_ROOT / "docs/report_template.md",
        )
        report_path = PROJECT_ROOT / "build/test_report.md"
        report_path.write_text(report_md, encoding="utf-8")
        print(f"Preflight failed, report written: {report_path}")
        return 1

    async with stdio_client(servers["test"].params) as (r, w):
        async with ClientSession(r, w) as test_sess:
            await test_sess.initialize()
            result = await _call(
                test_sess,
                "run_pytest",
                {"project_root": str(PROJECT_ROOT), "extra_args": ["tests/test_order_validator.py"]},
            )

    status, findings = summarize_pytest_result(result["exit_code"], result["output"])
    what_was_tested = build_what_was_tested(features, chunks)
    next_steps = (
        "Promote the merged class into the production module and keep the generated tests in CI."
        if status == "PASS"
        else "Review failing scenarios, refine merge policy, and regenerate tests."
    )

    async with stdio_client(servers["report"].params) as (r, w):
        async with ClientSession(r, w) as report_sess:
            await report_sess.initialize()
            report_result = await _call(
                report_sess,
                "render_report",
                {
                    "template_path": str(PROJECT_ROOT / "docs/report_template.md"),
                    "output_path": str(PROJECT_ROOT / "build/test_report.md"),
                    "status": status,
                    "what_was_tested": what_was_tested,
                    "pytest_output": result["output"],
                    "findings": findings,
                    "next_steps": next_steps,
                },
            )

    print(f"Pytest exit_code={result['exit_code']} status={status}")
    print(f"Report written: {report_result}")
    return 0 if status == "PASS" else 1


def main() -> None:
    goal = os.environ.get(
        "USER_GOAL",
        "Собрать лучший OrderValidator из нескольких вариантов, автоматически сгенерировать тесты по правилам и выпустить тестовый отчет.",
    )
    code = asyncio.run(run_pipeline(goal))
    raise SystemExit(code)


if __name__ == "__main__":
    main()
