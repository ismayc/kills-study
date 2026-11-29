# The whole kills pipeline in R, written from the docstrings of python/lib.py
# and the python/NN_*.py steps. It starts from the same raw inputs as Python
# and reads nothing Python wrote: the pbpstats archive's tar.xz files and
# playbyplay-study's live builds as stored (possessions), and the shared
# prepared PlayByPlayV3 events and finals (points). It maps possessions,
# assigns points, applies the live-build corrections, and writes an _r twin
# of every committed output table. python/03_reconcile.py compares them cell
# by cell: computed cells within 1e-9, bootstrap interval endpoints within a
# stated tolerance (resampling cannot match Python draw for draw).
#
# Run from the repo root:  Rscript R/kills.R

suppressPackageStartupMessages({
  library(dplyr)
  library(readr)
  library(tidyr)
  library(purrr)
})
source("R/functions.R")

Z <- qnorm(0.975)
B <- 10000
OVERLAP <- c("nba_2023" = "nba_2023-24", "nba_2024" = "nba_2024-25",
             "wnba_2024" = "wnba_2024", "wnba_2025" = "wnba_2025")
STRIP_SEASON <- list(league = "nba", year = 2024)
EV_COLS <- c("gameId", "seq", "period", "secs_left", "actionType", "location", "score_h",
             "score_a", "home_id", "away_id", "isFieldGoal", "teamId")
SPECS <- list(carry = c("gameId", "dfn"), drop_last = c("gameId", "dfn"),
              reset = c("gameId", "dfn", "period"))
POSITIONS <- c("first", "middle", "second_to_last", "last")

read_finals <- function(league, year) {
  read_csv(file.path(ARCHIVE, "events", sprintf("%s_%d_rs_finals.csv", league, year)),
           col_types = cols(gameId = col_character(), abbr_h = col_character(),
                            abbr_a = col_character(), status = col_character(),
                            game_date = col_character(), .default = col_double()),
           progress = FALSE)
}

read_events <- function(league, year) {
  nanoparquet::read_parquet(file.path(ARCHIVE, "events", sprintf("%s_%d_rs.parquet", league, year)),
                            col_select = EV_COLS)
}

memo_iid <- new.env()
iid <- function(n, p) {
  key <- sprintf("%d_%.12f", n, round(p, 12))
  if (is.null(memo_iid[[key]])) memo_iid[[key]] <- expected_kills(n, round(p, 12))
  memo_iid[[key]]
}
memo_perm <- new.env()
perm <- function(n, S) {
  key <- sprintf("%d_%d", n, S)
  if (is.null(memo_perm[[key]])) memo_perm[[key]] <- expected_kills_perm(n, S)
  memo_perm[[key]]
}

# Random-order mean (e) and variance (v) of each sequence's kills.
with_perm <- function(sq) {
  ev <- sq |> distinct(n, stops) |>
    mutate(m = map2(n, stops, perm), e = map_dbl(m, 1), v = map_dbl(m, 2)) |> select(-m)
  sq |> left_join(ev, by = c("n", "stops"))
}

# Possessions with points for one season, from the raw sources.
season_possessions <- function(league, year, fin, ev) {
  key <- sprintf("%s_%d", league, year)
  live <- key %in% names(LIVE)
  poss <- if (live) live_possessions(live_raw(LIVE[[key]]), fin, ev)
          else possessions(archive_possessions(league, year), fin)
  sc <- scoring_events(ev |> filter(gameId %in% poss$gameId))
  c(attribute_points(poss, sc), list(sc = sc, live = live))
}

# Stops in game order, with each team's points before each possession.
stop_frame <- function(out) {
  out |> filter(abbr_ok) |> arrange(gameId, ord) |>
    group_by(gameId) |> mutate(t1 = min(off)) |>
    mutate(p1 = ifelse(off == t1, pts, 0), p2 = ifelse(off != t1, pts, 0),
           b1 = cumsum(p1) - p1, b2 = cumsum(p2) - p2) |> ungroup() |>
    mutate(margin_before = ifelse(dfn == t1, b1 - b2, b2 - b1),
           stop = as.integer(pts == 0)) |>
    arrange(gameId, dfn, ord)
}

