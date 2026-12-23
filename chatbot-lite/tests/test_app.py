"""API tests (`task test` / `uv run pytest`). Uses the real embedding model (`task model.download`)."""

import numpy as np
import pytest
from fastapi.testclient import TestClient

from faq_retrieval import db
from faq_retrieval.app import app
from faq_retrieval.embeddings import DIM, embed_message, embed_questions
from faq_retrieval.faqs import load_hotels
from faq_retrieval.pipeline import build_db
from faq_retrieval.retrieval import rank

client = TestClient(app)
HOTELS = load_hotels()
AMARA_ID, JAIZ_ID, TAIWAN_ID = 3001, 3002, 3003  # id_3001.jsonl: English; id_3002.jsonl: Japanese; id_3003.jsonl: Chinese
JAIZ = HOTELS[JAIZ_ID]["faqs"]
DISTINCT_ANSWERS = {f["answer"] for f in JAIZ}
ALL_FAQS = [(i, f) for i, h in HOTELS.items() for f in h["faqs"]]


@pytest.fixture(autouse=True)
def faq_db(tmp_path, monkeypatch):
    path = str(tmp_path / "faq.db")
    monkeypatch.setenv("FAQ_DB_PATH", path)
    build_db()
    return path


def top(message, n=1, hotel_id=JAIZ_ID):
    resp = client.post("/retrieve", json={"hotel_id": hotel_id, "message": message, "max_answers": n})
    assert resp.status_code == 200
    return resp.json()


def test_sources_loaded_from_jsonl_per_hotel():
    assert set(HOTELS) == {AMARA_ID, JAIZ_ID, TAIWAN_ID}
    assert [HOTELS[i]["language"] for i in (AMARA_ID, JAIZ_ID, TAIWAN_ID)] == ["en", "ja", "zh"]
    assert len(JAIZ) > 0
    assert all({"id", "question", "answer"} <= f.keys() for _, f in ALL_FAQS)


def test_pipeline_inserts_one_vectorized_row_per_faq_for_every_hotel(faq_db):
    conn = db.connect(faq_db)
    rows = conn.execute("SELECT hotel_id, faq_id, question, answer, vector FROM faqs ORDER BY id").fetchall()
    assert [(h, i, q, a) for h, i, q, a, _ in rows] == [(n, f["id"], f["question"], f["answer"]) for n, f in ALL_FAQS]
    assert db.hotel_ids(conn) == sorted(HOTELS)
    assert [db.hotel_language(conn, i) for i in sorted(HOTELS)] == ["en", "ja", "zh"]
    expected = embed_questions([f["question"] for _, f in ALL_FAQS])
    for (*_, blob), vec in zip(rows, expected):
        np.testing.assert_allclose(np.frombuffer(blob, dtype=np.float32), vec, atol=1e-6)


def test_embedding_shape_and_normalization():
    v = embed_message("チェックアウトは何時ですか？")
    assert v.shape == (DIM,)
    assert np.linalg.norm(v) == pytest.approx(1.0, abs=1e-4)


def test_rank_orders_by_similarity_and_dedupes_answers():
    rows = [(f"q{i}", answer, np.array(vec, dtype=np.float32)) for i, (answer, vec) in enumerate(
        [("orthogonal", [0, 1]), ("close", [1, 0.1]), ("close", [1, 0.5]), ("opposite", [-1, 0]), ("zero", [0, 0])], 1)]
    assert [(a, s) for _, a, s in rank(rows, [1, 0], 4)] == [
        ("close", pytest.approx(0.995, abs=1e-3)), ("orthogonal", 0.0), ("zero", 0.0), ("opposite", -1.0)]
    assert [a for _, a, _ in rank(rows, [1, 0], 1)] == ["close"]
    assert rank([], [1, 0], 3) == []


def test_hotel_faqs_returns_only_that_hotels_rows(tmp_path):
    conn = db.connect(str(tmp_path / "x.db"))
    db.init(conn)
    db.add_hotel(conn, 1, "en")
    db.add_hotel(conn, 2, "en")
    db.insert(conn, 1, "a", "q-a", "ans-a", [1, 0])
    db.insert(conn, 2, "b", "q-b", "ans-b", [0, 1])
    [(question, answer, vector)] = db.hotel_faqs(conn, 1)
    assert (question, answer) == ("q-a", "ans-a")
    np.testing.assert_array_equal(vector, np.array([1, 0], dtype=np.float32))


@pytest.mark.parametrize("message, expected", [  # paraphrases that are not in the source file
    ("チェックアウトの時間を教えて", "チェックアウトは10:00です。"),
    ("犬は泊まれますか", "大変申し訳ございませんが、ペットのご宿泊はできません。ご了承ください。"),
    ("夕食は何時から？", "夕食は18:00からです。"),
    ("Do you have parking?", "はい、駐車場を完備しています。"),
])
def test_retrieves_most_relevant_answer_first(message, expected):
    assert top(message)[0][0] == expected


def test_english_onsen_question_in_top_3():
    # Cross-lingual matching is weaker: observed rank 2.
    assert "無色透明の天然温泉（伊東温泉）です。" in [a for a, _ in top("Is there an onsen?", 3)]


def test_answers_are_distinct_sorted_and_capped():
    body = top("駐車場はありますか", 100)
    answers = [a for a, _ in body]
    assert len(answers) == len(set(answers)) == len(DISTINCT_ANSWERS)
    scores = [s for _, s in body]
    assert scores == sorted(scores, reverse=True)
    assert len(top("駐車場はありますか", 3)) == 3


@pytest.mark.parametrize("payload", [
    {"hotel_id": 3002, "message": "hi", "max_answers": 0},
    {"hotel_id": 3002, "message": "hi", "max_answers": -1},
    {"hotel_id": 3002, "message": "hi"},
    {"hotel_id": 3002, "max_answers": 2},
    {"message": "hi", "max_answers": 2},  # hotel_id is required
    {"hotel_id": "amara", "message": "hi", "max_answers": 2},  # hotel_id must be an integer
])
def test_invalid_request_rejected(payload):
    assert client.post("/retrieve", json=payload).status_code == 422


def test_each_hotel_only_returns_its_own_answers():
    amara = HOTELS[AMARA_ID]["faqs"]
    answers = {a for a, _ in top("What is the hotel's address?", 1000, hotel_id=AMARA_ID)}
    assert answers == {f["answer"] for f in amara}
    assert not answers & DISTINCT_ANSWERS
    assert top("What is the hotel's address?", hotel_id=AMARA_ID)[0][0].startswith("Amara Bangkok is at 180/1")


def test_unknown_hotel_id_is_404():
    resp = client.post("/retrieve", json={"hotel_id": 9999, "message": "hi", "max_answers": 1})
    assert resp.status_code == 404
    assert all(str(i) in resp.json()["detail"] for i in HOTELS)


def test_source_files_must_be_named_by_hotel_id(tmp_path):
    (tmp_path / "amara.jsonl").write_text("{}\n")
    with pytest.raises(ValueError, match="id_<hotel_id>.jsonl"):
        load_hotels(tmp_path)
