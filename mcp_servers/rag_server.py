from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("rag", json_response=True)


@dataclass(frozen=True)
class DocChunk:
    doc: str
    chunk_id: int
    text: str


def _chunks(text: str, size: int = 600, overlap: int = 120) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(text):
        out.append(text[i:i+size])
        i += max(1, size - overlap)
    return out


def _tokenize(s: str) -> list[str]:
    # tiny tokenizer: letters/digits only, lowercase
    cur = []
    out = []
    for ch in s.lower():
        if ch.isalnum() or ch in "_-":
            cur.append(ch)
        else:
            if cur:
                out.append("".join(cur))
                cur = []
    if cur:
        out.append("".join(cur))
    return out


def _score(query_tokens: list[str], text: str) -> float:
    # simple TF score
    tokens = _tokenize(text)
    if not tokens:
        return 0.0
    freq = {}
    for t in tokens:
        freq[t] = freq.get(t, 0) + 1
    return float(sum(freq.get(t, 0) for t in query_tokens)) / (len(tokens) ** 0.5)


_DOCS: list[DocChunk] = []


@mcp.tool()
def index_docs(dir_path: str) -> dict[str, Any]:
    """Index markdown docs for retrieval."""
    global _DOCS
    p = Path(dir_path)
    docs = sorted([x for x in p.glob("*.md")])
    chunks: list[DocChunk] = []
    for d in docs:
        text = d.read_text(encoding="utf-8")
        for i, ch in enumerate(_chunks(text)):
            chunks.append(DocChunk(doc=d.name, chunk_id=i, text=ch))
    _DOCS = chunks
    return {"docs": [d.name for d in docs], "chunks": len(_DOCS)}


@mcp.tool()
def search_docs(query: str, k: int = 5) -> list[dict[str, Any]]:
    """Retrieve top-k chunks by naive scoring."""
    if not _DOCS:
        raise RuntimeError("Docs are not indexed. Call index_docs(dir_path) first.")
    qt = _tokenize(query)
    scored = []
    for ch in _DOCS:
        s = _score(qt, ch.text)
        if s > 0:
            scored.append((s, ch))
    scored.sort(key=lambda x: x[0], reverse=True)
    out = []
    for s, ch in scored[:k]:
        out.append({"doc": ch.doc, "chunk_id": ch.chunk_id, "score": s, "text": ch.text})
    return out


if __name__ == "__main__":
    mcp.run(transport="stdio")