# The source check of python/06_source_check.py for one overlap season: team
# kill rates and the league-season streakiness z, from one source.
source_rates <- function(out) {
  p <- out |> filter(abbr_ok) |> mutate(stop = as.integer(pts == 0))
  g <- with_perm(sequences(p, c("gameId", "dfn")))
  list(team = g |> group_by(dfn) |> summarise(n = sum(n), kills = sum(kills), .groups = "drop") |>
         mutate(rate = 100 * kills / n),
       z = (sum(g$kills) - sum(g$e)) / sqrt(sum(g$v)))
}

source_check_rows <- function(league, year, arch_out, fin, ev) {
  a <- source_rates(arch_out)
  raw <- live_raw(OVERLAP[[sprintf("%s_%d", league, year)]])
  map_dfr(c(FALSE, TRUE), function(corrected) {
    poss <- if (corrected) live_possessions(raw, fin, ev) else live_uncorrected(raw, fin)
    sp <- attribute_points(poss, scoring_events(ev |> filter(gameId %in% poss$gameId)))
    l <- source_rates(sp$poss)
    cc <- a$team |> inner_join(l$team, by = "dfn", suffix = c("", "_l"))
    d <- cc$rate_l - cc$rate
    m <- sp$poss |>
      inner_join(arch_out |> select(gameId, period, start, end, off_a = off),
                 by = c("gameId", "period", "start", "end"), relationship = "many-to-many")
    tibble(league = league, year = year, season = season_label(league, year),
           corrected = corrected, archive_possessions = nrow(arch_out),
           live_possessions = nrow(sp$poss), offense_agrees = mean(m$off == m$off_a),
           kills_archive = sum(a$team$kills), kills_live = sum(l$team$kills),
           kills_diff = sum(l$team$kills) / sum(a$team$kills) - 1,
           rate_corr = cor(cc$rate, cc$rate_l), rate_mean_diff = mean(d),
           rate_max_abs_diff = max(abs(d)), rate_sd = sd(cc$rate),
           z_archive = a$z, z_live = l$z)
  })
}

