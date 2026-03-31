from __future__ import annotations

import platform
from datetime import datetime
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("report", json_response=True)


def _render(template: str, vars: dict[str, str]) -> str:
    out = template
    for k, v in vars.items():
        out = out.replace("{{" + k + "}}", v)
    return out


@mcp.tool()
def render_report(
    template_path: str,
    output_path: str,
    status: str,
    what_was_tested: str,
    pytest_output: str,
    findings: str,
    next_steps: str,
) -> dict[str, Any]:
    """Render markdown report from template."""
    tp = Path(template_path)
    op = Path(output_path)
    tpl = tp.read_text(encoding="utf-8")

    vars = {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": status,
        "python": platform.python_version(),
        "pytest": "pytest (via python -m pytest)",
        "os": platform.platform(),
        "what_was_tested": what_was_tested,
        "pytest_output": pytest_output[:2000],
        "findings": findings,
        "next_steps": next_steps,
    }
    out = _render(tpl, vars)
    op.parent.mkdir(parents=True, exist_ok=True)
    op.write_text(out, encoding="utf-8")
    return {"written": str(op), "bytes": op.stat().st_size}


if __name__ == "__main__":
    mcp.run(transport="stdio")
