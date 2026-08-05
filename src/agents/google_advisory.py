from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import groq
from groq import AsyncGroq

from src.contracts.models import AgentAdvisory, CaseOutput

MODEL_NAME: Final = "llama-3.1-8b-instant"


@dataclass(frozen=True, slots=True)
class GroqAdvisoryAgent:
    api_key: str

    async def review(self, result: CaseOutput) -> AgentAdvisory | None:
        if not self.api_key:
            return None
        client = AsyncGroq(api_key=self.api_key, timeout=30.0, max_retries=3)
        try:
            response = await client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {
                        "role": "user",
                        "content": (
                            "Review this deterministic dispute decision. Do not change facts or "
                            "amounts. Return one concise Vietnamese paragraph.\n"
                            + result.model_dump_json()
                        ),
                    }
                ],
                temperature=0,
            )
        except groq.APIError:
            return None
        content = response.choices[0].message.content
        if content is None:
            return None
        return AgentAdvisory(summary=content.strip())
