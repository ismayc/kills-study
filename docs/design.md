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
   98.8-99.3% to at least 99.87% in every archive season.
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
  (`output/validation.csv`): at least 99.87% captured per archive season,
  93-99% of team-games exact; the live seasons NBA 2025-26 and WNBA 2026
  capture at least 99.85% (rounded down), with 91.2% and 90.6% of team-games
  exact (rounded down). The rest are free throws outside any possession.
- The longest NBA streak (LAC holding NOK scoreless on 22 straight
  possessions, March 1, 2006, 7:45 of Q3 to 7:50 of Q4) was checked against
  the raw V3 rows: NOK sat on 59 points through that span.

## Second review fixes (December 25, 2026)

An outside review and a verifier raised four points. Each was checked
against the committed tables before any edit.

- **Newest-season z uncertainty (method).** The story and README said a
  newest-season streakiness z "carries about that much builder uncertainty,"
  taken from the overlap-season z shifts. The overlap seasons compare the two
  builders on the same games; they do not check the newest seasons' period
  ends, and period-end handling moves z the most (`output/sensitivity.csv`:
  NBA z -1.85 published against +4.56 with each period's last possession
  dropped). The wording now says builder differences alone move a season's z
  by that much and that the newest seasons may carry more. The reviewer's
  per-season period-end figures (stop rate and count of period-final
  possessions in NBA 2025-26 and WNBA 2026 against the archive seasons) are
  not in a committed table, so the page does not quote them; adding a
  per-season period-position table, or checking the live period-end rows
  against V3, is left open.
- **Heaves are not identified (overclaim).** The study never classifies
  heaves or two-for-one shots; `python/08_robustness.py` tags only a
  possession's place in its period, and `output/heave_effect.csv` measures
  each period's last possession. "Often a heave" and "often a quick
  two-for-one shot" are now stated as possible, unverified explanations, and
  the README paragraph and both Limits sections name the measured quantity,
  each period's last possession. The table name `heave_effect` is kept.
- **1.37% ceiling (nit).** The largest league-level excess share is
  1.3737% (WNBA, streaks reset at each period). "1.37% or less" rounded a
  ceiling down; the story and the generator (`python/05_report.py`) now round
  it up, to 1.38%, and the story binding is a rounded-up expression.
- **Stale data-check figures (nit).** Decision 4 and the data checks gave
  99.87% captured and 93-99% exact for every season; those hold for the
  archive seasons only. Both now say so, and the data checks give the live
  seasons' figures from `output/validation.csv`.

### Second review fixes, round 2

A checker of the fix above found one copy of the old newest-season z claim
left in the `python/06_source_check.py` docstring. It now matches the story
and README: builder differences alone move a season's z by about +0.5 to
+1.2 (`output/source_check.csv`, corrected rows), and the newest seasons may
carry more. No output, story, or page changed.
