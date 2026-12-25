"""LLM flow tests (judge FAQ -> compose reply). Both Ollama calls are stubbed; no LLM server is needed."""

import pytest
from fastapi.testclient import TestClient

from faq_retrieval import llm
from faq_retrieval.app import app
from faq_retrieval.pipeline import build_db

client = TestClient(app)


class FakeJudge:
    """Says "yes" to the FAQs whose question is in `yes_questions`."""

    def __init__(self, yes_questions=()):
        self.yes_questions = set(yes_questions)
        self.inputs = []

    def invoke(self, inputs):
        self.inputs.append(inputs)
        return llm.Judgement(relevant=inputs["faq_question"] in self.yes_questions)


class FakeReply:
    def __init__(self, text="stub reply"):
        self.text = text
        self.inputs = []

    def invoke(self, inputs):
        self.inputs.append(inputs)
        return self.text


@pytest.fixture(autouse=True)
def faq_db(tmp_path, monkeypatch):
    monkeypatch.setenv("FAQ_DB_PATH", str(tmp_path / "faq.db"))
    # No Ollama in tests: by default "translation" echoes the message (tests below override it).
    monkeypatch.setattr(llm, "_translate_chain", lambda lang: type("T", (), {"invoke": lambda self, i: i["message"]})())
    build_db()


def stub(monkeypatch, *yes_questions, reply="stub reply"):
    judge, writer = FakeJudge(yes_questions), FakeReply(reply)
    monkeypatch.setattr(llm, "_chain", lambda: judge)
    monkeypatch.setattr(llm, "_reply_chain", lambda: writer)
    return judge, writer


def test_find_faq_returns_first_yes(monkeypatch):
    judge, _ = stub(monkeypatch, "q2", "q3")
    assert llm.find_faq("msg", [("q1", "a1"), ("q2", "a2"), ("q3", "a3")]) == ("q2", "a2")
    assert judge.inputs == [{"message": "msg", "faq_question": "q1"}, {"message": "msg", "faq_question": "q2"}]


def test_find_faq_none_when_no_yes_or_no_candidates(monkeypatch):
    judge, _ = stub(monkeypatch)
    assert llm.find_faq("msg", [("q1", "a1"), ("q2", "a2")]) is None
    assert llm.find_faq("msg", []) is None
    assert len(judge.inputs) == 2


def test_judge_parse_failure_counts_as_no(monkeypatch):
    from langchain_core.exceptions import OutputParserException

    class Broken:
        def invoke(self, inputs):
            raise OutputParserException("truncated")

    monkeypatch.setattr(llm, "_chain", lambda: Broken())
    assert llm.find_faq("msg", [("q", "a")]) is None


def test_choose_answer_replies_from_the_matched_faq(monkeypatch):
    _, writer = stub(monkeypatch, "q2", reply="  Yes, she stays free.  ")
    assert llm.choose_answer_with_source("msg", [("q1", "a1"), ("q2", "a2")])[0] == "Yes, she stays free."
    assert writer.inputs == [
        {"message": "msg", "faq_question": "q2", "faq_answer": "a2", "reply_language": "English"}
    ]


def test_choose_answer_apology_when_no_faq_matches(monkeypatch):
    _, writer = stub(monkeypatch)
    assert llm.choose_answer_with_source("msg", [("q1", "a1")])[0] == llm.APOLOGY_EN
    assert llm.choose_answer_with_source("チェックアウト", [("q1", "a1")])[0] == llm.APOLOGY
    assert llm.choose_answer_with_source("幾點退房？", [("q1", "a1")])[0] == llm.APOLOGY_ZH
    assert llm.choose_answer_with_source("温泉", [("q1", "a1")], han_as="ja")[0] == llm.APOLOGY  # Han-only: read per the hotel
    assert writer.inputs == []


def test_empty_reply_falls_back_to_verbatim_faq(monkeypatch):
    stub(monkeypatch, "q1", reply="   ")
    assert llm.choose_answer_with_source("msg", [("q1", "the faq text")])[0] == "the faq text"


