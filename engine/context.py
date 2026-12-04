"""Context passed to every effect primitive."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from engine.cards import CardInstance
from engine.catalog import Catalog
from engine.classes import ClassDef
from engine.events import Event
from engine.prompts import NeedChoice, Prompt

# Keep in sync with engine/history.py: REVEALING_EVENTS.
REVEALING_EVENT_KEYS = frozenset(
    {"log.cards_drawn", "log.deck_reshuffled", "log.scouted", "log.market_revealed", "log.hand_looked_at", "log.random_discard",
     "log.dice_rolled"}
)
from engine.state import GameState, PlayerState


@dataclass
class EffectContext:
    state: GameState
    catalog: Catalog
    seat: int  # player who controls the effect
    source: CardInstance | None  # card that produced the effect (None for class passives)
    events: list[Event]
    answers: list[Any] = field(default_factory=list)  # player's answers to prompts, in order
    answer_index: int = 0
    invoke_value: int | None = None  # a card invokes once; later uses reuse the value
    invoke_result: int | None = None  # Highroller: the die face of this card's last invoke
    keywords: dict[str, dict[str, Any]] = field(default_factory=dict)  # granted while this card resolves
    invoke_extra: int = 0  # one-off bonus to this card's invoke (e.g. "next spell gets +1")
    exceed_limit: bool = False  # resource gains may go past the class limit (up to hard_max)
    kills: int = 0  # units destroyed by this card
    targeted: list[str] = field(default_factory=list)  # units this card already chose as damage targets
    damaged: list[str] = field(default_factory=list)  # units that lost HP to this card (shielded hits don't count)
    trigger: dict[str, Any] = field(default_factory=dict)  # data about what fired a trigger (e.g. the freed spot)

    def child(self, source: CardInstance | None) -> EffectContext:
        """Context for a nested card or trigger. Shares the answers so replay stays in order."""
        return EffectContext(self.state, self.catalog, self.seat, source, self.events, self.answers, self.answer_index)

    def as_seat(self, seat: int, source: CardInstance | None, trigger: dict[str, Any] | None = None) -> EffectContext:
        """Context for another player's (or this player's) unit reacting mid-resolution, e.g. a death trigger.
        Shares the answers so replay stays in order; call `adopt` afterwards."""
        child = EffectContext(self.state, self.catalog, seat, source, self.events, self.answers, self.answer_index)
        child.trigger = dict(trigger or {})
        return child

    def adopt(self, child: EffectContext) -> None:
        """Continue after a nested resolution (answers it consumed are used up)."""
        self.answer_index = child.answer_index

    @property
    def player(self) -> PlayerState:
        return self.state.players[self.seat]

    @property
    def class_def(self) -> ClassDef:
        return self.catalog.cls(self.player.class_id)

    def emit(self, key: str, **params: Any) -> None:
        self.events.append(Event(key, params))

    def ask(self, prompt: Prompt) -> Any:
        """Return the player's answer to `prompt`, or raise NeedChoice if it hasn't been given yet."""
        if prompt.seat is None:
            prompt = replace(prompt, seat=self.seat)  # the player who controls this effect answers
        if prompt.kind == "number" and prompt.min == prompt.max:
            return prompt.min  # only one possible answer: don't ask
        if prompt.cancellable and any(e.key in REVEALING_EVENT_KEYS for e in self.events):
            prompt = replace(prompt, cancellable=False)  # hidden cards were already shown during this card
        if self.answer_index < len(self.answers):
            answer = prompt.validate(self.answers[self.answer_index])
            self.answer_index += 1
            return answer
        raise NeedChoice(prompt)
