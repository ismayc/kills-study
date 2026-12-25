# Is a "kill" anything more than a good stop rate?

Coaches and broadcasters call three defensive stops in a row a "kill," but
no league keeps it as a stat. This study counts every kill in 31,197 NBA
games from 2000-01 to 2025-26 and 3,880 WNBA games from 2009 to 2026,
6,543,543 possessions in all, and asks whether a kill measures anything a
defense's stop rate does not. The short answer: very little. Kill rate
follows stop rate almost exactly, and the best kill defenses are the best
stop defenses. Across a whole league, the order of stops moves the kill
total by 1.38% or less under each of the three definitions tried.
The counting does leave a record book worth keeping.

<div class="tiles">
<div class="tile"><div class="label">Explained by stop rate</div>
<div class="value">90%</div>
<div class="sub">Share of the variation in NBA team-season kill rates that stop rate alone accounts for (86% in the WNBA). Resampling whole seasons, the 95% intervals are 88% to 91% and 83% to 89%.</div></div>
<div class="tile"><div class="label">Streakiness</div>
<div class="value">-0.16%</div>
<div class="sub">NBA kills against each game's own stops in random order: 661 fewer than expected (95% interval 1,360 fewer to 38 more), z -1.85 (WNBA +0.20%, z +0.83). The sign depends on how period ends are handled; the size stays small.</div></div>
<div class="tile"><div class="label">Best kill rate</div>
<div class="value">8.60</div>
<div class="sub">Kills per 100 opponent possessions, 2019-20 Milwaukee, also the NBA's best stop rate in the study (54.6%). Resampling its games gives 8.07 to 9.13, which covers the next nine kill rates.</div></div>
<div class="tile"><div class="label">Longest stop streak</div>
<div class="value">22</div>
<div class="sub">Straight scoreless opponent possessions, reached twice: LAC against NOK in 2006 and CLE against MIL in 2009.</div></div>
</div>

<div class="eyebrow beat">The question</div>

## Counting a stat that nobody keeps

A stop is an opponent possession that scores no points. Possessions come
from a public archive of NBA and WNBA play-by-play that is already split
into possessions (built with the open-source pbpstats library), so an
offensive rebound continues a possession rather than starting a new one,
and points come from the league's
play-by-play score timeline. Every three straight stops is a kill: six in a
row are two kills, and five are one. A streak carries across quarters and
ends at the final buzzer. These rules were set on October 19, 2026, before
anything was counted, so the results could not shape the definition.

