# Decisions

Rule interpretations and technical choices that aren't spelled out in `docs/RULES.md`. Confirm or overturn them here.

## Rules (to confirm)

1. **"Played this turn" and the card itself.** `played_this_turn` counts the card being played unless the condition says `other: true` (card text "other ... cards"). Cards played later never count.
2. **"In your discard pile" during a turn** counts `discard + in_play`, including the card currently resolving.
3. **Mid-turn reshuffle.** If a draw effect empties the deck mid-turn, only the `discard` pile is reshuffled. Cards played this turn (`in_play`) stay out until clean up.
4. **Units count as played cards** for the 2-card minimum and for "played this turn" conditions, even though they go to the board instead of `in_play`.
5. **Resource caps.** Passives and prepare cap at the class `limit` (Mage: 4). Card effects cap at `hard_max` (Mage: 7). A gain never lowers a value that is already above the cap.

6. **Undo and hidden information.** Undo and Cancel can't go back past an action that revealed hidden information (drawing a card, reshuffling, and later scouting or revealing market cards). That action becomes the new checkpoint.
7. **Cancel keeps start-of-turn effects.** Cancel returns to the state right after start of turn (e.g. the Mage's +3 mana stays).
8. **Other players see plays immediately.** Cards played and then undone are visible to everyone (they're in the log). If uncommitted plays should stay hidden until End turn, the server can send opponents the last committed state instead.

9. **"[invoke] for X"** succeeds when the invoke value is **at least** X (card 010: Mage spends 3 mana, +1 spell bonus = 4).
10. **Split "limited to a single row"** (card 009) means all damage goes to units on **one tier**, of any players.
11. **Heal with a cap** (card 011: "can't have more than 6 HP after this card resolves") stops healing at 6 but never lowers a unit that already has more.
12. **Prepare (Mage)**: "refresh 1 spent mana" is implemented as +1 mana up to the limit of 4.
13. **Positive effects are optional.** Damage, healing and drawing a scouted card can be skipped (`allow_skip`). Invoke can't be skipped, but you may spend 0.
14. **Scout with a short deck** looks only at the cards left. It shuffles the discard pile only if the deck is completely empty.
15. **Invoke happens once per card.** Every `{invoke: N}` on the same card reuses the value. The spell bonus applies to spells only, not units.
16. **Tokens develop and score.** A summoned token is a unit, so it can develop (taking a normal spot) and scores VP by its tier like any other unit.
17. **Develop cost comes from the unit owner's class board** (the `develop_cost` of the target tier).
18. **What can be removed.** A card in your hand, played this turn or in the discard pile. Never from the deck. Hand removal can't take you below 2 cards in hand.
19. **Removing a played card keeps its effects.** Inf it gave stays, and its elements still count as played this turn.
20. **"Next spell" bonuses (032)** are used up by the next spell played, even if it doesn't invoke. The fire check uses printed elements.
21. **"Prepare ×N, can exceed your mana limit" (033, 034)** goes up to the Mage's hard maximum of 7. 031's prepare ×2 respects the limit of 4.
22. **Unique elements (031, 035, 043)** count elements on cards played this turn. A card with all elements counts as all five. 031 and 035 count only *other* cards; 043 counts all.
23. **036 option 1** can hit any unit on any tier. **Option 2** splits damage among units of any player on tiers where you have at least one unit, and may span several such tiers.
24. **037 "rows"** are tiers. Tokens count.
25. **038** plays a spell from the discard pile: it moves to "played this turn", counts as played (elements, "next spell" bonuses) and resolves fully. 038 can't pick itself.
26. **039** "deal 1 damage" may hit any unit on any tier, or nothing. Once the card is drawn, the play can't be cancelled.
27. **040** hits every unit on the chosen tier, your own included. Value = invoke + other fire cards played this turn.
28. **041**: the next spell resolves twice and invokes once (mana is spent once). +1 VP per unit (any owner) destroyed by that spell.
29. **042**: your units on the board get +invoke attack until the end of your turn. +1 VP per enemy unit destroyed by your units' attacks this turn.
30. **043** health = invoke + 1. Units don't get the spell bonus.
31. **044** "non-primary" means the card has at least one element outside your class's primary elements (Mage: fire, water). After every card you play while 044 is on the board, it checks whether at least 4 such cards were played this turn. The first time that's true, you gain 2 inf. It doesn't fire again that turn (Jan's ruling).
32. **045** adds +1 to your spells' invoke values while it's on the board. Several copies stack.
33. **Attacks** follow the rulebook: same tier or one higher, enemy units only, attacker taps, damage = attack, no strike back.
34. **Refreshed-out market cards** go to the market's face-up removed pile, which sits on the left next to the deck. They don't go straight back into the deck: the removed pile is shuffled into a new deck only when the deck runs out (rulebook).
35. **Mage element swap** (Jan's ruling): free, once per turn, chosen when playing a card. A two-element card can't end up with the same element twice. All-element cards can't change, and "all" can't be chosen. A card with no element can't change either. The swap lasts while the card is in play (units keep it while on the board) and resets when the card goes to the discard pile.
36. **Basic supply (701–712)** is a separate face-up pile, buyable at any time for its printed cost (3). It's never part of the 6-card shared market and can't be refreshed. When it's empty, it's empty.
37. **713** counts cards with at least one of your class's primary elements (Mage: fire, water) played this turn, including element swaps.
38. **714** "any unit" means allies and enemies on any tier, and it can be skipped.
39. **715** only moves a card played this turn that's still in the "played" zone (units on the board can't be moved). The moved card's effects stay, and it still counts as played this turn.
40. **716** is a mandatory cost: the card can't be played without one of your units to damage. A shield on that unit still absorbs the hit.
41. **717 / 720** are influence cards, so their invoke gets no spell bonus. "(max. 4)" caps the inf, not the mana you can spend.
42. **719** counts every prepare triggered this turn, including start-of-turn prepares and this card's own.
43. **720**'s optional discard respects the 2-card minimum, so a card can only be discarded if you'd still have 2 or more.
44. **721**'s shield goes on one of your own units, and can be skipped.
45. **722** counts different tiers with at least one of your units (tokens count as tier 1). Prepares respect the mana limit.
46. **723**: "in your discard pile" includes cards played this turn and 723 itself. With 4+ lightning there, no damage and no unit needed. Otherwise the 3 damage to your unit is mandatory.
47. **724**'s refund = the develop cost of the tier the unit leaves (T2→T1: 3, T3→T2: 4, T4→T3: 5, from the owner's class). Degrading needs a free spot below. Units on tier 1 and undeveloped tokens can't degrade.
48. **725** hits any unit on any tier. +2 inf only if that damage destroys it.
49. **726**: buying it by losing 3 VP needs at least 3 VP. It's a flat 3 VP, with no market price modifier.
50. **727** counts enemy units destroyed by you this turn (attacks and card effects).
51. **728**: discarded scouted cards go to your discard pile, and the rest stay on top in the same order. Once you've seen them, the play can't be cancelled.
52. **729**'s free develop still needs a free spot and a unit that isn't frozen.
53. **730** counts other cards played this turn with fire **or** water (a card with both counts once). Prepare respects the limit.
54. **731** is discarded at the very start of your end of turn (before scoring), only if you tick it in the end-turn panel.
55. **734** puts the chosen market card on the shared removed pile, and a new card is revealed into that same spot.
56. **736** lets you look at each other player's hand and pick an influence card. Players with no influence card are skipped. The opponents' 2-card minimum doesn't apply (it isn't their own action).
57. **737**: "your market" = your private market. The refreshes are free and you pick 0–3.
58. **740 / 753**: "other" cards leave the card itself out. 753's chosen cards are shuffled into the deck, and the whole deck is reshuffled.
59. **742**: both bonuses are optional. "Every market" = the shared market and every player's private market, once each, for free.
60. **743** may develop the same unit twice (T1→T3).
61. **744** picks one unit of each other player (tiers 1–3). With 3 other fire cards, the damage is invoke + 3.
62. **746** swaps the tier spots of 2 of your units (tokens that haven't developed can't be swapped). With 2 other shadow cards, you also swap 2 units of every other player and deal 1 damage to each of them.
63. **748**: the 2 revealed wind cards stay in your hand but are locked for the rest of the turn.
64. **749**: after drawing 1, you choose to discard all the others or put them back on top in any order.
65. **751** and **754** give extra attacks for this turn only. 751 targets one of your units.
66. **755**: the second unit must be different from the first. One invoke sets both values.
67. **756** stuns up to [invoke] different enemy units (one token each).
68. **757**: the discount = prepares triggered this turn at the moment you develop. It's used up by your next develop action.
69. **758** counts any unit you kill (by attacks or card effects) while 758 is in your discard pile or played this turn.
70. **759**: "2 wind cards" counts this turn's wind cards. 759 is fire, so it doesn't count itself.
71. **760** "once for each enemy" = degrade players − 1 times (3 with 4 players), as Jan ruled. You choose any unit each time, and the same unit may be degraded again.
72. **761** can boost any unit, but only your own units attack on your turn. The VP comes when that unit's attack kills a unit this turn.
73. **762**: the returned unit goes back to its owner's hand without damage or tokens. Then a different random card from that hand is discarded (random, so it can't be undone).
74. **763** ignores shields (it kills, it doesn't deal damage). It's optional per opponent, and tokens count as cost 0.
75. **764**: other players draw right away, so their hands can go above 7.
76. **765** may shield any units (yours or enemies'), up to [invoke], max. 2.
77. **766**: the water count includes 766 itself (the discard pile includes cards played this turn).
78. **767**: each hit is a separate damage instance, so you choose a target each time and a shield absorbs one hit.
79. **769** copies the market card's effects as if you'd played it. Spells get the spell invoke bonus, but it doesn't count as a card you played (no element, no "played this turn"). Then that card goes to the removed pile.
80. **770**: invoke/2 rounded up, + 1. Paying 3 inf is optional and must be affordable.
81. **771**: "harmed" = actually lost HP (a shielded hit doesn't count).
82. **772** kills every unit on the chosen tier, yours too.
83. **773** gains the killed unit's current HP and VP = its tier − 1 (a tier 1 unit gives 0).
84. **774**: the 10 cards are discard + played this turn. Units on the board don't count.
85. **778**: the attacker takes 1 damage on every attack against 778, even if 778 dies.
86. **781**: "any tier" means any tier, lower ones too, this turn.
87. **782**: unit EOT abilities happen before the Mage's EOT mana loss, so 782 can invoke with the turn's mana. The prompt happens when you end the turn, and you can cancel back.
88. **786** caps every single hit (attack or effect) at 2 damage.
89. **787** damages the other units on the tier it enters, not itself. It fires whenever it's developed (action or card effect).
90. **788**'s stun is added after each attack, if the target survives.
91. **789** prepares once per invoke, before you choose how much mana to spend.
92. **791**: its owner gains the VP every time it takes damage and survives, even on another player's turn.
93. **793** shuffles the most recent shadow card from your discard pile into your deck automatically (the owner may not be the active player, so there's no prompt).
94. **795** is always shuffled back into your deck when it dies (automatic, no prompt).
95. **797 / 786**: damage reduction applies first, then the per-hit cap. A hit reduced to 0 does nothing.
96. **798**: an enemy attacking any of your units takes 1 damage per 798 you have. It stacks with 778's own thorns.
97. **799**: it enters on tier 1 first (needs a free tier 1 spot), then may move to tier 3 if there's a free spot there.
98. **801**'s taunt covers attacks and enemy card effects that choose a unit, not "all units on a tier" effects.
99. **802** counts elements that appear on at least 2 *other* cards played this turn (each card counts an element once).
100. **803**: its attack hits every unit on the target's tier, your own included, except 803 itself (Jan, Dec 2026). With 4+ water in your discard pile, they're all frozen.
101. **804** affects influence cards played *after* it this turn.
102. **807** counts 807 itself (it's fire and wind and in "played this turn"). Each point is a separate 1-damage / 1-HP choice.
103. **810**: VP can't go below 0.

### Monarch (board from "Character boards design", cards 101–112, 131–145)

104. **Gold** starts at 0 (the board doesn't say; Mage mana and Robot heat start at 0) and can't go above 20 (the end of the gold track). Gains past 20 are lost.
105. **Tax** = 1 gold per full 4 gold you have at the end of your turn (0–3: none, 4–7: 1, … 20: 5). It's paid after your units' end-of-turn abilities and after 133 turns inf into gold ("before tax"), then units score VP.
106. **+1 HP** applies to every Monarch unit that enters play (also with invoke-based HP, e.g. 112 and 141).
107. **Attack without tier restrictions**: once per turn, any one of your units may attack an enemy on any tier (taunt still applies). It's only used up when an attack actually needs it (a normal-range attack doesn't use it).
108. **Invoke** asks how much gold to spend, at most 10 (and at most what you have). The Monarch has no spell bonus.
109. **111** "same tier as any of your units or 1 tier above it": any unit (yours too) on a tier where you have a unit, or the tier above one of those. With no units of your own there's no target.
110. **112**: HP = invoke − 1, +1 from the board, and **at least 1 in total** (Jan: 0 gold → 1 HP, 2 gold → 2 HP). Cards can set `min_health`, applied after every bonus.
111. **131 / 136** "played 2 water / wind cards" counts other cards played earlier this turn (not the card itself).
112. **132**: develop-only inf is spent before normal inf when you develop (action or develop effect), can't buy, refresh or remove, and is lost at the end of the turn.
113. **133**: all normal inf left at the end of the turn becomes gold (up to 20), before tax. Develop-only inf doesn't convert.
114. **134**: you pick the invoke value (0 to min(gold, 8)) and no gold is spent.
115. **137** triggers on every buy by another player: shared, private, basic, and VP-cost buys.
116. **138** counts only the gold on your track (not gold kept on 143).
117. **139**: each 1 gold = one 1-damage hit on an enemy unit you pick (any tier); you can switch targets and stop any time. +1 inf (once) if at least one unit died to it.
118. **140** counts all your units in play, tokens included.
119. **141** "this unit's row" = every unit on 141's tier, all players' units included (Jan: P1 has 1 unit on T1, P2 has 2, my 141 is there too → 4 gold).
120. **142**: when it attacks, before damage, you choose 0, 1 or 2 times to pay 2 gold for +2 attack each (this turn). The attack can still be cancelled at that question.
121. **143**: during your turn you can move any gold between your track and the unit, any number of times (undoable). At the end of your turn (after tax) the gold on it doubles. Taking gold back can't put you over 20. All of it is lost when the unit leaves the board (dies or returns to the hand).
122. **144**: +1 VP for every gold paid as tax (0 tax = 0 VP; 135 means no tax and no VP).
123. **145**: may be developed paying gold instead of inf, same cost (discounts apply); the UI shows a second, gold "↑" button.
124. **Dev games**: each seat picks its class on the start screen. Classes may repeat in dev mode (the online lobby will enforce one of each).

### Card list update (sheet of 3 Dec 2026)

Cards were synced with "Vaporize - cards list" (edits up to 2 Dec). These replace the older decisions 23 (036 option 1), 26, 29, 30, 48, 61, 65, 70, 80, 85 and 111–123 where they disagree. Wording-only changes were not copied. 812–870 (new shared cards) and the Robot / Highroller cards aren't in the game yet.

125. **036** option 1 is now invoke damage (no +1). **039** is all five elements and no longer gives 1 inf. **042** gives invoke − 1 attack.
126. **043** (lightning unit, 5, 1 / invoke + 2): your *other* units get +2 attack while it's on the board (an aura; it stops when it leaves). The attack shown on units includes it.
127. **725**: 3 inf, 1 damage, +1 inf if that kills. **732**: 2 inf (no invoke). **744**: invoke damage; +2 with 2 other fire cards. **751**: +1 attack and one extra attack. **752** spares your own units. **759** is fire + wind, so it now counts itself for "2 wind cards". **764** costs 8. **770**: invoke damage to all units. **778**: 2 damage to each attacker. **779**: attack 1 (prepare ×2 still happens before its HP is set). **790**: HP invoke + 4.
128. **131** "any enemy unit has been killed this turn": any other player's unit died during the current turn, whoever killed it (also by thorns or during an opponent's effects).
129. **132** develops your unit with the most current HP for free (cost 4 card). On a tie you choose. If that unit can't develop (frozen, tier 4, no free spot) nothing happens: it doesn't fall back to the next unit. *(Assumed free; to confirm.)*
130. **133** gives 4 inf. **135**: 3 inf, or 5 if one of your units has at least 8 HP right now (no more "no tax").
131. **137**: +1 gold whenever another player's unit dies, any cause. Your own units dying don't count.
132. **138**: 1 VP + 1 per unit your cards and units destroyed this turn (any owner, also by attacks).
133. **139** is fire + wind, cost 5: +1 inf per unit killed by it.
134. **140**: your next invoke this turn (any card: spell, unit or influence) doesn't spend gold. You still choose 0 … min(gold, 10). It's used up by that invoke.
135. **142**: pay 1 gold for +1 attack, up to 2 times. Cost 3, HP 3.
136. **143** (cost 7, HP invoke, +1 Monarch): its attack is always its current HP, plus this turn's bonuses. Off the board it shows "X". The old "keep gold on it" ability is gone; the engine keeps it as an unused modifier.
137. **144**: cost 10, HP 7. **145** (water, cost 8, 3 / invoke + 2): when played, if its HP after the Monarch +1 is 10 or more, it gets a shield. The old "develop with gold" ability is gone (unused modifier).

### Robot (board from "Character boards design", cards 201–212, 231–245)

138. **Heat** goes 0–7 and starts at 0. Any gain that would pass 7 (also +2 from 6) sets it to 0 instead: that is a "reset" (Jan: 244 triggers on every reset). Losing heat stops at 0. "Reach 7" (245) means heat becomes exactly 7 from below, also by "set to 7" (238).
139. **Invoke** has no question: the value comes from the heat you have before it (0 → 0, 1–2 → 1, 3–5 → 2, 6 → 3, 7 → 4), then you gain 1 heat (which may reset to 0 or reach 7). The Robot has no spell bonus; "next spell +N" cards and `spell_invoke_bonus` units still add.
140. **Prices** (Jan): at 0–1 heat every card you buy costs 1 inf less, at 6–7 heat 1 more: shared market, your private market and the basic supply. VP costs (726) don't change. The badge shows the printed cost with the total change, e.g. "5 (+2)" (slot +1, heat +1).
141. **First development each turn** costs 1 inf less (also a develop from a card effect; a free develop still counts as the first).
142. **Prepare** asks "gain 1 heat or lose 1 heat" every time, also from cards and start-of-turn abilities (e.g. SHR-775). Start-of-turn questions are asked while the previous player's end of turn is being replayed; the previous player can't cancel them.
143. **208** "same tier as any of your units" = a unit (any player's) on a tier where you have a unit. **211**: invoke happens for its HP first (+1 heat), then "when played: gain 1 heat".
144. **232**: until the end of the turn your prices use 0 heat (−1), whatever your heat does. **233**: inf = min(heat, 5), then heat 0 (not a reset). **234**: the killed unit's printed cost / 2, rounded up, at least 1 (tokens and 0-cost units give 1).
145. **235** checks your heat before invoking. **236** gives HP (no cap) and +2 attack this turn to the units you have when it's played. **237**: the first hit is free (then lose 1 heat); you then choose 0–3 more hits (each costs 1 heat, at most the heat you have) and pick a tier for each.
146. **238**: heat is set to 7 (so 245 explodes), you draw 2, then every heat change is ignored until your end of turn (invoke's +1, prepare, losses, resets).
147. **239**: −1 damage per hit while its owner has 0–1 heat (after shields, before 786-style caps). **240** checks at your end of turn whether every spot of its row is taken (tier 4 = the shared row).
148. **241** (Jan): whenever another of your units dies, if its spot is on a higher tier than 241 (at most tier 3), you're asked whether to move 241 into that exact spot, even on another player's turn (the game waits for your answer). Same tier or lower: no question.
149. **242**: HP 8 − heat when played; it loses nothing at 0 heat (Jan). Heat is at most 7, so it always keeps at least 1 HP. **243** (Jan): a second choice when you control at least 2 units with a non-primary element (243 itself counts, being all elements); the same option may be picked twice. "Move it to tier 2" does nothing if tier 2 is full.
150. **245**: attack = your current heat (its fixed attack is ignored; this turn's bonuses add). On reaching 7: it dies first, then you split 7 damage among every unit on the tier it stood on (any player's, yours too); +1 VP per unit that damage kills (not counting 245).

### Highroller (board from "Character boards design", cards 301–312, 331–345)

151. **Invoke** rolls a d6 from the game's RNG. After each roll you may spend a reroll (while you have any) and roll again; only the final result counts (VP, repeat bonus, "depending on the result"). A roll is like drawing a card (Jan): it can't be undone and the card can't be cancelled after it.
152. **Value** by face: 1 → 0, 2–3 → 1, 4 → 2, 5 → 3, 6 → 4, +1 if the final result equals your previous final result (any of your invokes, also from an earlier turn), plus the usual invoke bonuses. A final 1 gains 1 VP, a final 6 loses 1 VP (never below 0). The die then stays on that face (`last_roll`), visible to everyone.
153. **Hand of 8** (Jan): at your end of turn, if you still have 3+ cards in hand when you draw back up, you draw up to 8.
154. **Rerolls** are the class resource: 0–5, prepare gains 1, kept between rounds.
155. **307 / 339** read the die result (307: 4–6) or the value (339: 0–5; a value above 5, e.g. 4 + repeat bonus + 1, counts as 5). **310**: before your next invoke's value is set (after rerolls), choose a result up to 2 away (1–6).
156. **312**: when an invoke would make you lose VP (a final 6), you're asked whether to kill a 312 instead. 312 can protect itself while its own HP is being invoked.
157. **331**: "lose 1 VP" is the price of the second option: you can't pick it with 0 VP. **332**: +1 per element that appears on at least 2 other cards played this turn. **333** (Jan): roll, then choose to roll again or stop, at most 3; a 1 at any point ends it with exactly 1 inf. **341**: always two invokes, inf = |value 1 − value 2|, max. 4.
158. **334** reveals the card (it can still be played). **335** counts every other card played this turn. **336**: attack = last final result − 1 (0 before any roll). **337**: the counts include 337 itself (wind and lightning); one invoke for all the damage.
159. **338**: while it's on your board you can't play a 5th card in a turn (cards played earlier that turn count). **340** (Jan): you see the whole deck, draw up to 3 cards that have any of your non-primary elements, then the deck is shuffled.
160. **342** checks your hand at your end of turn (before drawing). **344**: 10 inf that only buys cards this turn, spent before normal inf; it's lost at the end of the turn. **345**: the first VP loss in any turn (yours or an opponent's, also from buying with VP or 810) gives it 2 HP.

### Card list update (sheet of 7 Dec 2026)

Cards were synced with "Vaporize - cards list (2)" (edits up to 6 Dec). Wording-only changes were not copied. Where they disagree, these replace decisions 145 (236), 149 (242, 243), 150 (245 attack), 159 (340) and 160 (342).

161. **Shared cards were renumbered** by the sheet: old 713–799 are now 720–806 (+7), old 801–811 are now 807–817 (+6), so the shared market is 720–817 with no gap. Card numbers in the decisions above this section use the **old** numbers (e.g. "803" there is SHR-809 now). Market statistics recorded before this update use the old ids too.
162. **Basic supply** (Jan): 700–719 replace 701–712: five piles of four "Gain 2 inf" cards (cost 3), one per element (fire, water, wind, lightning, shadow). You choose the pile when buying (`Buy(market="basic", slot=pile)`). Each pile shows its count and price; an empty pile can't be bought.
163. **756**: after drawing 1 of the 4 scouted cards you either discard the other 3 or leave them on top of your deck in the same order (no reordering any more).
164. **783** "give another fire unit 1 HP": one of **your** other units with a fire element (printed or swapped), optional. **790** doubles only its attack damage (not effects) against units with water or wind; shields still stop the whole hit. **797**: whenever you develop any of your units (by the action or an effect, 797 itself included), that unit gains 1 HP; other players' developments don't count.
165. **043**: when played, your other units that have any of your primary elements get +2 attack until the end of the turn (units entering later don't). **040**: +1 damage per other card played this turn with a non-primary element. **042**: +[invoke] attack (the Mage spell bonus counts).
166. **144**: 1 VP per 2 gold paid as tax, rounded down per tax payment (3 tax = 1 VP).
167. **236**: every unit of yours gets 1 HP and +1 attack this turn, then the units with a lightning or fire element get another 1 HP and +1 attack. **237**: 2 damage per hit (first hit free, up to 3 more at 1 heat each).
168. **242** (no more "loses HP per heat"): whenever **you** buy a card (any market or the basic supply) that has an element other than lightning and fire, 242 gains 1 HP. Element-less cards don't count.
169. **243** (Jan): choose one of 3 HP / +3 attack this turn / +3 heat; if you control **another** unit with a non-primary element (243 itself doesn't count), choose two **different** options.
170. **245**: attack = the Robot invoke chart value at your current heat (0, 1, 1, 2, 2, 2, 3, 4), without the +1 heat or card bonuses; this turn's attack bonuses add.
171. **337**: [invoke] + 1 damage per hit, still one invoke for all hits. **340**: draw up to 3 cards with a non-primary element from your discard pile; cards played this turn aren't in the discard pile yet, so they can't be taken. Nothing is shuffled. **342**: at your end of turn you choose which card to reveal (cost 8+), or reveal nothing.

### Feedback round (8 Dec 2026)

172. **Market buys** (Jan): when a card leaves a market (bought, or discarded / resolved by a card effect), the cards above it slide one spot down and the new card is revealed in the top spot (shared: the "+1" slot), on the shared and private markets alike. Cards below the gap don't move.
173. **Start / end of turn abilities** of a unit that an earlier ability killed in the same step (e.g. a start-of-turn prepare takes the Robot to 7 heat and 245 explodes) don't happen. The same check applies to every "whenever …" unit trigger.
174. **Statistics database** (Jan: per appearance and per buy, shared and private): already recorded by `server/stats.py` (`market_events`: `revealed`, `bought`, `bought_vp`, `left`); see `docs/STATS.md` for buy-rate queries.

### Polish (11 Dec 2026)

175. **Polish translation** (Jan): the whole game (cards, character boards, keywords, interface, log, questions, errors), with every mechanic in Polish (glossary in `CLAUDE.md`, Internationalisation). The language is picked from a list of all available languages (more may come), remembered in the browser; default = the browser's language if the game has it.
176. **Unit cards** (Jan): back to the plain card look (the "stained glass" design D was tried and removed); element circles stay.

## Technical

1. **Engine models are stdlib dataclasses, not Pydantic.** This keeps `engine/` dependency-free and pure. Validation happens in `engine/loader.py`. Pydantic is used for HTTP/WebSocket schemas in `server/`.
2. **Temporary dev API.** `server/dev_service.py` exposes hot-seat games over plain HTTP (`/api/dev/games/...`). It will be replaced by lobby rooms + WebSockets.
3. **Locale namespaces** match file names: `ui`, `cards`, `classes`, `keywords`, `log`, `error`, `prompt`. A key is `<namespace>.<path>`, e.g. `ui.panel.end_turn`, `cards.MAG-S001.name`, `log.card_played`, `prompt.invoke`.
4. **Icons are inline SVG** (`client/js/icons.js`), so there's no external icon font or CDN.
5. **Test-only cards.** Engine tests that need special effects define cards with `catalog_with()` in `tests/helpers.py` instead of depending on real card data.
6. **Hand order is client-side.** Reordering cards by drag and drop (move and shift, not swap) doesn't go through the server. The order is stored per game and seat in `sessionStorage`. If it ever needs to sync across devices, add a `reorder_hand` action.
7. **Playing by drag.** A card is played by dragging it up out of the hand. Clicking no longer plays, to avoid accidental plays.
8. **Card names.** The card table has no names yet. Names are `MAG 009 · Spell` (number + type) until real names arrive (add a Name column).
9. **IDs use the printed card number.** "New card #" is unique across the whole game, so IDs are `<CLASS>-<SOURCE><NNN>` (e.g. `MAG-S001`, `MAG-P031`).
10. **One way to remove cards.** Removal happens only through the overlay, opened from the "Remove a card" chip. The inline trash buttons on hand cards and in the sidebar are gone.
11. **Seated table layout.** Jan approved the table sketch without answering the open layout questions, so these defaults apply until he says otherwise: the log sits under the private markets (can be hidden), the thin VP track stays at the top, and the shared market runs top → bottom (top = `+1` slot, bottom = `−1` slot, refresh slides cards down). With 3 players both opponents sit at the top (seat directions 240° and 300°, which avoid the diagonal overlaps of 210°/330°). Discard and removed piles open in an overlay when clicked; this replaces the old sidebar lists.
12. **Polling until WebSockets.** Two browser windows on the same dev game didn't see each other's moves (and a window kept a stale "not your turn" view). Dev games now have a version counter that every window polls once a second. It goes away when rooms move to WebSockets.
13. **Market statistics for games played by people.** Games started from the browser are recorded, hot-seat dev games included (Jan: records can always be deleted). Automated tests and simulated games never write to the real database (`tests/conftest.py` turns recording off). Each game gets its own id (`games.id`), separate from the reusable 6-character code. The basic supply isn't tracked. Turso is used through its HTTP API so the server needs no extra dependency.
14. **Online lobby over HTTP polling.** Rooms use the same polling as dev games instead of WebSockets: it already works on Northflank and keeps the server simple. Each player has a private token (in `sessionStorage`, per tab) that fixes their seat; the server ignores any seat sent by the client. Seats follow join order, classes may repeat for now, and the host leaving the lobby closes the room.
15. **Questions for other players.** A prompt says who answers (`Prompt.seat`). The engine still pauses the whole action (the replay model doesn't change): e.g. an attack that kills a Robot unit waits until the Robot player answers 241's question. Start-of-turn questions are part of the previous player's end-turn replay.