@pytest.mark.parametrize("message, language", [
    ("チェックアウトは何時ですか？", "Japanese, in polite keigo"),
    ("3歳の娘 is free?", "Japanese, in polite keigo"),
    ("What time is check-out?", "English"),
    ("幾點退房？", "Chinese, in the same script (Traditional or Simplified) as the guest's message"),
])
def test_reply_language_detection(message, language):
    assert llm.reply_language(message) == language


def test_ask_endpoint_replies_from_top_retrieved_faq(monkeypatch):
    message = "チェックアウトは何時ですか？"
    top_answer = client.post("/retrieve", json={"hotel_id": 3002, "message": message, "max_answers": 1}).json()[0][0]
    judge, writer = stub(monkeypatch)
    monkeypatch.setattr(llm, "_chain", lambda: type("J", (), {
        "invoke": lambda self, i: llm.Judgement(relevant=True)})())
    resp = client.post("/ask", json={"hotel_id": 3002, "message": message})
    assert resp.status_code == 200
    assert resp.json() == {"answer": "stub reply", "matched_question": writer.inputs[0]["faq_question"]}
    assert writer.inputs[0]["faq_answer"] == top_answer
    assert writer.inputs[0]["faq_question"] and writer.inputs[0]["reply_language"].startswith("Japanese")


def test_ask_endpoint_apology(monkeypatch):
    stub(monkeypatch)
    assert client.post("/ask", json={"hotel_id": 3002, "message": "x"}).json() == {"answer": llm.APOLOGY_EN, "matched_question": None}


def test_ask_endpoint_503_when_llm_unavailable(monkeypatch):
    def boom():
        raise ConnectionError("no ollama")
    monkeypatch.setattr(llm, "_chain", boom)
    assert client.post("/ask", json={"hotel_id": 3002, "message": "x"}).status_code == 503


def test_search_text_translates_non_japanese_only(monkeypatch):
    calls = []
    monkeypatch.setattr(llm, "_translate_chain", lambda lang: type("T", (), {
        "invoke": lambda self, i: calls.append((lang, i["message"])) or " translated "})())
    assert llm.search_text("onsen", "ja") == "translated"
    assert llm.search_text("温泉", "ja") == "温泉"  # already in the hotel's language: no LLM call
    assert llm.search_text("温泉", "en") == "translated"
    assert llm.search_text("pool", "en") == "pool"
    assert llm.search_text("幾點退房？", "zh") == "幾點退房？"  # Han-only message to a Chinese hotel: no LLM call
    assert llm.search_text("Is there a pool?", "zh") == "translated"
    assert llm.search_text("チェックアウト", "zh") == "translated"  # kana = Japanese, not Chinese
    assert calls == [("ja", "onsen"), ("en", "温泉"), ("zh", "Is there a pool?"), ("zh", "チェックアウト")]


def test_search_text_falls_back_to_original_when_translation_empty(monkeypatch):
    monkeypatch.setattr(llm, "_translate_chain", lambda lang: type("T", (), {"invoke": lambda self, i: "  "})())
    assert llm.search_text("onsen") == "onsen"


def test_ask_retrieves_with_the_translated_text(monkeypatch):
    stub(monkeypatch)
    seen = []
    monkeypatch.setattr(llm, "search_text", lambda m, lang: "温泉はありますか？")
    monkeypatch.setattr(llm, "embed_message", lambda text: seen.append(text) or __import__("faq_retrieval.embeddings", fromlist=["x"]).embed_message(text))
    llm.ask_with_source(3002, "onsen")
    assert seen == ["温泉はありますか？"]


def test_ask_unknown_hotel_is_404(monkeypatch):
    stub(monkeypatch)
    assert client.post("/ask", json={"hotel_id": 9999, "message": "x"}).status_code == 404


def test_language_detection_tells_chinese_from_japanese():
    from faq_retrieval.faqs import detect_language, message_language
    assert detect_language([{"question": "請問是什麼樣的飯店？"}, {"question": "有停車場嗎？"}]) == "zh"
    assert detect_language([{"question": "駐車場はありますか？"}, {"question": "温泉"}]) == "ja"
    assert detect_language([{"question": "Is there a pool?"}]) == "en"
    assert message_language("温泉") == "zh" and message_language("温泉", han_as="ja") == "ja"
