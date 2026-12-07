"""Damage, healing and destruction of units."""

from __future__ import annotations

from engine.cards import CardInstance
from engine.catalog import Catalog
from engine.context import EffectContext
from engine.state import GameState


def find_unit(state: GameState, uid: str) -> CardInstance | None:
    for player in state.players:
        for _, unit in state.units_of(player.seat):
            if unit.uid == uid:
                return unit
    return None


def destroy_unit(ctx: EffectContext, unit: CardInstance) -> None:
    """Remove a unit from the board. Cards go to the owner's discard pile; tokens are deleted."""
    state = ctx.state
    owner = state.players[unit.owner]
    spot: dict[str, int] = {}  # the freed tier spot (not for tokens that never developed)
    if owner.tokens.find(unit.uid):
        owner.tokens.take(unit.uid)
    elif state.tier4.find(unit.uid):
        spot = {"tier": 4, "slot": _slot_index(state.tier4.slots, unit.uid)}
        state.tier4.take(unit.uid)
    else:
        for tier, row in owner.tiers.items():
            if row.find(unit.uid):
                spot = {"tier": tier, "slot": _slot_index(row.slots, unit.uid)}
                row.take(unit.uid)
                break
    ctx.emit("log.unit_destroyed", card=unit.def_id, owner=unit.owner)
    ctx.kills += 1
    ctx.player.kills_this_turn += 1
    owner.units_lost_this_turn += 1
    if unit.owner != ctx.seat:
        ctx.player.enemy_kills_this_turn += 1
    # Cards like "while in your discard pile: gain 1 VP whenever you kill a unit" (played cards count too).
    killer = ctx.player
    vp = sum(
        (ctx.catalog.card(c.def_id).in_discard or {}).get("vp_per_kill", 0) for c in (*killer.discard, *killer.in_play)
    )
    if vp:
        killer.vp += vp
        ctx.emit("log.gain_vp", seat=ctx.seat, amount=vp)
    if not unit.is_token:
        unit.reset_runtime()
        if any(m.get("shuffle_on_death") for m in ctx.catalog.card(unit.def_id).modifiers):
            owner.deck.put_bottom(unit)  # 802: shuffled back into its owner's deck instead
            owner.deck.shuffle(state.rng)
            ctx.emit("log.shuffled_on_death", card=unit.def_id, owner=unit.owner)
        else:
            owner.discard.put_bottom(unit)
    _death_triggers(ctx, unit.owner, spot)


def _slot_index(slots: list[CardInstance | None], uid: str) -> int:
    return next(i for i, c in enumerate(slots) if c is not None and c.uid == uid)


def _death_triggers(ctx: EffectContext, dead_owner: int, spot: dict[str, int]) -> None:
    """React to a unit dying: `on_enemy_death` for other players' units (e.g. 137 "gain 1 gold"), `on_ally_death`
    for its owner's other units (e.g. 241, which may ask its owner, even on another player's turn)."""
    from engine.resolver import resolve_effects  # local import: resolver imports the effects package

    for player in ctx.state.players:
        trigger = "on_ally_death" if player.seat == dead_owner else "on_enemy_death"
        for _, unit in ctx.state.units_of(player.seat):
            nodes = ctx.catalog.card(unit.def_id).triggers.get(trigger, ())
            if nodes and not unit.is_token and find_unit(ctx.state, unit.uid):
                child = ctx.as_seat(player.seat, unit, {**spot, "owner": dead_owner})
                resolve_effects(child, nodes)
                ctx.adopt(child)


def unit_attack(state: GameState, catalog: Catalog, unit: CardInstance) -> int:
    """A unit's attack right now: its fixed attack (or its current HP with `attack_equals_hp`, 143),
    this turn's bonuses and `ally_attack_bonus` auras of its owner's other units (043)."""
    mods = catalog.card(unit.def_id).modifiers
    if any(m.get("attack_equals_hp") for m in mods):
        base = unit.current_hp or 0
    elif any(m.get("attack_equals_resource") for m in mods):  # attack equal to its owner's class resource
        base = state.players[unit.owner].resource
    elif any(m.get("attack_equals_invoke") for m in mods):  # 245: "equal to your current invoke value" (chart)
        owner = state.players[unit.owner]
        chart = catalog.cls(owner.class_id).invoke.get("chart")
        base = int(chart[min(max(owner.resource, 0), len(chart) - 1)]) if chart else owner.resource
    elif any(m.get("attack_equals_last_roll") for m in mods):  # 336: "your last invoke result - 1"
        minus = next(int(m["attack_equals_last_roll"].get("minus", 0)) for m in mods if m.get("attack_equals_last_roll"))
        base = max(0, (state.players[unit.owner].last_roll or 0) - minus)
    else:
        base = unit.fixed_attack or 0
    aura = sum(
        int(m.get("ally_attack_bonus", 0))
        for _, other in state.units_of(unit.owner)
        if other.uid != unit.uid
        for m in catalog.card(other.def_id).modifiers
    )
    return max(0, base + unit.temp_attack + aura)


