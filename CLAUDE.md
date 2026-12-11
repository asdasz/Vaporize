# CLAUDE.md — Vaporize

Guidance for AI agents (and humans) working on this repository. Read this file first, then `docs/RULES.md`.

## Project

Vaporize is an online deck-building card game for 2–4 players. Each player leads one of five classes (Mage, Robot, …), builds a deck, develops units through tiers 1–4 and races to 30 VP. The full rulebook is in `docs/RULES.md` and is the source of truth for game rules.

**Golden rule (from the rulebook):** when a card or a character board contradicts the rulebook, the card or board wins. The engine must allow card/class data to override default rules.

## Language

- Everything is in **English** by default: code, comments, commit messages, docs, UI strings, card data.
- User-facing text is never hardcoded. It always goes through translation keys (see *Internationalisation*).
- `en` (source) and `pl` ship. Every feature must be built so that adding a language means adding one locale folder and nothing else.

## Tech stack

| Layer | Choice | Notes |
|---|---|---|
| Language | Python 3.14 (code stays 3.10-compatible) | Type hints everywhere, `from __future__ import annotations` |
| Server | FastAPI + WebSockets (uvicorn) | Authoritative: all rules run on the server |
| Data models | stdlib dataclasses in `engine/`, Pydantic v2 in `server/` | Engine stays dependency-free; loader validates YAML |
| Card / class data | YAML | One file per card, human-editable |
| Client | Plain HTML + CSS + JavaScript (ES modules) | No build step, no framework, served by FastAPI as static files |
| Tests | pytest | Engine is fully testable without a server or browser |
| Hosting | Northflank (Docker, `docs/DEPLOY.md`) + Turso for statistics | Single process / one instance: in-memory game rooms for now |

## Architecture

```
Browser client  ──WebSocket──►  server/  ──calls──►  engine/  ──reads──►  data/
(renders view,                 (rooms, lobby,       (pure game logic,     (cards, classes,
 sends intents)                 auth-less sessions)  no I/O)               locales)
```

Principles:

1. **Engine is pure.** `engine/` has no network, file or time access. It receives a `GameState` plus an `Action` and returns a new state plus a list of `Event`s. Randomness comes from a seeded RNG stored in the state, so every game is replayable from seed + action log.
2. **Server is authoritative.** The client only sends intents (`play_card`, `buy`, `attack`, …). The server validates them through the engine. The client never decides whether something is legal.
3. **Redacted views.** The server sends each player a `PlayerView`: their own hand is visible, opponents' hands are counts only, and deck order is hidden for everyone. Private markets (face-up cards) and discard piles are public information.
4. **Data, not code, for cards.** Cards are YAML files that reference reusable effects by name. No card has its own Python logic.
5. **Choices are prompts.** When the engine needs a decision (pick a target, choose the order of simultaneous effects, split damage, choose Mage element swap), it pauses and emits a `Prompt`. The client answers with a `PromptResponse` action.

## Repository layout

```
vaporize/
├── CLAUDE.md
├── docs/
│   └── RULES.md                 # rulebook (source of truth)
├── data/
│   ├── cards/
│   │   ├── shared/              # shared-market cards 720–817 (source: shared) and basic supply 700–719 (source: basic)
│   │   │   └── SHR-720_primary_inf.yaml
│   │   ├── mage/
│   │   │   ├── starter/         # MAG-S001 … MAG-S012
│   │   │   └── private/         # MAG-P031 … MAG-P045 (private market)
│   │   ├── monarch/
│   │   │   ├── starter/         # MON-S101 … MON-S112
│   │   │   └── private/         # MON-P131 … MON-P145
│   │   ├── robot/
│   │   │   ├── starter/         # ROB-S201 … ROB-S212
│   │   │   └── private/         # ROB-P231 … ROB-P245
│   │   ├── highroller/
│   │   │   ├── starter/         # HRL-S301 … HRL-S312
│   │   │   └── private/         # HRL-P331 … HRL-P345
│   │   └── …
│   ├── classes/
│   │   ├── mage.yaml            # character board: tiers, resource, passives, prepare, invoke
│   │   ├── monarch.yaml
│   │   ├── robot.yaml
│   │   └── highroller.yaml
│   └── locales/
│       ├── pl/                  # Polish: the same files and keys as en/
│       └── en/
│           ├── ui.json          # UI strings
│           ├── cards.json       # card names + rules text, keyed by card ID
│           ├── classes.json     # class names, passives, prepare/invoke text
│           ├── keywords.json    # keyword names + reminder text
│           ├── log.json         # game log messages (event keys)
│           ├── error.json       # illegal-action messages
│           └── prompt.json      # questions asked while a card resolves
├── engine/
│   ├── rules.py                 # rulebook constants (hand size, elements, keywords, ...)
│   ├── state.py                 # GameState, PlayerState, MarketState
│   ├── zones.py                 # Zone (ordered pile) + helpers
│   ├── cards.py                 # CardDef (static) and CardInstance (runtime)
│   ├── catalog.py               # Catalog: all loaded CardDefs + ClassDefs
│   ├── setup.py                 # new_game(): rulebook setup
│   ├── drawing.py               # draw / draw-up-to with reshuffle
│   ├── resolver.py              # runs effect lists (if/then/else)
│   ├── context.py               # EffectContext passed to effects
│   ├── loader.py                # loads + validates YAML into CardDef / ClassDef
│   ├── actions.py               # player actions: play, respond, cancel_choice, develop, remove_card, attack, buy, refresh, undo, cancel_turn, end_turn
│   ├── playing.py               # resolving a played card (unit stats, "next spell" modifiers, on_card_played triggers)
│   ├── attacks.py               # unit attacks (range, tap, kill rewards)
│   ├── market.py                # buy / refresh, price modifiers, market reveal + reshuffle
│   ├── removal.py               # removing cards from the game (cost track)
│   ├── resource.py              # change_resource: every class-resource gain/loss/set (Robot heat reset, lock, triggers)
│   ├── dice.py                  # Highroller dice invoke: roll, rerolls, ±N change, VP on 1/6, repeat bonus, last roll
│   ├── vp.py                    # lose_vp: every VP loss (absorbing units, on_vp_lost triggers)
│   ├── bank.py                  # keeping class resource on a unit (`resource_bank`; no card uses it now)
│   ├── development.py           # develop (tier up) rules, legal develops, end-of-turn VP preview
│   ├── errors.py                # IllegalAction (translation key + params)
│   ├── invoke.py                # class invoke modes + spell bonus
│   ├── element_swap.py          # Mage passive: change one printed element when playing a card
│   ├── cardview.py              # JSON-ready card description (views, prompts)
│   ├── history.py               # undo snapshots for the current turn
│   ├── turn.py                  # SOT → actions → EOT sequencing, round + game end
│   ├── combat.py                # damage, shields, healing, destruction
│   ├── effects/
│   │   ├── registry.py          # @effect("name") decorator + lookup
│   │   ├── resources.py         # gain_inf, gain_resource, lose_resource, gain_vp, …
│   │   ├── damage.py            # deal_damage, heal, split handling
│   │   ├── keywords.py          # grant_keyword (e.g. Split)
│   │   ├── cards.py             # draw, scout, play_from_discard
│   │   ├── modifiers.py         # next_spell_invoke_bonus, next_spell_twice, boost_attack, vp_per_attack_kill
│   │   ├── class_hooks.py       # prepare (delegates to ClassDef)
│   │   ├── status.py            # shield, stun, freeze tokens
│   │   ├── movement.py          # develop (effect, e.g. free), degrade (optional refund)
│   │   ├── market_effects.py    # refresh_market (free, up to N, every market), discard_from_market
│   │   ├── economy.py           # pay_tax, skip_tax, convert_inf_eot, paid_damage, pay_resource_times
│   │   └── …                    # units.py (summon) to come
│   ├── conditions.py            # played_this_turn, in_discard, has_unit_on_tier, …
│   ├── targeting.py             # target selectors (ally/enemy/any, tier ranges)
│   ├── values.py                # value expressions: literal, invoke, invoke+N, count_of(…)
│   ├── events.py                # Event types (for log + client animations)
│   ├── prompts.py               # Prompt, NeedChoice, PendingChoice
│   └── view.py                  # GameState → PlayerView (redaction)
├── server/
│   ├── app.py                   # FastAPI app, static files, API endpoints
│   ├── dev_service.py           # temporary hot-seat dev games (HTTP)
│   ├── stats.py                 # market statistics recorder (SQLite locally, Turso in production)
│   ├── codes.py                 # 6-char join codes
│   ├── rooms.py                 # online lobby rooms: host / join / start, one token per player
│   └── protocol.py              # message schemas (client ⇄ server)
├── client/
│   ├── index.html
│   ├── css/
│   └── js/
│       ├── main.js
│       ├── api.js               # HTTP client (dev games + online rooms)
│       ├── i18n.js              # t(key, params)
│       ├── lobby.js             # start screen (Host / Join / local test), host & join forms, room lobby
│       └── board/               # one module per UI region (see UI design): table, seats, markets, panel, log, …
└── tests/
    ├── effects/                 # one test file per effect module
    ├── cards/                   # data validation for every card file
    └── test_turn.py, test_combat.py, …
```

