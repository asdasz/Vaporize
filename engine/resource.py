"""Changing a player's class resource (mana, gold, heat) and what reacts to it.

Every gain, loss or "set to" of the class resource made by an effect goes through `change_resource`, so that:

- `overflow: reset` resources (Robot heat) go back to 0 instead of above `hard_max`,
- "until the end of this turn, ignore any change to your heat" (`resource_locked` turn modifier, 238) holds,
- units can react: `on_resource_reset` (e.g. 244 "whenever your heat resets from 7 to 0") and
  `on_resource_max` (e.g. 245 "whenever you reach 7 heat").
"""

from __future__ import annotations

from engine.context import EffectContext

LOCK = "resource_locked"


def is_locked(ctx: EffectContext) -> bool:
    return any(m["kind"] == LOCK for m in ctx.player.turn_modifiers)


def change_resource(ctx: EffectContext, amount: int = 0, *, set_to: int | None = None, cap: int | None = None) -> int:
    """Add `amount` (may be negative) or set the resource to `set_to`. `cap` limits gains (Mage mana limit) but never
    lowers a value already above it. Returns the change actually made."""
    player = ctx.player
    rule = ctx.class_def.resource
    if is_locked(ctx):
        ctx.emit("log.resource_unchanged", seat=ctx.seat, resource=rule.key)
        return 0
    before = player.resource
    target = before + amount if set_to is None else set_to
    reset = False
    if rule.overflow == "reset" and rule.hard_max is not None and target > rule.hard_max:
        after, reset = 0, True  # "if your heat would go above 7, set it to 0 instead"
    else:
        after = target
        if cap is not None and after > before:
            after = min(after, max(cap, before))
        if rule.hard_max is not None:
            after = min(after, max(rule.hard_max, before) if set_to is None else rule.hard_max)
        after = max(0, after)
    player.resource = after
    if reset:
        ctx.emit("log.resource_reset", seat=ctx.seat, resource=rule.key, before=before)
    elif after > before:
        ctx.emit("log.gain_resource", seat=ctx.seat, amount=after - before, resource=rule.key)
    elif after < before:
        ctx.emit("log.lose_resource", seat=ctx.seat, amount=before - after, resource=rule.key)
    if reset:
        _unit_triggers(ctx, "on_resource_reset")
    elif rule.hard_max is not None and after == rule.hard_max and before != after:
        _unit_triggers(ctx, "on_resource_max")
    return after - before


def _unit_triggers(ctx: EffectContext, trigger: str) -> None:
    from engine.combat import find_unit
    from engine.resolver import resolve_effects  # local import: resolver imports the effects package

    for _, unit in list(ctx.state.units_of(ctx.seat)):
        nodes = ctx.catalog.card(unit.def_id).triggers.get(trigger, ())
        if nodes and not unit.is_token and find_unit(ctx.state, unit.uid):  # not if an earlier trigger killed it
            child = ctx.as_seat(ctx.seat, unit)
            resolve_effects(child, nodes)
            ctx.adopt(child)
