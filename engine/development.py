"""Developing units: moving a unit up one tier (rulebook: Units, tiers and combat)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from engine.cards import CardInstance
from engine.catalog import Catalog
from engine.errors import IllegalAction
from engine.events import Event
from engine.state import GameState
from engine.zones import SlotRow, Zone

if TYPE_CHECKING:
    from engine.context import EffectContext

MAX_TIER = 4


@dataclass(frozen=True)
class DevelopOption:
    uid: str
    from_tier: int
    to_tier: int
    cost: int
    pay: str = "inf"  # inf (develop-only inf first, e.g. 132) | resource (145: "develop paying gold instead of inf")


def unit_tier(state: GameState, seat: int, uid: str) -> tuple[int, CardInstance] | None:
    for tier, unit in state.units_of(seat):
        if unit.uid == uid:
            return tier, unit
    return None


def _row(state: GameState, seat: int, tier: int) -> SlotRow:
    return state.tier4 if tier == MAX_TIER else state.players[seat].tiers[tier]


def _container(state: GameState, seat: int, tier: int, unit: CardInstance) -> SlotRow | Zone:
    player = state.players[seat]
    if player.tokens.find(unit.uid):
        return player.tokens
    return _row(state, seat, tier)


def check_develop(
    state: GameState, catalog: Catalog, seat: int, uid: str, cost_override: int | None = None, pay: str = "inf"
) -> DevelopOption:
    """Validate developing `uid` by one tier for `seat`. Raises IllegalAction."""
    if pay not in ("inf", "resource"):
        raise IllegalAction("error.unknown_payment")
    found = unit_tier(state, seat, uid)
    if found is None:
        raise IllegalAction("error.not_your_unit")
    tier, unit = found
    if tier >= MAX_TIER:
        raise IllegalAction("error.max_tier")
    if unit.status["freeze"] > 0:
        raise IllegalAction("error.unit_frozen")
    to_tier = tier + 1
    if not _row(state, seat, to_tier).has_free():
        raise IllegalAction("error.tier_full", tier=to_tier)
    rule_cost = catalog.cls(state.players[seat].class_id).tiers[to_tier].develop_cost or 0
    cost = rule_cost if cost_override is None else cost_override
    if cost_override is None:
        cost = max(0, cost - develop_discount(state, catalog, seat))
    player = state.players[seat]
    if pay == "resource":
        if not any(m.get("develop_with_resource") for m in catalog.card(unit.def_id).modifiers):
            raise IllegalAction("error.unknown_payment")
        if player.resource < cost:
            raise IllegalAction("error.not_enough_resource", cost=cost, resource=catalog.cls(player.class_id).resource.key)
    elif player.inf + player.develop_inf < cost:
        raise IllegalAction("error.not_enough_inf", cost=cost)
    return DevelopOption(uid, tier, to_tier, cost, pay)


def develop_discount(state: GameState, catalog: Catalog, seat: int) -> int:
    """Static discounts (units with `develop_discount`) + "your next development costs 1 less per prepare"."""
    player = state.players[seat]
    total = sum(int(m.get("develop_discount", 0)) for _, u in state.units_of(seat) for m in catalog.card(u.def_id).modifiers)
    if any(m["kind"] == "next_develop_discount_per_prepare" for m in player.turn_modifiers):
        total += player.prepares_this_turn
    if player.developments_this_turn == 0:  # Robot: "your first unit development each turn costs 1 inf less"
        passives = catalog.cls(player.class_id).passives
        total += sum(int(p.get("amount", 0)) for p in passives if p.get("modifier") == "first_develop_discount")
    return total


def develop_unit(
    state: GameState, catalog: Catalog, seat: int, option: DevelopOption, events: list[Event], parent: EffectContext | None = None
) -> None:
    """Pay and move the unit up. Developing doesn't heal or untap it. `parent` (a card or the Develop action)
    lets on-develop abilities ask questions."""
    unit = unit_tier(state, seat, option.uid)
    assert unit is not None
    _, card = unit
    _container(state, seat, option.from_tier, card).take(card.uid)
    _row(state, seat, option.to_tier).place(card)
    player = state.players[seat]
    if option.pay == "resource":
        player.resource -= option.cost
    else:
        from_develop = min(player.develop_inf, option.cost)  # develop-only inf goes first
        player.develop_inf -= from_develop
        player.inf -= option.cost - from_develop
    player.developments_this_turn += 1
    # "your next development costs less" is used up by this development
    player.turn_modifiers = [m for m in player.turn_modifiers if m["kind"] != "next_develop_discount_per_prepare"]
    events.append(
        Event(
            "log.unit_developed_resource" if option.pay == "resource" else "log.unit_developed",
            {"seat": seat, "card": card.def_id, "tier": option.to_tier, "cost": option.cost,
             "resource": catalog.cls(player.class_id).resource.key},
        )
    )
    nodes = catalog.card(card.def_id).triggers.get("on_develop", ())
    if nodes:  # e.g. 794 "when developed: deal 2 dmg to all units in the tier it enters"
        from engine.context import EffectContext
        from engine.resolver import resolve_effects

        if parent is None:
            resolve_effects(EffectContext(state, catalog, seat, card, events), nodes)
        else:
            child = parent.as_seat(seat, card)
            resolve_effects(child, nodes)
            parent.adopt(child)
    # 797 "when you develop any unit, it gains 1 HP": the owner's units with `on_ally_develop` (itself included)
    from engine.combat import find_unit

    for _, unit in state.units_of(seat):
        ally_nodes = catalog.card(unit.def_id).triggers.get("on_ally_develop", ())
        if not ally_nodes or unit.is_token or find_unit(state, unit.uid) is None:
            continue
        from engine.context import EffectContext
        from engine.resolver import resolve_effects

        if parent is None:
            ctx = EffectContext(state, catalog, seat, unit, events)
            ctx.trigger = {"uid": card.uid}
            resolve_effects(ctx, ally_nodes)
        else:
            child = parent.as_seat(seat, unit, {"uid": card.uid})
            resolve_effects(child, ally_nodes)
            parent.adopt(child)


def legal_develops(state: GameState, catalog: Catalog, seat: int, pay: str = "inf") -> list[DevelopOption]:
    options = []
    for _, unit in state.units_of(seat):
        try:
            options.append(check_develop(state, catalog, seat, unit.uid, pay=pay))
        except IllegalAction:
            continue
    return options


def eot_vp(state: GameState, catalog: Catalog, seat: int) -> int:
    """VP the player's units would score at the end of their turn right now."""
    tiers = catalog.cls(state.players[seat].class_id).tiers
    return sum(tiers[tier].vp for tier, _ in state.units_of(seat))
