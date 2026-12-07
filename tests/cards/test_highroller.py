"""Highroller class board (dice invoke, rerolls, VP on 1 / 6, repeat bonus, hand of 8) and cards 301-312, 331-345."""

from __future__ import annotations

import random
from typing import Any

import pytest

from engine.actions import Buy, CancelChoice, EndTurn, IllegalAction, PlayCard, Respond, apply_action
from engine.combat import unit_attack
from engine.state import GameState
from engine.view import build_view
from tests.helpers import catalog, make_cards, make_game, place_unit, set_hand

FILLER = ["HRL-S301"] * 6


class FixedDice:
    """Stands in for the state's RNG: dice give the listed results, shuffles use a seeded RNG."""

    def __init__(self, rolls: list[int], seed: int = 0) -> None:
        self.rolls = list(rolls)
        self.index = 0
        self.rng = random.Random(seed)

    def randint(self, a: int, b: int) -> int:
        value = self.rolls[self.index]
        self.index += 1
        assert a <= value <= b
        return value

    def shuffle(self, items: list[Any]) -> None:
        self.rng.shuffle(items)

    def random(self) -> float:
        return self.rng.random()

    def choice(self, items: Any) -> Any:
        return self.rng.choice(items)


def _setup(hand: list[str], rolls: list[int] | None = None, rerolls: int = 0, opponent: str = "mage") -> tuple[GameState, int, list[str]]:
    state = make_game(classes=["highroller", opponent])
    if state.current != 0:  # the Highroller (seat 0) goes first in these tests
        state = make_game(classes=["highroller", opponent], seed=2)
    assert state.current == 0
    cards = set_hand(state, 0, hand + FILLER[: max(0, 7 - len(hand))])
    state.players[0].resource = rerolls
    if rolls is not None:
        state.rng = FixedDice(rolls)  # type: ignore[assignment]
    return state, 0, [c.uid for c in cards]


def _do(state: GameState, action: Any, *answers: Any) -> GameState:
    state, _ = apply_action(state, catalog(), action)
    for answer in answers:
        assert state.pending is not None, "expected a prompt"
        state, _ = apply_action(state, catalog(), Respond(state.pending.answerer, answer))
    assert state.pending is None, f"unexpected prompt {state.pending.prompt.key if state.pending else ''}"
    return state


def _play(state: GameState, seat: int, uid: str, *answers: Any) -> GameState:
    return _do(state, PlayCard(seat, uid), *answers)


def _unit(state: GameState, uid: str) -> Any:
    return next((u for p in state.players for _, u in state.units_of(p.seat) if u.uid == uid), None)


def _hit(state: GameState, seat: int, uid: str, roll: int, enemy_hp: int = 20) -> int:
    """Play 308 (invoke + 1 damage) with a fixed roll; returns the damage dealt."""
    enemy = place_unit(state, 1, 1, hp=enemy_hp)
    state.rng = FixedDice([roll])  # type: ignore[assignment]
    state = _play(state, seat, uid, enemy.uid)
    return enemy_hp - _unit(state, enemy.uid).current_hp


# --- class board -------------------------------------------------------------------------------


def test_board() -> None:
    cdef = catalog().cls("highroller")
    assert cdef.primary_elements == ("wind", "lightning")
    assert cdef.resource.key == "rerolls" and cdef.resource.hard_max == 5
    assert [cdef.tiers[t].spots for t in (1, 2, 3)] == [2, 2, 2]
    assert len(catalog().starter_cards("highroller")) == 12
    assert [c.number for c in catalog().private_cards("highroller")] == list(range(331, 346))


@pytest.mark.parametrize(("roll", "value"), [(1, 0), (2, 1), (3, 1), (4, 2), (5, 3), (6, 4)])
def test_dice_values(roll: int, value: int) -> None:
    state, seat, uids = _setup(["HRL-S308"])
    assert _hit(state, seat, uids[0], roll) == value + 1


def test_one_gains_a_vp_six_loses_one_and_the_die_stays() -> None:
    state, seat, uids = _setup(["HRL-S308", "HRL-S308"], rolls=[1, 6])
    state.players[0].vp = 3
    enemy = place_unit(state, 1, 1, hp=20)
    state = _play(state, seat, uids[0], enemy.uid)
    assert (state.players[0].vp, state.players[0].last_roll) == (4, 1)
    state = _play(state, seat, uids[1], enemy.uid)
    assert (state.players[0].vp, state.players[0].last_roll) == (3, 6)
    assert build_view(state, catalog(), 1)["players"][0]["last_roll"] == 6


