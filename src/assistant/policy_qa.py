"""Answer agents' policy questions from the policy documents, with citations (RAG)."""
import json
import re

from src.assistant import llm
from src.rag.chunker import load_all_chunks
from src.rag.retriever import EmbeddingRetriever, KeywordRetriever

CONFIG = json.loads((llm.PROJECT_ROOT / "models" / "rag_config.json").read_text())
CITATION_BLOCK = re.compile(r"\[([^\]]+)\]")


def extract_citations(text):
    """Return section-level citations like 'RET-001 §4', including '[RET-001 §2.2, §4.2]' style lists."""
    found = set()
    for block in CITATION_BLOCK.findall(text):
        doc = None
        for part in re.split(r"[;,]", block):
            doc_match = re.search(r"RET-\d{3}", part)
            if doc_match:
                doc = doc_match.group(0)
            section_match = re.search(r"§\s*(\d+)", part)
            if doc and section_match:
                found.add(f"{doc} §{section_match.group(1)}")
    return sorted(found)

SYSTEM_PROMPT = """You are the ConnectWave Retention Policy Assistant. You help call-centre agents follow company policy.

Rules:
1. Answer ONLY from the policy excerpts provided. Never use outside knowledge, and never invent offers, numbers or rules.
2. Cite every fact with its citation in square brackets, exactly as given, for example [RET-001 §2].
3. If the excerpts do not answer the question, start your reply with "NOT COVERED:" and tell the agent not to guess and to check with a team supervisor.
4. If the question needs a calculation, show it in one short line.
5. Be brief: at most 4 sentences, in plain English."""


class PolicyAssistant:
    def __init__(self):
        self.chunks = load_all_chunks()
        self.top_k = CONFIG["top_k"]
        if CONFIG["retriever"] == "embeddings":
            self.retriever = EmbeddingRetriever(self.chunks, CONFIG["embedding_model"])
        else:
            self.retriever = KeywordRetriever(self.chunks)

    def build_prompt(self, question, retrieved):
        excerpts = "\n\n".join(f"[{chunk['citation']}]\n{chunk['text']}" for chunk, _ in retrieved)
        return f"Policy excerpts:\n\n{excerpts}\n\nAgent's question: {question}"

    def ask(self, question):
        retrieved = self.retriever.search(question, k=self.top_k)
        answer, tokens = llm.ask_claude(SYSTEM_PROMPT, self.build_prompt(question, retrieved))
        allowed = {chunk["citation"] for chunk, _ in retrieved}
        cited = extract_citations(answer)
        return {
            "question": question,
            "answer": answer,
            "covered": not answer.upper().startswith("NOT COVERED"),
            "citations": cited,
            "unsupported_citations": [c for c in cited if c not in allowed],
            "retrieved": [chunk["citation"] for chunk, _ in retrieved],
            "tokens": tokens,
        }
