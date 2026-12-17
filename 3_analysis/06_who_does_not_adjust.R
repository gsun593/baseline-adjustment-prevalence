# Who are the trials we cannot code, and does non-adjustment vary with what we can observe?
#
# Change-endpoint trials (Phase 3 / 2-3, not terminated), within sponsor type, in three groups:
#   posted     posted a statistical analysis of the primary change endpoint
#   sap_only   no posted analysis, posted a SAP     (Block A frame: hand-coded)
#   no_sap     no posted analysis, no SAP           (not codable: assumed like sap_only)
# 1. Profile of the three groups on registry observables, with the posted group also split by
#    whether the trial posts a SAP (posted_sap, posted_no_sap): every stratum is coded from
#    SAP-posting trials only, so the comparison of SAP-posting and other trials matters in all.
# 2. Whether those observables predict non-adjustment where it is observed: the mechanical
#    'unadj' class among posted trials, and the hand codes in Block A. If they did, and the
#    groups differed on them, extrapolating from sap_only to no_sap would be biased.
# 3. Breakdown by disease area (top-level MeSH category; a trial can be in several areas):
#    trials, share posting an analysis, share mechanically 'unadj' among those posting, and
#    the estimated pi2 of each area: the hand-coded rates of each sponsor x posted-class cell
#    (as in script 02) applied to the area's own mix of cells. Area differences therefore come
#    from the mix of sponsors and posted analyses, not from area-specific hand codes.
# Era: primary completion on or after January 2017, when the ClinicalTrials.gov final rule
# (42 CFR 11) began requiring the protocol and SAP to be posted.
#
# Run from 3_analysis/. Writes output/profile.csv, output/by_observables.csv, output/by_condition.csv.

library(dplyr, warn.conflicts = FALSE)
library(tidyr)
library(readr)

trials <- read_csv("../data/trials.csv", show_col_types = FALSE)
codes <- read_csv("../data/codes.csv", show_col_types = FALSE)
sample_A <- read_csv("../data/sample_blockA.csv", show_col_types = FALSE)
sample_B <- read_csv("../data/sample_blockB.csv", show_col_types = FALSE)
areas <- read_csv("../data/condition_areas.csv", show_col_types = FALSE)

population <- trials |>
  filter(phase_group %in% c("Phase 3", "Phase 2/3"), status != "TERMINATED", change_primary) |>
  mutate(group = case_when(posted_class != "no_analysis" ~ "posted",
                           has_sap ~ "sap_only",
                           TRUE ~ "no_sap"),
         sponsor = if_else(industry, "Industry", "Non-industry"),
         mech_class = case_when(posted_class %in% c("mixed_unstated", "regression_unstated") ~ "ambiguous",
                                TRUE ~ posted_class),
         completion_year = as.integer(substr(primary_completion, 1, 4)),
         after_2017_rule = primary_completion >= "2017-01",
         phase_2_3 = phase == "PHASE2/PHASE3",
         double_blind = masking %in% c("DOUBLE", "TRIPLE", "QUADRUPLE"),
         parallel = intervention_model %in% "PARALLEL",
         treatment_purpose = primary_purpose %in% "TREATMENT")


# ---- 1. profile ------------------------------------------------------------------------
profile <- bind_rows(population,
                     population |> mutate(group = "all"),
                     population |> filter(group == "posted") |>
                       mutate(group = if_else(has_sap, "posted_sap", "posted_no_sap"))) |>
  group_by(sponsor, group) |>
  summarise(trials = n(),
            median_enrollment = median(enrollment, na.rm = TRUE),
            median_completion_year = median(completion_year, na.rm = TRUE),
            pct_after_2017_rule = mean(after_2017_rule, na.rm = TRUE),
            pct_phase_2_3 = mean(phase_2_3),
            pct_double_blind = mean(double_blind),
            pct_parallel = mean(parallel),
            pct_treatment = mean(treatment_purpose),
            mean_primary_outcomes = mean(n_primary_outcomes),
            .groups = "drop")

print(profile, width = Inf)
write_csv(profile, "output/profile.csv")


# ---- 2. non-adjustment by observables -------------------------------------------------
posted <- population |>
  filter(group == "posted") |>
  mutate(mechanical_unadj = posted_class == "unadj",
         era = case_when(after_2017_rule ~ "2017 on", !after_2017_rule ~ "before 2017", TRUE ~ "unknown"),
         size = cut(enrollment, quantile(enrollment, c(0, 1/3, 2/3, 1), na.rm = TRUE),
                    include.lowest = TRUE, dig.lab = 6))  # enrollment terciles, pooled across sponsors

share_by <- function(data, outcome, by, source) {
  data |>
    group_by(sponsor, level = as.character(.data[[by]])) |>
    summarise(share_unadj = mean(.data[[outcome]]), trials = n(), .groups = "drop") |>
    mutate(source = source, characteristic = by, .before = 1)
}

by_observables <- bind_rows(lapply(c("era", "size", "double_blind"), \(by)
  share_by(posted, "mechanical_unadj", by, "posted analyses, mechanical class 'unadj'")))

block_A <- sample_A |>
  filter(set == "main") |>
  inner_join(codes, by = "nct") |>
  inner_join(population |> select(nct, sponsor, enrollment, after_2017_rule), by = "nct") |>
  filter(code %in% c("ADJ", "UNADJ")) |>
  mutate(unadj = code == "UNADJ",
         era = case_when(after_2017_rule ~ "2017 on", !after_2017_rule ~ "before 2017", TRUE ~ "unknown"),
         size = if_else(enrollment > median(enrollment), "above median", "at or below median"))

by_observables <- bind_rows(by_observables, lapply(c("era", "size"), \(by)
  share_by(block_A, "unadj", by, "SAP-only trials, hand-coded UNADJ among ADJ/UNADJ")))

print(by_observables, n = Inf, width = Inf)
write_csv(by_observables, "output/by_observables.csv")


# ---- 3. by disease area -----------------------------------------------------------------
unadj_rate <- function(code) sum(code %in% "UNADJ") / sum(code %in% c("ADJ", "UNADJ"))
in_scope <- population$nct

coded <- bind_rows(sample_A |> filter(set == "main") |> mutate(mech_class = "no_analysis"),
                   sample_B) |>
  filter(nct %in% in_scope) |>
  left_join(codes, by = "nct")

cell_rates <- coded |>
  group_by(industry, mech_class) |>
  summarise(rate = unadj_rate(code), .groups = "drop")
pooled_rates <- coded |>
  filter(mech_class != "no_analysis") |>
  group_by(industry) |>
  summarise(pooled_rate = unadj_rate(code))

by_condition <- population |>
  inner_join(areas, by = "nct", relationship = "many-to-many") |>
  left_join(cell_rates, by = c("industry", "mech_class")) |>
  left_join(pooled_rates, by = "industry") |>
  mutate(rate = coalesce(rate, pooled_rate)) |>
  group_by(area) |>
  summarise(trials = n(),
            pct_industry = mean(industry),
            pct_posted = mean(group == "posted"),
            pct_mechanical_unadj_of_posted = mean(posted_class[group == "posted"] == "unadj"),
            estimated_pi2 = mean(rate),
            estimated_pi2_industry = mean(rate[industry]),
            estimated_pi2_non_industry = mean(rate[!industry])) |>
  arrange(desc(trials))

cat("\nBy disease area (a trial can be in several areas)\n")
print(by_condition, n = Inf, width = Inf)
write_csv(by_condition, "output/by_condition.csv")
