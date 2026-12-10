"""Robot class board (heat, prices, first develop discount, invoke chart) and its cards 201-212, 231-245."""

from __future__ import annotations

from typing import Any

import pytest

from engine.actions import Attack, Buy, CancelChoice, Develop, EndTurn, IllegalAction, PlayCard, Respond, apply_action
from engine.combat import unit_attack
from engine.market import price
from engine.state import GameState
from engine.view import build_view
from tests.helpers import catalog, make_cards, make_game, place_unit, set_hand

FILLER = ["ROB-S201"] * 6


def _setup(hand: list[str], heat: int = 0, opponent: str = "mage") -> tuple[GameState, int, list[str]]:
    state = make_game(classes=["robot", opponent])
    if state.current != 0:  # the Robot (seat 0) goes first in these tests
        state = make_game(classes=["robot", opponent], seed=2)
    assert state.current == 0
    cards = set_hand(state, 0, hand + FILLER[: max(0, 7 - len(hand))])
    state.players[0].resource = heat
    return state, 0, [c.uid for c in cards]


def _do(state: GameState, action: Any, *answers: Any) -> GameState:
    state, _ = apply_action(state, catalog(), action)
    for answer in answers:
        assert state.pending is not None, "expected a prompt"
        state, _ = apply_action(state, catalog(), Respond(state.pending.answerer, answer))
    assert state.pending is None, f"unexpected prompt {state.pending.prompt.kind if state.pending else ''}"
    return state


def _play(state: GameState, seat: int, uid: str, *answers: Any) -> GameState:
    return _do(state, PlayCard(seat, uid), *answers)


def _unit(state: GameState, uid: str) -> Any:
    return next((u for p in state.players for _, u in state.units_of(p.seat) if u.uid == uid), None)


# --- class board -------------------------------------------------------------------------------


def test_board() -> None:
    cdef = catalog().cls("robot")
    assert cdef.primary_elements == ("lightning", "fire")
    assert cdef.resource.key == "heat" and cdef.resource.start == 0 and cdef.resource.overflow == "reset"
    assert [cdef.tiers[t].spots for t in (1, 2, 3)] == [3, 3, 2]
    assert [cdef.tiers[t].develop_cost for t in (2, 3, 4)] == [3, 4, 5]
    assert len(catalog().starter_cards("robot")) == 12
    assert [c.number for c in catalog().private_cards("robot")] == list(range(231, 246))


def test_heat_above_7_resets_to_0() -> None:
    state, seat, uids = _setup(["ROB-S207", "ROB-S207"], heat=6)
    state = _play(state, seat, uids[0], 0)  # prepare: gain 1 heat -> 7
    assert state.players[0].resource == 7
    state = _play(state, seat, uids[1], 0)  # 8 -> back to 0
    assert state.players[0].resource == 0


@pytest.mark.parametrize(("heat", "value"), [(0, 0), (1, 1), (2, 1), (3, 2), (5, 2), (6, 3), (7, 4)])
def test_invoke_chart_then_gain_1_heat(heat: int, value: int) -> None:
    state, seat, uids = _setup(["ROB-S208"], heat=heat)
    place_unit(state, 0, 1)
    enemy = place_unit(state, 1, 1, hp=20)
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[0]))
    assert state.pending.prompt.kind == "choose_unit"  # no invoke question: the value comes from the heat
    state = _do(state, Respond(seat, enemy.uid))
    assert _unit(state, enemy.uid).current_hp == 20 - (value + 1)
    assert state.players[0].resource == (heat + 1 if heat < 7 else 0)


def test_prepare_asks_gain_or_lose() -> None:
    state, seat, uids = _setup(["ROB-S207", "ROB-S207"], heat=3)
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[0]))
    prompt = state.pending.prompt
    assert prompt.kind == "choose_option" and prompt.params["labels"] == "classes.robot.prepare_options"
    state = _do(state, Respond(seat, 1))
    assert state.players[0].resource == 2
    state = _play(state, seat, uids[1], 0)
    assert state.players[0].resource == 3