one_season <- function(league, year) {
  lg <- league; yr <- year; sl <- season_label(league, year)
  fin <- read_finals(league, year)
  ev <- read_events(league, year)
  sp <- season_possessions(league, year, fin, ev)
  out <- sp$poss
  live <- sp$live
  tot <- sp$sc |> group_by(gameId, team) |> summarise(all = sum(pts), .groups = "drop")
  got <- out |> group_by(gameId, team = off) |> summarise(pts = sum(pts), .groups = "drop")
  cmp <- tot |> left_join(got, by = c("gameId", "team")) |> mutate(pts = coalesce(pts, 0))
  val <- tibble(league = league, year = year, season = sl,
                source = if (live) "live" else "archive",
                games_ok = sum(fin$status == "ok"), games = n_distinct(out$gameId),
                possessions = nrow(out), abbr_unmatched = sum(!out$abbr_ok),
                points_captured = round(sum(cmp$pts) / sum(cmp$all), 12),
                team_games_exact = round(mean(cmp$pts == cmp$all), 12),
                unassigned = nrow(sp$unassigned))

  p <- stop_frame(out)
  st <- streak_table(p)
  tg <- p |> group_by(gameId, dfn) |>
    summarise(n = n(), stops = sum(stop), pts = sum(pts), .groups = "drop") |>
    left_join(st |> group_by(gameId, dfn) |> summarise(kills = sum(length %/% 3), .groups = "drop"),
              by = c("gameId", "dfn")) |>
    mutate(kills = coalesce(kills, 0L))
  ts <- tg |> group_by(dfn) |> group_modify(function(g, key) {
    n <- sum(g$n); s <- sum(g$stops); ps <- s / n
    a <- map(g$n, iid, p = ps)
    b <- map2(g$n, g$stops, perm)
    es <- sum(map_dbl(a, 1)); vs <- sum(map_dbl(a, 2))
    eg <- sum(map_dbl(b, 1)); vg <- sum(map_dbl(b, 2))
    k <- sum(g$kills)
    tibble(games = nrow(g), opp_poss = n, stops = s, stop_rate = ps, kills = k,
           kill_rate = 100 * k / n, share_in_kill = 3 * k / n,
           pts_allowed_per100 = 100 * sum(g$pts) / n, exp_season = es, var_season = vs,
           exp_game = eg, var_game = vg, z_season = (k - es) / sqrt(vs), z_game = (k - eg) / sqrt(vg))
  }) |> ungroup() |>
    transmute(league = lg, year = yr, season = sl, team_id = dfn,
              games, opp_poss, stops, stop_rate, kills, kill_rate, share_in_kill, pts_allowed_per100,
              exp_season, var_season, exp_game, var_game, z_season, z_game)
  first <- p |> select(gameId, dfn, ord, start_period = period, start_clock = start, margin_start = margin_before)
  last <- p |> select(gameId, dfn, ord, end_period = period, end_clock = end)
  st <- st |> inner_join(first, by = c("gameId", "dfn", first_ord = "ord")) |>
    inner_join(last, by = c("gameId", "dfn", last_ord = "ord")) |>
    mutate(league = lg, year = yr)
  meta <- fin |> filter(status == "ok") |>
    transmute(gameId, year = yr, game_date, home_id, away_id, abbr_h, abbr_a, league = lg)

  # Period ends and the three definitions of the random-order test
  # (python/08_robustness.py).
  pc <- position_class(p)
  pos <- pc |> count(pos, name = "possessions") |>
    left_join(pc |> group_by(pos) |> summarise(stops = sum(stop)), by = "pos")
  spec <- imap_dfr(SPECS, function(keys, name) {
    q <- if (name == "drop_last") filter(pc, pos != "last") else pc
    with_perm(sequences(q, keys)) |>
      group_by(dfn) |>
      summarise(n = sum(n), stops = sum(stops), kills = sum(kills), e = sum(e), v = sum(v)) |>
      mutate(spec = name)
  })
  src <- if (live) "live" else "archive"
  list(val = val, ts = ts, st = st, meta = meta,
       tg = tg |> transmute(league = lg, year = yr, gameId, dfn, n, stops, kills),
       pos = pos |> mutate(league = lg, year = yr),
       spec = spec |> mutate(league = lg, year = yr, source = src),
       sc = if (sprintf("%s_%d", lg, yr) %in% names(OVERLAP)) source_check_rows(lg, yr, out, fin, ev),
       strip = if (lg == STRIP_SEASON$league && yr == STRIP_SEASON$year) p)
}

res <- unlist(lapply(names(YEARS), function(lg) lapply(YEARS[[lg]], function(y) one_season(lg, y))),
              recursive = FALSE)
pull_all <- function(name) bind_rows(map(res, name))

val <- pull_all("val")
write_csv(val, "output/validation_r.csv")
meta <- pull_all("meta")
abbr <- bind_rows(meta |> transmute(league, year, team_id = home_id, team = abbr_h),
                  meta |> transmute(league, year, team_id = away_id, team = abbr_a)) |>
  count(league, year, team_id, team) |> arrange(league, year, team_id, desc(n), team) |>
  group_by(league, year, team_id) |> slice(1) |> ungroup() |> select(-n)
ts <- pull_all("ts") |> left_join(abbr, by = c("league", "year", "team_id")) |>
  arrange(league, year, team_id) |>
  group_by(league, year) |> mutate(kill_rate_z = (kill_rate - mean(kill_rate)) / sd(kill_rate)) |>
  ungroup()
write_csv(ts, "output/team_seasons_r.csv")

st <- pull_all("st") |>
  inner_join(meta |> select(-league, -year), by = "gameId") |>
  mutate(team = ifelse(dfn == home_id, abbr_h, abbr_a),
         opponent = ifelse(dfn == home_id, abbr_a, abbr_h),
         season = map2_chr(league, year, season_label)) |>
  select(league, year, season, gameId, game_date, team, opponent, length, start_period,
         start_clock, margin_start, end_period, end_clock)
