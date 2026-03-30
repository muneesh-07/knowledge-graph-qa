"""
Unified LLM client — switches between Ollama (free), Claude, and OpenAI
via a single .env variable. Uses Pydantic structured outputs for reliable JSON.
"""

import os
import json
from typing import Type, TypeVar
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

T = TypeVar("T", bound=BaseModel)


class LLMClient:
    """
    One client, three providers. Change LLM_PROVIDER in .env to switch.

    Usage:
        llm = LLMClient()
        result = llm.extract(prompt, MyPydanticModel)
        plain  = llm.chat("system prompt", "user message")
    """

    def __init__(self):
        self.provider = os.getenv("LLM_PROVIDER", "ollama")
        self._init_client()

    def _init_client(self):
        if self.provider == "ollama":
            import ollama as _ollama
            self._ollama = _ollama
            self.model = os.getenv("LLM_MODEL", "llama3.1")

        elif self.provider == "claude":
            from anthropic import Anthropic
            self._client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
            self.model = os.getenv("CLAUDE_MODEL", "claude-haiku-4-5-20251001")

        elif self.provider == "openai":
            from openai import OpenAI
            self._client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

        else:
            raise ValueError(f"Unknown provider: {self.provider}. Use: ollama | claude | openai")

        print(f"[LLMClient] Provider: {self.provider} | Model: {self.model}")

    def extract(self, user_prompt: str, schema: Type[T], system_prompt: str = "") -> T:
        """
        Extract structured data using a Pydantic schema.
        Uses Ollama's native structured output — guarantees valid JSON.

        Args:
            user_prompt:   The text to extract from
            schema:        A Pydantic BaseModel class defining expected output
            system_prompt: Optional system context

        Returns:
            Validated instance of the schema
        """
        if self.provider == "ollama":
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": user_prompt})

            # Pass Pydantic schema directly — Ollama enforces the structure
            response = self._ollama.chat(
                model=self.model,
                messages=messages,
                format=schema.model_json_schema(),   # <- structured output
                options={"temperature": 0},           # <- deterministic
            )
            return schema.model_validate_json(response.message.content)

        elif self.provider == "claude":
            full_prompt = f"{system_prompt}\n\nRespond ONLY with valid JSON matching this schema:\n{json.dumps(schema.model_json_schema(), indent=2)}\n\n{user_prompt}"
            response = self._client.messages.create(
                model=self.model,
                max_tokens=2048,
                messages=[{"role": "user", "content": full_prompt}],
            )
            raw = response.content[0].text
            return schema.model_validate_json(raw)

        elif self.provider == "openai":
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": user_prompt})

            response = self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
            )
            raw = response.choices[0].message.content
            return schema.model_validate_json(raw)

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """
        Plain text chat — no schema enforcement.
        Used for answer generation (not extraction).
        """
        if self.provider == "ollama":
            response = self._ollama.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_prompt},
                ],
                options={"temperature": 0.3},
            )
            return response.message.content

        elif self.provider == "claude":
            response = self._client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            return response.content[0].text

        elif self.provider == "openai":
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_prompt},
                ],
            )
            return response.choices[0].message.content
