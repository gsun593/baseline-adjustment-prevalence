# pi2: share of change-endpoint trials (Phase 3 / Phase 2-3, not terminated) whose primary
# analysis does not adjust for the baseline value of the outcome.
#
# Population, by sponsor (industry / non-industry), split by what the trial posted:
#   no_analysis              no posted statistical analysis of the primary change endpoint
#   adj, unadj, ambiguous,   mechanical class of the posted analysis
#   other
# Hand codes
#   Block A  SAPs of trials with no posted analysis: rate applied to 'no_analysis', by sponsor
#   Block B  SAPs of trials with a posted analysis, stratified by mechanical class x sponsor:
#            each cell's rate applied to all posted-analysis trials of that cell
#            (assumes trials that post a SAP are representative of their cell)
# Rate = UNADJ / (ADJ + UNADJ). EXCLUDE drops a trial; UNCLEAR, NO_METHODS and DESCRIPTIVE are
# reported but not in the denominator. Trials dropped from samples and population alike:
# registry status TERMINATED, and trials that fail the tightened change definition.
#
# Intervals: Wilson for single proportions. For the weighted estimates, stratified Jeffreys
# intervals: in each of 10,000 draws, every coded cell's rate is drawn from its Jeffreys
# posterior, Beta(UNADJ + 1/2, ADJ + 1/2), and the weighted estimate recomputed; the interval is
# the 2.5th to 97.5th percentile of the draws. Unlike a bootstrap, this gives cells coded 0/n
# (industry adj 0/27, industry ambiguous 0/12) their sampling uncertainty.
# Sensitivity range (point estimates only): vague SAPs as UNCLEAR, undecided codes as ADJ or
# as UNADJ, and the one empty cell (industry x other) at 0% or 100%.
# pi2_enrollment: the same cell rates weighted by enrollment instead of trial counts (for the
# cost model's equal-cost-per-participant end, script 05), with its own interval.
#
# Run from 3_analysis/. Writes output/blockA.csv, output/blockB.csv, output/pi2.csv,
# output/pi2_sensitivity.csv, output/contrasts.csv, output/strata.csv.

library(dplyr, warn.conflicts = FALSE)
library(tidyr)
library(readr)

set.seed(1)
n_reps <- 10000

trials <- read_csv("../data/trials.csv", show_col_types = FALSE)
codes <- read_csv("../data/codes.csv", show_col_types = FALSE)
sample_A <- read_csv("../data/sample_blockA.csv", show_col_types = FALSE)
sample_B <- read_csv("../data/sample_blockB.csv", show_col_types = FALSE)

wilson <- function(k, n, z = qnorm(0.975)) {
  p <- k / n
  centre <- (p + z^2 / (2 * n)) / (1 + z^2 / n)
  half_width <- z * sqrt(p * (1 - p) / n + z^2 / (4 * n^2)) / (1 + z^2 / n)
  c(centre - half_width, centre + half_width)
}
unadj_rate <- function(code) sum(code %in% "UNADJ") / sum(code %in% c("ADJ", "UNADJ"))
sponsor_name <- function(industry) if_else(industry, "Industry", "Non-industry")


# ---- population counts ------------------------------------------------------------
population <- trials |>
  filter(phase_group %in% c("Phase 3", "Phase 2/3"), status != "TERMINATED", change_primary) |>
  mutate(mech_class = case_when(
    posted_class %in% c("mixed_unstated", "regression_unstated") ~ "ambiguous",
    TRUE ~ posted_class
  )) |>
  group_by(industry, mech_class) |>
  summarise(trials = n(), enrollment = sum(enrollment, na.rm = TRUE), .groups = "drop")

in_scope <- trials |>
  filter(status != "TERMINATED", change_primary) |>
  pull(nct)


# ---- coded samples -----------------------------------------------------------------
block_A <- sample_A |>
  filter(set == "main") |>
  left_join(codes, by = "nct") |>
  mutate(mech_class = "no_analysis")
block_B <- sample_B |>
  left_join(codes, by = "nct")

cat("Dropped from Block A (terminated or not a change endpoint):", sum(!block_A$nct %in% in_scope), "\n")
cat("Dropped from Block B (terminated or not a change endpoint):", sum(!block_B$nct %in% in_scope), "\n")

