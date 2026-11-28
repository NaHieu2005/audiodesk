import json
import re
from datetime import date
from pathlib import Path
from typing import Protocol
from pydantic import BaseModel, Field
from rank_bm25 import BM25Okapi
from backend.providers import normalize

POLICIES = Path(__file__).resolve().parent.parent / "policies"
SEARCH_ALIASES = re.compile(r"<!--\s*aliases:\s*(.*?)\s*-->")


class Source(BaseModel):
    policy_id: str
    version: int
    effective_date: date
    title: str
    section: str
    source: str
    excerpt: str
    aliases: tuple[str, ...] = Field(default=(), exclude=True)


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
                text = text.strip()
                marker = SEARCH_ALIASES.match(text)
                aliases = ()
                if marker:
                    aliases = tuple(part.strip() for part in marker[1].split("|") if part.strip())
                    text = text[marker.end() :].strip()
                self.chunks.append(
                    Source(**metadata, section=title.strip(), source=file.name, excerpt=text, aliases=aliases)
                )

    def active(self, clock):
        latest = {}
        for chunk in self.chunks:
            if chunk.effective_date <= clock:
                latest[chunk.policy_id] = max(latest.get(chunk.policy_id, 0), chunk.version)
        return [c for c in self.chunks if c.effective_date <= clock and c.version == latest[c.policy_id]]

    @staticmethod
    def rank(chunks: list[Source], query: list[str]) -> list[tuple[float, Source]]:
        if not chunks:
            return []
        corpus = [tokens(c.title + " " + c.section + " " + c.excerpt) for c in chunks]
        scores = BM25Okapi(corpus).get_scores(query)
        return sorted(zip(scores, chunks), key=lambda pair: pair[0], reverse=True)

    def search_baseline(self, query: str, clock: date, limit: int = 3) -> list[Source]:
        return [c for score, c in self.rank(self.active(clock), tokens(query))[:limit] if score > 0]

    def search(self, query: str, clock: date, limit: int = 3) -> list[Source]:
        """Require an explicit topic phrase, then use BM25 to order supported sections."""
        query_tokens = tokens(query)
        text = " " + " ".join(query_tokens) + " "
        ranked = self.rank(self.active(clock), query_tokens)
        return [chunk for _, chunk in ranked if self.matches_topic(chunk, text)][:limit]

    @staticmethod
    def matches_topic(chunk: Source, query: str) -> bool:
        # Untagged documents can still match a full multiword heading or title.
        phrases = chunk.aliases or (chunk.section, chunk.title)
        for phrase in phrases:
            words = tokens(phrase)
            if len(words) >= 2 and " " + " ".join(words) + " " in query:
                return True
        return False


if __name__ == "__main__":
    index = BM25Retriever()
    target = Path("reports/policy-index.json")
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        json.dumps([c.model_dump(mode="json") for c in index.chunks], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Rebuilt and validated {len(index.chunks)} sections: {target}")
