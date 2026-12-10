"""Markets: buying and refreshing (rulebook: The shared market, Private markets)."""

from __future__ import annotations

from engine.catalog import Catalog
from engine.errors import IllegalAction
from engine.events import Event
from engine.cards import CardInstance
from engine.rules import ELEMENTS, PRIVATE_MARKET_SIZE, SHARED_MARKET_SIZE, SHARED_PRICE_MODIFIERS
from engine.state import GameState, MarketState

MARKETS = ("shared", "private", "basic")  # basic = the basic supply pile (buy only, no refresh)
REFRESH_COST = 1


def get_market(state: GameState, seat: int, market: str) -> MarketState:
    """The shared market or the player's private market (not the basic pile)."""
    if market == "shared":
        return state.shared_market
    if market == "private":
        return state.players[seat].private_market
    raise IllegalAction("error.unknown_market")


def player_price_modifier(state: GameState, catalog: Catalog, seat: int) -> int:
    """Class passives that change every card's price for this player, e.g. Robot: at 0-1 heat cards cost 1 inf less,
    at 6-7 heat 1 inf more (`resource_price_modifier` bands). 232 makes it count "as if you had 0 heat" this turn."""
    player = state.players[seat]
    rules = [p for p in catalog.cls(player.class_id).passives if p.get("modifier") == "resource_price_modifier"]
    if not rules:
        return 0
    value = next((int(m["value"]) for m in player.turn_modifiers if m["kind"] == "price_as_resource"), player.resource)
    return sum(
        int(band["amount"])
        for rule in rules
        for band in rule["bands"]
        if band.get("min", value) <= value <= band.get("max", value)
    )


def basic_pile_card(state: GameState, catalog: Catalog, pile: int) -> CardInstance | None:
    """The basic supply is 5 piles, one per element in ELEMENTS order (pile 0 = fire, …): the next card of that pile."""
    if not 0 <= pile < len(ELEMENTS):
        return None
    element = ELEMENTS[pile]
    return next((c for c in state.basic_supply if element in catalog.card(c.def_id).elements), None)


def basic_price(state: GameState, catalog: Catalog, seat: int | None = None, pile: int = 0) -> int | None:
    card = basic_pile_card(state, catalog, pile)
    if card is None:
        return None
    extra = player_price_modifier(state, catalog, seat) if seat is not None else 0
    return max(0, catalog.card(card.def_id).cost + extra)


def price(state: GameState, catalog: Catalog, seat: int, market: str, slot: int) -> int | None:
    if market == "basic":
        return basic_price(state, catalog, seat, slot)
    m = get_market(state, seat, market)
    if not 0 <= slot < len(m.row) or m.row.slots[slot] is None:
        return None
    card = m.row.slots[slot]
    assert card is not None
    mod = SHARED_PRICE_MODIFIERS[slot] if market == "shared" else 0
    return max(0, catalog.card(card.def_id).cost + mod + player_price_modifier(state, catalog, seat))


def market_params(state: GameState, market: MarketState, slot: int) -> dict[str, int]:
    """`slot`, plus `owner` for a private market: lets the stats recorder (server/stats.py) place every market event."""
    params = {"slot": slot}
    owner = next((p.seat for p in state.players if p.private_market is market), None)
    if owner is not None:
        params["owner"] = owner
    return params


def reveal(state: GameState, market: MarketState, name: str, slot: int, events: list[Event]) -> None:
    """Fill an empty slot from the market deck (reshuffling the removed pile if the deck is empty)."""
    if market.deck.is_empty() and not market.removed.is_empty():
        market.deck.cards = market.removed.take_all()
        market.deck.shuffle(state.rng)
        events.append(Event("log.market_reshuffled", {"market": name}))
    if market.deck.is_empty() or market.row.slots[slot] is not None:
        return
    card = market.deck.draw()
    market.row.place(card, slot)
    events.append(Event("log.market_revealed", {"market": name, "card": card.def_id, **market_params(state, market, slot)}))


