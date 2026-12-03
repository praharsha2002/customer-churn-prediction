"""Split the policy documents into chunks the assistant can search and cite.

One chunk = one numbered section (## 2. Budget rules) of one policy document.
Run from the project folder:  python -m src.rag.chunker
"""
import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
POLICY_DIR = PROJECT_ROOT / "policies"
CHUNKS_FILE = PROJECT_ROOT / "data" / "processed" / "policy_chunks.json"

FRONT_MATTER = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
SECTION_HEADING = re.compile(r"^## (\d+)\. (.+)$", re.MULTILINE)


def read_front_matter(text):
    """Return (metadata dict, body text without the front matter)."""
    match = FRONT_MATTER.match(text)
    meta = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta, text[match.end():]


def chunk_policy(path):
    """Split one policy file into one chunk per numbered section."""
    meta, body = read_front_matter(path.read_text(encoding="utf-8"))
    headings = list(SECTION_HEADING.finditer(body))
    chunks = []
    for i, heading in enumerate(headings):
        start = heading.end()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(body)
        number, section_title = heading.group(1), heading.group(2).strip()
        section_text = body[start:end].strip()
        chunks.append({
            "chunk_id": f"{meta['doc_id']}-s{number}",
            "doc_id": meta["doc_id"],
            "doc_title": meta["title"],
            "version": meta["version"],
            "section": number,
            "section_title": section_title,
            "citation": f"{meta['doc_id']} §{number}",
            # A short header gives every chunk its context, even when read on its own
            "text": f"{meta['doc_id']} {meta['title']} - Section {number}: {section_title}\n{section_text}",
        })
    return chunks


def load_all_chunks():
    """Chunk every policy document, in file-name order."""
    chunks = []
    for path in sorted(POLICY_DIR.glob("RET-*.md")):
        chunks.extend(chunk_policy(path))
    return chunks


if __name__ == "__main__":
    all_chunks = load_all_chunks()
    CHUNKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    CHUNKS_FILE.write_text(json.dumps(all_chunks, indent=2), encoding="utf-8")
    print(f"Saved {len(all_chunks)} chunks from "
          f"{len({c['doc_id'] for c in all_chunks})} documents to {CHUNKS_FILE.name}")
