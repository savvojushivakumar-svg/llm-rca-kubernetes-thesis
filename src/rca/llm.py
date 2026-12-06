"""Thin wrapper around an OpenAI-compatible chat endpoint (Groq, Gemini, etc.).

Settings come from environment variables (see .env.example). Use the SAME
model for every agent so the comparison is fair, and record model + date.
Free tiers have per-minute and per-day limits, so rate-limit errors (HTTP 429)
are retried after a wait instead of crashing the run.
"""
import os
import time
from dataclasses import dataclass


@dataclass
class LLMReply:
    text: str
    tokens: int
    seconds: float


class LLM:
    def __init__(self, model=None, temperature=0.0, max_tries=6, wait_seconds=20):
        from openai import OpenAI  # imported here so tests need no API package

        self.model = model or os.environ["LLM_MODEL"]
        self.temperature = temperature
        self.max_tries = max_tries
        self.wait_seconds = wait_seconds
        self.client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                             api_key=os.environ["LLM_API_KEY"], max_retries=0)

    def chat(self, messages):
        start = time.time()
        for attempt in range(1, self.max_tries + 1):
            try:
                r = self.client.chat.completions.create(
                    model=self.model, messages=messages, temperature=self.temperature)
                break
            except Exception as e:  # only rate limits are retried
                if getattr(e, "status_code", None) != 429 or attempt == self.max_tries:
                    raise
                time.sleep(self.wait_seconds * attempt)
        used = r.usage.total_tokens if r.usage else 0
        return LLMReply(r.choices[0].message.content or "", used, time.time() - start)
