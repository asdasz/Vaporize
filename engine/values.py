"""Value expressions used by effect params.

- an int
- {invoke: N}                                   invoke + N (never below 0)
- {count: {played: {element: fire, other: true}}}   cards played this turn with that element
- {count: {unique_played_elements: {other: true}}}  different elements on cards played this turn
- {sum: [v1, v2, ...]}
- {min: [v1, v2, ...]}                              smallest value, e.g. "(max. 4)" = {min: [value, 4]}
- {max: [...]}, {mul: [...]}, {div_ceil: [a, b]}    largest value, product, a / b rounded up
- {count: {ally_units: {min_tier: 2}}}              your units on tier 2 or higher
- {count: {prepares_this_turn: {}}}                 prepares you triggered this turn
- {count: {ally_tiers: {}}}                         different tiers where you have a unit
- {count: {enemy_kills_this_turn: {}}}              enemy units you destroyed this turn
- {count: {opponents: {}}}                          number of other players (players - 1)
- {count: {resource: {}}}                           your class resource (Monarch gold), not counting resource kept on units
- {count: {ally_units: {same_tier: true}}}          your units on the same tier as this unit (itself included)
- {count: {units_on_source_tier: {}}}               every player's units on this unit's tier (itself included)
"""

from __future__ import annotations

from typing import Any

from engine.context import EffectContext
from engine.invoke import invoke
from engine.rules import ELEMENTS

COUNTERS = {
    "played": {"element", "other", "filter"},
    "unique_played_elements": {"other"},
    "ally_units": {"min_tier", "same_tier"},
    "ally_tiers": set(),
    "prepares_this_turn": set(),
    "enemy_kills_this_turn": set(),
    "kills_this_turn": set(),
    "enemy_units_died_this_turn": set(),
    "card_kills": set(),
    "last_roll": set(),
    "opponents": set(),
    "discard_cards": set(),
    "discard_element": {"element"},
    "vp": set(),
    "elements_at_least_twice": {"other"},
    "resource": set(),
    "units_on_source_tier": set(),
}


def validate_value(value: Any, where: str) -> list[str]:
    if isinstance(value, bool):
        return [f"{where}: expected a number or a value expression"]
    if isinstance(value, int):
        return []
    if isinstance(value, dict) and len(value) == 1:
        (kind, arg), = value.items()
        if kind == "invoke" and isinstance(arg, int) and not isinstance(arg, bool):
            return []
        if kind in ("sum", "min", "max", "mul", "div_ceil", "div_floor") and isinstance(arg, list) and arg:
            return [e for i, v in enumerate(arg) for e in validate_value(v, f"{where}.{kind}[{i}]")]
        if kind == "count" and isinstance(arg, dict) and len(arg) == 1:
            (counter, params), = arg.items()
            if counter not in COUNTERS or not isinstance(params, dict):
                return [f"{where}: unknown counter {counter!r}"]
            errors = [f"{where}.count.{counter}: unknown param {k!r}" for k in sorted(params.keys() - COUNTERS[counter])]
            if "element" in params and params["element"] not in ELEMENTS:
                errors.append(f"{where}.count.{counter}: unknown element {params['element']!r}")
            return errors
    return [f"{where}: expected an int, {{invoke: N}}, {{count: …}} or {{sum: […]}}, got {value!r}"]


def _played(ctx: EffectContext, other: bool) -> list[tuple[str, ...]]:
    source_uid = ctx.source.uid if ctx.source else None
    return [p.elements for p in ctx.player.played_this_turn if not (other and p.uid == source_uid)]


