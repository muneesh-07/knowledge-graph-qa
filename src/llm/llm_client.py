"""
Unified LLM client — switches between Ollama (free), Claude, and OpenAI
via a single .env variable. Uses Pydantic structured outputs for reliable JSON.

Fixes applied for llama3.2 compatibility:
- Handles {} empty response instead of {"entities":[],"relationships":[]}
- Strips markdown fences if model wraps output in ```json blocks
- Falls back gracefully on any parse failure — never crashes the pipeline
"""

import os
import json
from typing import Type, TypeVar
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

T = TypeVar("T", bound=BaseModel)

# Responses that mean "nothing found" — normalised to empty result
_EMPTY_RESPONSES = {"", "{}", "null", "[]", "{ }", "{\n}"}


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
            self.model = os.getenv("LLM_MODEL", "llama3.2")

        elif self.provider == "claude":
            from anthropic import Anthropic
            self._client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
            self.model = os.getenv("CLAUDE_MODEL", "claude-haiku-4-5-20251001")

        elif self.provider == "openai":
            from openai import OpenAI
            self._client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

        else:
            raise ValueError(
                f"Unknown provider: '{self.provider}'. "
                f"Set LLM_PROVIDER in .env to: ollama | claude | openai"
            )

        print(f"[LLMClient] Provider: {self.provider} | Model: {self.model}")

    # ── Structured extraction ─────────────────────────────────────────────────

    def extract(self, user_prompt: str, schema: Type[T], system_prompt: str = "") -> T:
        """
        Extract structured data using a Pydantic schema.

        Args:
            user_prompt:   The text to extract from
            schema:        A Pydantic BaseModel class defining expected output
            system_prompt: Optional system context

        Returns:
            Validated instance of the schema. Never raises — returns empty
            schema instance on any failure so the pipeline keeps running.
        """
        if self.provider == "ollama":
            return self._extract_ollama(user_prompt, schema, system_prompt)
        elif self.provider == "claude":
            return self._extract_claude(user_prompt, schema, system_prompt)
        elif self.provider == "openai":
            return self._extract_openai(user_prompt, schema, system_prompt)

    def _extract_ollama(self, user_prompt: str, schema: Type[T], system_prompt: str) -> T:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt})

        response = self._ollama.chat(
            model=self.model,
            messages=messages,
            format=schema.model_json_schema(),  # Ollama enforces schema shape
            options={"temperature": 0},          # deterministic output
        )

        raw = response.message.content.strip()

        # llama3.2 quirk: returns {} instead of {"entities":[],...}
        if raw in _EMPTY_RESPONSES:
            raw = self._empty_json_for(schema)

        # Strip markdown fences if model wrapped output in ```json
        if raw.startswith("```"):
            lines = raw.split("\n")
            raw   = "\n".join(
                line for line in lines
                if not line.strip().startswith("```")
            ).strip()

        try:
            return schema.model_validate_json(raw)
        except Exception as e:
            print(f"[LLMClient] Parse warning (ollama): {e}")
            return schema.model_validate_json(self._empty_json_for(schema))

    def _extract_claude(self, user_prompt: str, schema: Type[T], system_prompt: str) -> T:
        full_prompt = (
            f"{system_prompt}\n\n"
            f"Respond ONLY with valid JSON matching this schema:\n"
            f"{json.dumps(schema.model_json_schema(), indent=2)}\n\n"
            f"{user_prompt}"
        )
        response = self._client.messages.create(
            model=self.model,
            max_tokens=2048,
            messages=[{"role": "user", "content": full_prompt}],
        )
        raw = response.content[0].text.strip()

        if raw in _EMPTY_RESPONSES:
            raw = self._empty_json_for(schema)

        if raw.startswith("```"):
            lines = raw.split("\n")
            raw   = "\n".join(
                line for line in lines
                if not line.strip().startswith("```")
            ).strip()

        try:
            return schema.model_validate_json(raw)
        except Exception as e:
            print(f"[LLMClient] Parse warning (claude): {e}")
            return schema.model_validate_json(self._empty_json_for(schema))

    def _extract_openai(self, user_prompt: str, schema: Type[T], system_prompt: str) -> T:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt})

        response = self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            response_format={"type": "json_object"},
        )
        raw = response.choices[0].message.content.strip()

        if raw in _EMPTY_RESPONSES:
            raw = self._empty_json_for(schema)

        try:
            return schema.model_validate_json(raw)
        except Exception as e:
            print(f"[LLMClient] Parse warning (openai): {e}")
            return schema.model_validate_json(self._empty_json_for(schema))

    # ── Plain chat ────────────────────────────────────────────────────────────

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """
        Plain text chat — no schema enforcement.
        Used for answer generation and Cypher generation.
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

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _empty_json_for(schema: Type[T]) -> str:
        """
        Build a minimal valid empty JSON for any schema.
        Inspects the schema's fields and sets lists to [] and others to null.
        Lets Pydantic validate successfully instead of crashing.
        """
        props  = schema.model_json_schema().get("properties", {})
        result = {}
        for field_name, field_def in props.items():
            if field_def.get("type") == "array" or "items" in field_def:
                result[field_name] = []
            else:
                result[field_name] = None
        return json.dumps(result)