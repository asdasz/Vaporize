"""Resource effects: inf, class resource, VP."""

from __future__ import annotations

from typing import Any

from engine.context import EffectContext
from engine.effects.registry import effect
from engine.resource import LOCK, change_resource
from engine.values import resolve_value


@effect("gain_inf", required=("amount",), optional=("develop_only", "buy_only"))
def gain_inf(ctx: EffectContext, p: dict[str, Any]) -> None:
    """With `develop_only` the inf can only be spent on developing units this turn; with `buy_only` (344) only on
    buying cards."""
    amount = resolve_value(ctx, p["amount"])
    if p.get("buy_only"):
        ctx.player.buy_inf += amount
        ctx.emit("log.gain_buy_inf", seat=ctx.seat, amount=amount)
        return
    if p.get("develop_only"):
        ctx.player.develop_inf += amount
        ctx.emit("log.gain_develop_inf", seat=ctx.seat, amount=amount)
        return
    ctx.player.inf += amount
    ctx.emit("log.gain_inf", seat=ctx.seat, amount=amount)


@effect("gain_resource", required=("amount",), optional=("up_to_limit",))
def gain_resource(ctx: EffectContext, p: dict[str, Any]) -> None:
    """`up_to_limit`: gains stop at the class limit (Mage mana), unless a card lets you exceed it."""
    rule = ctx.class_def.resource
    cap = rule.limit if p.get("up_to_limit") and not ctx.exceed_limit else None
    change_resource(ctx, resolve_value(ctx, p["amount"]), cap=cap)


@effect("lose_resource", required=("amount",))
def lose_resource(ctx: EffectContext, p: dict[str, Any]) -> None:
    change_resource(ctx, -resolve_value(ctx, p["amount"]))


@effect("set_resource", required=("amount",))
def set_resource(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Set your class resource to `amount` (e.g. 231 "set your heat to 4"; 0 = lose all)."""
    change_resource(ctx, set_to=resolve_value(ctx, p["amount"]))


@effect("lock_resource")
def lock_resource(ctx: EffectContext, p: dict[str, Any]) -> None:
    """238: "until the end of this turn, ignore any change to your heat"."""
    ctx.player.turn_modifiers.append({"kind": LOCK})
    ctx.emit("log.resource_locked", seat=ctx.seat, resource=ctx.class_def.resource.key)


@effect("gain_vp", required=("amount",))
def gain_vp(ctx: EffectContext, p: dict[str, Any]) -> None:
    amount = resolve_value(ctx, p["amount"])
    ctx.player.vp += amount
    ctx.emit("log.gain_vp", seat=ctx.seat, amount=amount)


def _can_pay(state: Any, seat: int, p: dict[str, Any]) -> bool:
    amount = p["amount"]
    return not isinstance(amount, int) or state.players[seat].inf >= amount


@effect("pay_inf", required=("amount",), can_apply=_can_pay)
def pay_inf(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Spend inf as part of a card (e.g. "you can pay 3 inf to …"). Fails if you can't pay."""
    from engine.errors import IllegalAction

    amount = resolve_value(ctx, p["amount"])
    if ctx.player.inf < amount:
        raise IllegalAction("error.not_enough_inf", cost=amount)
    ctx.player.inf -= amount
    ctx.emit("log.paid_inf", seat=ctx.seat, amount=amount)


@effect("others_lose_vp", required=("amount",))
def others_lose_vp(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Every other player loses VP (never below 0)."""
    from engine.vp import lose_vp

    amount = resolve_value(ctx, p["amount"])
    for player in ctx.state.players:
        if player.seat != ctx.seat:
            child = ctx.as_seat(player.seat, None)
            lose_vp(child, amount)
            ctx.adopt(child)


def _has_vp(state: Any, seat: int, p: dict[str, Any]) -> bool:
    amount = p["amount"]
    return not isinstance(amount, int) or state.players[seat].vp >= amount


@effect("lose_vp", required=("amount",), can_apply=_has_vp)
def lose_vp_effect(ctx: EffectContext, p: dict[str, Any]) -> None:
    """You lose VP as part of a card (331 "gain 5 inf and lose 1 VP"). With `required`, you need that many VP."""
    from engine.errors import IllegalAction
    from engine.vp import lose_vp

    amount = resolve_value(ctx, p["amount"])
    if p.get("_required") and ctx.player.vp < amount:
        raise IllegalAction("error.not_enough_vp", vp=amount)
    lose_vp(ctx, amount)


@effect("influence_bonus", required=("amount",))
def influence_bonus(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Each other influence card you play later this turn gives `amount` extra inf."""
    ctx.player.turn_modifiers.append(
        {"kind": "influence_bonus", "amount": resolve_value(ctx, p["amount"]), "source": ctx.source.uid if ctx.source else None}
    )
