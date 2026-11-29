"""Versioned token prices and cost arithmetic.

Money is handled as Decimal end to end so ledger totals never drift.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

METERS: tuple[str, ...] = ("prefill", "cached_prefill", "sample", "train")
_MILLION = Decimal(1_000_000)


class PriceError(ValueError):
    """The price table is malformed, or a cost was requested for something it doesn't price."""


@dataclass(frozen=True)
class PriceTable:
    source: str
    checked: str
    models: Mapping[str, Mapping[str, Decimal]]


def _to_price(value: object, where: str) -> Decimal:
    if not isinstance(value, str | int | float) or isinstance(value, bool):
        raise PriceError(f"{where}: price must be a number, got {value!r}")
    try:
        price = Decimal(str(value))
    except InvalidOperation as exc:
        raise PriceError(f"{where}: not a number: {value!r}") from exc
    if not price.is_finite() or price < 0:
        raise PriceError(f"{where}: price must be finite and non-negative, got {price}")
    return price


def load_prices(path: Path) -> PriceTable:
    raw: Any = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise PriceError(f"{path}: top level must be an object")
    doc = cast(dict[str, Any], raw)
    for key in ("source", "checked", "models"):
        if key not in doc:
            raise PriceError(f"{path}: missing {key!r}")
    models_raw: Any = doc["models"]
    if not isinstance(models_raw, dict) or not models_raw:
        raise PriceError(f"{path}: 'models' must be a non-empty object")
    models: dict[str, dict[str, Decimal]] = {}
    for model, meters in cast(dict[str, Any], models_raw).items():
        if not isinstance(meters, dict):
            raise PriceError(f"{path}: {model}: meters must be an object")
        named = cast(dict[str, Any], meters)
        if set(named) != set(METERS):
            raise PriceError(f"{path}: {model}: meters must be {METERS}, got {sorted(named)}")
        models[model] = {m: _to_price(named[m], f"{model}.{m}") for m in METERS}
    return PriceTable(source=str(doc["source"]), checked=str(doc["checked"]), models=models)


def cost_usd(table: PriceTable, model: str, tokens: Mapping[str, int]) -> Decimal:
    """Cost of a token count per meter. Unknown models or meters raise rather than guess."""
    if model not in table.models:
        raise PriceError(f"no price for model {model!r}")
    prices = table.models[model]
    total = Decimal(0)
    for meter, count in tokens.items():
        if meter not in prices:
            raise PriceError(f"unknown meter {meter!r}")
        # Runtime check on purpose: token counts arrive from API responses, not just typed code.
        valid = isinstance(count, int) and not isinstance(count, bool)  # pyright: ignore[reportUnnecessaryIsInstance]
        if not valid or count < 0:
            raise PriceError(f"{meter}: token count must be a non-negative int, got {count!r}")
        total += prices[meter] * Decimal(count) / _MILLION
    return total
