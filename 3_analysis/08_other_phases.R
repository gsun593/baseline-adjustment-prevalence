# Beyond Phase 3: change endpoints and (non-)adjustment in other phases. Part 1 is the
# "Other phases" table of the paper's Additional file 4 (via 09_tables.R). Part 2 is not in the
# paper, which restricts its estimates to Phase 3 and 2-3; it supports the response to
# reviewers on other phases.
#
# 1. Descriptive, all phases (registry only, no hand codes): by phase and sponsor, among
#    randomized trials with posted results that were not terminated: trials, change-endpoint
#    trials, pi1, median enrollment, share posting an analysis of the primary change endpoint,
#    and the share of those posted analyses the mechanical classifier calls 'unadj'.
# 2. Extrapolation to Phase 2 (an assumption, not an estimate): the Phase 3 / 2-3 hand-coded
#    rates of each sponsor x posted-class cell (as in script 02) applied to the Phase 2
#    trials' own mix of cells, and the implied savings using Phase II spending:
#      Industry      PhRMA 2025 Table 3, Phase II $10,608.8M, uncategorized R&D allocated
#                    pro rata as in script 05
#      Non-industry  NIH clinical trials $6.5B (GAO-23-105656) x Phase 2 share 43.2% (Zhou et al. 2023)
#    Equal cost per trial; same VR and variable-cost share as script 05.
#
# Run from 3_analysis/ after scripts 01-05. Writes output/by_phase.csv, output/phase2_extension.csv.

library(dplyr, warn.conflicts = FALSE)
library(readr)

trials <- read_csv("../data/trials.csv", show_col_types = FALSE)
codes <- read_csv("../data/codes.csv", show_col_types = FALSE)
sample_A <- read_csv("../data/sample_blockA.csv", show_col_types = FALSE)
sample_B <- read_csv("../data/sample_blockB.csv", show_col_types = FALSE)
vr_summary <- read_csv("output/vr_summary.csv", show_col_types = FALSE)

trials <- trials |>
  filter(status != "TERMINATED") |>
  mutate(sponsor = if_else(industry, "Industry", "Non-industry"),
         phase_label = case_when(phase == "EARLY_PHASE1" ~ "Phase 1",
                                 phase == "PHASE1" ~ "Phase 1",
                                 phase == "PHASE1/PHASE2" ~ "Phase 1/2",
                                 phase == "PHASE2" ~ "Phase 2",
                                 phase == "PHASE2/PHASE3" ~ "Phase 2/3",
                                 phase == "PHASE3" ~ "Phase 3",
                                 phase == "PHASE4" ~ "Phase 4",
                                 TRUE ~ "Not applicable"),
         mech_class = case_when(posted_class %in% c("mixed_unstated", "regression_unstated") ~ "ambiguous",
                                TRUE ~ posted_class))


# ---- 1. all phases ----------------------------------------------------------------------
by_phase <- trials |>
  group_by(phase_label, sponsor) |>
  summarise(trials = n(),
            change_endpoint = sum(change_primary),
            pi1 = mean(change_primary),
            median_enrollment_change = median(enrollment[change_primary], na.rm = TRUE),
            pct_posted_analysis = mean(posted_class[change_primary] != "no_analysis"),
            pct_mechanical_unadj_of_posted =
              mean(posted_class[change_primary & posted_class != "no_analysis"] == "unadj"),
            .groups = "drop")

print(by_phase, n = Inf, width = Inf)
write_csv(by_phase, "output/by_phase.csv")


# ---- 2. Phase 2 extrapolation ------------------------------------------------------------
unadj_rate <- function(code) sum(code %in% "UNADJ") / sum(code %in% c("ADJ", "UNADJ"))
in_scope <- trials |> filter(change_primary) |> pull(nct)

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

vr <- vr_summary |> filter(subset == "Phase 3 / 2-3") |> pull(mean_VR)
phrma_phase2 <- 10608.8 / 1000
phrma_total <- 104344.0 / 1000
phrma_unclassified <- 31261.3 / 1000
spending_phase2 <- c("Industry" = phrma_phase2 / (phrma_total - phrma_unclassified) * phrma_total,
                     "Non-industry" = 6.5 * 0.432)
variable_cost_share <- 0.9

phase2_extension <- trials |>
  filter(phase_label == "Phase 2") |>
  group_by(sponsor) |>
  mutate(phase2_trials = n()) |>
  filter(change_primary) |>
  left_join(cell_rates, by = c("industry", "mech_class")) |>
  left_join(pooled_rates, by = "industry") |>
  mutate(rate = coalesce(rate, pooled_rate)) |>
  summarise(trials = first(phase2_trials),
            change_endpoint = n(),
            pi1 = change_endpoint / trials,
            pi2_extrapolated = mean(rate)) |>
  mutate(spending_busd = spending_phase2[sponsor],
         savings_musd = 1000 * spending_busd * variable_cost_share * pi1 * pi2_extrapolated * vr)

print(phase2_extension, width = Inf)
write_csv(phase2_extension, "output/phase2_extension.csv")