{{svg:dg_kill_rules|A real stretch of Houston's defense against Portland on November 22, 2024, one cell per Portland possession. Six straight stops that straddle the break between the third and fourth quarters make two kills, because the count carries over (a reset would leave one). The next five straight stops make one kill, and the last two start nothing.}}

That archive stops at NBA 2024-25 and WNBA 2025. The two newest seasons come
from a second possession builder, corrected two ways and checked against
the archive on four seasons both sources cover (the last section below).
Possession points capture at least 99.85% of every season's points; the rest
are free throws that belong to no possession. Every table was computed in
Python and again in R, each starting from the raw possession files, and the
two agree on every cell (bootstrap interval ends within a stated
tolerance).

<div class="eyebrow beat">Kills and stops</div>

## A kill rate is a stop rate in different units

Across team-seasons, the correlation between stop rate and kill rate is
0.948 in the NBA and 0.929 in the WNBA, so stop rate alone explains 90% and
86% of the variation in kill rate. The WNBA's higher kill rate (7.93 per 100
opponent possessions, against 6.87 in the NBA) comes with a higher stop rate
(52.5% against 49.6%). Resampling whole seasons, the correlation's 95%
interval is 0.938 to 0.955 in the NBA and 0.910 to 0.944 in the WNBA.

What stop rate leaves unexplained is about what the order of stops alone
would produce. After a straight-line fit on stop rate, the variance left in
team kill rates is 0.0294 in the NBA and 0.0800 in the WNBA; the average
variance a team-season's kill rate gets from the random order of its own
stops is 0.0282 and 0.0815.

{{fig:fig1_kill_vs_stop_py|Kill rate against stop rate for every team-season, with each league's highest and lowest kill rate named. The points hug the dotted line that independent possessions would give, and the WNBA sits further up the same line because its defenses stop more possessions. The two best kill rates sit on the line. The two lowest fall below it: 2023-24 Washington and 2014 Tulsa also had fewer kills than their own stops give in random order (z -2.15 and -2.37), so part of each low came from the order of its stops.}}

<div class="eyebrow beat">Streakiness</div>

## The order of stops barely matters

The sharper test holds each game's stops fixed and asks whether they bunch
together. If every ordering of a game's own stops were equally likely, how
many kills should a team have had? An exact calculation answers that, and
because it keeps each game's stop count, it already absorbs opponent
strength, pace, and blowouts.

The chart below runs that calculation for the NBA's best kill defense, and
it shows why the order of stops, not their number, is the test: Milwaukee's
kill total sits inside what its own stops give in random order, far above
what an average defense would get from the same possessions.

{{fig:fig4_perm_baseline_py|The bars are the exact distribution of 2019-20 Milwaukee's season kill total if each game's own stops fell in a random order. Its observed total (solid line) sits inside that distribution, slightly below its center. A league-average kill rate over the same possessions (dotted line) lands far to the left: the distance from average is stop rate, and the order of the stops adds little.}}

| League | Team-seasons | Kills | Excess over random order | 95% interval | z | Team-seasons with abs(z) > 1.96 |
|---|---|---|---|---|---|---|
| NBA | 776 | 407,654 | -661 (-0.16%) | -1,360 to +38 | -1.85 | 5.5% |
| WNBA | 221 | 48,310 | +96 (+0.20%) | -131 to +323 | +0.83 | 4.5% |

The interval is the excess plus or minus 1.96 standard deviations of the
random-order count; games are independent under that baseline, so the unit
is the game. About 5% of team-seasons would pass 1.96 by chance alone, and
5.5% and 4.5% do. They split evenly by direction: in the NBA, 21
team-seasons sit above +1.96 and 22 below -1.96; in the WNBA, 5 and 5. So,
under this definition, about as many team-seasons look streaky as chance
alone gives, and no defense stands out for bunching its stops beyond what
its own games' stop counts give in random order. The WNBA's pooled count is not distinguishable from
random order. The NBA's is slightly below it, with 18 of 26 seasons under
zero, and its interval just reaches zero. Leaving out the newest season,
which comes from a second possession builder (below), the NBA figure is
-767 (95% interval -1,452 to -83), z -2.20.

That reading rests on how the test treats period ends, and they are not
like other possessions. Pooled over every season, the last possession of a
period is a stop 72.1% of the time in the NBA, against 49.1% in the middle
of a period, and the one before it only 44.2%. The WNBA shows the same
pattern (75.6%, 52.0%, and 46.3%). Why is not tested here: end-of-period
heaves and quick two-for-one shots are possible, unverified explanations.
The random-order test treats every possession in a game as
interchangeable, so two other reasonable definitions are worth running:

| Definition | NBA excess | NBA z | WNBA excess | WNBA z |
|---|---|---|---|---|
| Published: streaks carry across periods; stops shuffled within the game | -661 (-0.16%) | -1.85 | +96 (+0.20%) | +0.83 |
| Each period's last possession dropped first | +1,605 (+0.41%) | +4.56 | +474 (+1.03%) | +4.16 |
| Streaks reset at each period; stops shuffled within the period | -5,147 (-1.34%) | -14.59 | -619 (-1.37%) | -5.40 |

Read the size, not the sign. Under the three definitions tried, order
changes a league's kill total by 1.38% or less, and the 95% intervals
reach 1.87%, so the effect is small whichever way period ends are handled:
a kill rate is still a stop rate in different units. Whether the small
departure is significant, and in which direction, depends on a choice about
period ends that this data cannot settle: the NBA z runs from -14.59 to
+4.56. The published definition was fixed in advance; the other two were
added after an outside review. Why the sign flips is not tested here.

{{fig:fig2_streak_z_py|Each league-season's z for observed against random-order kills, under the published definition. Seasons scatter around zero inside the dotted lines at plus and minus 1.96; two NBA seasons, 2018-19 (z -2.46) and 2023-24 (z -1.99), fall just below them. The newest season in each league (grey) comes from the second possession builder.}}

{{fig:fig3_kill_rate_py|Kills per 100 opponent possessions by season, observed (solid) against the random-order expectation (dotted). The two lines track each other closely; the year-to-year swings come from stop rates, not from streaks. The newest season in each league (grey) comes from the second possession builder.}}

A first version of this test gave each possession its game's stop rate as
an independent chance, and it made every NBA season look anti-streaky. That
shortcut overstates how often three stops line up, so the study uses the
exact random-order baseline instead.

<div class="eyebrow beat">Leaders</div>

## The best kill defenses are the best stop defenses

The top NBA kill rate is 2019-20 Milwaukee at 8.60 per 100, from the best
stop rate of any NBA team-season here (54.6%), and its own streakiness z is
-0.73. In the WNBA, 2021 Connecticut leads at 9.88 with the league's best
stop rate (57.2%) and a streakiness z of +0.73. The 2003-04 NBA season holds
four of the top seven spots (Detroit, San Antonio, New Jersey, and Indiana),
in part because that whole season ran high: its league kill rate was 7.22
per 100, against 6.87 for every NBA season pooled. Ranked against its own
season instead, 2024-25 Oklahoma City leads the NBA (z 2.84).

The ranks below the top are close. Resampling each team-season's games, the
top ten NBA kill rates all have overlapping 95% intervals (Milwaukee's is
8.07 to 9.13), and ranks 2 to 10 run only from 8.43 to 8.12. Their order is
mostly noise.

The Milwaukee comparison above holds across the NBA's top ten: each kill
rate sits close to what its own stops give in random order, and the distance
from the league average comes from stopping more possessions.

{{fig:fig6_leaders_py|The ten best NBA kill rates (dark dots) beside the rate each team's own stops give in random order (light dots), with each team-season's stop-rate rank among all 776 NBA team-seasons. Every one is a top-20 stop defense, and the gaps between observed and random order run in both directions.}}

Of the NBA's top ten, one team-season clears 1.96 on streakiness: 2000-01
San Antonio, at 8.43 kills per 100 and a z of +2.66. The highest of any
team-season is 2012 Los Angeles in the WNBA at +3.03, and the lowest is
2018-19 Dallas in the NBA at -3.79. One top-ten team-season past 1.96 is
about what chance gives across this many tests, so it is not evidence of a
streaky defense.

<div class="eyebrow beat">Record book</div>

## Twenty-two straight possessions without a point

On March 1, 2006, the Clippers held New Orleans/Oklahoma City scoreless for
22 straight possessions, from 7:45 of the third quarter to 7:50 of the
fourth, starting from 7 points down. Cleveland matched it against Milwaukee
on December 6, 2009, from 4:13 of the first quarter to 5:42 of the second,
also from 7 down. The WNBA record is 21, also reached twice: Minnesota
against Indiana on August 18, 2017, and Indiana against Seattle on June 22,
2023.

{{fig:fig5_record_margin_py|The Clippers' score margin through the March 1, 2006 game against New Orleans/Oklahoma City. The shaded span is the 22 straight scoreless opponent possessions, from 7:45 of the third quarter to 7:50 of the fourth; the Clippers went from 7 points down to 15 up inside it and won by 22.}}

<div class="eyebrow beat">Newest seasons</div>

## A second possession source, checked before it was used

NBA 2025-26 and WNBA 2026 come from live-feed possession builds. As stored,
those builds hold empty end-of-period stubs and give period-start
possessions to the wrong team, which would add 0.35 to 0.43 kills per 100 to
every team on the overlap seasons, a false jump in the newest seasons.
Corrected, they reproduce the archive's team kill rates with a correlation
of at least 0.995 and mean team differences of -0.018 to +0.029 per 100.
For scale, the spread across teams is 0.47 to 0.97 per 100.

Against that, the NBA's kill rate went from 6.75 in 2024-25 to 6.51 in
2025-26, and the WNBA's from 8.01 in 2025 to 7.33 in 2026, as points per 100
opponent possessions rose from 114.8 to 116.2 and from 104.5 to 108.9. Both
drops are many times the mean builder difference. Next to ordinary
year-to-year change, the two leagues differ. Between archive seasons, the NBA's
league kill rate has moved by up to 0.52 per 100, and five earlier moves
were bigger than its drop, so the drop is within the usual range. The WNBA's drop is the
second largest in its series: only one move between archive seasons, 0.81
per 100, is bigger. The 2026 WNBA season also added two teams, one possible
factor that this study does not test.

Stop order is less settled than rates. On the overlap seasons, the
corrected builds move the NBA's league-season streakiness z from -1.99 to
-0.83 (2023-24) and from +0.62 to +1.64 (2024-25), so builder differences
alone move a season's z by that much. The newest seasons may carry more:
the overlap seasons check the two builders against each other, not the
newest seasons' period ends, and period-end handling moves z the most
(above). Points also match less often:
91.3% of NBA 2025-26 team-games have possession points equal to their scored
points, against at least 93.3% in the archive seasons.

<div class="eyebrow beat">Limits</div>

## What this does not show

The random-order baseline treats a game's possessions as interchangeable.
Period ends are the clearest exception (above); possessions late in close
games or in garbage time may be others, which the study does not model.
Every possession counts, including each period's last possession, as a
broadcast would count them (the study does not identify heaves). Dropping each period's last possession lowers team kill
rates by 0.13 per 100 on average in the NBA, with a spread of 0.07 across
teams, against a spread of 0.54 in the rates themselves; rates with and
without correlate at 0.992, and Milwaukee stays first. Those last
possessions add kills roughly, not exactly, evenly. The study does not test whether kills predict
winning beyond stop rate. Free throws that fall outside any possession, such as
technicals, are not charged to the defense. Record-book margins come from
summed possession points, so they can differ from the true score by an
unassigned free throw. Twelve games that pass the score checks are missing
from the possession sources. And the newest seasons come from a different
builder: a change of a few hundredths of a kill per 100 into them could be
the builder rather than the game.
