"""Language handling shared by ingestion and the LLM pipeline: detecting a text's language (`ja`, `zh` or `en`)
and the per-language strings (apology, reply-language instruction)."""

import re

KANA = re.compile(r"[\u3040-\u30ff]")
HAN = re.compile(r"[\u4e00-\u9fff]")

APOLOGY = "申し訳ございません。お問い合わせの内容に関する情報はございません。"
APOLOGY_EN = "I'm sorry, I don't have information about that."
APOLOGY_ZH = "很抱歉，我們沒有關於此問題的資訊。"
APOLOGIES = {"ja": APOLOGY, "zh": APOLOGY_ZH, "en": APOLOGY_EN}

REPLY_LANGUAGES = {
    "ja": "Japanese, in polite keigo",
    "zh": "Chinese, in the same script (Traditional or Simplified) as the guest's message",
    "en": "English",
}


def message_language(text: str, han_as: str = "zh") -> str:
    """`ja` if the text has kana, else `han_as` (`zh` or `ja`) if it has Han characters, else `en`.
    Japanese text almost always has kana; Han-only text is ambiguous, so the caller says how to read it."""
    if KANA.search(text):
        return "ja"
    return han_as if HAN.search(text) else "en"


def han_as_for(language: str) -> str:
    """How to read a Han-only message for a hotel whose FAQs are in `language`: as that language if it is `ja`
    or `zh`, otherwise as `zh`."""
    return language if language in ("ja", "zh") else "zh"


def reply_language(message: str, han_as: str = "zh") -> str:
    """Detect the guest's language in code (small models ignore 'reply in the same language'). `han_as` says how
    to read a message with Han characters but no kana (`zh` or `ja`)."""
    return REPLY_LANGUAGES[message_language(message, han_as)]
