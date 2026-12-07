"""Target selectors: validation and the `elements` / `other` filters."""

from __future__ import annotations

from engine.context import EffectContext
from engine.targeting import find_targets, validate_target
from tests.helpers import catalog, make_game, place_unit


def test_validate_elements_filter() -> None:
    assert validate_target({"side": "ally", "elements": "primary", "other": True}, "t") == []
    assert validate_target({"elements": ["fire", "wind"]}, "t") == []
    assert validate_target({"elements": "purple"}, "t") != []
    assert validate_target({"elements": []}, "t") != []


def test_elements_and_other_filters_need_the_context() -> None:
    state = make_game(classes=["mage", "robot"])
    source = place_unit(state, 0, 1)  # MAG-S012: water (Mage primary)
    water = place_unit(state, 0, 1)
    bolt = place_unit(state, 0, 2, "SHR-795")  # lightning
    fire_enemy = place_unit(state, 1, 1, "SHR-790")
    ctx = EffectContext(state, catalog(), 0, source, [])
    uids = lambda spec: {u.uid for _, u in find_targets(state, 0, spec, ctx)}  # noqa: E731
    assert uids({"side": "ally", "elements": "primary", "other": True}) == {water.uid}
    assert uids({"side": "ally", "elements": "non_primary"}) == {bolt.uid}
    assert uids({"side": "any", "elements": ["fire"]}) == {fire_enemy.uid}
    # without a context the filters are ignored (e.g. "can this card be played?" checks)
    assert len(find_targets(state, 0, {"side": "ally", "elements": "primary"})) == 3