## Zones (card piles)

Every pile is its own explicit `Zone` object. Never infer a pile from a flag on a card.

**Per player**

| Zone | Order matters | Visibility |
|---|---|---|
| `deck` | yes (top = index 0) | hidden (count only) |
| `hand` | no | owner only |
| `in_play` | yes (play order) | public; cards played this turn |
| `discard` | yes | public |
| `removed` | no | public; cards removed from the game via the removal action |
| `private_market.deck` | yes | hidden |
| `private_market.row` | 3 slots | public (UI hides behind a click) |
| `private_market.removed` | yes | public |

**Shared**

| Zone | Notes |
|---|---|
| `shared_market.deck` | hidden |
| `shared_market.row` | 6 fixed slots, index 0 = leftmost (+1 inf), index 5 = rightmost (−1 inf) |
| `shared_market.removed` | public; reshuffled into the deck when the deck runs out |
| `basic_supply` | basic cards 700–719: five face-up piles of four, one per element (fire, water, wind, lightning, shadow; `basic_pile_card`); buyable at any time at printed price; not part of the 6-card market, never refreshed |

**Board**

- `player.tiers[1..3]`: per-player `SlotRow`s; spot counts come from the player's `ClassDef`.
- `state.tier4`: shared `SlotRow`, `players − 1` slots.
- `player.tokens`: summoned token units. They count as Tier 1 but don't use a Tier 1 spot.
- `player.played_this_turn`: ordered list of every card played this turn (units included), used by "played this turn" conditions.

Rule notes the engine must respect:

- "In your discard pile" counts `discard + in_play`. Cards played this turn are already counted as discarded for queries and for the remove action.
- "Played this turn" conditions use `player.played_this_turn`: only cards played **before** the current one, plus the card itself unless the condition has `other: true` (see `docs/DECISIONS.md`).
- When the deck is empty and a draw/scout is needed, shuffle `discard` into `deck` first.
- Destroyed units go to the owner's `discard`. Destroyed tokens are deleted.

## Developing units and scoring

- `Develop(seat, unit_uid)` moves one of your units up **one** tier (no skipping) and costs the target tier's `develop_cost` from the owner's class (Mage: T2 3, T3 4, T4 5 inf).
- It needs a free spot on the target tier. Tier 4 is the shared `state.tier4` row with `players − 1` spots, first come first served.
- A unit with a freeze token can't develop. Developing doesn't heal or untap. It's undoable like playing a card.
- Tokens can develop too: they leave `player.tokens` and take a normal spot on the next tier, but stay tokens (deleted when destroyed).
- End of turn: every unit scores its tier's `vp` (T1 0, T2 1, T3 2, T4 3), tokens included. `eot_vp()` gives the same number as a preview for the UI.
- The view lists legal develops as `legal.develop = {uid: {cost, to}}`. The UI shows a green "↑ T2 · 3" button on those units.
- `Develop(seat, unit_uid, pay)`: `pay="resource"` pays the class resource instead of inf, only for units with the `develop_with_resource` modifier (no card uses it since the 145 rework); listed in `legal.develop_resource` and shown as a second, gold "↑" button. Develop-only inf (`player.develop_inf`, `gain_inf develop_only`) is spent before normal inf.

## Attacks

- `Attack(seat, attacker_uid, target_uid)`: an untapped own unit with attack > 0 and no stun token hits an **enemy** unit on the same tier or one tier higher. Damage = attack (`fixed_attack + temp_attack`); shields absorb the hit; the target doesn't strike back. The attacker becomes tapped and untaps at the end of its owner's turn.
- A unit's attack is `unit_attack()` in `engine/combat.py`: fixed attack (or current HP with `attack_equals_hp`) + this turn's bonus + `ally_attack_bonus` auras of its owner's other units. The view shows that number.
- If the target is destroyed: `vp_per_attack_kill` turn modifiers pay VP and the attacker's `on_kill` trigger runs.
- A unit attacks once per turn, plus static `extra_attacks` modifiers and `temp_extra_attacks` granted this turn (`boost_units`). `attacks_made` counts; the unit is tapped when it runs out. Both reset at its owner's end of turn.
- `taunt` units (set from the modifier when they enter): enemies can't target that player's other units, by attacks or by effects, while they could target the taunting unit instead (`error.must_target_taunt`).
- Classes with the `any_tier_attack_once_per_turn` modifier (Monarch) get `player.any_tier_attacks = 1` at start of turn: one attack that ignores the tier range. It's used only when an attack needs it.
- `on_attack` unit triggers resolve before the damage and may ask (142 "pay 2 gold for +2 attack"). The attack is then replayed like a card: `state.pending.kind == "attack"` (`card_uid` = attacker, `target_uid`), `Respond` continues, `CancelChoice` drops the attack.
- Undoable. The view lists `legal.attacks = {attacker_uid: [target uids]}`. UI: click a green-outlined own unit to select it (blue), then click a red-tinted enemy to attack. Clicking anywhere else drops the selection.

## Markets

- `Buy(seat, market, slot, pay)` with `pay` = `inf` (default) or `vp` for cards with `alt_cost: {lose_vp: N}` (you need at least N VP; market price modifiers don't apply). `market` = `shared`, `private` (your own only) or `basic` (the next card of one basic-supply pile: `slot` = pile index 0–4 in element order fire, water, wind, lightning, shadow; no slot modifier, nothing is revealed so it's undoable). Price = printed cost, in the shared market +1 for the leftmost slot and −1 for the rightmost, plus the buyer's class price change (`player_price_modifier`: Robot −1 at 0–1 heat, +1 at 6–7, on every market and the basic supply; 232 counts "as if 0 heat" this turn). The view's `modifier` per market card includes it (shared: the viewer's; private: the owner's). The card goes to your discard pile (owner = you); the cards above it (smaller slot numbers) slide one spot down and a new card is revealed in the top spot (slot 0, the "+1" spot in the shared market), on the shared and the private markets alike (`fill_gap`; also for `discard_from_market` and `resolve_market_card`).
- `Refresh(seat, market)`: the rightmost card goes to the market's removed pile, the others slide right, and a new card is revealed on the left. The first shared refresh each turn is free; every other refresh costs 1 inf.
- When a market deck is empty, its removed pile is shuffled into a new deck.
- Revealing a market card is hidden information, so a buy or refresh that reveals a card becomes a new undo checkpoint.
- The view lists `legal.market = {shared_buy: [slots], private_buy: [slots], shared_refresh: cost|null, private_refresh: cost|null}`. UI: buyable cards get a green outline (click to buy). Green refresh buttons sit next to the markets.
- Each market column has the face-down **deck** above its cards and the face-up **removed** pile below them. Market changes are animated (`client/js/board/animate.js`, FLIP): on refresh the cards slide down, the bottom (rightmost) card flies to the removed pile and the new card comes out of the deck. A bought card flies to the buyer's discard pile.