def fill_gap(state: GameState, market: MarketState, name: str, slot: int, events: list[Event]) -> None:
    """A card left `slot` (bought, discarded, resolved): the cards above it (the "+1" side) slide one spot down
    to close the gap and a new card is revealed in the top spot (slot 0), like a refresh."""
    slots = market.row.slots
    for i in range(slot, 0, -1):
        slots[i] = slots[i - 1]
    slots[0] = None
    reveal(state, market, name, 0, events)


def _card_at(state: GameState, seat: int, market: str, slot: int, catalog: Catalog | None = None) -> CardInstance | None:
    if market == "basic":
        return basic_pile_card(state, catalog, slot) if catalog is not None else None
    m = get_market(state, seat, market)
    return m.row.slots[slot] if 0 <= slot < len(m.row) else None


def check_buy(state: GameState, catalog: Catalog, seat: int, market: str, slot: int, pay: str = "inf") -> int:
    """Returns the inf to pay (0 when paying with VP)."""
    cost = price(state, catalog, seat, market, slot)
    if cost is None:
        raise IllegalAction("error.empty_slot")
    if pay == "vp":
        card = _card_at(state, seat, market, slot, catalog)
        alt = catalog.card(card.def_id).alt_cost if card else None
        if not alt:
            raise IllegalAction("error.no_alt_cost")
        if state.players[seat].vp < alt["lose_vp"]:
            raise IllegalAction("error.not_enough_vp", vp=alt["lose_vp"])
        return 0
    if pay != "inf":
        raise IllegalAction("error.unknown_payment")
    if spendable_inf(state, seat) < cost:
        raise IllegalAction("error.not_enough_inf", cost=cost)
    return cost


def spendable_inf(state: GameState, seat: int) -> int:
    """Inf you can spend on buying: normal inf plus buy-only inf (344)."""
    player = state.players[seat]
    return player.inf + player.buy_inf


def _pay(
    state: GameState, catalog: Catalog, seat: int, card: CardInstance, cost: int, pay: str, market: str, events: list[Event],
    slot: int = 0,
) -> None:
    player = state.players[seat]
    where: dict[str, int] = {"slot": slot}
    if market == "shared":
        where["modifier"] = SHARED_PRICE_MODIFIERS[slot]
    elif market == "private":
        where["owner"] = seat
    if pay == "vp":
        lose = (catalog.card(card.def_id).alt_cost or {})["lose_vp"]
        events.append(Event("log.card_bought_vp", {"seat": seat, "card": card.def_id, "vp": lose, "market": market, **where}))
        from engine.context import EffectContext  # local imports: vp -> combat -> context
        from engine.vp import lose_vp

        lose_vp(EffectContext(state, catalog, seat, None, events), lose)  # 345 reacts to VP lost this way too
    else:
        from_buy = min(player.buy_inf, cost)  # buy-only inf goes first (344)
        player.buy_inf -= from_buy
        player.inf -= cost - from_buy
        events.append(Event("log.card_bought", {"seat": seat, "card": card.def_id, "price": cost, "market": market, **where}))


def buy(
    state: GameState, catalog: Catalog, seat: int, market: str, slot: int, events: list[Event], pay: str = "inf"
) -> None:
    """Pay the price (or the card's alternative VP cost); the card goes to your discard pile, the cards above it slide
    down one spot and a new card is revealed at the top (slot 0)."""
    cost = check_buy(state, catalog, seat, market, slot, pay)
    player = state.players[seat]
    if market == "basic":  # the next card of the chosen element's pile, printed price, nothing revealed
        found = basic_pile_card(state, catalog, slot)
        assert found is not None
        card = state.basic_supply.take(found.uid)
        card.owner = seat
        _pay(state, catalog, seat, card, cost, pay, market, events)
        player.discard.put_bottom(card)
        _buy_triggers(state, catalog, seat, card, events)
        return
    m = get_market(state, seat, market)
    card = m.row.slots[slot]
    assert card is not None
    m.row.slots[slot] = None
    card.owner = seat
    _pay(state, catalog, seat, card, cost, pay, market, events, slot)
    player.discard.put_bottom(card)
    fill_gap(state, m, market, slot, events)
    _buy_triggers(state, catalog, seat, card, events)