coded <- bind_rows(block_A, block_B) |>
  filter(nct %in% in_scope) |>
  select(nct, block, label, industry, mech_class, code, code_before_reconciliation, vague_sap)

count(coded, block, code) |> pivot_wider(names_from = code, values_from = n, values_fill = 0) |> print()


# ---- Block A and Block B tables (Wilson intervals) ---------------------------------
rate_table <- function(data) {
  data |>
    summarise(coded = n(),
              ADJ = sum(code %in% "ADJ"), UNADJ = sum(code %in% "UNADJ"),
              UNCLEAR = sum(code %in% "UNCLEAR"), NO_METHODS = sum(code %in% "NO_METHODS"),
              DESCRIPTIVE = sum(code %in% "DESCRIPTIVE"), EXCLUDE = sum(code %in% "EXCLUDE"),
              .groups = "drop") |>
    rowwise() |>
    mutate(pct_unadj = UNADJ / (ADJ + UNADJ),
           ci_low = wilson(UNADJ, ADJ + UNADJ)[1],
           ci_high = wilson(UNADJ, ADJ + UNADJ)[2]) |>
    ungroup()
}

blockA_table <- bind_rows(coded |> filter(block == "A") |> mutate(sponsor = sponsor_name(industry)),
                          coded |> filter(block == "A") |> mutate(sponsor = "All")) |>
  group_by(sponsor) |>
  rate_table()

blockB_table <- coded |>
  filter(block == "B") |>
  mutate(sponsor = sponsor_name(industry)) |>
  group_by(mech_class, sponsor) |>
  rate_table()

print(blockA_table)
print(blockB_table)
write_csv(blockA_table, "output/blockA.csv")
write_csv(blockB_table, "output/blockB.csv")


# ---- weighted pi2 ------------------------------------------------------------------
# cell_rates: one row per coded cell (industry, mech_class, rate). A population cell without
# coded draws takes the pooled rate of its sponsor's posted-analysis cells.
pi2_from_rates <- function(cell_rates, pooled_rates) {
  by_sponsor <- population |>
    left_join(cell_rates, by = c("industry", "mech_class")) |>
    left_join(pooled_rates, by = "industry") |>
    mutate(rate = coalesce(rate, pooled_rate),
           unadj_trials = trials * rate,
           unadj_enrollment = enrollment * rate,
           posted = mech_class != "no_analysis") |>
    group_by(industry) |>
    summarise(pi2 = sum(unadj_trials) / sum(trials),
              pi2_posted = sum(unadj_trials[posted]) / sum(trials[posted]),
              pi2_no_analysis = sum(unadj_trials[!posted]) / sum(trials[!posted]),
              pi2_enrollment = sum(unadj_enrollment) / sum(enrollment),
              unadj_trials = sum(unadj_trials),
              trials = sum(trials),
              unadj_enrollment = sum(unadj_enrollment),
              enrollment = sum(enrollment))
  overall <- by_sponsor |>
    summarise(industry = NA, pi2 = sum(unadj_trials) / sum(trials), unadj_trials = sum(unadj_trials),
              trials = sum(trials), pi2_enrollment = sum(unadj_enrollment) / sum(enrollment))
  bind_rows(by_sponsor, overall) |>
    mutate(sponsor = if_else(is.na(industry), "All", sponsor_name(industry)))
}

rates_from_codes <- function(coded) {
  list(cells = coded |> group_by(industry, mech_class) |> summarise(rate = unadj_rate(code), .groups = "drop"),
       pooled = coded |> filter(mech_class != "no_analysis") |> group_by(industry) |>
         summarise(pooled_rate = unadj_rate(code)))
}

pi2_from_codes <- function(coded) {
  rates <- rates_from_codes(coded)
  pi2_from_rates(rates$cells, rates$pooled)
}

estimate <- pi2_from_codes(coded)