## Resource on units (`resource_bank`, unused since the 143 rework)

- `Bank(seat, unit_uid, amount)`: during your turn, move class resource onto (`amount > 0`) or off (`amount < 0`) one of your units with the `resource_bank` modifier. Stored in `CardInstance.stored`, not taxed, doubled at your end of turn (after tax), lost when the unit leaves the board (`reset_runtime`). Taking can't push you past the class `hard_max`. Undoable.
- The view lists `legal.bank = {uid: {put, take, stored}}` and every unit view has `stored`. UI: a gold coin badge on the unit (green-outlined when you can use it) opens an inline panel above the hand with Put / Take amount buttons.

## Element swap (Mage passive)

- `PlayCard(seat, card_uid, swap=(from, to))`: once per turn, for free, the played card treats one printed element as another (`player.element_swap_used`).
- Allowed only for cards with 1 or 2 printed elements. Cards with all five elements or none can't change. `to` must be a single element the card doesn't already have, so there are no duplicates and never "all".
- The swap sets `card.effective_elements`. It counts for "played this turn" and "in your discard pile" while the card is in play, and resets when played cards go to the discard pile at end of turn. "Element changes don't count" cards (e.g. 032) read printed elements.
- The swap is stored in `PendingChoice.swap`, so it survives prompts. Undo restores it.
- The view: `legal.element_swap = {has, available, options: {uid: {from: [to…]}}}`.
- UI: a green ⇄ button on swappable hand cards opens an inline panel ("Change [fire] into [water | wind | …]"). The chosen swap shows on the card (accent-coloured element icons) and is sent with the next play of that card. The chip "Element swap available" turns grey with a strikethrough once used.

## End of turn choices

- End-of-turn abilities may ask questions (e.g. 789 invokes and picks a target). `EndTurn` is then replayed like a card: `state.pending.kind == "end_turn"` (with the chosen `hand_discards`), `Respond` continues, and `CancelChoice` goes back to before ending the turn. Unit EOT triggers run **before** the class's EOT passive.
- `EndTurn(seat, hand_discards=(uid, …))`: hand cards with `hand_eot: {discard_for_vp: N}` (e.g. 738) that the player chooses to discard at the start of their end of turn, for N VP each. This may break the 2-card minimum (the card says so).
- UI: if the hand has such cards, End turn first opens a small panel with a checkbox per card.

## Removing cards