@pytest.mark.parametrize(("heat", "change"), [(0, -1), (1, -1), (2, 0), (5, 0), (6, 1), (7, 1)])
def test_card_prices_follow_heat(heat: int, change: int) -> None:
    state, _, _ = _setup([], heat=heat)
    cat = catalog()
    printed = cat.card(state.shared_market.row.slots[2].def_id).cost
    assert price(state, cat, 0, "shared", 2) == max(0, printed + change)
    assert price(state, cat, 0, "shared", 0) == max(0, printed_at(state, 0) + 1 + change)
    basic = 3  # every basic supply card costs 3
    assert price(state, cat, 0, "basic", 0) == max(0, basic + change)
    private = state.players[0].private_market.row.slots[0]
    assert price(state, cat, 0, "private", 0) == max(0, cat.card(private.def_id).cost + change)
    view = build_view(state, cat, 0)
    assert view["shared_market"]["row"][2]["modifier"] == change
    assert price(state, cat, 1, "shared", 2) == printed  # the Mage pays the normal price


def printed_at(state: GameState, slot: int) -> int:
    return catalog().card(state.shared_market.row.slots[slot].def_id).cost


def test_first_development_each_turn_costs_1_less() -> None:
    state, _, _ = _setup([])
    a, b = place_unit(state, 0, 1), place_unit(state, 0, 1)
    state.players[0].inf = 5
    assert build_view(state, catalog(), 0)["legal"]["develop"][a.uid]["cost"] == 2
    state = _do(state, Develop(0, a.uid))
    assert state.players[0].inf == 3
    assert build_view(state, catalog(), 0)["legal"]["develop"][b.uid]["cost"] == 3
    state = _do(state, Develop(0, b.uid))
    assert state.players[0].inf == 0


# --- starter cards ------------------------------------------------------------------------------


def test_starters() -> None:
    state, seat, uids = _setup(["ROB-S201", "ROB-S205", "ROB-S210", "ROB-S209", "ROB-S212"], heat=1)
    for uid in uids[:3]:
        state = _play(state, seat, uid)
    assert state.players[0].inf == 3
    state = _play(state, seat, uids[3])  # lose 2 heat, never below 0
    assert state.players[0].resource == 0
    state = _play(state, seat, uids[4])  # 0 heat -> invoke 0 -> HP 1, then +1 heat
    drone = state.players[0].tiers[1].cards()[0]
    assert (drone.fixed_attack, drone.current_hp, state.players[0].resource) == (0, 1, 1)


def test_211_hp_invoke_minus_one_min_one_and_heat() -> None:
    state, seat, uids = _setup(["ROB-S211"], heat=6)
    state = _play(state, seat, uids[0])  # invoke 3 (then 7 heat) -> HP 2, then when played +1 heat -> 0
    unit = state.players[0].tiers[1].cards()[0]
    assert (unit.fixed_attack, unit.current_hp, state.players[0].resource) == (1, 2, 0)


# --- market cards -------------------------------------------------------------------------------


def test_231_set_heat_to_4() -> None:
    state, seat, uids = _setup(["ROB-P231"], heat=7)
    state = _play(state, seat, uids[0])
    assert (state.players[0].inf, state.players[0].resource) == (2, 4)


def test_232_prices_as_if_0_heat_this_turn() -> None:
    state, seat, uids = _setup(["ROB-P232"], heat=6)
    printed = printed_at(state, 2)
    state = _play(state, seat, uids[0])  # invoke 3 -> 3 inf; heat 7
    assert state.players[0].inf == 3
    assert price(state, catalog(), 0, "shared", 2) == max(0, printed - 1)
    state = _do(state, EndTurn(0))
    state = _do(state, EndTurn(1))
    assert price(state, catalog(), 0, "shared", 2) in (None, max(0, printed_at(state, 2) + 1))  # back to heat 7


def test_233_inf_per_heat_max_5_then_lose_all() -> None:
    state, seat, uids = _setup(["ROB-P233", "ROB-P233"], heat=7)
    state = _play(state, seat, uids[0])
    assert (state.players[0].inf, state.players[0].resource) == (5, 0)
    state.players[0].resource = 3
    state = _play(state, seat, uids[1])
    assert state.players[0].inf == 8


def test_234_kill_your_unit_for_half_its_cost() -> None:
    state, seat, uids = _setup(["ROB-P234", "ROB-P234"])
    big = place_unit(state, 0, 1, "ROB-P243")  # cost 7 -> 4
    state = _play(state, seat, uids[0], big.uid)
    assert state.players[0].inf == 5 + 4
    small = place_unit(state, 0, 1, "ROB-S212")  # cost 0 -> min. 1
    state = _play(state, seat, uids[1], small.uid)
    assert state.players[0].inf == 9 + 5 + 1


