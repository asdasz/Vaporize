"""Effects that change the rest of the turn ("your next spell…", "this turn…")."""

from __future__ import annotations

from typing import Any

from engine.context import EffectContext
from engine.effects.registry import effect
from engine.values import resolve_value


@effect("next_spell_invoke_bonus", required=("amount",), optional=("element", "element_amount"))
def next_spell_invoke_bonus(ctx: EffectContext, p: dict[str, Any]) -> None:
    """The next spell you play this turn gets +amount invoke (or +element_amount if it has `element`)."""
    ctx.player.turn_modifiers.append(
        {
            "kind": "next_spell_invoke_bonus",
            "amount": resolve_value(ctx, p["amount"]),
            "element": p.get("element"),
            "element_amount": p.get("element_amount", 0),
        }
    )
    ctx.emit("log.next_spell_bonus", seat=ctx.seat)


@effect("next_invoke_free")
def next_invoke_free(ctx: EffectContext, p: dict[str, Any]) -> None:
    """140: your next invoke this turn doesn't spend your class resource (any card that invokes)."""
    ctx.player.turn_modifiers.append({"kind": "next_invoke_free"})
    ctx.emit("log.next_invoke_free", seat=ctx.seat)


@effect("next_spell_twice", optional=("vp_per_kill",))
def next_spell_twice(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Your next spell this turn resolves twice with the same invoke value."""
    ctx.player.turn_modifiers.append({"kind": "next_spell_twice", "vp_per_kill": p.get("vp_per_kill", 0)})
    ctx.emit("log.next_spell_twice", seat=ctx.seat)


@effect("boost_attack", required=("amount",))
def boost_attack(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Each of your units on the board gains +amount attack until the end of this turn."""
    amount = resolve_value(ctx, p["amount"])
    for _, unit in ctx.state.units_of(ctx.seat):
        unit.temp_attack += amount
    ctx.emit("log.attack_boosted", seat=ctx.seat, amount=amount)


@effect("vp_per_attack_kill", required=("amount",))
def vp_per_attack_kill(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Until the end of this turn, gain VP whenever one of your units' attacks destroys an enemy unit."""
    ctx.player.turn_modifiers.append({"kind": "vp_per_attack_kill", "amount": resolve_value(ctx, p["amount"])})


@effect("boost_units", required=("target",), optional=("attack", "extra_attacks", "all", "kill_vp"))
def boost_units(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Until the end of this turn: +`attack` and/or `extra_attacks` for one chosen unit (or `all` matching units).
    `kill_vp: N`: you gain N VP if the boosted unit's attack kills a unit this turn."""
    from engine.cardview import attacks_allowed
    from engine.combat import find_unit
    from engine.prompts import Prompt
    from engine.targeting import find_targets

    targets = [u for _, u in find_targets(ctx.state, ctx.seat, p["target"], ctx)]
    if not targets:
        return
    attack = resolve_value(ctx, p.get("attack", 0))
    if not p.get("all"):
        uid = ctx.ask(
            Prompt(
                kind="choose_unit",
                key="prompt.boost_unit",
                params={"attack": attack, "extra_attacks": p.get("extra_attacks", 0)},
                options=tuple(u.uid for u in targets),
                allow_skip=True,
            )
        )
        unit = find_unit(ctx.state, uid) if uid else None
        targets = [unit] if unit else []
    for unit in targets:
        unit.temp_attack += attack
        unit.temp_extra_attacks += p.get("extra_attacks", 0)
        if p.get("kill_vp"):
            unit.temp_kill_vp.append([ctx.seat, p["kill_vp"]])
        unit.tapped = unit.attacks_made >= attacks_allowed(unit, ctx.catalog)
        ctx.emit("log.unit_boosted", card=unit.def_id, owner=unit.owner, attack=attack, extra=p.get("extra_attacks", 0))


@effect("boost_self", optional=("attack", "any_tier"))
def boost_self(ctx: EffectContext, p: dict[str, Any]) -> None:
    """The unit playing this ability gets +attack and/or may attack any tier this turn (e.g. 788)."""
    unit = ctx.source
    if unit is None:
        return
    unit.temp_attack += resolve_value(ctx, p.get("attack", 0))
    if p.get("any_tier"):
        unit.temp_any_tier = True
    ctx.emit("log.unit_boosted", card=unit.def_id, owner=unit.owner, attack=p.get("attack", 0), extra=0)


@effect("gain_attack_self", required=("amount",))
def gain_attack_self(ctx: EffectContext, p: dict[str, Any]) -> None:
    """The unit with this ability gets +amount attack for as long as it stays on the board (243 "gain 3 attack")."""
    unit = ctx.source
    if unit is None or unit.fixed_attack is None:
        return
    amount = resolve_value(ctx, p["amount"])
    unit.fixed_attack += amount
    ctx.emit("log.unit_attack_gained", card=unit.def_id, owner=unit.owner, amount=amount)


@effect("price_as_resource", required=("value",))
def price_as_resource(ctx: EffectContext, p: dict[str, Any]) -> None:
    """232: "this turn, modify card costs on the market as if you had 0 heat" (`resource_price_modifier` classes)."""
    ctx.player.turn_modifiers = [m for m in ctx.player.turn_modifiers if m["kind"] != "price_as_resource"]
    ctx.player.turn_modifiers.append({"kind": "price_as_resource", "value": int(p["value"])})
    ctx.emit("log.price_as_resource", seat=ctx.seat, value=int(p["value"]), resource=ctx.class_def.resource.key)


@effect("next_develop_discount")
def next_develop_discount(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Your next development this turn costs 1 less for each prepare you triggered this turn."""
    ctx.player.turn_modifiers.append({"kind": "next_develop_discount_per_prepare"})
    ctx.emit("log.next_develop_discount", seat=ctx.seat)


@effect("adjust_next_roll", required=("amount",))
def adjust_next_roll(ctx: EffectContext, p: dict[str, Any]) -> None:
    """310: "you can change your next invoke's result this turn by up to +2/-2" (dice classes)."""
    ctx.player.turn_modifiers.append({"kind": "adjust_next_roll", "amount": resolve_value(ctx, p["amount"])})
    ctx.emit("log.next_roll_adjustable", seat=ctx.seat, amount=resolve_value(ctx, p["amount"]))


@effect("invoke")
def invoke_effect(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Invoke now (e.g. 307 "[invoke], then depending on the result …"); later `{invoke: N}` on the card reuse it."""
    from engine.invoke import invoke

    invoke(ctx)


@effect("invoke_series", required=("times",), optional=("mode", "may_stop", "bust_on", "bust_amount", "max"))
def invoke_series(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Invoke several times and gain inf: `mode: sum` (values combined) or `diff` (difference of the first two).
    `may_stop`: after each invoke you may stop (333). `bust_on`: a die result that ends it and gives `bust_amount` inf
    instead. `max` caps the inf."""
    from engine.invoke import invoke
    from engine.prompts import Prompt

    times = resolve_value(ctx, p["times"])
    values: list[int] = []
    bust = False
    for n in range(times):
        if n and p.get("may_stop"):
            more = ctx.ask(
                Prompt(
                    kind="choose_option",
                    key="prompt.invoke_again",
                    params={"total": sum(values), "done": n, "times": times, "labels": "ui.prompt.invoke_again"},
                    options=(0, 1),
                    cancellable=False,
                )
            )
            if more != 0:
                break
        ctx.invoke_value = None  # every invoke here is a new one
        values.append(invoke(ctx))
        if p.get("bust_on") is not None and ctx.invoke_result == p["bust_on"]:
            bust = True
            break
    if bust:
        amount = int(p.get("bust_amount", 0))
    elif p.get("mode", "sum") == "diff":
        amount = abs(values[0] - values[1]) if len(values) >= 2 else 0
    else:
        amount = sum(values)
    if p.get("max") is not None:
        amount = min(amount, int(p["max"]))
    ctx.player.inf += amount
    ctx.emit("log.gain_inf", seat=ctx.seat, amount=amount)
