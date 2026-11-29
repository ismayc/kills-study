# Design

## Question

Is a "kill" (three straight defensive stops, a broadcast and coaching term
with no official stat) a measure of anything beyond a defense's stop rate?
Which defenses piled up the most, and what are the longest stop streaks on
record? From the backlog idea "kills, three defensive stops in a row"
(`../hub/ideas/historical-analysis-ideas.md`, added July 31, 2026).

## Decisions

Made by Chester Ismay on October 19, 2026, before any result was computed:

1. **Its own private repo**, one of three studies built on the shared
   PlayByPlayV3 layer. (Made public, with a hub card, on November 10, 2026.)
2. **Full history** the possession archive allows: NBA 2000-01 to 2024-25,
   WNBA 2009 to 2025, regular season.
3. **Every three stops is a kill**: six straight stops are two kills, five
   are one. Streaks carry across quarters and reset at the final buzzer (the
   backlog's suggested default).

Made while building (October 19, 2026), each for the reason given:

4. **Possessions from the pbpstats archive, points from V3.** The archive's
   possession rows hold no free-throw makes, so a possession's points are the
   scoring team's rises in the V3 running score inside its window, assigned to
   that team's possession (python/lib.py). Points are compared on whole
   seconds because the archive floors its clock; that took points capture from
   98.8-99.3% to at least 99.87% in every season.
5. **The archive's period-start possessions are trusted.** In
   playbyplay-study's live builds, period-start possessions name the wrong
   offense on 37% of their scoring rows; in the archive the listed defense
   scores on 0.5-1.2% of period-start scoring rows (NBA 2024-25, NBA 2000-01,
   WNBA 2009 checked), no worse than other possessions. The live-build seasons
   (NBA 2025-26, WNBA 2026) were left out of the first build for that reason.
6. **The game-level baseline is a random permutation, not p = S / n.** A
   first version plugged each game's stop rate into the independence model and
   found kills 1-4 standard deviations below expectation in every NBA season;
   that came from the plug-in, which puts three straight stops at p cubed
   instead of the exact S(S-1)(S-2) / (n(n-1)(n-2)). Both dynamic programs
   match brute-force enumeration in Python and R (`tests/`).

7. **NBA 2025-26 and WNBA 2026 added from corrected live builds** (Chester
   chose this on October 19, 2026, provided the builds were first checked
   against the archive). As stored, the live builds disagree with the archive
   two ways: about 1% more possessions, mostly empty 0:00 stubs at period
   ends, and the wrong offense on period-start possessions. Dropping
   possessions with no field-goal attempt, turnover, or free-throw attempt,
   and giving each period-start possession to the team of its first
   field-goal attempt or turnover, brings team kill rates on the four
   overlap seasons to a correlation of at least 0.995 with the archive's.
   `python/06_source_check.py` holds that check as a gate
   (`output/source_check.csv`).

8. **After an outside review (November 28, 2026).** The published
   streakiness test (streaks carry across periods, stops shuffled within the
   game) stays the primary definition, because it was fixed before counting.
   Two other definitions are reported beside it, since period-final
   possessions are stops far more often than others: drop each period's
   last possession, and reset streaks at each period. They change the sign
   of the z, not its size, so the write-up states the size and shows all
   three (`python/08_robustness.py`). A stratified baseline that shuffles
   stops only within position classes, and a model of whether kills predict
   winning beyond stop rate, were not built. R was rewritten to start from
   the raw files instead of a copy Python wrote, and every published table
   is now reconciled.

## Data checks

- Every archive OPPONENT abbreviation matched one of its game's two
  LeagueGameLog teams (0 unmatched in 6.2 million possessions).
- Possession points against every team-game's scored points
  (`output/validation.csv`): at least 99.87% captured per season, 93-99% of
  team-games exact; the rest are free throws outside any possession.
- The longest NBA streak (LAC holding NOK scoreless on 22 straight
  possessions, March 1, 2006, 7:45 of Q3 to 7:50 of Q4) was checked against
  the raw V3 rows: NOK sat on 59 points through that span.