- `RemoveCard(seat, card_uid)` removes a card from the **hand**, **played this turn** (`in_play`) or the **discard pile** into `player.removed`. Cards in the deck can't be removed. Removing from the hand respects the 2-card minimum, and a card removed from the hand never counts as played.
- Cost comes from the class `removal_costs` track (1, 1, 2, 2, 3, 3, …), paid in inf; `player.removal_index` moves 1 space per removal. When the track is used up, no more removals.
- Effects of a removed played card stay: inf it gave, and its elements in `played_this_turn`.
- Undoable. The view lists `legal.removable` (uids) and each player's `removed` pile.
- UI (Hearthstone-style): a green "Remove a card: N inf" chip opens an overlay in the middle of the screen with the cards grouped as **In hand / Played this turn / Discard pile**. Removable cards are outlined green and turn red on hover. "Peek at the table" hides the overlay until "Back to removing a card". Picking any card asks for confirmation first (the hand version adds that the card won't be played). Esc, Cancel or a click outside closes it.

## Undo

- Every undoable action pushes a snapshot of the state before it onto `state.undo_stack` (`UndoEntry`).
- `Undo` restores the last snapshot. `CancelTurn` restores the first one (the turn's checkpoint, after start-of-turn effects).
- `EndTurn` clears the stack: a finished turn is final.
- Actions that reveal hidden information (events in `engine/history.py: REVEALING_EVENTS`, e.g. drawing a card) clear the stack and become a new checkpoint, so nobody can peek and undo.
- Snapshots are shared between copies (`copy_state`), never deep-copied again.

## Choices (prompts)

Some effects need a decision: how much to invoke, which unit to hit, which scouted card to draw, how to split damage.

- An effect calls `ctx.ask(Prompt(...))`. If the answer isn't known yet, this raises `NeedChoice`.
- The engine then keeps the state from **before** the card was played and stores `state.pending = PendingChoice(seat, card_uid, answers, prompt)`. The card stays in the hand while the player chooses.
- `Respond(seat, answer)` replays the whole card from that state with all answers so far. Replay is deterministic because the RNG lives in the state. It either resolves completely (and pushes one undo entry) or stops at the next prompt.
- `CancelChoice` drops the pending card. It isn't allowed once hidden cards were shown during this card (scout, draw, market reveal): `ctx.ask` then marks the prompt `cancellable: false`.
- While a choice is pending, every other action is rejected with `error.choice_pending`.
- `pending.kind` is `play` (a card), `end_turn` (end-of-turn abilities **and the next player's start-of-turn abilities**, e.g. a Robot prepare), `attack` (on-attack abilities, thorns) or `develop` (on-develop abilities); each replays from the state before it.
- **Who answers:** every prompt carries `seat` (set by `ctx.ask` from the context's seat). It's usually the acting player, but triggers of other players' units ask their owner (241 when an ally dies during an opponent's attack). `PendingChoice.answerer` gives it; `Respond` must come from that seat (`error.not_your_choice`), only the answerer sees the prompt in the view (`pending.answerer`), and the acting player can't cancel another player's question. Triggers that fire mid-resolution use `ctx.as_seat(seat, unit, trigger)` + `ctx.adopt(child)` so they share the replay answers.
- Prompt kinds: `number` (min..max), `choose_unit` (uids), `choose_card` (card views), `choose_cards` (list of uids, min..max), `split_damage` ({uid: amount}, optional `same_tier`), `order_cards` (all options in a new order, first = top), `choose_option` (index into `choose_one`), `choose_tier`. Optional (positive) effects set `allow_skip`, and the answer `null` skips them.
- `params.skip_key` names the skip button (e.g. `ui.prompt.skip_damage` = "Deal no damage"), so a player can play a damage spell just to get rid of it without hurting their own units.
- Only the acting player sees the prompt in their view. The others only see who is choosing and for which card.
- A `number` prompt with a single possible value (e.g. invoke with 0 mana) is answered automatically.
- **Previews** (`engine/preview.py`): for a number prompt the acting player's view has `pending.previews = {value: summary}`. Each value is replayed on a throwaway copy of the state, like `Respond`, so class bonuses (Mage +1) and card conditions are included. The summary lists `vp`, `inf`, `draw`, `damage`, `kills`, `unit` ([attack, hp] of the unit it puts into play) and `next` (the next question's key + params). The UI shows it under the slider ("Result: +1 VP"), updated live while dragging. Only counts and prompt texts: nothing hidden is revealed.

## Cards

### Two layers

- `CardDef`: static data loaded from YAML (id, type, cost, elements, stats, effects).
- `CardInstance`: a runtime copy with a unique `uid` that points to its `def_id`, plus mutable state: `current_hp`, `status` (`shield`, `stun`, `freeze` counts), `tapped`, `fixed_attack` / `fixed_health` (resolved invoke stats), and `effective_elements` (for the Mage element swap).

### IDs and file names

- Format: `<CLASS>-<SOURCE><NNN>` where NNN is the **printed card number**, which is unique across the whole game ("New card #"). Examples: `MAG-S001` (Mage starter, card 1), `MAG-P031` (Mage private market, card 31), `SHR-112` (shared market).
- Class codes: `MAG`, `MON`, `ROB`, `HRL` (Highroller), … (add as classes arrive). Shared cards use `SHR`.
- File name: `<ID>_<snake_case_name>.yaml`, e.g. `MAG-S03_scorch.yaml`.
- Every printed card has its own number and its own file, even identical ones (e.g. Mage starter 001–004 are four copies of the same fire influence). `number:` in the file repeats the printed number; `copies` stays 1 for numbered cards.
- IDs never change once assigned.

### Card file schema

```yaml
id: MAG-S003
number: 3                # printed card number, unique across all cards
type: spell              # influence | spell | unit
cost: 0                  # printed buy cost
elements: [fire]         # any of fire, water, wind, lightning, shadow; [all] for all five; [] for none
class: mage              # or "shared"
source: starter          # starter | private | shared | basic
copies: 2                # how many copies in the starting deck / market deck

# units only
attack: 0                # int, or {invoke: 0}
health: 2                # int, or {invoke: 1}  (= invoke + 1)

effects:                 # resolved in order on play, unless a trigger is given
  - do: deal_damage
    amount: {invoke: 0}
    target: {side: any, tiers: [1, 2, 3]}
  - if: {played_this_turn: {element: water, min: 2}}
    then:
      - do: grant_keyword
        keyword: split

triggers:                # units: ongoing abilities
  sot:  [{do: prepare}]
  eot:  []
  on_damage_taken: []
  on_kill: []
  on_card_played: []     # after each card its owner plays (while this unit is on the board)
  on_develop: []         # after this unit is developed (action or effect)
  on_ally_develop: []    # after its owner develops any unit, itself included; `ctx.trigger` = {uid} of that unit (797)
  on_attack: []          # when this unit attacks, before damage (may ask; e.g. 142)
  on_other_buy: []       # whenever another player buys a card
  on_buy: []             # whenever its owner buys a card; `ctx.trigger` = {card: def_id} (242)
  on_enemy_death: []     # whenever another player's unit dies, any cause (e.g. 137)
  on_ally_death: []      # whenever another of its owner's units dies; `ctx.trigger` = {tier, slot, owner} of the freed spot (241)
  on_resource_reset: []  # its owner's resource went above the top and reset to 0 (244)
  on_resource_max: []    # its owner's resource reached the top (245)
  on_vp_lost: []         # its owner lost VP (any cause, also buying with VP; 345 with once_per_turn)

pre_effects: []          # units: resolved before invoke-based stats are set (e.g. 786)

modifiers:               # units: static, while on the board
  - spell_invoke_bonus: 1        # also: extra_attacks, develop_discount, thorns (damage to attackers),
                                 # stun_on_attack, freeze_on_attack, max_damage_per_hit, prepare_before_invoke,
                                 # taunt, cleave {freeze_if}, ally_thorns, ally_damage_reduction,
                                 # cheat_death {element, min}, shuffle_on_death,
                                 # vp_per_tax (N per tax, or {vp, per}: 144 = 1 VP per 2 gold), resource_bank,
                                 # develop_with_resource, ally_attack_bonus (other units +N attack; unused now),
                                 # attack_equals_hp (143), attack_equals_resource (unused now),
                                 # attack_equals_invoke (245: class invoke chart at the current resource),
                                 # double_damage_vs [elements] (790: attack damage x2 vs those units),
                                 # damage_reduction_at_resource {max, amount} (239),
                                 # attack_equals_last_roll {minus} (336), absorb_invoke_vp_loss (312), max_plays_per_turn (338)

alt_cost: {lose_vp: 3}   # optional: the card may also be bought by losing VP (Buy with pay: vp)
hand_eot: {discard_for_vp: 1}   # optional: at your end of turn, may discard it from hand for VP
in_discard: {vp_per_kill: 1}    # optional: while in your discard pile (played cards count), VP per unit you kill
invoke: {free: true, max: 8}    # optional: how this card invokes (134: doesn't spend the resource, value at most 8)
min_health: 1            # optional, units: HP floor applied after every bonus (112: "invoke − 1, min. 1")
```

Choice text for `choose_one` lives in the locale too: `"options": ["Gain 4 inf", "Draw 2 cards", …]` next to `name` and `text`.

Display text (name, rules text) does **not** live in the card file. It lives in `data/locales/<lang>/cards.json` under the card ID:

```json
{
  "MAG-S003": { "name": "Scorch", "text": "Deal {invoke} damage. If you played at least 2 water cards this turn, gain **Split**." }
}
```

### Mandatory vs optional effects

From the rulebook: negative parts of a card are mandatory (and the card can't be played if they can't be met), positive and neutral parts are optional.

- Effects are optional by default (the player may skip them).
- Mark a mandatory effect with `required: true` (anywhere, also inside `if` / `choose_one` branches; a dry run follows the branch that would really happen). Its primitive must define `can_apply(state, seat, params)`; `check_play` refuses the card with `error.requirement_not_met` when it can't happen (e.g. 723 needs one of your units). A required effect's prompt has no skip (the effect gets `_required: true`).

## Effects

All card behaviour is composed from **effect primitives** implemented once in `engine/effects/`. Every primitive:

- is registered with `@effect("name")`,
- declares its required and optional params (validated when cards are loaded, so typos fail at startup),
- is a pure function `(ctx, params) -> list[Event]` that mutates state only through `ctx`,
- has unit tests in `tests/effects/`.

Initial primitive list (extend as cards require):

| Name | Params |
|---|---|
| `gain_inf` | `amount`, optional `develop_only` (only for developing units, this turn) or `buy_only` (344: only for buying cards; `player.buy_inf`, spent first on buys) |
| `gain_resource` / `lose_resource` | `amount` (class resource: mana, heat, …); all go through `engine/resource.py: change_resource` |
| `set_resource` | `amount` (231 "set your heat to 4", 0 = lose all) |
| `lock_resource` | — : ignore any change to your class resource until the end of the turn (238) |
| `price_as_resource` | `value`: this turn your card prices change as if your resource were `value` (232) |
| `gain_vp` | `amount` |
| `lose_vp` | `amount` (with `required`: you need that many VP; 331). All VP losses go through `engine/vp.py: lose_vp` |
| `invoke` | — : invoke now (307 "[invoke], then depending on the result") |
| `invoke_series` | `times`, optional `mode: sum \| diff`, `may_stop`, `bust_on` + `bust_amount`, `max`: several new invokes, gain inf (333, 341) |
| `adjust_next_roll` | `amount`: your next dice invoke's result may be changed by up to ±amount (310) |
| `reveal_card_for_inf` | — : reveal a hand card, gain half its cost rounded up (334) |
| `reveal_for_vp` | `min_cost`, `vp`: you may reveal a hand card costing min_cost+ (choose which) for VP (342) |
| `search_deck` | `count`, optional `filter`: look at the whole deck, draw up to count matching cards, shuffle (no card uses it now) |
| `draw_from_discard` | `count`, optional `filter`: put up to count matching cards from your discard pile (not played this turn) into your hand (340) |
| `prepare` | optional `times`, `exceed_limit` (resource may go past the class limit, up to `hard_max`) |
| `deal_damage` | `amount`, `target`, optional `split: true` (or from `grant_keyword: split`), `if_killed: [effects]`, `different: true` (not a unit this card already hit) |
| `deal_damage_tier` | `amount`, optional `tiers` (or `source` = this unit's tier, no choice), `status` (token on each first), `spare_allies`, `exclude_self` |
| `heal` | `amount`, `target`, optional `max_hp` (cap; never lowers HP) |
| `heal_trigger_unit` | `amount`: HP for the unit that fired the trigger (`ctx.trigger["uid"]`, 797) |
| `shield` / `stun` / `freeze` | `target`, optional `count` (tokens), `units: N` (up to N different units), `all: true`, `heal` (HP for the chosen unit); or `self: true` instead of `target` (the unit with this ability, 145) |
| `develop` | optional `cost_override` (e.g. 0 = free), `highest_hp` (132: only your unit with the most HP; you choose on a tie): develop one of your units |
| `degrade` | `target`, optional `times` (value; choose again each time), `refund` (gain the develop cost of the tier the unit leaves), `per_opponent` (one unit of each other player) |
| `draw` | `count` |
| `scout` | `count`, optional `draw: 1`, `discard_any: true`, or `draw: 1` + `rest_choice: true` (discard the rest or put them back in any order; + `rest_keep: true`: or leave them in the same order, 756) |
| `play_from_discard` | optional `card_type`: play a card from your discard pile not played this turn |
| `discard_from_hand` | optional `then`: you may discard 1 hand card (keeps the 2-card minimum); if you do, resolve `then` |
| `move_played_to_deck` | optional `element`, `position` (top/bottom): you may put one of your other cards played this turn into your deck |
| `next_spell_invoke_bonus` | `amount`, optional `element` + `element_amount` (printed elements) |
| `next_invoke_free` | — : your next invoke this turn (any card) doesn't spend the class resource (140) |
| `next_spell_twice` | optional `vp_per_kill`: next spell resolves twice with the same invoke value |
| `boost_attack` | `amount`: your units gain attack until end of turn |
| `vp_per_attack_kill` | `amount`: VP per enemy unit your units' attacks destroy this turn |
| `refresh_market` | `market: shared \| private \| all`, optional `times` or `up_to` (player picks 0..N); free |
| `discard_from_market` | `market`: a chosen market card goes to its removed pile; the cards above slide down, a new card enters on top |
| `disrupt` | optional `card_type`, `count`: look at each other player's hand, choose card(s), they discard them |
| `reveal_for` | `element`, `count`, `then`: reveal hand cards (locked: can't be played this turn) to resolve `then` |
| `shuffle_into_deck` | `count`: choose up to N other cards from your discard pile, shuffle them into your deck |
| `heal_all` | `amount`, `target`, optional `same_tier` (the source unit's tier), `exclude_self`: HP for every matching unit |
| `deal_damage_each_opponent` | `amount`, optional `tiers`: one chosen unit of each other player |
| `swap_units` | optional `heal`, `damage`, `per_opponent`: swap the places of 2 units |
| `boost_units` | `target`, optional `attack` (value), `extra_attacks`, `all`, `kill_vp` (you gain VP if its attack kills this turn): this turn only |
| `next_develop_discount` | — : your next development this turn costs 1 less per prepare this turn |
| `boost_self` | optional `attack`, `any_tier`: the unit with this ability, this turn |
| `pay_inf` | `amount` (use with `required: true`): pay inf as part of a card |
| `others_draw` | `count`: every other player draws |
| `bounce` | `target`, optional `random_discard`: unit back to its owner's hand (tokens are removed) |
| `resolve_market_card` | `max_cost`, optional `card_types`: copy a shared-market card's effects, then discard it from the market |
| `deal_damage_all` | `amount`, optional `spare_allies` |
| `status_damaged` | `status`: token on every unit this card harmed |
| `destroy_each_opponent` | optional `max_cost`: kill one unit of each other player (shields don't help) |
| `destroy_tier` | — : kill every unit on a chosen tier |
| `sacrifice_ally` | optional `transfer_hp`, `vp: tier_minus_one`, `inf: half_cost` (234) |
| `self_destruct_split` | `amount`, optional `vp_per_kill`: kill the source unit, split damage among the units on its tier (245) |
| `heal_self` | `amount`: the unit with this ability gains HP |
| `move_self_to_tier` | `tier` (needs a free spot; usable with `required`), optional `if_free` (do nothing when full) |
| `move_self_to_freed_spot` | optional `max_tier` (3): `on_ally_death`, the owner may move the unit into the freed spot if it's higher (241) |
| `gain_attack_self` | `amount`: the source unit gets permanent +attack (243) |
| `others_lose_vp` | `amount` (never below 0) |
| `influence_bonus` | `amount`: each other influence card played later this turn gives extra inf |
| `summon` | `attack`, `health`, `count` |
| `grant_keyword` | `keyword`, optional `scope` (e.g. `split` with `scope: same_tier`, for the rest of this card) |
| `pay_tax` | optional `per` (4): class EOT, pay 1 resource per `per` you have; skipped by `skip_tax`; `vp_per_tax` units give VP |
| `skip_tax` | — : you pay no tax at the end of this turn (135) |
| `convert_inf_eot` | — : at end of turn, unspent inf becomes class resource, before tax (133) |
| `paid_damage` | `amount`, `target`, optional `cost` (1): pay resource per hit, pick a target each time or stop (139) |
| `pay_resource_times` | `cost`, `times`, `effects`: choose 0..times to pay `cost` resource and resolve `effects` each time (142) |

Invoke isn't an effect: it's a value. `{invoke: N}` asks the class's invoke once per card (Mage: choose mana to spend; spells +1) and adds N (never below 0).

Card input in the format Jan uses (one row per printed card): `New card #`, `Current card #` (legacy, kept as a comment), `Element`, `Cost`, `Type`, `Affiliation`, `Card text`, `Attack`, `Health`.

Control structures, handled by the resolver rather than registered as effects: `if` / `then` / `else`, `by_value: <value>` + `cases: [[…], …]` (index = value, the last case for anything higher; 339), `repeat: <value>` + `effects` (e.g. "deal 2 dmg [invoke] times") and `choose_one: [[effects…], [effects…]]` (a `choose_option` prompt; an option may be `[]` for "don't"; optional `label: name` picks the option texts `cards.<id>.<name>` when a card has several choices; `pick: N` asks N times, each time without the options already chosen, 243).

Turn modifiers (`player.turn_modifiers`) hold "this turn" effects such as "your next spell…". They're consumed by the next spell (`engine/playing.py`) or cleared at the end of the turn. Temporary attack bonuses live on the unit (`temp_attack`) and reset at its owner's end of turn.

**Values** (`values.py`): an int, `{invoke: N}`, `{count: {played: {element, other}}}`, `{count: {unique_played_elements: {other}}}`, `{count: {ally_units: {min_tier}}}`, `{count: {ally_tiers: {}}}`, `{count: {prepares_this_turn: {}}}`, `{count: {enemy_kills_this_turn: {}}}`, `{count: {opponents: {}}}` (players − 1), `{count: {discard_cards: {}}}`, `{count: {discard_element: {element}}}`, `{count: {vp: {}}}`, `{count: {elements_at_least_twice: {other}}}`, `{count: {resource: {}}}` (your class resource on the track), `{count: {kills_this_turn: {}}}` (units your cards and units destroyed this turn, any owner), `{count: {enemy_units_died_this_turn: {}}}` (other players' units that died this turn, whoever killed them), `{count: {card_kills: {}}}` (units this card destroyed so far), `{count: {last_roll: {}}}` (Highroller: your last final die result), `{count: {played: {other}}}` (without `element`: every card played this turn), `{count: {played: {filter: non_primary | primary, other}}}` (040), `{count: {ally_units: {same_tier: true}}}` (your units on this unit's tier), `{count: {units_on_source_tier: {}}}` (every player's units on this unit's tier), `{sum: […]}`, `{mul: […]}`, `{max: […]}`, `{div_ceil: [a, b]}`, `{div_floor: [a, b]}` or `{min: [values…]}` ("max. 4" = `{min: [value, 4]}`). Unit `attack`/`health` may be values too (resolved once when the unit enters).

**Targets** (`targeting.py`): `{side: any | ally | enemy, tiers: [1, 2, 3, 4] | with_ally_units | with_ally_units_or_above, elements: primary | non_primary | [elements…], other: true}`. Tokens count as tier 1. Allies and enemies alike unless `side` says otherwise. `elements` (units with any of them, current elements) and `other` (not the unit with this ability) are applied when the effect passes its context (`find_targets(…, ctx)`: `heal`, `heal_all`, `boost_units`; 043, 236, 783).

**Conditions** (`conditions.py`): `played_this_turn {element | elements, min, other}`, `in_discard {element, min, other}`, `value_at_least {value, min}` (e.g. "invoke for 4"), `ally_tiers_at_least {min}`, `unique_played_elements_at_least {min, other}`, `played_matching {filter: non_primary | primary, min}`, `discard_count_at_least {min}`, `card_kills_at_least {min}` (units killed by this card so far), `source_on_tier {tier}`, `removed_this_turn {min}`, `ally_unit_hp_at_least {min}` (one of your units has ≥ min HP), `source_hp_at_least {min}` (the unit with this ability), `source_row_full {}` (240), `ally_units_with_elements {filter, min, other}` (your units with e.g. a non-primary element, the unit itself included unless `other: true`; 243), `trigger_card_matching {filter}` (the card that fired the trigger, e.g. the bought card for `on_buy`; 242).

An `if` block may carry `once_per_turn: true`: it's checked every time, fires the first time its condition is true, and then stays off until the end of the turn (tracked in `player.turn_flags`, per source unit).

**Adding a new mechanic:** add a primitive or condition once, test it, then reference it from any number of card files. Never special-case a card ID in engine code.

## Classes

`data/classes/<class>.yaml` describes the character board:

```yaml
id: mage
primary_elements: [fire, water]
resource: {key: mana, start: 0, limit: 4, hard_max: 7}
tiers:
  1: {spots: 2}
  2: {spots: 2, develop_cost: 3, vp: 1}
  3: {spots: 1, develop_cost: 4, vp: 2}
  4: {develop_cost: 5, vp: 3}            # spots = players − 1 (shared)
removal_costs: [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7]
passives:
  - trigger: sot
    effects: [{do: gain_resource, amount: 3}]
  - trigger: eot
    effects: [{do: lose_resource, amount: 3}]
  - modifier: spell_invoke_bonus
    amount: 1
  - modifier: element_swap_once_per_turn
prepare: [{do: gain_resource, amount: 1, up_to_limit: true}]
invoke: {mode: spend_resource_any}       # value = amount spent
```

Class modifiers: `spell_invoke_bonus`, `element_swap_once_per_turn` (Mage), `unit_health_bonus {amount}` (units enter with +N HP), `any_tier_attack_once_per_turn` (Monarch), `first_develop_discount {amount}` and `resource_price_modifier {bands: [{min, max, amount}]}` (Robot), `hand_size_bonus {min_kept, size}` (Highroller). `invoke` may carry `max` (Monarch: spend up to 10 gold at once). Invoke modes: `spend_resource_any` (choose how much to spend) `resource_chart` (`chart`: value per resource amount, no question; then `then_gain`) and `dice` (`chart`: value per face 1–6, `vp: {face: ±N}`, `repeat_bonus`; see `engine/dice.py`). `resource.overflow: reset` sends the resource back to 0 when it would go above `hard_max`. Class EOT passives run after unit EOT triggers. A class prepare may be a `choose_one` with `labels: classes.<id>.prepare_options` (option texts not tied to a card).

The **Monarch** (`monarch.yaml`): primary water + wind; gold 0–20 (`limit`/`hard_max` 20), kept between turns; EOT `pay_tax` (1 per 4 gold); units +1 HP; one any-tier attack per turn; prepare = gain 2 gold; invoke = spend up to 10 gold. Tiers 2 / 2 / 3 spots, develop 3 / 4 / 5.

The **Robot** (`robot.yaml`): primary lightning + fire; heat 0–7, start 0, above 7 → 0 (`overflow: reset`); first development each turn 1 inf cheaper; card prices −1 at 0–1 heat, +1 at 6–7; prepare = choose gain or lose 1 heat; invoke = chart 0,1,1,2,2,2,3,4 by heat, then +1 heat. Tiers 3 / 3 / 2 spots, develop 3 / 4 / 5.

The **Highroller** (`highroller.yaml`): primary wind + lightning; rerolls 0–5 (the class resource), kept between rounds; prepare = +1 reroll; invoke = roll a d6 (reroll while you have rerolls; the earlier result doesn't count), value 0,1,1,2,3,4 by face, +1 when it repeats your previous final result, a final 1 = +1 VP and a final 6 = −1 VP, the die stays on the chart (`player.last_roll`); keep 3+ cards at your end of turn → draw up to 8. Tiers 2 / 2 / 2, develop 3 / 4 / 5. A roll is revealing (`log.dice_rolled`): checkpoint, no cancel after it.

Class-specific rules that don't fit the generic primitives go in `engine/classes/<class>.py` as small hook functions referenced from the YAML.

## Internationalisation

- Locale files: `data/locales/<lang>/*.json`: `en` (the source; every new key goes here first) and `pl` (Polish). Each `ui.json` has `language.name` (the language in its own name, e.g. "Polski"). `GET /api/languages` lists every folder, so adding a language = copying `en/` to a new folder and translating it.
- **Picking a language:** a select in the top bar (game) and bottom right next to the theme switch (start screen, lobby), `languagePicker()` in `i18n.js`. The choice is kept in `localStorage` (`vaporize.lang`); the default is the browser's language when the game has it, else English. Changing it reloads the page (the game, room and seat survive: URL + browser storage).
- **Polish glossary** (keep it consistent): inf → wpływ ("Zyskaj 2 wpływu"), VP → PZ, HP → PŻ, invoke → przywołanie ([**przywołanie**], stats "PRZ+3"), prepare → przygotuj / przygotowanie, develop → rozwiń, degrade → zdegraduj, tier → poziom (P1–P4), split → podział, shield → tarcza, stun → ogłusz, freeze → zamroź, scout → zwiad, refresh → odśwież, unit / spell / influence → jednostka / czar / wpływ, start / end of turn → Początek / Koniec tury, when played → Po zagraniu, discard pile → stos odrzuconych, basic supply → zapas podstawowy, Mage / Monarch / Robot / Highroller → Mag / Monarcha / Robot / Hazardzista; resources in the genitive for amounts (`ui.resources`: many, ciepła, złota, przerzutów) and `ui.resource_titles` for headings.
- Nothing in the client may depend on English text: e.g. the board's START / END OF TURN pills match `keywords.sot.name` / `keywords.eot.name`, "N VP" is `ui.board.vp_amount`. `tests/test_locales.py` checks that every language has every `en` key and no unknown `{placeholders}`.
- Keys are `<namespace>.<path>`, where the namespace is the file name: `ui.panel.end_turn`, `cards.MAG-S001.name`, `keywords.split.name`, `classes.mage.prepare`, `log.card_played`, `error.min_hand`.
- Client uses `t(key, params)` from `client/js/i18n.js`, with `{param}` interpolation and fallback to `en` when a key is missing.
- The server never sends display strings. Events and errors carry a key + params, e.g. `{"key": "log.attack", "params": {"attacker": "MAG-S005", "target": "ROB-S02", "damage": 2}}`.
- A test checks that every card ID, class and keyword has an `en` entry.
- `client/index.html` has `translate="no"` and `<meta name="google" content="notranslate">`, so browsers don't auto-translate the page (e.g. Chrome turning it into Polish); languages come only from `data/locales`.

## Online play

- **Start screen:** *Host game*, *Join game*, and a small link to the local hot-seat test game (the old dev setup).
- **Host:** name + class → `POST /api/rooms` creates a room with a 6-character code (uppercase letters and digits, without 0/O and 1/I) and returns a private player token. The lobby shows the share link `/?room=CODE` with a Copy button.
- **Join:** opening the link (or typing the code) asks for a name and class → `POST /api/rooms/{code}/join`. Seats follow join order. A 5th player gets `error.room_full` ("All seats in this game are taken."); joining a started game gives `error.room_started`.
- **Lobby:** everyone sees the players (2–4 seats, empty ones dashed) and can change their own class. The host's *Start game* button is enabled from 2 players; the host may also wait for a 3rd and 4th. Non-hosts can leave; the host leaving closes the room.
- **Playing:** `GET /api/rooms/{code}/game` and `POST /api/rooms/{code}/actions` with the token in the `X-Player-Token` header. The server takes the seat from the token, so you only ever see your own hand and act for your own seat. Online games are hidden from the dev endpoints (`/api/dev/games/...`). The client keeps the token in `sessionStorage` (per tab: two tabs can be two players; reloading keeps your seat).
- **Updates:** for now every client polls `GET /api/rooms/{code}/version` once a second (lobby and game) and reloads when it changed, like the dev games. WebSockets can replace polling later without changing the engine.
- Classes may repeat in a room for now (four classes exist; Jan hasn't asked for one of each yet). Pickers list classes in `CLASS_ORDER` (`server/dev_service.py`): Mage, Monarch, Robot, Highroller; the default is the Mage.
- Rooms are saved with the dev games (`.devgames.pkl`), so a local server restart keeps them; a redeploy on Northflank doesn't.
- The dev hot-seat mode stays: `GET /api/dev/classes`, `POST /api/dev/games {players, classes}`, any seat via "Viewing as". Dev games carry a `version` that each window polls (`GET /api/dev/games/{id}/version`), not while its own action is in flight, a card is being dragged or the tab is hidden.

## Market statistics

- Every game played by people (started from the browser: dev hot-seat and online) is recorded by `server/stats.py`; automated tests and simulations never write to the real database (`tests/conftest.py` sets `VAPORIZE_STATS=off`): a `games` row and a `market_events` row for each card that is revealed in, bought from or leaves the shared market or a private market (the basic supply isn't tracked). Schema and example queries: `docs/STATS.md`.
- The engine only emits events; market events carry `slot`, `owner` (private markets) and, for shared buys, `modifier` (+1 / 0 / −1). A refresh emits `log.market_card_left` for the card that drops out.
- Writes go through a background `Writer` and never block or break a game (failures are logged). Rows of undoable actions are held back until a checkpoint or the end of the turn, so taken-back actions are never written.
- Storage: `TURSO_DATABASE_URL` + `TURSO_AUTH_TOKEN` → Turso over HTTP (no extra package); otherwise a local SQLite file `.stats.db` (or `VAPORIZE_STATS_DB`); `VAPORIZE_STATS=off` disables it (tests do). Never commit tokens.

## UI design (approved)

The approved layout is the **seated table** ("table v2" sketch). Keep it unless told otherwise. Three columns: shared market | seats around the table + your panel | private markets + log.

**Top.** Top bar (room code, round, whose turn, players with colour dots and VP) and a thin VP track: cells 0–30 (30 gold) with one pawn per player.

**Seats.** Every player sits around the table, relative to the viewer: you at the bottom, the others clockwise (`client/js/board/seats.js`). 2 players: opponent on top. 3 players: both opponents on top (left and right). 4 players: left, top, right. Each seat has:

- a **plate outside the table** (fixed width, the same for every player and class; two stat lines: VP · EOT · hand, then resource · tax · inf · removed): colour, name, class, VP, "EOT +N VP" preview, hand size as one card-back icon + count, class resource, removed-card count (click to view). The current player's plate is highlighted with a "Turn" badge.
- a **card row**: face-down **deck** on the left, the cards **played this turn** laid out left → right in play order as whole cards (name, type, rules text, stats; public, so everyone sees them), the face-up **discard pile** on the right (top card + count; click to see the whole pile). At end of turn all played cards fly to the discard pile together. Side seats (4 players) show the row vertically. Opponents at the top have a fixed, compact row (as tall as their plate) with small played cards (name, type, one line of text; zoom for the whole card), so it never grows; your own row is always a card tall, so nothing jumps when you play.

**Animations** (`client/js/board/animate.js`, compares the board before and after every render; off with *prefers-reduced-motion*):

- Another player's card or unit: shown big in the middle of the screen (spotlight, queued one after another), then it flies to its place in their played row or on the table.
- Your own card: slides from the hand into your played row; your unit slides from the hand onto the table.
- Units: pop in when they enter, slide to the new ring with a gold glow on tier up, shake with a red flash and a floating "−N" when damaged, "+N" when healed; when destroyed they burst in place (every player sees it) and fly to the owner's discard pile.
- A card removed from the game (remove action): shown big in the middle of the screen and burns away, for every player; the owner's removed-cards counter pulses.
- Hand: drawn cards come out of your deck pile one after another; cards taken back (undo) slide back into the hand.
- Markets: a bought card (shared, private or basic supply) is shown big in the middle of the screen (shorter for your own buys), then flies to the buyer's discard pile, which pulses; the cards above it slide down and the new card comes out of the deck into the top spot; on refresh the cards slide down, the bottom card flies to the removed pile and the new card comes out of the deck.

**Table** (`client/js/board/table.js`): tiers are concentric ellipses, T1 outside, then T2, T3 and the shared T4 in the middle (gold, `players − 1` spots). Each player's units sit on the rings in their seat's direction (index 0 on the owner's left), empty spots are dashed outlines (spot counts come from the class), tokens sit on T1. Ring labels show tier, VP per unit and develop cost. The layout is computed after render from the table's real size (`fitLayout`): radii follow the card size and cards shrink (down to 0.6×) only when they wouldn't fit.

- Each unit is a mini card. **Its border colour is the owner's player colour.** It shows element icon(s), name, its ability text (2 lines; full text on hover), attack and current HP, and status icons with counts (shield, stun, freeze).
- Units the viewer can develop right now get a green outline and a green "↑ T{n} · {cost}" button. Clicking it develops the unit.
- Tapped units are slightly rotated and dimmed.

**Light / dark mode** (`client/js/theme.js`). In a game the switch is a button in the top bar ("Dark mode" / "Light mode", next to New game); on the start screen and in the lobby it's a round button bottom right (`#theme-toggle` in `index.html`, hidden once the board is shown). It switches `data-theme` on `<html>`; the choice is kept in `localStorage` (`vaporize.theme`), default = the system setting. Colours come from the CSS variables in `base.css` (`:root` and `:root[data-theme="dark"]`); never hard-code a light colour in `board.css`, add a variable instead. The printed-board parts (class board, strip, mat) keep their own cream-on-class-colour palette in both modes.

**Colour semantics** (keep these exclusive):

| Meaning | Colour |
|---|---|
| Player identity | one fixed colour per seat (blue, coral, purple, teal) on card borders, pawns, plates, market buttons |
| Available, not yet used action | **green** outline (`--fill-success`) |
| Valid attack / effect target | red tint (`--bg-danger`) |
| Selected | accent blue outline |
| Tier 4 / VP goal | gold / warning tint |

Elements are shown as **icons** in a small circle of the element colour (`elementIcons` in `card.js`, `--el-<element>` variables; white icon), so they're easy to spot and still distinct from the player colours (which are card borders, pawns and plates): fire = flame (red), water = droplet (blue), wind = wind (green), lightning = bolt (yellow), shadow = moon (purple).

**Shared market** (left column). Whole cards (name, type, price, full text) stacked top → bottom: the top card is the leftmost slot (`+1`), the bottom card the rightmost (`−1`). The price badge keeps the printed cost and shows the slot modifier next to it (`5 (−1)`), while affordability uses the real price (that card is green at 4 inf). The deck pile sits above the cards and the removed pile below them (click it to see the cards that left the market; the same works for every private market); a refresh slides the cards down. Affordable cards get a green price badge, unaffordable ones are dimmed. The free refresh is a green button until used. The basic supply sits under the market: five small piles (element icon, count, price badge), click one to buy its next card.

**Private markets** (right column). One button per player, side by side, in seat colour; clicking one switches to that player's 3 cards (whole cards, same layout as the shared market). Your own market is shown by default and buyable; the others are view-only.

**Log** (right column, under the private markets): newest first, can be hidden.

**Player panel** (bottom):

- Layout (Jan picked variant B): your card row (deck | played this turn | discard) on its own at the top; below it the **player mat** (`.mat`, the class colour striped like the printed board) holding the board strip, any prompt panels, and a row with the available-actions chips as a vertical column on the left, the hand in the middle and the turn buttons on the right.
- Your card row, then **your board strip** (`boardStrip` in `classboard.js`, styled like the character board in the class colour): emblem + class + name + VP (click for the full board), **inf** (large; develop-only inf under it), the resource track with the current value marked (Monarch: tax groups as alternating shades, equal spacing, plus the end-of-turn tax; Mage: limit and hatched cells above it), the removal-cost track (used / next cost, removed-cards counter) and the elements played this turn. The strip uses the same two-row grid for every class (resource track across the top; removal track and played elements below), so it has the same size whatever the class.
- Available-actions chips (vertical column left of the hand) with a green outline (e.g. free refresh, Mage element swap, "N units can attack", affordable develops). Used ones turn grey and get a strikethrough.
- Hand as cards, always on one row, pure CSS (no JS): `.mat .hand` is a grid of 8 equal columns (at most a card's normal width), the same for every class (up to 8 cards, e.g. the Highroller). Each card fills its column, so cards never overlap and playing one never resizes the others (the cards to its right just close the gap). Played rows: one column per card (at most a card's width), narrowing when full; no overlap, no scrollbar. The 2-card minimum is shown as a reminder slot.
- Turn buttons next to the hand: **Undo** (take back the last card played), **Cancel** (take back the whole turn so far) and **End turn** (commits the turn; can't be undone).

**Interactions.**

- Clicking an own unit that can attack highlights valid targets: same tier or one higher, never lower. Clicking a target attacks.
- Dragging a hand card **up** and releasing it anywhere on the screen above the hand plays the card. While dragging, a translucent drop zone covers the whole viewport above the hand (green if the card can be played, grey/red if not). A single click doesn't play it.
- Dragging a hand card left or right moves it to the drop position and the other cards shift to make room (live, animated; e.g. dragging card 1 between 3 and 4 gives 2, 3, 1, 4, …). Hand order is cosmetic and client-side only (kept per game and seat in `sessionStorage`).
- **Pointing at** any card with the mouse (hand, market, played row, table, piles, prompt choices) for ~0.35 s shows it big in the middle of the screen with its whole text; moving to another card switches at once, moving off or clicking closes it (`client/js/board/zoom.js`). On touch screens a long press (~0.45 s) does the same and the click after it is swallowed. Card texts that don't fit their box first get a smaller font (down to about 80 %), then a "…" marker (`markClipped`). In card texts a line break in the locale ("\n") is a new line: "Choose one:" options are listed one per line ("• …"). Hovering the class name shows passives, prepare and invoke.
- **Character board** (`client/js/board/classboard.js`): clicking a class name (any player's plate, or your own in the panel) opens that class's board, styled like the printed "Character boards design" sheets (class colour and emblem, cream panels): primary elements, passives (with START/END OF TURN pills), prepare, invoke, the resource track (current value marked; Mage limit with hatched "card effects only" cells, Monarch tax groups; Robot heat cells cool → hot with the invoke value under each, price bands and the "above 7 → back to 0" arrow; Highroller dice faces with values, ±1 VP on 1 / 6, the die on the last result, rerolls track), the units table (spots, develop costs, VP per tier), the VP track (tens + ones, current value marked) and the removal-cost track (used and next cost). Class colour and emblem live in `THEMES` there. Texts come from `classes.json`, numbers from `player.board` and `tier_rules` in the view. The lobby and the host/join forms show the chosen class's passives, prepare and invoke under the class picker.
- **Double-clicking** a playable hand card plays it (same as dragging it up).
- **Hand order:** a "Sort hand" select above the turn buttons: *By type* (influence, spells, units; then cost; the default), *By cost*, *By element* (fire, water, wind, lightning, shadow, all five, none) or *My order*. The choice is kept in `localStorage` (`vaporize.handSort`). Sorted modes are applied on every render; dragging a card switches to *My order* from the current order, which is kept per game and seat in `sessionStorage`, newly drawn cards added on the right (by type).
- Prompts (targets, order of simultaneous effects, split damage) appear as an inline panel above the hand, not a blocking modal.
- Units are always picked **on the board**, never from a list: valid targets are red-tinted (`targetInfo` in `table.js`). `choose_unit`: click one. `split_damage`: click adds 1 damage, right-click takes 1 back ("−N" badges on the units), then Confirm (Reset clears). `choose_cards` with unit options (e.g. stun N units, swap 2 units): click to pick / unpick (picked = selected outline), then Confirm.

## Conventions

- Hand cards revealed by `reveal_for` are in `player.locked_cards` and can't be played this turn (`error.card_locked`).
- Format with `ruff format`, lint with `ruff`. Type-check with `mypy --strict` on `engine/`.
- Tests: `pytest`. Every effect primitive, condition and target selector has unit tests. Every card file is load-validated by a test.
- Keep the engine deterministic. Use only the state's RNG.
- Small commits with English messages in the imperative mood ("Add refresh_market effect").
- Keep code 3.10-compatible (no 3.11+-only syntax or stdlib features).
- When a rule is ambiguous, check `docs/RULES.md`. If it's still unclear, ask instead of guessing, then record the decision in `docs/DECISIONS.md`.

## Workflow for adding cards

1. Create `data/cards/<class>/<source>/<ID>_<name>.yaml`.
2. Add the name and text to `data/locales/en/cards.json`.
3. If the card needs a mechanic that doesn't exist yet, add the primitive or condition in `engine/` with tests first.
4. Run `pytest`. The data-validation test must pass.
