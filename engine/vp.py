"""Losing VP, and what reacts to it (e.g. 216 "the first time you lose VP each turn, gain 2 HP")."""

from __future__ import annotations

from engine.context import EffectContext
from engine.prompts import Prompt


def lose_vp(ctx: EffectContext, amount: int, reason: str | None = None) -> int:
    """`ctx.player` loses `amount` VP (never below 0). Returns the VP actually lost.

    `reason="invoke"`: a unit with `absorb_invoke_vp_loss` (312) may die instead; its owner is asked."""
    from engine.combat import destroy_unit, find_unit
    from engine.resolver import resolve_effects  # local import: resolver imports the effects package

    player = ctx.player
    if amount <= 0:
        return 0
    if reason == "invoke":
        guards = [u for _, u in ctx.state.units_of(ctx.seat) if any(m.get("absorb_invoke_vp_loss") for m in ctx.catalog.card(u.def_id).modifiers)]
        if guards:
            uid = ctx.ask(
                Prompt(
                    kind="choose_unit",
                    key="prompt.absorb_vp_loss",
                    params={"amount": amount, "skip_key": "ui.prompt.lose_vp"},
                    options=tuple(u.uid for u in guards),
                    allow_skip=True,
                    cancellable=False,
                )
            )
            unit = find_unit(ctx.state, uid) if uid is not None else None
            if unit is not None:
                ctx.emit("log.vp_loss_absorbed", seat=ctx.seat, card=unit.def_id, amount=amount)
                destroy_unit(ctx, unit)
                return 0
    lost = min(player.vp, amount)
    player.vp -= lost
    ctx.emit("log.lose_vp", seat=ctx.seat, amount=lost)
    if lost > 0:
        for _, unit in list(ctx.state.units_of(ctx.seat)):
            nodes = ctx.catalog.card(unit.def_id).triggers.get("on_vp_lost", ())
            if nodes and not unit.is_token and find_unit(ctx.state, unit.uid):
                child = ctx.as_seat(ctx.seat, unit)
                resolve_effects(child, nodes)
                ctx.adopt(child)
    return lost
