"""Call-sign generation — OpenAI-compatible chat API with deterministic fallback."""

import hashlib
import json
import logging

import httpx

from .config import settings

logger = logging.getLogger("danflow.callsign")

PROMPT_TEMPLATE = """Generate 3 call signs for the identity "{name}".

Each call sign: exactly 1 emoji + 1-3 English words (max 30 chars total).

Requirements:
- The call sign MUST have a perceptible link to the name
  (sound, meaning, visual pun, word decomposition, cultural reference)
- It should be memorable and fun
- No generic/random combinations

Examples of good associations:
- "gunegg" → 🥚 Egg Cannon (word decomposition: gun + egg)
- "nightowl-dev" → 🦉 Midnight Code (semantic: night owl → midnight)
- "storm-mac" → ⛈️ Thunder Drive (semantic: storm → thunder)

Return exactly 3 options as JSON array:
[{{"emoji": "🥚", "words": "Egg Cannon"}}, ...]"""

FALLBACK_EMOJIS = ["🔮", "⚡", "🌀", "🎯", "🦊", "🌊", "🔥", "💎", "🚀", "🌿"]
FALLBACK_WORDS = [
    "Spark", "Drift", "Pulse", "Orbit", "Flux",
    "Echo", "Nova", "Shade", "Bolt", "Prism",
]


async def generate_callsign_suggestions(name: str) -> list[dict]:
    if settings.llm_enabled_for_callsign:
        try:
            return await _call_openai_compatible(name)
        except Exception as e:
            logger.warning("LLM call sign request failed, using fallback: %s", e)

    return _deterministic_fallback(name)


async def _call_openai_compatible(name: str) -> list[dict]:
    timeout = httpx.Timeout(settings.DANFLOW_LLM_TIMEOUT)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            settings.llm_chat_completions_url,
            headers={
                "Authorization": f"Bearer {settings.llm_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.DANFLOW_LLM_MODEL,
                "messages": [{"role": "user", "content": PROMPT_TEMPLATE.format(name=name)}],
                "max_tokens": 256,
                "temperature": 0.7,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise ValueError("empty choices in LLM response")
        msg = choices[0].get("message") or {}
        text = msg.get("content") or ""
        if isinstance(text, list):
            text = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in text
            )
        text = str(text).strip()
        if not text:
            raise ValueError("empty message content in LLM response")
        start = text.index("[")
        end = text.rindex("]") + 1
        return json.loads(text[start:end])


def _deterministic_fallback(name: str) -> list[dict]:
    h = int(hashlib.md5(name.encode()).hexdigest(), 16)
    results = []
    for i in range(3):
        idx = (h + i * 7) % len(FALLBACK_EMOJIS)
        widx = (h + i * 13) % len(FALLBACK_WORDS)
        widx2 = (h + i * 17 + 3) % len(FALLBACK_WORDS)
        results.append({
            "emoji": FALLBACK_EMOJIS[idx],
            "words": FALLBACK_WORDS[widx] + " " + FALLBACK_WORDS[widx2],
        })
    return results