def _buy_triggers(state: GameState, catalog: Catalog, buyer: int, card: CardInstance, events: list[Event]) -> None:
    """Units react to a buy: `on_other_buy` when another player buys a card (e.g. 137 "gain 1 gold"), `on_buy`
    when their owner does (242); `ctx.trigger["card"]` is the bought card's id."""
    from engine.context import EffectContext  # local imports: resolver imports the effects package
    from engine.combat import find_unit
    from engine.resolver import resolve_effects

    for player in state.players:
        trigger = "on_buy" if player.seat == buyer else "on_other_buy"
        for _, unit in state.units_of(player.seat):
            nodes = catalog.card(unit.def_id).triggers.get(trigger, ())
            if nodes and not unit.is_token and find_unit(state, unit.uid):
                ctx = EffectContext(state, catalog, player.seat, unit, events)
                ctx.trigger = {"card": card.def_id}
                resolve_effects(ctx, nodes)


def refresh_cost(state: GameState, seat: int, market: str) -> int:
    """The first shared-market refresh each turn is free; every other refresh costs 1 inf."""
    if market == "shared" and not state.players[seat].free_refresh_used:
        return 0
    return REFRESH_COST


def check_refresh(state: GameState, seat: int, market: str) -> int:
    if market == "basic":
        raise IllegalAction("error.cannot_refresh_basic")
    m = get_market(state, seat, market)
    if all(c is None for c in m.row.slots) and m.deck.is_empty() and m.removed.is_empty():
        raise IllegalAction("error.empty_market")
    cost = refresh_cost(state, seat, market)
    if state.players[seat].inf < cost:
        raise IllegalAction("error.not_enough_inf", cost=cost)
    return cost


def refresh(state: GameState, seat: int, market: str, events: list[Event]) -> None:
    """Remove the rightmost card from the game, slide the others right, reveal a new leftmost card."""
    cost = check_refresh(state, seat, market)
    m = get_market(state, seat, market)
    player = state.players[seat]
    player.inf -= cost
    if market == "shared" and cost == 0:
        player.free_refresh_used = True
    events.append(Event("log.market_refreshed", {"seat": seat, "market": market, "cost": cost}))
    slide(state, m, market, events)


def slide(state: GameState, m: MarketState, name: str, events: list[Event]) -> None:
    """The refresh move: rightmost card to the removed pile, others one spot right, new card on the left."""
    slots = m.row.slots
    if slots[-1] is not None:
        m.removed.put_bottom(slots[-1])
        params = {"market": name, "card": slots[-1].def_id, "reason": "refresh", **market_params(state, m, len(slots) - 1)}
        events.append(Event("log.market_card_left", params))
    for i in range(len(slots) - 1, 0, -1):
        slots[i] = slots[i - 1]
    slots[0] = None
    reveal(state, m, name, 0, events)


def legal_market(state: GameState, catalog: Catalog, seat: int) -> dict[str, object]:
    out: dict[str, object] = {}
    out["basic_buy"] = [  # piles (element index) you can afford
        i for i in range(len(ELEMENTS)) if (c := basic_price(state, catalog, seat, i)) is not None and c <= spendable_inf(state, seat)
    ]
    alt: list[dict[str, object]] = []
    for name, slots in (("shared", range(SHARED_MARKET_SIZE)), ("private", range(PRIVATE_MARKET_SIZE)), ("basic", range(len(ELEMENTS)))):
        for i in slots:
            try:
                check_buy(state, catalog, seat, name, i, "vp")
            except IllegalAction:
                continue
            card = _card_at(state, seat, name, i, catalog)
            assert card is not None
            alt.append({"market": name, "slot": i, "vp": (catalog.card(card.def_id).alt_cost or {})["lose_vp"]})
    out["alt_buy"] = alt
    for name in ("shared", "private"):
        m = get_market(state, seat, name)
        out[f"{name}_buy"] = [
            i for i in range(len(m.row)) if (c := price(state, catalog, seat, name, i)) is not None and c <= spendable_inf(state, seat)
        ]
        try:
            out[f"{name}_refresh"] = check_refresh(state, seat, name)
        except IllegalAction:
            out[f"{name}_refresh"] = None
    return out
