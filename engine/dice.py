"""Highroller dice: invoke by rolling a die (`invoke.mode: dice`).

Roll a d6 from the state's RNG (replays give the same rolls). While you have rerolls (the class resource) you may
reroll; the earlier result doesn't count. A "change your next result by up to ±N" turn modifier (310) then lets you
move the result. The final result:

- gives the value from `invoke.chart` (face 1 … 6), +`repeat_bonus` when it equals your previous final result,
- gains / loses VP by `invoke.vp` (Highroller: a 1 gives 1 VP, a 6 loses 1 VP; `absorb_invoke_vp_loss` units may
  die instead, 312),
- stays on the dice chart as `player.last_roll` (shown on the board, used by 207 / 336 and "depending on the result").

A roll reveals hidden information (`log.dice_rolled`), so it's a checkpoint and the card can't be cancelled after it.
"""

from __future__ import annotations

from engine.context import EffectContext
from engine.prompts import Prompt

ADJUST = "adjust_next_roll"


def roll(ctx: EffectContext) -> int:
    result = ctx.state.rng.randint(1, 6)
    ctx.emit("log.dice_rolled", seat=ctx.seat, result=result)
    return result


def dice_invoke(ctx: EffectContext, bonus: int) -> tuple[int, int]:
    """Roll for one invoke. Returns (final result, value)."""
    from engine.resource import change_resource  # local import: resource -> context
    from engine.vp import lose_vp

    cfg = ctx.class_def.invoke
    chart = cfg["chart"]
    player = ctx.player
    result = roll(ctx)
    while player.resource > 0:  # rerolls
        again = ctx.ask(
            Prompt(
                kind="choose_option",
                key="prompt.dice_roll",
                params={"result": result, "value": int(chart[result - 1]), "rerolls": player.resource,
                        "labels": "ui.prompt.dice_choice"},
                options=(0, 1),
                cancellable=False,
            )
        )
        if again != 1:
            break
        change_resource(ctx, -1)
        ctx.emit("log.dice_rerolled", seat=ctx.seat, result=result)
        result = roll(ctx)
    mods = player.turn_modifiers
    i = next((n for n, m in enumerate(mods) if m["kind"] == ADJUST), None)
    if i is not None:  # 310: "you can change your next invoke's result this turn by up to +2/-2"
        step = int(mods[i]["amount"])
        player.turn_modifiers = mods[:i] + mods[i + 1 :]
        rolled = result
        result = ctx.ask(
            Prompt(
                kind="number",
                key="prompt.dice_adjust",
                params={"result": rolled},
                min=max(1, result - step),
                max=min(6, result + step),
                cancellable=False,
            )
        )
        if result != rolled:
            ctx.emit("log.dice_adjusted", seat=ctx.seat, before=rolled, result=result)
    value = int(chart[result - 1]) + bonus
    if player.last_roll == result and cfg.get("repeat_bonus"):  # "matches your previous invoke's final result"
        value += int(cfg["repeat_bonus"])
        ctx.emit("log.dice_repeat", seat=ctx.seat, result=result, bonus=int(cfg["repeat_bonus"]))
    player.last_roll = result
    ctx.emit("log.invoke_dice", seat=ctx.seat, result=result, value=value)
    vp = int((cfg.get("vp") or {}).get(result, 0))
    if vp > 0:
        player.vp += vp
        ctx.emit("log.gain_vp", seat=ctx.seat, amount=vp)
    elif vp < 0:
        lose_vp(ctx, -vp, reason="invoke")
    ctx.invoke_result = result
    return result, value
