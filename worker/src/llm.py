"""
LLM client for Cloudflare Workers Python.
Calls Groq's OpenAI-compatible API directly via fetch.
Replaces the openai SDK (which has native extensions that don't run in Workers).
"""

import json
from js import fetch, Object
from pyodide.ffi import to_js


GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"


async def _groq_request(env, messages: list, temperature: float = 0.7, max_tokens: int = 2048) -> str:
    """Make a raw request to the Groq API. Returns the assistant message content."""
    payload = {
        "model": GROQ_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    init = to_js({
        "method": "POST",
        "headers": {
            "Authorization": f"Bearer {env.GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        "body": json.dumps(payload),
    }, dict_converter=Object.fromEntries)

    response = await fetch(GROQ_API_URL, init)
    data = await response.json()

    # Check for API error response
    if hasattr(data, 'error'):
        error_msg = data.error.message if hasattr(data.error, 'message') else str(data.error)
        raise Exception(f"Groq API error: {error_msg}")

    if not hasattr(data, 'choices') or data.choices is None:
        raise Exception(f"Unexpected Groq response shape: choices missing")

    return data.choices[0].message.content


async def chat(env, messages: list, system: str = "", temperature: float = 0.7, max_tokens: int = 2048) -> str:
    """Send a chat request and return the assistant's reply as a string."""
    full_messages = []
    if system:
        full_messages.append({"role": "system", "content": system})
    full_messages.extend(messages)
    return await _groq_request(env, full_messages, temperature=temperature, max_tokens=max_tokens)


async def chat_json(env, messages: list, system: str = "", temperature: float = 0.2, max_tokens: int = 2048) -> str:
    """Like chat(), but appends a JSON-only instruction and returns the raw string for parsing."""
    json_system = (system + "\n\nRespond ONLY with valid JSON. No markdown, no explanation.").strip()
    return await chat(env, messages, system=json_system, temperature=temperature, max_tokens=max_tokens)
