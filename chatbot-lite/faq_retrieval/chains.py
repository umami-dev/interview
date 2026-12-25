"""The one place a LangChain chain is assembled: prompt | ChatOllama | output parser."""

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from pydantic import BaseModel

MAX_REPLY_TOKENS = 400
MAX_JUDGEMENT_TOKENS = 30   # hard cap so a small model can't ramble; a truncated judgement counts as "no"
MAX_TRANSLATION_TOKENS = 100


def build_chain(
    system_prompt: str,
    user_prompt: str,
    *,
    model: str,
    base_url: str,
    max_tokens: int,
    schema: type[BaseModel] | None = None,
):
    """`system_prompt | ChatOllama`, then structured output for `schema` if given, else a plain-string parser."""
    llm = ChatOllama(model=model, base_url=base_url, temperature=0, num_predict=max_tokens)
    prompt = ChatPromptTemplate.from_messages([("system", system_prompt), ("human", user_prompt)])
    if schema is not None:
        return prompt | llm.with_structured_output(schema)
    return prompt | llm | StrOutputParser()
