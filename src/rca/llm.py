"""Thin wrapper around an OpenAI-compatible chat endpoint (Groq, Gemini, etc.).

Settings come from environment variables (see .env.example). Use the SAME
model for every agent so the comparison is fair, and record model + date.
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
    def __init__(self, model=None, temperature=0.0):
        from openai import OpenAI  # imported here so tests need no API package

        self.model = model or os.environ["LLM_MODEL"]
        self.temperature = temperature
        self.client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                             api_key=os.environ["LLM_API_KEY"])

    def chat(self, messages):
        start = time.time()
        r = self.client.chat.completions.create(
            model=self.model, messages=messages, temperature=self.temperature)
        used = r.usage.total_tokens if r.usage else 0
        return LLMReply(r.choices[0].message.content or "", used, time.time() - start)