ordered <- st |> arrange(desc(length), game_date, gameId, team)
records <- map_dfr(names(YEARS), function(lg) ordered |> filter(league == lg) |> head(25) |>
  mutate(rank = 1:25))
write_csv(records, "output/records_r.csv")
season_records <- ordered |> group_by(league, year) |> slice(1) |> ungroup() |> arrange(league, year)
write_csv(season_records, "output/season_records_r.csv")

ls <- ts |> group_by(league, year, season) |>
  summarise(teams = n(), opp_poss = sum(opp_poss), kills = sum(kills), exp_season = sum(exp_season),
            var_season = sum(var_season), exp_game = sum(exp_game), var_game = sum(var_game),
            .groups = "drop") |>
  mutate(kill_rate = 100 * kills / opp_poss, excess_season = kills - exp_season,
         excess_game = kills - exp_game, z_season = excess_season / sqrt(var_season),
         z_game = excess_game / sqrt(var_game)) |>
  arrange(league, year)
write_csv(ls, "output/league_seasons_r.csv")

lead <- map_dfr(names(YEARS), function(lg) map_dfr(c("kill_rate", "kill_rate_z"), function(by)
  ts |> filter(league == lg) |> arrange(desc(.data[[by]]), year, team_id) |> head(15) |>
    transmute(ranked_by = by, rank = 1:15, league, season, team, kill_rate, kill_rate_z, stop_rate,
              pts_allowed_per100, z_game)))
write_csv(lead, "output/leaders_r.csv")

# The exact random-order distribution of kills for the NBA's top kill rate
# (python/07_examples.py writes the Python twin, perm_example.csv).
tg_all <- pull_all("tg")
top <- lead |> filter(ranked_by == "kill_rate", league == "nba", rank == 1)
tsr <- ts |> filter(league == top$league, season == top$season, team == top$team)
tgr <- tg_all |> filter(league == tsr$league, year == tsr$year, dfn == tsr$team_id) |> arrange(gameId)
pmf <- season_pmf_perm(tgr$n, tgr$stops)
stopifnot(abs(sum((seq_along(pmf) - 1) * pmf) - tsr$exp_game) < 1e-6)
ks <- (tsr$kills - 100):(tsr$kills + 100)
ks <- ks[ks >= 0 & ks < length(pmf)]
write_csv(tibble(league = tsr$league, season = tsr$season, team = tsr$team, kills = ks,
                 prob = round(pmf[ks + 1], 15)), "output/perm_example_r.csv")

summ <- map_dfr(names(YEARS), function(lg) {
  x <- ts |> filter(league == lg)
  k <- sum(x$kills)
  r <- cor(x$stop_rate, x$kill_rate)
  tibble(league = lg, team_seasons = nrow(x), kills = k,
         excess_season = k - sum(x$exp_season), z_season = (k - sum(x$exp_season)) / sqrt(sum(x$var_season)),
         excess_game = k - sum(x$exp_game), z_game = (k - sum(x$exp_game)) / sqrt(sum(x$var_game)),
         share_abs_z_over_1_96 = mean(abs(x$z_game) > Z), corr_stop_kill = r, r2_stop_kill = r * r)
})
write_csv(summ, "output/summary_r.csv")

# ---- the source check (python/06_source_check.py)
write_csv(pull_all("sc") |> arrange(league, year, corrected), "output/source_check_r.csv")

# ---- the story's example tables (python/07_examples.py)
names_of <- function(g) {
  m <- meta |> filter(gameId == g)
  list(m = m, map = setNames(c(m$abbr_h, m$abbr_a), c(m$home_id, m$away_id)))
}
sp <- res[[which(map_lgl(res, \(x) !is.null(x$strip)))]]$strip
runs_tbl <- sp |>
  group_by(gameId, dfn) |>
  mutate(i = row_number() - 1L, brk = cumsum(stop == 0)) |>
  filter(stop == 1) |>
  group_by(gameId, dfn, brk) |>
  summarise(i = first(i), L = n(), a = sum(period == first(period)),
            periods = n_distinct(period), .groups = "drop")
