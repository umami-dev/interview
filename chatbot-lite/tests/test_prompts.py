"""Pins the LLM prompts to `tests/snapshots/prompts.json`, so an edit to a prompt is a deliberate, visible change.

To change a prompt on purpose, update the snapshot in the same commit (regenerate it from `faq_retrieval.prompts`)."""

import json
from pathlib import Path

from faq_retrieval import prompts

SNAPSHOT = json.loads((Path(__file__).parent / "snapshots" / "prompts.json").read_text(encoding="utf-8"))


def test_prompts_match_snapshot():
    assert {name: getattr(prompts, name) for name in SNAPSHOT} == SNAPSHOT


def test_every_prompt_is_snapshotted():
    current = {n for n in vars(prompts) if n.isupper() and n != "TRANSLATE_USER_PROMPT"}
    assert current == set(SNAPSHOT)
