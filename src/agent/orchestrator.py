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


    return 0    # сделать проверку на ошибки в тестах и вернуть 1 при провале


def main() -> None:
    goal = os.environ.get("USER_GOAL", "Собрать лучший OrderValidator из нескольких вариантов и автоматически протестировать.")
    code = asyncio.run(run_pipeline(goal))
    raise SystemExit(code)


if __name__ == "__main__":
    main()  
