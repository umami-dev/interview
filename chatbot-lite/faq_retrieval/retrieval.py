"""FAQ retrieval: the N FAQ answers of one hotel most cosine-similar to a query vector, from the SQLite DB."""

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from faq_retrieval import db


class UnknownHotel(LookupError):
    """The requested hotel id is not in the DB."""

    def __init__(self, hotel_id: int, known: list[int]):
        super().__init__(f"Unknown hotel_id {hotel_id}; known hotel ids: {', '.join(map(str, known))}")
        self.hotel_id, self.known = hotel_id, known


def hotel_language(hotel_id: int) -> str:
    """Language of the hotel's FAQs; raises UnknownHotel."""
    conn = db.connect()
    try:
        language = db.hotel_language(conn, hotel_id)
        if language is None:
            raise UnknownHotel(hotel_id, db.hotel_ids(conn))
        return language
    finally:
        conn.close()


def rank(rows: list[tuple[str, str, np.ndarray]], query, n: int) -> list[tuple[str, str, float]]:
    """Cosine-compare `query` against each (question, answer, vector) row and return the `n` most similar distinct
    answers as (matched_question, answer, similarity), most similar first.

    Several rows (paraphrased questions) can share one answer; each answer is returned once, at its best score.
    """
    if not rows:
        return []
    matrix = np.stack([vector for _, _, vector in rows])
    sims = cosine_similarity(np.asarray(query, dtype=np.float32).reshape(1, -1), matrix)[0]
    results, seen = [], set()
    for i in np.argsort(-sims, kind="stable"):
        question, answer, _ = rows[i]
        if answer not in seen:
            seen.add(answer)
            results.append((question, answer, float(sims[i])))
            if len(results) == n:
                break
    return results


def retrieve(hotel_id: int, query_vector, max_answers: int) -> list[tuple[str, float]]:
    """Return up to `max_answers` (faq_answer, cosine_similarity) tuples for the hotel, most similar first."""
    return [(a, s) for _, a, s in retrieve_faqs(hotel_id, query_vector, max_answers)]


def retrieve_faqs(hotel_id: int, query_vector, max_answers: int) -> list[tuple[str, str, float]]:
    """Like `retrieve`, but also returns the matched FAQ question: (question, answer, similarity)."""
    conn = db.connect()
    try:
        if db.hotel_language(conn, hotel_id) is None:
            raise UnknownHotel(hotel_id, db.hotel_ids(conn))
        return rank(db.hotel_faqs(conn, hotel_id), query_vector, max_answers)
    finally:
        conn.close()
