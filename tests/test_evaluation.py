"""The evaluation helpers: judge parsing, sentence counting and the neighbour retriever."""
from src.evaluation.judge import parse_judgement
from src.evaluation.run_eval import count_sentences
from src.evaluation.variants import NeighbourRetriever
from src.rag.chunker import load_all_chunks


def test_judge_json_is_parsed_even_with_extra_words():
    result = parse_judgement('Sure! {"verdict": "Partial", "grounded": true, "reason": "misses approver"}')
    assert result == {"verdict": "partial", "grounded": True, "reason": "misses approver"}


def test_unreadable_judge_reply_is_flagged():
    assert parse_judgement("I think it's fine")["verdict"] == "unparsed"
    assert parse_judgement('{"verdict": "great"}')["verdict"] == "unparsed"


def test_sentence_count_ignores_citations():
    assert count_sentences("Yes, $50 [RET-001 §2.1]. Get approval [RET-004 §2].") == 2


def test_neighbours_add_the_approval_levels_for_q22():
    retriever = NeighbourRetriever(load_all_chunks())
    found = [c["citation"] for c, _ in retriever.search(
        "A customer wants $120 of offers and pays $105.90 a month. Can it be approved, and by whom?", k=5)]
    assert "RET-004 §3" in found and "RET-004 §2" in found
