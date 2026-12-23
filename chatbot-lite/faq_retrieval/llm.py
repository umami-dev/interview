"""Answer a guest message from the retrieved FAQs using a local LLM (Ollama, via LangChain).

Flow: (translate a message not in the hotel's FAQ language, for retrieval) -> retrieve the top-K FAQs -> for each, most similar first, ask the LLM a yes/no question ("does this FAQ
answer the message?") -> take the first FAQ answered "yes" and have the LLM write a direct reply to the guest's
specific question, grounded only in that FAQ -> otherwise return a canned apology. If writing the reply fails,
the FAQ text is returned verbatim. Judging candidates one at a time is much more reliable for small local
models than asking them to pick one out of a list.
"""

from langchain_core.exceptions import OutputParserException
from pydantic import BaseModel, Field

from faq_retrieval.chains import MAX_JUDGEMENT_TOKENS, MAX_REPLY_TOKENS, MAX_TRANSLATION_TOKENS, build_chain
from faq_retrieval.config import get_settings
from faq_retrieval.embeddings import embed_message
from faq_retrieval.languages import APOLOGIES, APOLOGY, APOLOGY_EN, APOLOGY_ZH, han_as_for, message_language, reply_language
from faq_retrieval.prompts import (
    REPLY_SYSTEM_PROMPT,
    REPLY_USER_PROMPT,
    SYSTEM_PROMPT,
    TRANSLATE_SYSTEM_PROMPTS,
    TRANSLATE_USER_PROMPT,
    USER_PROMPT,
)
from faq_retrieval.retrieval import hotel_language, retrieve_faqs


class Judgement(BaseModel):
    relevant: bool = Field(description="True if the guest's message is asking about the same thing as the FAQ question.")


def _chain():
    settings = get_settings()
    return build_chain(SYSTEM_PROMPT, USER_PROMPT, model=settings.ollama_model, base_url=settings.ollama_host_url,
                       max_tokens=MAX_JUDGEMENT_TOKENS, schema=Judgement)


def _reply_chain():
    settings = get_settings()
    return build_chain(REPLY_SYSTEM_PROMPT, REPLY_USER_PROMPT, model=settings.ollama_model,
                       base_url=settings.ollama_host_url, max_tokens=MAX_REPLY_TOKENS)


def _translate_chain(language: str):
    settings = get_settings()
    return build_chain(TRANSLATE_SYSTEM_PROMPTS[language], TRANSLATE_USER_PROMPT, model=settings.ollama_model,
                       base_url=settings.ollama_host_url, max_tokens=MAX_TRANSLATION_TOKENS)


def needs_translation(message: str, language: str) -> bool:
    """Whether `message` must be translated into the hotel's FAQ language (`ja`, `zh` or `en`) for retrieval.
    A Han-only message counts as already in the language of a `ja` or `zh` hotel."""
    if language not in TRANSLATE_SYSTEM_PROMPTS:
        return False
    return message_language(message, han_as=han_as_for(language)) != language


def search_text(message: str, language: str = "ja") -> str:
    """Text to embed for retrieval. The embedding model matches across languages poorly, so a message not in the hotel's
    FAQ language is translated first. Falls back to the original message if the translation comes back empty."""
    if not needs_translation(message, language):
        return message
    return _translate_chain(language).invoke({"message": message}).strip() or message


def find_faq(message: str, faqs: list[tuple[str, str]]) -> tuple[str, str] | None:
    """`faqs` are (question, answer) pairs, most relevant first. Returns the first one the LLM says answers
    `message`, or None if none does."""
    if not faqs:
        return None
    chain = _chain()
    for question, answer in faqs:
        try:
            judgement = chain.invoke({"message": message, "faq_question": question})
        except OutputParserException:  # truncated / malformed JSON -> treat as "does not answer"
            continue
        if judgement is not None and judgement.relevant:
            return question, answer
    return None


def compose_reply(message: str, question: str, answer: str, han_as: str = "zh") -> str:
    """Write a direct reply to the guest's specific question from one FAQ. Falls back to the FAQ text if the
    model returns nothing."""
    reply = _reply_chain().invoke(
        {"message": message, "faq_question": question, "faq_answer": answer, "reply_language": reply_language(message, han_as)}
    )
    return reply.strip() or answer


def choose_answer_with_source(message: str, faqs: list[tuple[str, str]], han_as: str = "zh") -> tuple[str, str | None]:
    """Reply to `message` from the first FAQ that answers it, or return the apology if none does. Also returns the question of the FAQ the reply was written from (None for an apology)."""
    match = find_faq(message, faqs)
    if match is None:
        return APOLOGIES[message_language(message, han_as)], None
    return compose_reply(message, *match, han_as=han_as), match[0]


def ask_with_source(hotel_id: int, message: str) -> tuple[str, str | None]:
    """Full pipeline for hotel `hotel_id`: retrieve candidates, let the LLM vet them, then reply to the guest or apologize.
    Returns the reply and the question of the FAQ it came from (None for an apology).
    Raises `UnknownHotel` if the hotel isn't in the DB."""
    language = hotel_language(hotel_id)
    query = search_text(message, language)
    faqs = [(q, a) for q, a, _ in retrieve_faqs(hotel_id, embed_message(query), get_settings().faq_candidates)]
    return choose_answer_with_source(message, faqs, han_as=han_as_for(language))