def test_repeating_the_last_result_adds_1() -> None:
    state, seat, uids = _setup(["HRL-S308", "HRL-S308"], rolls=[4, 4])
    enemy = place_unit(state, 1, 1, hp=20)
    state = _play(state, seat, uids[0], enemy.uid)  # 2 + 1
    state = _play(state, seat, uids[1], enemy.uid)  # 2 + 1 (repeat) + 1
    assert _unit(state, enemy.uid).current_hp == 20 - 3 - 4


def test_reroll_spends_a_reroll_and_only_the_final_result_counts() -> None:
    state, seat, uids = _setup(["HRL-S308"], rolls=[6, 5], rerolls=2)
    state.players[0].vp = 2
    enemy = place_unit(state, 1, 1, hp=20)
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[0]))
    prompt = state.pending.prompt
    assert prompt.key == "prompt.dice_roll" and prompt.params["result"] == 6 and not prompt.cancellable
    with pytest.raises(IllegalAction):
        apply_action(state, catalog(), CancelChoice(0))  # the die has been rolled
    state, _ = apply_action(state, catalog(), Respond(0, 1))  # reroll the 6 (no VP lost)
    assert state.pending.prompt.params["result"] == 5
    state = _do(state, Respond(0, 0), enemy.uid)  # keep the 5
    p = state.players[0]
    assert (p.resource, p.vp, p.last_roll) == (1, 2, 5) and _unit(state, enemy.uid).current_hp == 20 - 4


def test_roll_is_a_checkpoint() -> None:
    state, seat, uids = _setup(["HRL-S301", "HRL-S308"], rolls=[3])
    state = _play(state, seat, uids[0])
    assert state.undo_stack
    enemy = place_unit(state, 1, 1, hp=20)
    state = _play(state, seat, uids[1], enemy.uid)
    assert state.undo_stack == []


def test_prepare_gains_a_reroll_up_to_5() -> None:
    state, seat, uids = _setup(["HRL-S309", "HRL-S311"], rerolls=4)
    state = _play(state, seat, uids[0])
    state = _play(state, seat, uids[1])
    assert state.players[0].resource == 5


def test_keep_3_cards_to_draw_up_to_8() -> None:
    state, _, _ = _setup([])
    state = _do(state, EndTurn(0))  # 7 cards kept -> up to 8
    assert len(state.players[0].hand) == 8
    state, seat, uids = _setup(["HRL-S301"] * 5)
    for uid in uids[:5]:
        state = _play(state, seat, uid)
    state = _do(state, EndTurn(0))  # 2 cards kept -> up to 7
    assert len(state.players[0].hand) == 7


# --- starter cards ------------------------------------------------------------------------------


@pytest.mark.parametrize(("roll", "inf"), [(3, 0), (4, 2), (6, 2)])
def test_307_two_inf_on_4_to_6(roll: int, inf: int) -> None:
    state, seat, uids = _setup(["HRL-S307"], rolls=[roll])
    state = _play(state, seat, uids[0])
    assert state.players[0].inf == inf


def test_310_change_the_next_result() -> None:
    state, seat, uids = _setup(["HRL-S310", "HRL-S308"], rolls=[5])
    state.players[0].vp = 2
    enemy = place_unit(state, 1, 1, hp=20)
    state = _play(state, seat, uids[0])
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[1]))
    prompt = state.pending.prompt
    assert prompt.key == "prompt.dice_adjust" and (prompt.min, prompt.max) == (3, 6)
    state = _do(state, Respond(0, 6), enemy.uid)  # 5 -> 6: value 4, lose 1 VP
    p = state.players[0]
    assert (p.last_roll, p.vp, p.turn_modifiers) == (6, 1, [])
    assert _unit(state, enemy.uid).current_hp == 20 - 5