# one row per stratum (sponsor x posted class): population, SAP-posting trials, codes, and the
# rate applied (the stratum's own rate, or the sponsor's pooled posted-analysis rate if empty)
main_rates <- rates_from_codes(coded)
strata <- trials |>
  filter(phase_group %in% c("Phase 3", "Phase 2/3"), status != "TERMINATED", change_primary) |>
  mutate(mech_class = if_else(posted_class %in% c("mixed_unstated", "regression_unstated"),
                              "ambiguous", posted_class)) |>
  group_by(industry, mech_class) |>
  summarise(trials = n(), with_sap = sum(has_sap), .groups = "drop") |>
  left_join(coded |>
              group_by(industry, mech_class) |>
              summarise(coded = n(), ADJ = sum(code %in% "ADJ"), UNADJ = sum(code %in% "UNADJ"),
                        not_determinate = sum(code %in% c("UNCLEAR", "NO_METHODS", "DESCRIPTIVE")),
                        EXCLUDE = sum(code %in% "EXCLUDE"), .groups = "drop"),
            by = c("industry", "mech_class")) |>
  left_join(main_rates$cells, by = c("industry", "mech_class")) |>
  left_join(main_rates$pooled, by = "industry") |>
  mutate(across(c(coded, ADJ, UNADJ, not_determinate, EXCLUDE), \(x) coalesce(x, 0L)),
         rate_source = if_else(is.na(rate), "pooled posted-analysis rate", "stratum"),
         rate_applied = coalesce(rate, pooled_rate),
         sponsor = sponsor_name(industry),
         mech_class = factor(mech_class, levels = c("no_analysis", "adj", "unadj", "ambiguous", "other"))) |>
  arrange(desc(industry), mech_class) |>
  select(sponsor, mech_class, trials, with_sap, coded, ADJ, UNADJ, not_determinate, EXCLUDE,
         rate_applied, rate_source)
print(strata, width = Inf)
write_csv(strata, "output/strata.csv")

# registry classes at face value (ambiguous and other counted as adjusted), for comparison
mechanical <- population |>
  filter(mech_class != "no_analysis") |>
  group_by(industry) |>
  summarise(pi2_posted_mechanical = sum(trials[mech_class == "unadj"]) / sum(trials))


# ---- stratified Jeffreys draws ---------------------------------------------------------
# each coded cell's rate, and each sponsor's pooled posted-analysis rate (for the empty cell),
# drawn from its Jeffreys posterior; a cell with no ADJ or UNADJ code stays empty (pooled rate)
jeffreys <- function(counts) if_else(counts$ADJ + counts$UNADJ > 0,
                                     rbeta(nrow(counts), counts$UNADJ + 0.5, counts$ADJ + 0.5), NA_real_)
count_codes <- function(data) summarise(data, UNADJ = sum(code %in% "UNADJ"), ADJ = sum(code %in% "ADJ"), .groups = "drop")
cell_counts <- coded |> group_by(industry, mech_class) |> count_codes()
pooled_counts <- coded |> filter(mech_class != "no_analysis") |> group_by(industry) |> count_codes()

draws <- replicate(n_reps, simplify = FALSE, {
  pi2_from_rates(cell_counts |> mutate(rate = jeffreys(cell_counts)) |> select(industry, mech_class, rate),
                 pooled_counts |> mutate(pooled_rate = jeffreys(pooled_counts)) |> select(industry, pooled_rate))
}) |>
  bind_rows(.id = "rep")

interval <- function(draws, column) {
  draws |>
    group_by(sponsor) |>
    summarise(low = quantile({{ column }}, 0.025, na.rm = TRUE), high = quantile({{ column }}, 0.975, na.rm = TRUE))
}

pi2_table <- estimate |>
  left_join(mechanical, by = "industry") |>
  left_join(interval(draws, pi2) |> rename(pi2_low = low, pi2_high = high), by = "sponsor") |>
  left_join(interval(draws, pi2_posted) |> rename(pi2_posted_low = low, pi2_posted_high = high), by = "sponsor") |>
  left_join(interval(draws, pi2_enrollment) |> rename(pi2_enrollment_low = low, pi2_enrollment_high = high),
            by = "sponsor") |>
  select(sponsor, trials, unadj_trials, pi2, pi2_low, pi2_high,
         pi2_posted, pi2_posted_low, pi2_posted_high, pi2_posted_mechanical, pi2_no_analysis,
         pi2_enrollment, pi2_enrollment_low, pi2_enrollment_high)

