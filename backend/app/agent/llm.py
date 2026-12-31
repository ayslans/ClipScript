from __future__ import annotations

import os

from langchain_openai import ChatOpenAI

ANSWER_SECONDS = 180  # o padrão da OpenAI é dez minutos


def get_llm() -> ChatOpenAI:
    return ChatOpenAI(model=os.getenv("LLM_MODEL", "gpt-6.1-terra"), timeout=ANSWER_SECONDS)
