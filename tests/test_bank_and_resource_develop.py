"""Generic unit modifiers no card uses right now (143 and 145 used them before their rework):
`resource_bank` (keep class resource on a unit) and `develop_with_resource` (develop paying the resource)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.actions import Bank, Develop, EndTurn, IllegalAction, Respond, apply_action
from engine.catalog import Catalog
from engine.state import GameState
from engine.view import build_view
from tests.helpers import catalog_with, make_game, place_unit


def _unit_def(card_id: str, modifier: str) -> dict[str, Any]:
    return {
        "id": card_id, "type": "unit", "cost": 0, "class": "monarch", "source": "starter",
        "elements": [], "attack": 0, "health": 5, "modifiers": [{modifier: True}],
    }


CAT: Catalog = catalog_with(_unit_def("TST-901", "resource_bank"), _unit_def("TST-902", "develop_with_resource"))


def _setup(gold: int) -> GameState:
    state = make_game(classes=["monarch", "monarch"])
    if state.current != 0:
        state = make_game(classes=["monarch", "monarch"], seed=2)
    state.players[0].resource = gold
    return state


def _do(state: GameState, action: Any, *answers: Any) -> GameState:
    state, _ = apply_action(state, CAT, action)
    for answer in answers:
        state, _ = apply_action(state, CAT, Respond(action.seat, answer))
    assert state.pending is None
    return state


def test_bank_doubles_and_is_not_taxed() -> None:
    state = _setup(8)
    vault = place_unit(state, 0, 1, "TST-901")
    state = _do(state, Bank(0, vault.uid, 5))
    assert state.players[0].resource == 3
    state = _do(state, EndTurn(0))  # 3 gold: no tax; 5 on the unit -> 10
    assert state.players[0].resource == 3
    assert next(u for _, u in state.units_of(0)).stored == 10
    with pytest.raises(IllegalAction):
        apply_action(state, CAT, Bank(0, vault.uid, -1))  # not your turn
    state = _do(state, EndTurn(1))
    state = _do(state, Bank(0, vault.uid, -10))
    assert state.players[0].resource == 13


def test_bank_take_is_limited_by_the_gold_cap() -> None:
    state = _setup(18)
    vault = place_unit(state, 0, 1, "TST-901")
    vault.stored = 10
    with pytest.raises(IllegalAction):
        apply_action(state, CAT, Bank(0, vault.uid, -3))
    assert build_view(state, CAT, 0)["legal"]["bank"][vault.uid]["take"] == 2


def test_develop_with_resource() -> None:
    state = _setup(3)
    knight = place_unit(state, 0, 1, "TST-902")
    view = build_view(state, CAT, 0)
    assert view["legal"]["develop_resource"][knight.uid] == {"cost": 3, "to": 2}
    assert knight.uid not in view["legal"]["develop"]
    state = _do(state, Develop(0, knight.uid, pay="resource"))
    assert state.players[0].resource == 0
    other = place_unit(state, 0, 1)
    with pytest.raises(IllegalAction):
        apply_action(state, CAT, Develop(0, other.uid, pay="resource"))
