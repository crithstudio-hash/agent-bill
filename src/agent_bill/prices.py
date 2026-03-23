"""Bundled pricing data for LLM models.

Prices are in USD per 1,000 tokens (input and output priced separately).
Last verified: March 23, 2026.
Sources: official provider pricing pages (anthropic.com, openai.com, ai.google.dev, deepseek.com).

Users can register custom or corrected prices via ``register_price()``.
Note: ``register_price()`` mutates module-level state and affects all Bill
instances in the process. It does not persist across restarts.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass


PRICING_VERSION = "2026-03-23"

_price_lock = threading.Lock()


@dataclass(frozen=True, slots=True)
class ModelPrice:
    """Pricing for a single model."""

    provider: str
    model: str
    input_per_1k: float
    output_per_1k: float


# fmt: off
PRICES: dict[str, ModelPrice] = {
    # -- OpenAI ---------------------------------------------------------------
    "gpt-5":               ModelPrice("openai", "gpt-5",               0.00125, 0.0100),
    "gpt-5-mini":          ModelPrice("openai", "gpt-5-mini",          0.00025, 0.0020),
    "gpt-5-nano":          ModelPrice("openai", "gpt-5-nano",          0.00005, 0.0004),
    "gpt-4.1":             ModelPrice("openai", "gpt-4.1",             0.0020,  0.0080),
    "gpt-4.1-mini":        ModelPrice("openai", "gpt-4.1-mini",        0.0004,  0.0016),
    "gpt-4.1-nano":        ModelPrice("openai", "gpt-4.1-nano",        0.0001,  0.0004),
    "gpt-4o":              ModelPrice("openai", "gpt-4o",              0.0025,  0.0100),
    "gpt-4o-mini":         ModelPrice("openai", "gpt-4o-mini",         0.00015, 0.0006),
    "gpt-4-turbo":         ModelPrice("openai", "gpt-4-turbo",         0.0100,  0.0300),
    "gpt-4":               ModelPrice("openai", "gpt-4",               0.0300,  0.0600),
    "gpt-3.5-turbo":       ModelPrice("openai", "gpt-3.5-turbo",       0.0005,  0.0015),
    "o1":                  ModelPrice("openai", "o1",                  0.0150,  0.0600),
    "o1-mini":             ModelPrice("openai", "o1-mini",             0.0011,  0.0044),
    "o1-pro":              ModelPrice("openai", "o1-pro",              0.1500,  0.6000),
    "o3":                  ModelPrice("openai", "o3",                  0.0020,  0.0080),
    "o3-mini":             ModelPrice("openai", "o3-mini",             0.0011,  0.0044),
    "o4-mini":             ModelPrice("openai", "o4-mini",             0.0011,  0.0044),

    # -- Anthropic ------------------------------------------------------------
    "claude-opus-4.6":     ModelPrice("anthropic", "claude-opus-4.6",     0.0050,  0.0250),
    "claude-opus-4.5":     ModelPrice("anthropic", "claude-opus-4.5",     0.0050,  0.0250),
    "claude-opus-4.1":     ModelPrice("anthropic", "claude-opus-4.1",     0.0150,  0.0750),
    "claude-opus-4":       ModelPrice("anthropic", "claude-opus-4",       0.0150,  0.0750),
    "claude-sonnet-4.6":   ModelPrice("anthropic", "claude-sonnet-4.6",   0.0030,  0.0150),
    "claude-sonnet-4.5":   ModelPrice("anthropic", "claude-sonnet-4.5",   0.0030,  0.0150),
    "claude-sonnet-4":     ModelPrice("anthropic", "claude-sonnet-4",     0.0030,  0.0150),
    "claude-haiku-4.5":    ModelPrice("anthropic", "claude-haiku-4.5",    0.0010,  0.0050),
    "claude-haiku-3.5":    ModelPrice("anthropic", "claude-haiku-3.5",    0.0008,  0.0040),
    "claude-3-opus":       ModelPrice("anthropic", "claude-3-opus",       0.0150,  0.0750),
    "claude-3-sonnet":     ModelPrice("anthropic", "claude-3-sonnet",     0.0030,  0.0150),
    "claude-3-haiku":      ModelPrice("anthropic", "claude-3-haiku",      0.00025, 0.00125),

    # -- Google ---------------------------------------------------------------
    "gemini-2.5-pro":      ModelPrice("google", "gemini-2.5-pro",      0.00125, 0.0100),
    "gemini-2.5-flash":    ModelPrice("google", "gemini-2.5-flash",    0.0003,  0.0025),
    "gemini-2.5-flash-lite": ModelPrice("google", "gemini-2.5-flash-lite", 0.0001, 0.0004),
    "gemini-2.0-flash":    ModelPrice("google", "gemini-2.0-flash",    0.0001,  0.0004),
    "gemini-1.5-pro":      ModelPrice("google", "gemini-1.5-pro",      0.00125, 0.0050),
    "gemini-1.5-flash":    ModelPrice("google", "gemini-1.5-flash",    0.000075,0.0003),

    # -- Meta (typical hosted pricing) ----------------------------------------
    "llama-3.3-70b":       ModelPrice("meta", "llama-3.3-70b",        0.0009,  0.0009),
    "llama-3.1-405b":      ModelPrice("meta", "llama-3.1-405b",       0.0030,  0.0030),
    "llama-3.1-8b":        ModelPrice("meta", "llama-3.1-8b",         0.0001,  0.0001),

    # -- Mistral --------------------------------------------------------------
    "mistral-large":       ModelPrice("mistral", "mistral-large",      0.0020,  0.0060),
    "mistral-small":       ModelPrice("mistral", "mistral-small",      0.0002,  0.0006),
    "codestral":           ModelPrice("mistral", "codestral",          0.0003,  0.0009),

    # -- DeepSeek (V3.2 unified pricing) --------------------------------------
    "deepseek-chat":       ModelPrice("deepseek", "deepseek-chat",     0.00028, 0.00042),
    "deepseek-reasoner":   ModelPrice("deepseek", "deepseek-reasoner", 0.00028, 0.00042),

    # -- Cohere ---------------------------------------------------------------
    "command-r-plus":      ModelPrice("cohere", "command-r-plus",      0.0025,  0.0100),
    "command-r":           ModelPrice("cohere", "command-r",           0.00015, 0.0006),
}
# fmt: on

_ALIASES: dict[str, str] = {
    "gpt-4o-2024-08-06": "gpt-4o",
    "gpt-4o-2024-11-20": "gpt-4o",
    "gpt-4o-mini-2024-07-18": "gpt-4o-mini",
    "gpt-4-0125-preview": "gpt-4-turbo",
    "gpt-4-1106-preview": "gpt-4-turbo",
    "gpt-3.5-turbo-0125": "gpt-3.5-turbo",
    "claude-3-5-sonnet-20241022": "claude-sonnet-4",
    "claude-3-5-haiku-20241022": "claude-haiku-3.5",
    "claude-3-opus-20240229": "claude-3-opus",
    "claude-3-sonnet-20240229": "claude-3-sonnet",
    "claude-3-haiku-20240307": "claude-3-haiku",
    "claude-opus-4-20250514": "claude-opus-4",
    "claude-sonnet-4-20250514": "claude-sonnet-4",
    "gemini-2.0-flash-001": "gemini-2.0-flash",
    "gemini-1.5-pro-002": "gemini-1.5-pro",
    "gemini-1.5-flash-002": "gemini-1.5-flash",
    "meta-llama/llama-3.3-70b-instruct": "llama-3.3-70b",
    "meta-llama/llama-3.1-405b-instruct": "llama-3.1-405b",
    "meta-llama/llama-3.1-8b-instruct": "llama-3.1-8b",
    "deepseek-v3": "deepseek-chat",
    "deepseek-r1": "deepseek-reasoner",
}

# Precomputed sorted keys for prefix matching (longest first).
_sorted_keys: list[str] = sorted(PRICES, key=len, reverse=True)


def _rebuild_sorted_keys() -> None:
    global _sorted_keys
    _sorted_keys = sorted(PRICES, key=len, reverse=True)


def resolve_model(model: str) -> str:
    """Resolve a model name or alias to a canonical key in PRICES."""
    if model in PRICES:
        return model
    lower = model.lower()
    if lower in PRICES:
        return lower
    if model in _ALIASES:
        return _ALIASES[model]
    if lower in _ALIASES:
        return _ALIASES[lower]
    # Prefix matching: longest key first, require delimiter or end-of-string after match
    for key in _sorted_keys:
        if lower.startswith(key) and (len(lower) == len(key) or lower[len(key)] in "-_:/"):
            return key
    return model


def lookup(model: str) -> ModelPrice | None:
    """Look up pricing for a model. Returns None if unknown."""
    canonical = resolve_model(model)
    return PRICES.get(canonical)


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """Calculate the cost in USD for a single call. Returns None if model is unknown."""
    price = lookup(model)
    if price is None:
        return None
    return (input_tokens * price.input_per_1k + output_tokens * price.output_per_1k) / 1000


def register_price(
    key: str,
    *,
    provider: str,
    model: str,
    input_per_1k: float,
    output_per_1k: float,
) -> None:
    """Register a custom or corrected model price at runtime.

    This mutates module-level state and affects all Bill instances in the
    current process. Registered prices do not persist across restarts.
    """
    with _price_lock:
        PRICES[key] = ModelPrice(
            provider=provider,
            model=model,
            input_per_1k=input_per_1k,
            output_per_1k=output_per_1k,
        )
        _rebuild_sorted_keys()