def attack_damage(state: GameState, catalog: Catalog, attacker: CardInstance, target: CardInstance) -> int:
    """The damage an attack deals to one target: the attacker's attack, doubled against units with one of the
    `double_damage_vs` elements (790 "double dmg to water and wind units")."""
    from engine.elements import elements_of

    amount = unit_attack(state, catalog, attacker)
    for m in catalog.card(attacker.def_id).modifiers:
        if "double_damage_vs" in m and set(m["double_damage_vs"]) & set(elements_of(target, catalog)):
            return amount * 2
    return amount


def damage_unit(ctx: EffectContext, uid: str, amount: int) -> None:
    """One instance of damage. A shield token absorbs the whole hit."""
    unit = find_unit(ctx.state, uid)
    if unit is None or amount <= 0:
        return
    if unit.status["shield"] > 0:
        unit.status["shield"] -= 1
        ctx.emit("log.shield_absorbed", card=unit.def_id, owner=unit.owner)
        return
    catalog = ctx.catalog
    # "all your units receive 1 less dmg from all sources" (auras on the owner's board)
    amount -= sum(int(m.get("ally_damage_reduction", 0)) for _, u in ctx.state.units_of(unit.owner) for m in catalog.card(u.def_id).modifiers)
    # 239: "reduce dmg this unit takes by 1 if your heat is 0 or 1"
    owner_resource = ctx.state.players[unit.owner].resource
    for m in catalog.card(unit.def_id).modifiers:
        rule = m.get("damage_reduction_at_resource")
        if rule and rule.get("min", owner_resource) <= owner_resource <= rule.get("max", owner_resource):
            amount -= int(rule.get("amount", 1))
    cap = min((int(m["max_damage_per_hit"]) for m in catalog.card(unit.def_id).modifiers if "max_damage_per_hit" in m), default=None)
    if cap is not None:
        amount = min(amount, cap)  # "takes max. N damage from a single source"
    if amount <= 0:
        return
    unit.current_hp = (unit.current_hp or 0) - amount
    ctx.damaged.append(unit.uid)
    ctx.emit("log.damage", card=unit.def_id, owner=unit.owner, amount=amount)
    if unit.current_hp <= 0 and _cheat_death(ctx, unit):
        return
    if unit.current_hp <= 0:
        destroy_unit(ctx, unit)
        return
    nodes = catalog.card(unit.def_id).triggers.get("on_damage_taken", ())
    if nodes and not unit.is_token:  # e.g. 798 "whenever this unit takes dmg and survives, gain 1 VP"
        from engine.resolver import resolve_effects

        child = ctx.as_seat(unit.owner, unit)
        resolve_effects(child, nodes)
        ctx.adopt(child)


def _cheat_death(ctx: EffectContext, unit: CardInstance) -> bool:
    """`cheat_death: {element, min}` (800): with enough such cards in the owner's discard pile, survive with 1 HP
    and shuffle the most recent of them into the owner's deck."""
    rule = next((m["cheat_death"] for m in ctx.catalog.card(unit.def_id).modifiers if "cheat_death" in m), None)
    if rule is None:
        return False
    owner = ctx.state.players[unit.owner]
    matching = [c for c in (*owner.discard, *owner.in_play) if rule["element"] in ctx.catalog.card(c.def_id).elements]
    if len(matching) < rule["min"]:
        return False
    unit.current_hp = 1
    card = matching[-1]
    (owner.discard if owner.discard.find(card.uid) else owner.in_play).take(card.uid)
    owner.deck.put_bottom(card)
    owner.deck.shuffle(ctx.state.rng)
    ctx.emit("log.cheated_death", card=unit.def_id, owner=unit.owner, shuffled=card.def_id)
    return True


def heal_unit(ctx: EffectContext, uid: str, amount: int, max_hp: int | None = None) -> None:
    """Add HP tokens. With `max_hp`, healing stops there but never lowers a unit that is already above it."""
    unit = find_unit(ctx.state, uid)
    if unit is None or amount <= 0:
        return
    before = unit.current_hp or 0
    after = before + amount
    if max_hp is not None:
        after = max(before, min(after, max_hp))
    unit.current_hp = after
    ctx.emit("log.heal", card=unit.def_id, owner=unit.owner, amount=after - before)