def test_312_may_die_instead_of_losing_vp() -> None:
    state, seat, uids = _setup(["HRL-S308", "HRL-S308"], rolls=[6, 6])
    state.players[0].vp = 2
    guard = place_unit(state, 0, 1, "HRL-S312", hp=1)
    enemy = place_unit(state, 1, 1, hp=20)
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[0]))
    assert state.pending.prompt.key == "prompt.absorb_vp_loss" and state.pending.prompt.options == (guard.uid,)
    state = _do(state, Respond(0, guard.uid), enemy.uid)
    assert state.players[0].vp == 2 and _unit(state, guard.uid) is None
    state = _play(state, seat, uids[1], enemy.uid)  # no guard left: lose 1 VP
    assert state.players[0].vp == 1


# --- market cards -------------------------------------------------------------------------------


def test_331_choose_inf_or_more_inf_for_a_vp() -> None:
    state, seat, uids = _setup(["HRL-P331", "HRL-P331"])
    state.players[0].vp = 1
    state = _play(state, seat, uids[0], 1)
    assert (state.players[0].inf, state.players[0].vp) == (5, 0)
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[1]))
    with pytest.raises(IllegalAction):
        apply_action(state, catalog(), Respond(0, 1))  # no VP to lose
    state = _do(state, Respond(0, 0))
    assert state.players[0].inf == 8


def test_332_bonus_per_element_on_two_other_cards() -> None:
    state, seat, uids = _setup(["HRL-S301", "HRL-S302", "HRL-S303", "HRL-P332"])
    for uid in uids[:4]:
        state = _play(state, seat, uid)
    assert state.players[0].inf == 3 + 2 + 1  # wind twice; lightning once


def test_333_stop_whenever_and_a_1_busts() -> None:
    state, seat, uids = _setup(["HRL-P333"], rolls=[5, 4])
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[0]))
    assert state.pending.prompt.key == "prompt.invoke_again" and state.pending.prompt.params["total"] == 3
    state = _do(state, Respond(0, 0), 1)  # roll again (4 -> 2), then stop
    assert state.players[0].inf == 5
    state, seat, uids = _setup(["HRL-P333"], rolls=[6, 1])
    state.players[0].vp = 3
    state = _play(state, seat, uids[0], 0)  # 6 (4, -1 VP), then a 1 (+1 VP): only 1 inf, no third roll
    assert (state.players[0].inf, state.players[0].vp) == (1, 3)


def test_334_reveal_for_half_its_cost() -> None:
    state, seat, uids = _setup(["HRL-P334", "HRL-P344"])
    state = _play(state, seat, uids[0], uids[1])
    assert state.players[0].inf == 6 and state.players[0].hand.find(uids[1]) is not None


def test_335_prepare_4_after_5_other_cards() -> None:
    state, seat, uids = _setup(["HRL-S301"] * 5 + ["HRL-P335", "HRL-P335"])
    state = _play(state, seat, uids[5])
    assert state.players[0].resource == 2
    state, seat, uids = _setup(["HRL-S301"] * 5 + ["HRL-P335"])
    state.players[0].hand.cards += make_cards(state, 0, ["HRL-S301"] * 2)
    for uid in uids[:5]:
        state = _play(state, seat, uid)
    state = _play(state, seat, uids[5])
    assert state.players[0].resource == 4


def test_336_attack_is_last_result_minus_1() -> None:
    state, seat, uids = _setup(["HRL-P336"], rolls=[5])
    state = _play(state, seat, uids[0])
    gambler = state.players[0].tiers[1].cards()[0]
    assert gambler.current_hp == 6 and unit_attack(state, catalog(), gambler) == 4
    state.players[0].last_roll = 1
    assert unit_attack(state, catalog(), gambler) == 0
    from engine.cardview import card_view
    from engine.cards import CardInstance

    assert card_view(CardInstance(uid="x", def_id="HRL-P336", owner=0), catalog())["attack"] == "X"


def test_337_prepare_per_wind_damage_per_lightning() -> None:
    state, seat, uids = _setup(["HRL-S301", "HRL-S303", "HRL-P337"], rolls=[4])
    enemy = place_unit(state, 1, 1, hp=20)
    for uid in uids[:2]:
        state = _play(state, seat, uid)
    state = _play(state, seat, uids[2], 0, enemy.uid, enemy.uid)  # 2 wind -> 2 rerolls (keep the 4); 2 lightning -> 2 x (2 + 1) dmg
    assert state.players[0].resource == 2 and _unit(state, enemy.uid).current_hp == 14


