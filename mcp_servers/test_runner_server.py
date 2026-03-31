from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("test-runner", json_response=True)


@mcp.tool()
def run_pytest(project_root: str, extra_args: list[str] | None = None) -> dict[str, Any]:
    """Run pytest in a given project root and return exit code + captured output."""
    pr = Path(project_root)
    if not pr.exists():
        raise FileNotFoundError(project_root)

    args = [sys.executable, "-m", "pytest", "-q"]
    if extra_args:
        args.extend(extra_args)

    proc = subprocess.run(
        args,
        cwd=str(pr),
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(pr)},
    )
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    return {"exit_code": proc.returncode, "output": out[:20000]}


if __name__ == "__main__":
    mcp.run(transport="stdio")