def test_235_damage_at_4_heat_otherwise_prepare_and_draw() -> None:
    state, seat, uids = _setup(["ROB-P235"], heat=4)
    enemy = place_unit(state, 1, 2, hp=9)
    state = _play(state, seat, uids[0], enemy.uid)  # invoke 2 + 2
    assert _unit(state, enemy.uid).current_hp == 5 and state.players[0].resource == 5
    state, seat, uids = _setup(["ROB-P235"], heat=2)
    hand = len(state.players[0].hand)
    state = _play(state, seat, uids[0], 0)  # prepare: gain 1
    assert state.players[0].resource == 3 and len(state.players[0].hand) == hand


def test_236_hp_and_attack_for_all_your_units() -> None:
    state, seat, uids = _setup(["ROB-P236"])
    a = place_unit(state, 0, 1, hp=2)  # MAG-S012: water, not a Robot primary element
    b = place_unit(state, 0, 2, "SHR-795", hp=3)  # lightning: primary -> twice
    state = _play(state, seat, uids[0])
    assert [(_unit(state, u.uid).current_hp, _unit(state, u.uid).temp_attack) for u in (a, b)] == [(3, 1), (5, 2)]


def test_237_repeat_while_heat_lasts() -> None:
    state, seat, uids = _setup(["ROB-P237"], heat=2)
    a = place_unit(state, 1, 1, hp=9)
    b = place_unit(state, 1, 2, hp=9)
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[0]))
    state, _ = apply_action(state, catalog(), Respond(0, 1))  # tier 1; then lose 1 heat -> 1
    assert state.pending.prompt.kind == "number" and state.pending.prompt.max == 1  # only 1 heat left
    state = _do(state, Respond(0, 1), 2)
    assert (_unit(state, a.uid).current_hp, _unit(state, b.uid).current_hp, state.players[0].resource) == (7, 7, 0)


def test_238_heat_7_draw_2_and_locked() -> None:
    state, seat, uids = _setup(["ROB-P238", "ROB-S208", "ROB-S209"], heat=1)
    place_unit(state, 0, 1)
    enemy = place_unit(state, 1, 1, hp=20)
    hand = len(state.players[0].hand)
    state = _play(state, seat, uids[0])
    p = state.players[0]
    assert p.resource == 7 and len(p.hand) == hand - 1 + 2
    state = _play(state, seat, uids[1], enemy.uid)  # invoke 4 at 7 heat; the +1 heat is ignored
    state = _play(state, seat, uids[2])  # lose 2: ignored too
    assert state.players[0].resource == 7 and _unit(state, enemy.uid).current_hp == 15
    assert build_view(state, catalog(), 0)["players"][0]["board"]["resource_locked"]
    state = _do(state, EndTurn(0))
    assert not any(m["kind"] == "resource_locked" for m in state.players[0].turn_modifiers)


def test_239_takes_1_less_at_low_heat() -> None:
    state, seat, uids = _setup([], heat=1)
    guard = place_unit(state, 0, 1, "ROB-P239", hp=3)
    attacker = place_unit(state, 1, 1, hp=5)
    attacker.fixed_attack = 2
    state = _do(state, EndTurn(0))
    state = _do(state, Attack(1, attacker.uid, guard.uid))
    assert _unit(state, guard.uid).current_hp == 2  # 2 - 1
    state.players[0].resource = 4
    state.players[1].hand.cards = make_cards(state, 1, ["MAG-S009"] + ["MAG-S001"] * 6)
    state.players[1].resource = 1
    state = _play(state, 1, state.players[1].hand.cards[0].uid, 1, guard.uid)  # 1 + 1 = 2 damage, full
    assert _unit(state, guard.uid) is None


def test_240_full_row_heals_the_others_at_eot() -> None:
    state, _, _ = _setup([])
    node = place_unit(state, 0, 2, "ROB-P240", hp=3)
    others = [place_unit(state, 0, 2, hp=2), place_unit(state, 0, 2, hp=2)]
    low = place_unit(state, 0, 1, hp=2)
    state = _do(state, EndTurn(0))
    assert [_unit(state, u.uid).current_hp for u in others] == [3, 3]
    assert (_unit(state, node.uid).current_hp, _unit(state, low.uid).current_hp) == (3, 2)


def test_240_not_full_does_nothing() -> None:
    state, _, _ = _setup([])
    place_unit(state, 0, 2, "ROB-P240", hp=3)
    other = place_unit(state, 0, 2, hp=2)
    state = _do(state, EndTurn(0))
    assert _unit(state, other.uid).current_hp == 2


