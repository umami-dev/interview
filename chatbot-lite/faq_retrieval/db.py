"""SQLite vector store: one row per FAQ question, tagged with its hotel id; vector stored as a float32 BLOB."""

import sqlite3

import numpy as np

from faq_retrieval.config import get_settings


def connect(path: str | None = None) -> sqlite3.Connection:
    return sqlite3.connect(path or get_settings().faq_db_path)


def init(conn: sqlite3.Connection) -> None:
    conn.execute("DROP TABLE IF EXISTS faqs")
    conn.execute("DROP TABLE IF EXISTS hotels")
    conn.execute("CREATE TABLE hotels (id INTEGER PRIMARY KEY, language TEXT NOT NULL)")
    conn.execute("CREATE TABLE faqs (id INTEGER PRIMARY KEY, hotel_id INTEGER NOT NULL REFERENCES hotels(id), "
        "faq_id TEXT, question TEXT NOT NULL, answer TEXT NOT NULL, vector BLOB NOT NULL)")
    conn.execute("CREATE INDEX faqs_hotel_id ON faqs (hotel_id)")


def add_hotel(conn: sqlite3.Connection, hotel_id: int, language: str) -> None:
    conn.execute("INSERT INTO hotels (id, language) VALUES (?, ?)", (hotel_id, language))


def hotel_language(conn: sqlite3.Connection, hotel_id: int) -> str | None:
    """Language of the hotel's FAQs, or None if there is no such hotel."""
    row = conn.execute("SELECT language FROM hotels WHERE id = ?", (hotel_id,)).fetchone()
    return row[0] if row else None


def hotel_ids(conn: sqlite3.Connection) -> list[int]:
    return [r[0] for r in conn.execute("SELECT id FROM hotels ORDER BY id")]


def insert(conn: sqlite3.Connection, hotel_id: int, faq_id: str, question: str, answer: str, vector) -> None:
    conn.execute(
        "INSERT INTO faqs (hotel_id, faq_id, question, answer, vector) VALUES (?, ?, ?, ?, ?)",
        (hotel_id, faq_id, question, answer, np.asarray(vector, dtype=np.float32).tobytes()),
    )


def hotel_faqs(conn: sqlite3.Connection, hotel_id: int) -> list[tuple[str, str, np.ndarray]]:
    """Every FAQ row of the hotel as (question, answer, vector), in insertion order."""
    rows = conn.execute("SELECT question, answer, vector FROM faqs WHERE hotel_id = ? ORDER BY id", (hotel_id,))
    return [(question, answer, np.frombuffer(blob, dtype=np.float32)) for question, answer, blob in rows]
