"""The FAQ sources: one JSONL file per hotel in `hotel_source/` (override the directory with `FAQ_SOURCE_DIR`).

File names are `id_<hotel_id>.jsonl` (e.g. `id_3001.jsonl` -> hotel 3001). Each line is a row with at least
`id`, `question` and `answer`. A hotel's language (`ja`, `zh` or `en`) is detected from its questions.
"""

import json
import re
from pathlib import Path

from faq_retrieval.config import get_settings
from faq_retrieval.languages import message_language

FILENAME = re.compile(r"^id_(\d+)$")


def hotel_id_from_path(path: Path) -> int:
    m = FILENAME.match(path.stem)
    if not m:
        raise ValueError(f"FAQ source file {path.name!r} must be named id_<hotel_id>.jsonl")
    return int(m[1])


def detect_language(faqs: list[dict]) -> str:
    """The language of most of a hotel's questions: `ja` (kana), `zh` (Han characters only) or `en`."""
    counts = {"ja": 0, "zh": 0, "en": 0}
    for f in faqs:
        counts[message_language(f["question"])] += 1
    return max(counts, key=counts.get)


def load_faqs(path: Path) -> list[dict]:
    """Read FAQ rows from one JSONL file, skipping blank lines."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_hotels(directory: Path | None = None) -> dict[int, dict]:
    """Load every `*.jsonl` in the source directory: {hotel_id: {"language": ..., "faqs": [...]}}."""
    hotels: dict[int, dict] = {}
    for path in sorted((directory or get_settings().faq_source_dir).glob("*.jsonl")):
        hotel_id = hotel_id_from_path(path)
        faqs = load_faqs(path)
        hotels[hotel_id] = {"language": detect_language(faqs), "faqs": faqs}
    if not hotels:
        raise FileNotFoundError(f"No .jsonl FAQ files in {directory or get_settings().faq_source_dir}")
    return hotels
