"""Card-flow effects: draw, scout, ..."""

from __future__ import annotations

from typing import Any

from engine.cardview import card_view
from engine.context import EffectContext
from engine.drawing import draw_cards, reshuffle_discard
from engine.effects.registry import effect
from engine.prompts import Prompt
from engine.values import resolve_value


@effect("draw", required=("count",))
def draw(ctx: EffectContext, p: dict[str, Any]) -> None:
    draw_cards(ctx.state, ctx.seat, resolve_value(ctx, p["count"]), ctx.events)


@effect("scout", required=("count",), optional=("draw", "discard_any", "rest_choice", "rest_keep"))
def scout(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Look at the top X cards (fewer if the deck is short). With `draw: 1`, draw one of them;
    the rest stay on top in the same order."""
    count = resolve_value(ctx, p["count"])
    if count <= 0:
        return
    deck = ctx.player.deck
    if deck.is_empty():
        reshuffle_discard(ctx.state, ctx.seat, ctx.events)
    cards = deck.cards[:count]
    if not cards:
        return
    ctx.emit("log.scouted", seat=ctx.seat, count=len(cards))
    if p.get("discard_any"):
        chosen = ctx.ask(
            Prompt(
                kind="choose_cards",
                key="prompt.scout_discard",
                params={"count": len(cards)},
                options=tuple(card_view(c, ctx.catalog) for c in cards),
                min=0,
                max=len(cards),
                cancellable=False,
            )
        )
        for uid in chosen:
            ctx.player.discard.put_bottom(deck.take(uid))
        if chosen:
            ctx.emit("log.scout_discarded", seat=ctx.seat, count=len(chosen))
        return
    if not p.get("draw"):
        return
    uid = ctx.ask(
        Prompt(
            kind="choose_card",
            key="prompt.scout_draw",
            params={"count": len(cards), "skip_key": "ui.prompt.skip_draw"},
            options=tuple(card_view(c, ctx.catalog) for c in cards),
            allow_skip=True,
            cancellable=False,  # the player has seen the cards now
        )
    )
    if uid is not None:
        ctx.player.hand.put_bottom(deck.take(uid))
        ctx.emit("log.cards_drawn", seat=ctx.seat, count=1)
    rest = [c for c in cards if c.uid != uid]
    if not p.get("rest_choice") or not rest:
        return
    # "discard the rest or leave them in your deck in any order" (`rest_keep`: in the same order, 756)
    keep = bool(p.get("rest_keep"))
    labels = "ui.prompt.scout_rest_keep" if keep else "ui.prompt.scout_rest"
    choice = ctx.ask(
        Prompt(kind="choose_option", key="prompt.scout_rest", params={"labels": labels}, options=(0, 1), cancellable=False)
    )
    if choice == 0:
        for c in rest:
            ctx.player.discard.put_bottom(deck.take(c.uid))
        ctx.emit("log.scout_discarded", seat=ctx.seat, count=len(rest))
        return
    if keep or len(rest) == 1:
        return
    order = ctx.ask(
        Prompt(
            kind="order_cards",
            key="prompt.scout_order",
            options=tuple(card_view(c, ctx.catalog) for c in rest),
            cancellable=False,
        )
    )
    for c in rest:
        deck.take(c.uid)
    by_uid = {c.uid: c for c in rest}
    for u in reversed(order):  # first in the answer ends up on top
        deck.put_top(by_uid[u])


@effect("play_from_discard", optional=("card_type",))
def play_from_discard(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Play a card (e.g. a spell) from your discard pile that hasn't been played this turn."""
    from engine.playing import play_card_from_effect  # local import: playing -> resolver -> effects

    played = {x.uid for x in ctx.player.played_this_turn}
    wanted = p.get("card_type")
    options = [
        c
        for c in ctx.player.discard
        if c.uid not in played and (wanted is None or ctx.catalog.card(c.def_id).type == wanted)
    ]
    if not options:
        return
    uid = ctx.ask(
        Prompt(
            kind="choose_card",
            key="prompt.play_from_discard",
            params={"skip_key": "ui.prompt.skip_play"},
            options=tuple(card_view(c, ctx.catalog) for c in options),
            allow_skip=True,
        )
    )
    if uid is None:
        return
    card = ctx.player.discard.take(uid)
    ctx.emit("log.played_from_discard", seat=ctx.seat, card=card.def_id)
    play_card_from_effect(ctx, card)


@effect("discard_from_hand", optional=("then",))
def discard_from_hand(ctx: EffectContext, p: dict[str, Any]) -> None:
    """You may discard 1 card from your hand (keeping the 2-card minimum). If you do, resolve `then`."""
    from engine.resolver import resolve_effects  # local import: resolver imports this package
    from engine.rules import MIN_HAND

    hand = ctx.player.hand
    if len(hand) <= MIN_HAND:
        return
    uid = ctx.ask(
        Prompt(
            kind="choose_card",
            key="prompt.discard_from_hand",
            params={"skip_key": "ui.prompt.skip_discard"},
            options=tuple(card_view(c, ctx.catalog) for c in hand),
            allow_skip=True,
        )
    )
    if uid is None:
        return
    card = hand.take(uid)
    ctx.player.discard.put_bottom(card)
    ctx.emit("log.discarded_from_hand", seat=ctx.seat, card=card.def_id)
    resolve_effects(ctx, p.get("then", []))


@effect("move_played_to_deck", optional=("element", "position"))
def move_played_to_deck(ctx: EffectContext, p: dict[str, Any]) -> None:
    """You may put one of your other cards played this turn (optionally of an element) on top/bottom of your deck."""
    from engine.elements import elements_of

    source_uid = ctx.source.uid if ctx.source else None
    element = p.get("element")
    options = [
        c for c in ctx.player.in_play if c.uid != source_uid and (element is None or element in elements_of(c, ctx.catalog))
    ]
    if not options:
        return
    uid = ctx.ask(
        Prompt(
            kind="choose_card",
            key="prompt.move_played_to_deck",
            params={"skip_key": "ui.prompt.skip_move", "position": p.get("position", "bottom")},
            options=tuple(card_view(c, ctx.catalog) for c in options),
            allow_skip=True,
        )
    )
    if uid is None:
        return
    card = ctx.player.in_play.take(uid)
    card.effective_elements = None
    if p.get("position", "bottom") == "top":
        ctx.player.deck.put_top(card)
    else:
        ctx.player.deck.put_bottom(card)
    ctx.emit("log.moved_to_deck", seat=ctx.seat, card=card.def_id, position=p.get("position", "bottom"))


@effect("disrupt", optional=("card_type", "count"))
def disrupt(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Look at each other player's hand and choose `count` card(s) (optionally of `card_type`); they discard them."""
    count = resolve_value(ctx, p.get("count", 1))
    wanted = p.get("card_type")
    for player in ctx.state.players:
        if player.seat == ctx.seat:
            continue
        ctx.emit("log.hand_looked_at", seat=ctx.seat, owner=player.seat)
        for _ in range(count):
            options = [c for c in player.hand if wanted is None or ctx.catalog.card(c.def_id).type == wanted]
            if not options:
                break
            uid = ctx.ask(
                Prompt(
                    kind="choose_card",
                    key="prompt.disrupt",
                    params={"player_seat": player.seat, "card_type": wanted},
                    options=tuple(card_view(c, ctx.catalog) for c in options),
                    cancellable=False,
                )
            )
            card = player.hand.take(uid)
            player.discard.put_bottom(card)
            ctx.emit("log.disrupted", seat=ctx.seat, owner=player.seat, card=card.def_id)


@effect("reveal_for", required=("element", "count"), optional=("then",))
def reveal_for(ctx: EffectContext, p: dict[str, Any]) -> None:
    """You may reveal `count` hand cards of `element`; they can't be played this turn. If you do, resolve `then`."""
    from engine.resolver import resolve_effects  # local import: resolver imports this package

    from engine.elements import elements_of

    n = resolve_value(ctx, p["count"])
    options = [c for c in ctx.player.hand if p["element"] in elements_of(c, ctx.catalog) and c.uid not in ctx.player.locked_cards]
    if len(options) < n:
        return
    chosen = ctx.ask(
        Prompt(
            kind="choose_cards",
            key="prompt.reveal_for",
            params={"count": n, "element": p["element"], "skip_key": "ui.prompt.skip_reveal"},
            options=tuple(card_view(c, ctx.catalog) for c in options),
            min=n,
            max=n,
            allow_skip=True,
        )
    )
    if not chosen:
        return
    ctx.player.locked_cards.extend(chosen)
    for uid in chosen:
        card = ctx.player.hand.find(uid)
        ctx.emit("log.card_revealed", seat=ctx.seat, card=card.def_id if card else "")
    resolve_effects(ctx, p.get("then", []))


@effect("shuffle_into_deck", required=("count",))
def shuffle_into_deck(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Choose up to `count` other cards from your discard pile and shuffle them into your deck."""
    n = resolve_value(ctx, p["count"])
    source_uid = ctx.source.uid if ctx.source else None
    options = [c for c in ctx.player.discard if c.uid != source_uid]
    if n <= 0 or not options:
        return
    chosen = ctx.ask(
        Prompt(
            kind="choose_cards",
            key="prompt.shuffle_into_deck",
            params={"count": min(n, len(options))},
            options=tuple(card_view(c, ctx.catalog) for c in options),
            min=0,
            max=min(n, len(options)),
        )
    )
    for uid in chosen:
        ctx.player.deck.put_bottom(ctx.player.discard.take(uid))
    if chosen:
        ctx.player.deck.shuffle(ctx.state.rng)
        ctx.emit("log.shuffled_into_deck", seat=ctx.seat, count=len(chosen))


@effect("others_draw", required=("count",))
def others_draw(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Every other player draws cards."""
    count = resolve_value(ctx, p["count"])
    for player in ctx.state.players:
        if player.seat != ctx.seat:
            draw_cards(ctx.state, player.seat, count, ctx.events)


@effect("bounce", required=("target",), optional=("random_discard",))
def bounce(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Return a unit to its owner's hand (tokens are removed instead). With `random_discard`, its owner then
    discards a different random card from their hand."""
    from engine.combat import find_unit
    from engine.targeting import find_targets

    targets = find_targets(ctx.state, ctx.seat, p["target"])
    if not targets:
        return
    uid = ctx.ask(
        Prompt(kind="choose_unit", key="prompt.bounce", params={}, options=tuple(u.uid for _, u in targets), allow_skip=True)
    )
    unit = find_unit(ctx.state, uid) if uid else None
    if unit is None:
        return
    owner = ctx.state.players[unit.owner]
    for container in (owner.tokens, *owner.tiers.values(), ctx.state.tier4):
        if container.find(unit.uid):
            container.take(unit.uid)
            break
    ctx.emit("log.unit_bounced", card=unit.def_id, owner=unit.owner)
    if unit.is_token:
        return
    unit.reset_runtime()
    owner.hand.put_bottom(unit)
    if p.get("random_discard"):
        others = [c for c in owner.hand if c.uid != unit.uid]
        if others:
            card = owner.hand.take(ctx.state.rng.choice(others).uid)
            owner.discard.put_bottom(card)
            ctx.emit("log.random_discard", owner=owner.seat, card=card.def_id)


@effect("resolve_market_card", required=("max_cost",), optional=("card_types",))
def resolve_market_card(ctx: EffectContext, p: dict[str, Any]) -> None:
    """Resolve the effects of a shared-market card (of `card_types`, cost <= `max_cost`) as if you played it,
    then discard that card from the market."""
    from engine.market import fill_gap
    from engine.resolver import resolve_effects

    market = ctx.state.shared_market
    types = p.get("card_types", ["influence", "spell"])
    options = [
        c for c in market.row.cards()
        if ctx.catalog.card(c.def_id).type in types and ctx.catalog.card(c.def_id).cost <= p["max_cost"]
    ]
    if not options:
        return
    uid = ctx.ask(
        Prompt(
            kind="choose_card",
            key="prompt.resolve_market_card",
            params={"max_cost": p["max_cost"], "skip_key": "ui.prompt.skip_market_card"},
            options=tuple(card_view(c, ctx.catalog) for c in options),
            allow_skip=True,
        )
    )
    if uid is None:
        return
    card = market.row.find(uid)
    assert card is not None
    child = ctx.child(card)  # its own invoke, keywords, etc.
    resolve_effects(child, ctx.catalog.card(card.def_id).effects)
    ctx.adopt(child)
    ctx.kills += child.kills
    slot = next(i for i, c in enumerate(market.row.slots) if c is not None and c.uid == uid)
    market.row.take(uid)
    market.removed.put_bottom(card)
    ctx.emit("log.market_card_resolved", seat=ctx.seat, card=card.def_id, market="shared", slot=slot)
    fill_gap(ctx.state, market, "shared", slot, ctx.events)


@effect("reveal_card_for_inf")
def reveal_card_for_inf(ctx: EffectContext, p: dict[str, Any]) -> None:
    """334: reveal a card from your hand and gain inf equal to half its printed cost, rounded up."""
    options = list(ctx.player.hand)
    if not options:
        return
    uid = ctx.ask(
        Prompt(
            kind="choose_card",
            key="prompt.reveal_for_inf",
            params={"skip_key": "ui.prompt.skip_reveal"},
            options=tuple(card_view(c, ctx.catalog) for c in options),
            allow_skip=True,
        )
    )
    card = ctx.player.hand.find(uid) if uid is not None else None
    if card is None:
        return
    ctx.emit("log.card_shown", seat=ctx.seat, card=card.def_id)
    amount = (ctx.catalog.card(card.def_id).cost + 1) // 2
    ctx.player.inf += amount
    ctx.emit("log.gain_inf", seat=ctx.seat, amount=amount)


@effect("reveal_for_vp", required=("min_cost", "vp"))
def reveal_for_vp(ctx: EffectContext, p: dict[str, Any]) -> None:
    """342: you may reveal a card in hand with printed cost `min_cost`+ to gain `vp` VP."""
    options = [c for c in ctx.player.hand if ctx.catalog.card(c.def_id).cost >= int(p["min_cost"])]
    if not options:
        return
    uid = ctx.ask(
        Prompt(
            kind="choose_card",
            key="prompt.reveal_for_vp",
            params={"min_cost": int(p["min_cost"]), "vp": int(p["vp"]), "skip_key": "ui.prompt.skip_reveal"},
            options=tuple(card_view(c, ctx.catalog) for c in options),
            allow_skip=True,
        )
    )
    card = next((c for c in options if c.uid == uid), None)
    if card is None:
        return
    ctx.emit("log.card_shown", seat=ctx.seat, card=card.def_id)
    ctx.player.vp += int(p["vp"])
    ctx.emit("log.gain_vp", seat=ctx.seat, amount=int(p["vp"]))


@effect("search_deck", required=("count",), optional=("filter",))
def search_deck(ctx: EffectContext, p: dict[str, Any]) -> None:
    """340: look at your whole deck, draw up to `count` cards matching `filter` (e.g. `non_primary`: with any of your
    non-primary elements), then shuffle the deck."""
    from engine.conditions import _matches  # the same element filters as `played_matching`
    from engine.elements import elements_of

    deck = ctx.player.deck
    if deck.is_empty():
        reshuffle_discard(ctx.state, ctx.seat, ctx.events)
    if deck.is_empty():
        return
    ctx.emit("log.scouted", seat=ctx.seat, count=len(deck))
    primary = ctx.class_def.primary_elements
    filt = p.get("filter")
    options = [c for c in deck if filt is None or _matches(elements_of(c, ctx.catalog), filt, primary)]
    n = min(resolve_value(ctx, p["count"]), len(options))
    if n > 0:
        chosen = ctx.ask(
            Prompt(
                kind="choose_cards",
                key="prompt.search_deck",
                params={"count": n},
                options=tuple(card_view(c, ctx.catalog) for c in options),
                min=0,
                max=n,
                cancellable=False,
            )
        )
        for uid in chosen:
            ctx.player.hand.put_bottom(deck.take(uid))
        if chosen:
            ctx.emit("log.cards_drawn", seat=ctx.seat, count=len(chosen))
    deck.shuffle(ctx.state.rng)
    ctx.emit("log.deck_shuffled", seat=ctx.seat)


@effect("draw_from_discard", required=("count",), optional=("filter",))
def draw_from_discard(ctx: EffectContext, p: dict[str, Any]) -> None:
    """340: put up to `count` cards from your discard pile (not the cards played this turn) into your hand,
    optionally only cards matching `filter` (e.g. `non_primary`: with any of your non-primary elements)."""
    from engine.conditions import _matches
    from engine.elements import elements_of

    primary = ctx.class_def.primary_elements
    filt = p.get("filter")
    options = [c for c in ctx.player.discard if filt is None or _matches(elements_of(c, ctx.catalog), filt, primary)]
    n = min(resolve_value(ctx, p["count"]), len(options))
    if n <= 0:
        return
    chosen = ctx.ask(
        Prompt(
            kind="choose_cards",
            key="prompt.draw_from_discard",
            params={"count": n},
            options=tuple(card_view(c, ctx.catalog) for c in options),
            min=0,
            max=n,
        )
    )
    for uid in chosen:
        ctx.player.hand.put_bottom(ctx.player.discard.take(uid))
    if chosen:
        ctx.emit("log.drawn_from_discard", seat=ctx.seat, count=len(chosen))