def test_241_owner_is_asked_on_the_opponents_turn() -> None:
    state, _, _ = _setup([])
    spare = place_unit(state, 0, 1, "ROB-P241", hp=3)
    victim = place_unit(state, 0, 3, hp=1)
    state = _do(state, EndTurn(0))
    killer = place_unit(state, 1, 2, hp=5)
    killer.fixed_attack = 1
    state, _ = apply_action(state, catalog(), Attack(1, killer.uid, victim.uid))
    pending = state.pending
    assert pending.kind == "attack" and pending.seat == 1 and pending.answerer == 0
    assert pending.prompt.options == (spare.uid,)
    assert "prompt" in build_view(state, catalog(), 0)["pending"] and "prompt" not in build_view(state, catalog(), 1)["pending"]
    with pytest.raises(IllegalAction):
        apply_action(state, catalog(), Respond(1, spare.uid))  # not the attacker's question
    with pytest.raises(IllegalAction):
        apply_action(state, catalog(), CancelChoice(1))
    state = _do(state, Respond(0, spare.uid))
    assert {u.uid: t for t, u in state.units_of(0)}[spare.uid] == 3
    assert state.players[0].tiers[3].slots.index(_unit(state, spare.uid)) == 0  # the dead unit's spot


def test_241_can_stay_and_only_moves_up() -> None:
    state, seat, uids = _setup(["ROB-P237"], heat=0)
    spare = place_unit(state, 0, 2, "ROB-P241", hp=5)
    low = place_unit(state, 0, 1, hp=1)
    high = place_unit(state, 0, 3, hp=1)
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[0]))
    state = _do(state, Respond(0, 1))  # tier 1: low dies, but tier 1 isn't higher: no question
    assert _unit(state, low.uid) is None and {u.uid: t for t, u in state.units_of(0)}[spare.uid] == 2
    state.players[0].hand.cards = make_cards(state, 0, ["ROB-P237"] + FILLER)
    state, _ = apply_action(state, catalog(), PlayCard(0, state.players[0].hand.cards[0].uid))
    state, _ = apply_action(state, catalog(), Respond(0, 3))
    assert state.pending.prompt.key == "prompt.move_to_freed_spot"
    state = _do(state, Respond(0, None))  # stay
    assert _unit(state, high.uid) is None and {u.uid: t for t, u in state.units_of(0)}[spare.uid] == 2


def test_241_question_while_developing() -> None:
    """Developing 787 kills your unit on the tier it enters: the Develop action waits for 241's question."""
    state, _, _ = _setup([])
    spare = place_unit(state, 0, 1, "ROB-P241", hp=5)
    titan = place_unit(state, 0, 1, "SHR-794", hp=4)
    ally = place_unit(state, 0, 2, hp=1)
    state.players[0].inf = 2
    state, _ = apply_action(state, catalog(), Develop(0, titan.uid))
    assert state.pending.kind == "develop" and state.pending.prompt.key == "prompt.move_to_freed_spot"
    state = _do(state, Respond(0, spare.uid))
    tiers = {u.uid: t for t, u in state.units_of(0)}
    assert _unit(state, ally.uid) is None and tiers[titan.uid] == 2 and tiers[spare.uid] == 2
    assert state.players[0].inf == 0


def test_242_gains_hp_when_you_buy_a_card_with_a_non_primary_element() -> None:
    state, seat, _ = _setup([])
    mine = place_unit(state, 0, 1, "ROB-P242", hp=4)
    theirs = place_unit(state, 1, 1, "ROB-P242", hp=4)  # only its owner's buys count
    state.players[0].inf = 10
    state = _do(state, Buy(seat, "basic", 0))  # fire: a Robot primary element
    assert _unit(state, mine.uid).current_hp == 4
    state = _do(state, Buy(seat, "basic", 2))  # wind
    assert (_unit(state, mine.uid).current_hp, _unit(state, theirs.uid).current_hp) == (5, 4)


def test_243_choose_one() -> None:
    state, seat, uids = _setup(["ROB-P243"])
    state = _play(state, seat, uids[0], 1)  # +3 attack this turn; it doesn't count itself
    unit = state.players[0].tiers[1].cards()[0]
    assert (unit_attack(state, catalog(), unit), unit.current_hp, state.players[0].resource) == (5, 3, 0)