def _count(ctx: EffectContext, counter: str, params: dict[str, Any]) -> int:
    other = bool(params.get("other"))
    if counter == "played":  # without `element`: every card played this turn
        if "filter" in params:  # 040: cards with a non-primary (or primary) element
            from engine.conditions import _matches

            primary = ctx.class_def.primary_elements
            return sum(1 for els in _played(ctx, other) if _matches(els, params["filter"], primary))
        return sum(1 for els in _played(ctx, other) if "element" not in params or params["element"] in els)
    if counter == "unique_played_elements":
        return len({e for els in _played(ctx, other) for e in els})
    if counter == "ally_units":
        units = ctx.state.units_of(ctx.seat)
        if params.get("same_tier"):  # 141: "each unit in this unit's row, including this unit"
            source_tier = next((t for t, u in units if ctx.source is not None and u.uid == ctx.source.uid), None)
            return sum(1 for tier, _ in units if tier == source_tier) if source_tier is not None else 0
        return sum(1 for tier, _ in units if tier >= params.get("min_tier", 1))
    if counter == "resource":
        return ctx.player.resource
    if counter == "units_on_source_tier":  # 141: "each unit in this unit's row" - everyone's units on that tier
        mine = next((t for t, u in ctx.state.units_of(ctx.seat) if ctx.source is not None and u.uid == ctx.source.uid), None)
        if mine is None:
            return 0
        return sum(1 for p in ctx.state.players for t, _ in ctx.state.units_of(p.seat) if t == mine)
    if counter == "ally_tiers":
        return len({tier for tier, _ in ctx.state.units_of(ctx.seat)})
    if counter == "prepares_this_turn":
        return ctx.player.prepares_this_turn
    if counter == "enemy_kills_this_turn":
        return ctx.player.enemy_kills_this_turn
    if counter == "kills_this_turn":  # 138: every unit your cards and units destroyed this turn
        return ctx.player.kills_this_turn
    if counter == "enemy_units_died_this_turn":  # 131: other players' units that died this turn, whoever killed them
        return sum(p.units_lost_this_turn for p in ctx.state.players if p.seat != ctx.seat)
    if counter == "last_roll":  # Highroller: your last invoke's final die result (0 before the first roll)
        return ctx.player.last_roll or 0
    if counter == "card_kills":  # units destroyed by this card so far (139)
        return ctx.kills
    if counter == "opponents":
        return len(ctx.state.players) - 1
    if counter == "discard_cards":  # discard pile incl. cards played this turn
        return len(ctx.player.discard) + len(ctx.player.in_play)
    if counter == "discard_element":  # cards of an element in your discard pile (incl. played this turn)
        from engine.elements import elements_of

        return sum(1 for c in (*ctx.player.discard, *ctx.player.in_play) if params["element"] in elements_of(c, ctx.catalog))
    if counter == "vp":
        return ctx.player.vp
    if counter == "elements_at_least_twice":  # elements that appear on 2+ (other) cards played this turn
        from collections import Counter

        counts = Counter(e for els in _played(ctx, other) for e in set(els))
        return sum(1 for n in counts.values() if n >= 2)
    raise ValueError(f"unknown counter {counter!r}")


def resolve_value(ctx: EffectContext, value: Any) -> int:
    if isinstance(value, int):
        return value
    (kind, arg), = value.items()
    if kind == "invoke":
        return max(0, invoke(ctx) + int(arg))
    if kind == "sum":
        return sum(resolve_value(ctx, v) for v in arg)
    if kind == "min":
        return min(resolve_value(ctx, v) for v in arg)
    if kind == "max":
        return max(resolve_value(ctx, v) for v in arg)
    if kind == "mul":
        result = 1
        for v in arg:
            result *= resolve_value(ctx, v)
        return result
    if kind == "div_ceil":  # [a, b] -> a / b rounded up
        a, b = (resolve_value(ctx, v) for v in arg)
        return -(-a // b)
    if kind == "div_floor":  # [a, b] -> a / b rounded down ("1 for each 5 VP")
        a, b = (resolve_value(ctx, v) for v in arg)
        return a // b
    if kind == "count":
        (counter, params), = arg.items()
        return _count(ctx, counter, params)
    raise ValueError(f"unsupported value expression {value!r}")