sixes <- runs_tbl |> filter(L == 6, periods > 1, L %/% 3 > a %/% 3 + (L - a) %/% 3) |>
  select(gameId, dfn, i6 = i)
fives <- runs_tbl |> filter(L == 5) |> select(gameId, dfn, i5 = i)
best <- sixes |> inner_join(fives, by = c("gameId", "dfn"), relationship = "many-to-many") |>
  mutate(lo = pmin(i6, i5), hi = pmax(i6 + 6L, i5 + 5L), span = hi - lo) |>
  arrange(span, gameId, dfn, i6, i5) |> slice(1)
nm <- names_of(best$gameId)
strip <- sp |> filter(gameId == best$gameId, dfn == best$dfn) |> arrange(ord) |>
  mutate(seq_index = row_number() - 1L) |>
  filter(seq_index >= best$lo - 1L, seq_index <= best$hi) |>
  transmute(league = STRIP_SEASON$league, season = season_label(STRIP_SEASON$league, STRIP_SEASON$year),
            gameId, game_date = nm$m$game_date,
            team = unname(nm$map[as.character(best$dfn)]),
            opponent = unname(nm$map[setdiff(names(nm$map), as.character(best$dfn))]),
            seq_index, ord, period, start, end, pts, stop)
write_csv(strip, "output/example_strip_r.csv")

rec1 <- records |> filter(league == "nba", rank == 1)
rg_fin <- read_finals(rec1$league, rec1$year)
rg <- season_possessions(rec1$league, rec1$year, rg_fin, read_events(rec1$league, rec1$year))$poss
nm <- names_of(rec1$gameId)
write_csv(rg |> filter(gameId == rec1$gameId) |> arrange(ord) |>
            transmute(league = rec1$league, season = rec1$season, gameId, game_date = rec1$game_date,
                      ord, period, start, end, offense = unname(nm$map[as.character(off)]),
                      defense = unname(nm$map[as.character(dfn)]), pts, abbr_ok),
          "output/record_game_r.csv")

# ---- period ends, the three test definitions, and intervals
# (python/08_robustness.py)
pos <- pull_all("pos") |> group_by(league, position = pos) |>
  summarise(possessions = sum(possessions), stops = sum(stops), .groups = "drop") |>
  mutate(stop_rate = stops / possessions) |>
  arrange(league, match(position, POSITIONS))
write_csv(pos, "output/period_position_r.csv")

team <- pull_all("spec")
pooled <- function(y, which) {
  zs <- y |> group_by(year) |> summarise(z = (sum(kills) - sum(e)) / sqrt(sum(v)))
  y |> summarise(n_seasons = nrow(zs), possessions = sum(n), kills = sum(kills),
                 expected = sum(e), variance = sum(v)) |>
    mutate(seasons = which, excess = kills - expected, excess_share = excess / kills,
           z = excess / sqrt(variance), excess_lo = excess - Z * sqrt(variance),
           excess_hi = excess + Z * sqrt(variance), seasons_below_zero = sum(zs$z < 0))
}
sens <- team |> group_by(league, spec) |>
  group_modify(\(x, key) bind_rows(pooled(x, "all"), pooled(filter(x, source == "archive"), "archive"))) |>
  ungroup() |>
  select(league, spec, seasons, n_seasons, possessions, kills, expected, variance, excess,
         excess_share, z, excess_lo, excess_hi, seasons_below_zero) |>
  arrange(league, spec, seasons)
write_csv(sens, "output/sensitivity_r.csv")

rates <- team |> filter(spec %in% c("carry", "drop_last")) |>
  transmute(league, year, team_id = dfn, spec, rate = 100 * kills / n) |>
  pivot_wider(names_from = spec, values_from = rate) |>
  inner_join(ts |> select(league, year, team_id, season, team), by = c("league", "year", "team_id")) |>
  mutate(drop = carry - drop_last)
