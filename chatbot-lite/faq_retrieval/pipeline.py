"""Ingestion pipeline: read every hotel's FAQs -> vectorize the questions (multilingual-e5-small) -> insert into SQLite.

Run with `python -m faq_retrieval.pipeline`; the Docker image build runs it. Rebuilds the tables from scratch.
"""

from faq_retrieval import db
from faq_retrieval.config import get_settings
from faq_retrieval.embeddings import embed_questions
from faq_retrieval.faqs import load_hotels


def build_db(path: str | None = None) -> int:
    """(Re)build the DB at `path` (default: $FAQ_DB_PATH or faq.db) from all hotel source files.
    Returns the number of rows inserted."""
    hotels = load_hotels()
    rows = [(hotel_id, faq) for hotel_id, hotel in hotels.items() for faq in hotel["faqs"]]
    vectors = embed_questions([faq["question"] for _, faq in rows])
    conn = db.connect(path)
    with conn:  # one transaction
        db.init(conn)
        for hotel_id, hotel in hotels.items():
            db.add_hotel(conn, hotel_id, hotel["language"])
        for (hotel_id, faq), vector in zip(rows, vectors):
            db.insert(conn, hotel_id, faq["id"], faq["question"], faq["answer"], vector)
    conn.close()
    return len(rows)


if __name__ == "__main__":
    print(f"Inserted {build_db()} FAQs into {get_settings().faq_db_path}")
