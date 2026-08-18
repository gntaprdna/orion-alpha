"""ai.llm_client — Shared LLM client untuk semua agent.

Primary backend: freemodel.dev pakai OpenAI Responses API (newer, agent-oriented
format dengan native tool calling + reasoning effort tuning).

Per-agent usage:
    from ai.llm_client import chat_freemodel

    reply = chat_freemodel(
        system_prompt=MY_SYSTEM_PROMPT,
        input_list=[{"role": "user", "content": message}],
        tools=MY_TOOLS,             # OpenAI Chat Completions format (auto-converted)
        tool_executor=my_executor,  # callable: (name, args) -> dict
    )
    if reply is None:
        # freemodel gagal — fallback ke Gemini / Ollama (per-agent decision)
        reply = my_fallback(message)

Env vars (resolved at module load):
    FREEMODEL_API_KEY        — required, fallback to None
    FREEMODEL_BASE_URL       — default "https://api.freemodel.dev"
    FREEMODEL_MODEL          — default "gpt-5.5"
    FREEMODEL_REASONING      — default "low" (low|medium|high|xhigh).
                               Synthesis-heavy callers (e.g. orchestrator deep_analysis)
                               can override per-call. Default "low" avoids burning
                               reasoning tokens on trivial price lookups.
    FREEMODEL_TIMEOUT_SEC    — default 60. Per-request timeout in seconds.
    FREEMODEL_MAX_OUTPUT     — default 1500. Token cap; protects Telegram 4096-char
                               limit + runaway-cost from synthesis loops.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Callable

from openai import OpenAI

logger = logging.getLogger(__name__)

FREEMODEL_API_KEY    = os.getenv("FREEMODEL_API_KEY", "")
FREEMODEL_BASE_URL   = os.getenv("FREEMODEL_BASE_URL", "https://api.freemodel.dev")
FREEMODEL_MODEL      = os.getenv("FREEMODEL_MODEL", "gpt-5.5")
FREEMODEL_REASONING  = os.getenv("FREEMODEL_REASONING", "low")
FREEMODEL_TIMEOUT    = float(os.getenv("FREEMODEL_TIMEOUT_SEC", "60"))
FREEMODEL_MAX_OUTPUT = int(os.getenv("FREEMODEL_MAX_OUTPUT", "1500"))

_client: OpenAI | None = None


def get_freemodel_client() -> OpenAI | None:
    """Lazy-init freemodel.dev client. Returns None kalau API key kosong."""
    global _client
    if not FREEMODEL_API_KEY:
        return None
    if _client is None:
        _client = OpenAI(
            api_key=FREEMODEL_API_KEY,
            base_url=FREEMODEL_BASE_URL,
            timeout=FREEMODEL_TIMEOUT,
        )
    return _client


def is_freemodel_configured() -> bool:
    """Cek apakah freemodel API key ada — caller bisa decide fallback path."""
    return bool(FREEMODEL_API_KEY)


def convert_tools_to_responses(openai_tools: list[dict]) -> list[dict]:
    """Convert OpenAI Chat Completions tool format ke Responses API flat format.

    Chat Completions: {"type": "function", "function": {"name": ..., "parameters": ...}}
    Responses API:   {"type": "function", "name": ..., "parameters": ...}

    Returns empty list kalau input None/empty.
    """
    if not openai_tools:
        return []
    out = []
    for t in openai_tools:
        if t.get("type") != "function":
            continue
        fn = t.get("function", {})
        out.append({
            "type":        "function",
            "name":        fn.get("name", ""),
            "description": fn.get("description", ""),
            "parameters":  fn.get("parameters", {}),
        })
    return out


def extract_response_text(response) -> str | None:
    """Extract final assistant text dari Responses API output.

    Output bisa mix: 'reasoning' (internal, skip), 'function_call' (tool inv),
    'message' (assistant text). Prefer response.output_text helper, fallback
    manual extraction dari message items.

    Returns:
        str   — extracted text
        None  — empty/missing text (callers should treat as failure and fall back)

    Defensive: handle case where response itself adalah string (malformed
    server response yang ga ngikutin shape standar).
    """
    # Defensive: kalau response sendiri string (malformed server), return as-is
    if isinstance(response, str):
        return response or None

    text = getattr(response, "output_text", None)
    if text:
        return text
    texts: list[str] = []
    output_attr = getattr(response, "output", None)
    # Defensive: output might be string instead of list di malformed response
    if not isinstance(output_attr, list):
        coerced = text or (str(output_attr) if output_attr else "")
        return coerced or None
    for item in output_attr:
        if getattr(item, "type", None) != "message":
            continue
        for content in getattr(item, "content", []) or []:
            t = getattr(content, "text", None)
            if t:
                texts.append(t)
    return "\n".join(texts) if texts else None


def chat_freemodel(
    system_prompt: str,
    input_list: list[dict],
    tools: list[dict] | None = None,
    tool_executor: Callable[[str, dict], object] | None = None,
    model: str | None = None,
    reasoning: str | None = None,
    max_rounds: int = 5,
    max_output_tokens: int | None = None,
) -> str | None:
    """Chat via freemodel.dev pakai Responses API dengan multi-round tool calling.

    Args:
        system_prompt:     System instruction untuk model
        input_list:        Conversation context. Items bisa berupa:
                           - {"role": "user|assistant", "content": str}
                           - {"type": "function_call", "call_id": ..., "name": ..., "arguments": ...}
                           - {"type": "function_call_output", "call_id": ..., "output": ...}
                           Function call items auto-injected oleh loop ini.
        tools:             OpenAI Chat Completions tool format (akan auto-convert).
                           None = no tool calling, pure text chat.
        tool_executor:     Callable (name, args_dict) -> any. Required kalau tools ada.
        model:             Override FREEMODEL_MODEL env var.
        reasoning:         Override FREEMODEL_REASONING. Set ke "" / None untuk disable.
        max_rounds:        Max tool-calling iterations (default 5).
        max_output_tokens: Cap output tokens per round. Default FREEMODEL_MAX_OUTPUT.
                           Protects Telegram 4096-char limit + cost runaway.

    Returns:
        str  — final assistant text
        None — rate limit / service unavailable / config missing / empty output
               (caller harus fallback ke provider lain)
    """
    client = get_freemodel_client()
    if client is None:
        return None

    responses_tools = convert_tools_to_responses(tools or [])
    use_model       = model or FREEMODEL_MODEL
    use_reasoning   = reasoning if reasoning is not None else FREEMODEL_REASONING
    use_max_tokens  = max_output_tokens if max_output_tokens is not None else FREEMODEL_MAX_OUTPUT

    # Mutable copy supaya kita bisa append function_call items
    input_buf = list(input_list)

    try:
        for round_idx in range(max_rounds):
            kwargs: dict = {
                "model":             use_model,
                "input":             input_buf,
                "instructions":      system_prompt,
                "store":             False,
                "max_output_tokens": use_max_tokens,
            }
            if responses_tools:
                kwargs["tools"] = responses_tools
            if use_reasoning:
                kwargs["reasoning"] = {"effort": use_reasoning}

            response = client.responses.create(**kwargs)

            # Defensive: kalau response sendiri string (malformed server),
            # treat sebagai final text — skip tool processing.
            if isinstance(response, str):
                logger.warning(
                    f"[llm_client] freemodel({use_model}) returned string "
                    f"instead of Response object — treating as final text"
                )
                return response or None

            # Defensive: response.output might be unexpected type (str / None
            # bukannya list) dari malformed server response. Coerce ke list
            # supaya filter di bawah ga crash dengan AttributeError.
            output_attr = getattr(response, "output", None)
            if not isinstance(output_attr, list):
                # Tidak ada tool calls — extract text + return
                text = extract_response_text(response)
                logger.info(
                    f"[llm_client] freemodel({use_model}) OK "
                    f"(round {round_idx + 1}, no-tool path — output not list)"
                )
                return text

            # Pisahkan function_call dari message items
            function_calls = [
                item for item in output_attr
                if getattr(item, "type", None) == "function_call"
            ]

            if not function_calls or tool_executor is None:
                # No tools called OR no executor → return final text
                text = extract_response_text(response)
                logger.info(f"[llm_client] freemodel({use_model}) OK "
                            f"(round {round_idx + 1})")
                return text

            # Append function_call items + outputs ke input untuk next round
            for fc in function_calls:
                fn_name     = getattr(fc, "name", "")
                fn_args_raw = getattr(fc, "arguments", "") or ""
                call_id     = (getattr(fc, "call_id", None)
                               or getattr(fc, "id", ""))

                input_buf.append({
                    "type":      "function_call",
                    "call_id":   call_id,
                    "name":      fn_name,
                    "arguments": fn_args_raw,
                })

                try:
                    fn_args = json.loads(fn_args_raw) if fn_args_raw else {}
                except json.JSONDecodeError:
                    fn_args = {}

                try:
                    result = tool_executor(fn_name, fn_args)
                except Exception as e:
                    logger.error(f"[llm_client] tool {fn_name} exec error: {e}")
                    result = {"error": str(e)[:200]}

                input_buf.append({
                    "type":    "function_call_output",
                    "call_id": call_id,
                    "output":  json.dumps(result, ensure_ascii=False),
                })

        # Max rounds reached tanpa final message
        logger.warning(f"[llm_client] max_rounds ({max_rounds}) reached untuk {use_model}")
        return ("Maaf, terlalu banyak iterasi tool — coba pertanyaan yang lebih "
                "spesifik.")

    except Exception as e:
        err = str(e)
        if any(x in err for x in ("429", "rate", "503", "unavailable", "overloaded", "timeout", "timed out")):
            logger.warning(f"[llm_client] freemodel rate-limited/timeout/unavailable: {err[:100]}")
            return None
        logger.error(f"[llm_client] freemodel error: {e}", exc_info=True)
        return None


def chat_freemodel_text(
    system_prompt: str,
    user_message: str,
    model: str | None = None,
    reasoning: str | None = None,
    max_output_tokens: int | None = None,
) -> str | None:
    """Convenience: simple text-in-text-out chat (no tools, no history).

    Dipakai trading_agents untuk verdict synthesis dst — single-turn, no tools.
    Returns None kalau provider unavailable.
    """
    return chat_freemodel(
        system_prompt=system_prompt,
        input_list=[{"role": "user", "content": user_message}],
        tools=None,
        tool_executor=None,
        max_output_tokens=max_output_tokens,
        model=model,
        reasoning=reasoning,
        max_rounds=1,
    )