def test_243_two_different_options_with_another_non_primary_unit() -> None:
    state, seat, uids = _setup(["ROB-P243"])
    place_unit(state, 0, 1, "SHR-782")  # wind unit: non-primary for the Robot
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[0]))
    state, _ = apply_action(state, catalog(), Respond(0, 2))  # gain 3 heat
    assert state.pending.prompt.options == (0, 1)  # the same option can't be chosen twice
    with pytest.raises(IllegalAction):
        apply_action(state, catalog(), Respond(0, 2))
    state = _do(state, Respond(0, 0))  # +3 HP
    chassis = next(u for _, u in state.units_of(0) if u.def_id == "ROB-P243")
    assert (chassis.current_hp, state.players[0].resource) == (3 + 3, 3)


def test_244_vp_when_heat_resets() -> None:
    state, seat, uids = _setup(["ROB-S211", "ROB-S207"], heat=6)
    place_unit(state, 0, 1, "ROB-P244", hp=4)
    state = _play(state, seat, uids[0])  # invoke 3 -> heat 7, when played +1 -> reset
    assert (state.players[0].resource, state.players[0].vp) == (0, 1)


def test_245_attack_is_the_invoke_value_and_explodes_at_7() -> None:
    state, seat, uids = _setup(["ROB-S207"], heat=6)
    bomb = place_unit(state, 0, 2, "ROB-P245", hp=6)
    assert unit_attack(state, catalog(), bomb) == 3  # invoke chart at 6 heat
    assert build_view(state, catalog(), 0)["players"][0]["tiers"]["2"][0]["attack"] == 3
    a, b = place_unit(state, 1, 2, hp=3), place_unit(state, 1, 2, hp=5)
    mine = place_unit(state, 0, 2, hp=9)
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[0]))
    state, _ = apply_action(state, catalog(), Respond(0, 0))  # prepare: gain 1 -> 7 heat: boom
    prompt = state.pending.prompt
    assert prompt.kind == "split_damage" and prompt.total == 7 and set(prompt.options) == {a.uid, b.uid, mine.uid}
    state = _do(state, Respond(0, {a.uid: 3, b.uid: 4}))
    assert _unit(state, bomb.uid) is None and _unit(state, a.uid) is None and _unit(state, b.uid).current_hp == 1
    assert state.players[0].vp == 1  # 1 VP per unit the damage killed (not the bomb itself)


def test_245_shows_x_off_the_board() -> None:
    from engine.cardview import card_view
    from engine.cards import CardInstance

    assert card_view(CardInstance(uid="x", def_id="ROB-P245", owner=0), catalog())["attack"] == "X"


# --- questions at the start of a turn ----------------------------------------------------------


def test_start_of_turn_prepare_asks_the_robot() -> None:
    """The Mage ends their turn; the Robot's SHR-782 (start of turn: prepare) asks gain or lose before it begins."""
    state = make_game(classes=["mage", "robot"])
    if state.current != 0:
        state = make_game(classes=["mage", "robot"], seed=2)
    place_unit(state, 1, 1, "SHR-782", hp=3)
    state.players[1].resource = 4
    state, _ = apply_action(state, catalog(), EndTurn(0))
    pending = state.pending
    assert pending.kind == "end_turn" and pending.answerer == 1 and pending.prompt.kind == "choose_option"
    with pytest.raises(IllegalAction):
        apply_action(state, catalog(), CancelChoice(0))
    state = _do(state, Respond(1, 1))
    assert state.current == 1 and state.players[1].resource == 3


def test_a_unit_killed_at_the_start_of_turn_loses_its_own_start_of_turn_ability() -> None:
    """782's prepare takes the heat to 7, 245 explodes and kills an apprentice that would prepare next: it doesn't."""
    state = make_game(classes=["mage", "robot"])
    if state.current != 0:
        state = make_game(classes=["mage", "robot"], seed=2)
    place_unit(state, 1, 1, "SHR-782", hp=3)
    place_unit(state, 1, 2, "ROB-P245", hp=6)
    apprentice = place_unit(state, 1, 2, "MAG-S012", hp=1)  # start of turn: prepare
    state.players[1].resource = 6
    state, _ = apply_action(state, catalog(), EndTurn(0))
    state, _ = apply_action(state, catalog(), Respond(1, 0))  # 782: gain 1 heat -> 7 -> 245 explodes
    assert state.pending.prompt.kind == "split_damage"
    state, _ = apply_action(state, catalog(), Respond(1, {apprentice.uid: 7}))
    assert state.pending is None  # no prepare question from the dead apprentice
    assert state.current == 1 and state.players[1].resource == 7 and _unit(state, apprentice.uid) is None
