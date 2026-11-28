import json
import re
from datetime import date
from pathlib import Path
from typing import Protocol
from pydantic import BaseModel
from rank_bm25 import BM25Okapi
from backend.providers import normalize

POLICIES = Path(__file__).resolve().parent.parent / "policies"


class Source(BaseModel):
    policy_id: str
    version: int
    effective_date: date
    title: str
    section: str
    source: str
    excerpt: str


class Retriever(Protocol):
    def search(self, query: str, clock: date, limit: int = 3) -> list[Source]: ...


def tokens(text):
    return re.findall(r"\w+", normalize(text))


class BM25Retriever:
    def __init__(self, path=POLICIES):
        self.chunks = []
        for file in sorted(path.glob("*.md")):
            raw = file.read_text(encoding="utf-8")
            header, body = raw.split("\n\n", 1)
            metadata = dict(line.split(": ", 1) for line in header.splitlines())
            for section in body.split("## ")[1:]:
                title, text = section.split("\n", 1)
                self.chunks.append(
                    Source(**metadata, section=title.strip(), source=file.name, excerpt=text.strip())
                )

    def active(self, clock):
        latest = {}
        for chunk in self.chunks:
            if chunk.effective_date <= clock:
                latest[chunk.policy_id] = max(latest.get(chunk.policy_id, 0), chunk.version)
        return [c for c in self.chunks if c.effective_date <= clock and c.version == latest[c.policy_id]]

    def search(self, query, clock, limit=3):
        chunks = self.active(clock)
        if not chunks:
            return []
        corpus = [tokens(c.title + " " + c.section + " " + c.excerpt) for c in chunks]
        scores = BM25Okapi(corpus).get_scores(tokens(query))
        ranked = sorted(zip(scores, chunks), key=lambda pair: pair[0], reverse=True)
        return [c for score, c in ranked[:limit] if score > 0]


if __name__ == "__main__":
    index = BM25Retriever()
    target = Path("reports/policy-index.json")
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        json.dumps([c.model_dump(mode="json") for c in index.chunks], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Rebuilt and validated {len(index.chunks)} sections: {target}")