heave <- map_dfr(names(YEARS), function(lg) {
  x <- rates |> filter(league == lg)
  t0 <- x |> arrange(desc(carry), year, team_id)
  t1 <- x |> arrange(desc(drop_last), year, team_id)
  tibble(league = lg, team_seasons = nrow(x), mean_drop = mean(x$drop), sd_drop = sd(x$drop),
         min_drop = min(x$drop), max_drop = max(x$drop), corr_rates = cor(x$carry, x$drop_last),
         sd_rate = sd(x$carry),
         top10_kept = nrow(inner_join(head(t0, 10), head(t1, 10), by = c("year", "team_id"))),
         leader_season = t1$season[1], leader_team = t1$team[1],
         leader_same = t0$year[1] == t1$year[1] && t0$team_id[1] == t1$team_id[1])
})
write_csv(heave, "output/heave_effect_r.csv")

fit <- map_dfr(names(YEARS), function(lg) {
  x <- ts |> filter(league == lg)
  r <- cor(x$stop_rate, x$kill_rate)
  arch <- ls |> filter(league == lg, !sprintf("%s_%d", league, year) %in% names(LIVE)) |> arrange(year)
  ch <- abs(diff(arch$kill_rate))
  tibble(league = lg, corr_stop_kill = r, r2_stop_kill = r * r,
         resid_var = var(resid(lm(kill_rate ~ stop_rate, data = x))),
         order_var_mean = mean(1e4 * x$var_game / x$opp_poss^2),
         pooled_kill_rate = 100 * sum(x$kills) / sum(x$opp_poss),
         max_season_change = max(ch), median_season_change = median(ch))
})
write_csv(fit, "output/stop_fit_r.csv")

# Bootstrap intervals: league-seasons resampled for the correlation, each
# top-10 team-season's games resampled for its kill rate.
set.seed(20261128)
iv <- map_dfr(names(YEARS), function(lg) {
  x <- ts |> filter(league == lg)
  sr_by <- split(x$stop_rate, x$year)
  kr_by <- split(x$kill_rate, x$year)
  rs <- replicate(B, {
    pick <- sample.int(length(sr_by), length(sr_by), replace = TRUE)
    cor(unlist(sr_by[pick]), unlist(kr_by[pick]))
  })
  r <- cor(x$stop_rate, x$kill_rate)
  q <- quantile(rs, c(0.025, 0.975), names = FALSE)
  q2 <- quantile(rs^2, c(0.025, 0.975), names = FALSE)
  corr_rows <- tibble(league = lg, quantity = c("corr_stop_kill", "r2_stop_kill"),
                      rank = NA_integer_, season = NA_character_, team = NA_character_,
                      estimate = c(r, r * r), lo = c(q[1], q2[1]), hi = c(q[2], q2[2]),
                      order_sd = NA_real_, unit = "league-season", resamples = B)
  top <- lead |> filter(league == lg, ranked_by == "kill_rate") |> arrange(rank) |> head(10)
  lead_rows <- pmap_dfr(top, function(rank, season, team, ...) {
    row <- x |> filter(season == !!season, team == !!team)
    g <- tg_all |> filter(league == lg, year == row$year, dfn == row$team_id) |> arrange(gameId)
    rate <- replicate(B, {
      i <- sample.int(nrow(g), nrow(g), replace = TRUE)
      100 * sum(g$kills[i]) / sum(g$n[i])
    })
    q <- quantile(rate, c(0.025, 0.975), names = FALSE)
    tibble(league = lg, quantity = "kill_rate", rank = as.integer(rank), season = season, team = team,
           estimate = row$kill_rate, lo = q[1], hi = q[2],
           order_sd = 100 * sqrt(row$var_game) / row$opp_poss, unit = "game", resamples = B)
  })
  bind_rows(corr_rows, lead_rows)
})
write_csv(iv, "output/intervals_r.csv")

cat("R pipeline:", nrow(ts), "team-seasons,", nrow(st), "streaks, from the raw archive and live builds\n")