print(pi2_table, width = Inf)
write_csv(pi2_table, "output/pi2.csv")

non_industry <- pi2_table |> filter(sponsor == "Non-industry")
all_trials <- pi2_table |> filter(sponsor == "All")
cat(sprintf("Non-industry share of non-adjusting trials: %.0f%% (share of trials: %.0f%%)\n",
            100 * non_industry$unadj_trials / all_trials$unadj_trials,
            100 * non_industry$trials / all_trials$trials))


# ---- contrasts (intervals from the same draws) -----------------------------------------
wide <- draws |>
  select(rep, sponsor, pi2, pi2_posted, pi2_no_analysis) |>
  pivot_wider(names_from = sponsor, values_from = c(pi2, pi2_posted, pi2_no_analysis))
mech <- setNames(mechanical$pi2_posted_mechanical, sponsor_name(mechanical$industry))

contrast <- function(label, draws, null = 0) {
  tibble(contrast = label, median = median(draws),
         low = quantile(draws, 0.025), high = quantile(draws, 0.975),
         p = max(2 * min(mean(draws <= null), mean(draws >= null)), 1 / n_reps))
}

contrasts <- bind_rows(
  contrast("Non-industry minus industry, pi2", wide$`pi2_Non-industry` - wide$pi2_Industry),
  contrast("Non-industry / industry, pi2 (ratio)", wide$`pi2_Non-industry` / wide$pi2_Industry, null = 1),
  contrast("Industry: no posted analysis minus posted", wide$`pi2_no_analysis_Industry` - wide$pi2_posted_Industry),
  contrast("Non-industry: no posted analysis minus posted", wide$`pi2_no_analysis_Non-industry` - wide$`pi2_posted_Non-industry`),
  contrast("Industry posted: hand-coded minus mechanical", wide$pi2_posted_Industry - mech["Industry"]),
  contrast("Non-industry posted: hand-coded minus mechanical", wide$`pi2_posted_Non-industry` - mech["Non-industry"]),
  contrast("All: pi2 minus the original paper's 79.5%", wide$pi2_All - 0.795)
)
print(contrasts, width = Inf)
write_csv(contrasts, "output/contrasts.csv")


# ---- sensitivity range (point estimates) ---------------------------------------------
undecided <- c("UNCLEAR", "NO_METHODS")
industry_other <- population |> filter(industry, mech_class == "other")
industry_total <- sum(population$trials[population$industry])
industry_point <- estimate |> filter(sponsor == "Industry")
industry_pooled <- rates_from_codes(coded)$pooled |> filter(industry) |> pull(pooled_rate)
without_other <- industry_point$unadj_trials - industry_other$trials * industry_pooled
# the empty industry cell leaves non-industry unchanged; All recomputed from the trial counts
non_industry_point <- estimate |> filter(sponsor == "Non-industry")
empty_cell <- function(spec, industry_unadj) tibble(
  sponsor = c("Industry", "Non-industry", "All"), spec = spec,
  pi2 = c(industry_unadj / industry_total, non_industry_point$pi2,
          (industry_unadj + non_industry_point$unadj_trials) / sum(population$trials)))

sensitivity <- bind_rows(
  pi2_from_codes(coded) |> mutate(spec = "Main"),
  pi2_from_codes(coded |> mutate(code = code_before_reconciliation)) |> mutate(spec = "Codes before reconciliation"),
  pi2_from_codes(coded |> mutate(code = if_else(vague_sap, "UNCLEAR", code))) |> mutate(spec = "Vague SAPs as UNCLEAR"),
  pi2_from_codes(coded |> mutate(code = if_else(code %in% undecided, "ADJ", code))) |> mutate(spec = "Undecided codes as ADJ"),
  pi2_from_codes(coded |> mutate(code = if_else(code %in% undecided, "UNADJ", code))) |> mutate(spec = "Undecided codes as UNADJ"),
  empty_cell("Empty cell (industry x other) at 0%", without_other),
  empty_cell("Empty cell (industry x other) at 100%", without_other + industry_other$trials)
) |>
  select(spec, sponsor, pi2) |>
  pivot_wider(names_from = sponsor, values_from = pi2)

print(sensitivity)
write_csv(sensitivity, "output/pi2_sensitivity.csv")