def test_338_no_more_than_4_cards_a_turn() -> None:
    state, seat, uids = _setup(["HRL-S301"] * 7)
    place_unit(state, 0, 1, "HRL-P338", hp=6)
    for uid in uids[:4]:
        state = _play(state, seat, uid)
    assert build_view(state, catalog(), 0)["legal"]["plays_left"] == 0
    with pytest.raises(IllegalAction):
        apply_action(state, catalog(), PlayCard(seat, uids[4]))


@pytest.mark.parametrize(("roll", "check"), [(1, "nothing"), (2, "prepare"), (5, "dmg"), (6, "inf")])
def test_339_action_by_value(roll: int, check: str) -> None:
    state, seat, uids = _setup(["HRL-P339"], rolls=[roll])
    enemy = place_unit(state, 1, 1, hp=9)
    answers: list[Any] = [{enemy.uid: 6}] if check == "dmg" else []
    state = _play(state, seat, uids[0], *answers)
    p = state.players[0]
    if check == "nothing":
        assert (p.inf, p.resource) == (0, 0) and p.vp == 1  # a final 1 still gives its VP
    elif check == "prepare":
        assert p.resource == 3
    elif check == "dmg":
        assert _unit(state, enemy.uid).current_hp == 3
    else:
        assert p.inf == 6


def test_339_value_5_gives_4_vp() -> None:
    state, seat, uids = _setup(["HRL-P339"], rolls=[6])
    state.players[0].last_roll = 6  # repeat bonus: 4 + 1 = 5
    state.players[0].vp = 2
    state = _play(state, seat, uids[0])
    assert state.players[0].vp == 2 - 1 + 4


def test_340_draw_up_to_3_non_primary_from_the_discard_pile() -> None:
    state, seat, uids = _setup(["HRL-S310", "HRL-P340"])
    state = _play(state, seat, uids[0])  # a non-primary card played this turn doesn't count
    pile = make_cards(state, 0, ["HRL-S308", "HRL-S301", "HRL-S310", "HRL-S312", "HRL-S303", "HRL-S310"])
    state.players[0].discard.cards = list(pile)
    state, _ = apply_action(state, catalog(), PlayCard(seat, uids[1]))
    prompt = state.pending.prompt
    assert prompt.max == 3 and {o["uid"] for o in prompt.options} == {pile[0].uid, pile[2].uid, pile[3].uid, pile[5].uid}
    state = _do(state, Respond(0, [pile[0].uid, pile[2].uid]))
    assert len(state.players[0].discard) == 4 and all(state.players[0].hand.find(c.uid) for c in (pile[0], pile[2]))


def test_341_difference_of_two_invokes_max_4() -> None:
    state, seat, uids = _setup(["HRL-P341"], rolls=[1, 6])
    state.players[0].vp = 1
    state = _play(state, seat, uids[0])
    assert state.players[0].inf == 4


def test_342_reveal_an_expensive_card_for_a_vp() -> None:
    state, _, _ = _setup(["HRL-P344"])
    place_unit(state, 0, 1, "HRL-P342", hp=4)
    skipped = _do(state, EndTurn(0), None)  # revealing is optional
    assert skipped.players[0].vp == 0
    state, _ = apply_action(state, catalog(), EndTurn(0))
    assert [o["id"] for o in state.pending.prompt.options] == ["HRL-P344"]
    state = _do(state, Respond(0, state.pending.prompt.options[0]["uid"]))
    assert state.players[0].vp == 1


def test_344_inf_only_for_buying() -> None:
    state, seat, uids = _setup(["HRL-P344"])
    state = _play(state, seat, uids[0])
    p = state.players[0]
    assert (p.inf, p.buy_inf) == (0, 10)
    state = _do(state, Buy(0, "basic", 0))
    assert state.players[0].buy_inf < 10 and state.players[0].inf == 0
    state = _do(state, EndTurn(0))
    assert state.players[0].buy_inf == 0


def test_345_gains_hp_the_first_time_you_lose_vp_each_turn() -> None:
    state, seat, uids = _setup(["HRL-P331", "HRL-P331"])
    state.players[0].vp = 3
    loser = place_unit(state, 0, 1, "HRL-P345", hp=7)
    state = _play(state, seat, uids[0], 1)
    state = _play(state, seat, uids[1], 1)
    assert _unit(state, loser.uid).current_hp == 9 and state.players[0].vp == 1
