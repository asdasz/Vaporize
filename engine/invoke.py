"""Invoke: each class turns something into a value (Mage: spend any amount of mana)."""

from __future__ import annotations

from engine.context import EffectContext
from engine.prompts import Prompt

INVOKE_MODES = ("spend_resource_any", "resource_chart", "dice")


def invoke_bonus(ctx: EffectContext) -> int:
    """Everything added to this card's invoke value.

    - one-off bonuses for this card (e.g. "the next spell you play gets +1"),
    - for spells: the class passive (Mage +1) and units on your board with `spell_invoke_bonus`.
    """
    bonus = ctx.invoke_extra
    if ctx.source is None or ctx.catalog.card(ctx.source.def_id).type != "spell":
        return bonus
    bonus += sum(int(p.get("amount", 0)) for p in ctx.class_def.passives if p.get("modifier") == "spell_invoke_bonus")
    for _, unit in ctx.state.units_of(ctx.seat):
        for mod in ctx.catalog.card(unit.def_id).modifiers:
            bonus += int(mod.get("spell_invoke_bonus", 0))
    return bonus


def invoke(ctx: EffectContext) -> int:
    """Invoke once per card resolution; later uses on the same card reuse the value."""
    if ctx.invoke_value is not None:
        return ctx.invoke_value
    cdef = ctx.class_def
    mode = cdef.invoke.get("mode")
    prepares = sum(1 for _, u in ctx.state.units_of(ctx.seat) for m in ctx.catalog.card(u.def_id).modifiers if m.get("prepare_before_invoke"))
    if prepares:  # "each time you use invoke, prepare first"
        from engine.resolver import resolve_effects  # local import: resolver imports effects

        for _ in range(prepares):
            ctx.player.prepares_this_turn += 1
            resolve_effects(ctx, cdef.prepare)
    bonus = invoke_bonus(ctx)
    rules = (ctx.catalog.card(ctx.source.def_id).invoke_rules if ctx.source else None) or {}
    free = bool(rules.get("free"))  # 134: "this invoke does not spend your gold"
    if not free:  # 140: "your next invoke this turn does not spend your gold" (used up by this invoke)
        mods = ctx.player.turn_modifiers
        i = next((n for n, m in enumerate(mods) if m["kind"] == "next_invoke_free"), None)
        if i is not None:
            free = True
            ctx.player.turn_modifiers = mods[:i] + mods[i + 1 :]
    if mode == "spend_resource_any":
        # Spend any amount of the class resource, up to the class cap (Monarch: 10 at once) and the card's cap.
        caps = [ctx.player.resource]
        if cdef.invoke.get("max") is not None:
            caps.append(int(cdef.invoke["max"]))
        if rules.get("max") is not None:
            caps.append(int(rules["max"]))
        params = {"resource": cdef.resource.key, "bonus": bonus}
        if free:
            params["free"] = True
        spent = ctx.ask(Prompt(kind="number", key="prompt.invoke", params=params, min=0, max=max(0, min(caps))))
        if not free:
            ctx.player.resource -= spent
    elif mode == "dice":
        from engine.dice import dice_invoke  # local import: dice -> vp -> combat

        _, value = dice_invoke(ctx, bonus)
        ctx.invoke_value = value
        return value
    elif mode == "resource_chart":
        # Robot: the value comes from a chart indexed by your current heat (no choice), then you gain heat.
        chart = cdef.invoke["chart"]
        value = int(chart[min(max(ctx.player.resource, 0), len(chart) - 1)]) + bonus
        ctx.invoke_value = value
        ctx.emit("log.invoke_chart", seat=ctx.seat, value=value, heat=ctx.player.resource, resource=cdef.resource.key)
        gain = int(cdef.invoke.get("then_gain", 0))
        if gain:
            from engine.resource import change_resource  # local import: resource -> context

            change_resource(ctx, gain)
        return value
    else:
        raise ValueError(f"unknown invoke mode {mode!r} for class {cdef.id}")
    value = spent + bonus
    ctx.invoke_value = value
    ctx.emit("log.invoke", seat=ctx.seat, spent=0 if free else spent, value=value, resource=cdef.resource.key)
    return value
