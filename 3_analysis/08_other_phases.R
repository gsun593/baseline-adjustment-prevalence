# Beyond Phase 3: change endpoints and posted analyses in other phases, for the "Other phases"
# table of the paper's Additional file 4 (via 09_tables.R).
#
# Descriptive, all phases (registry only, no hand codes): by phase and sponsor, among
# randomized trials with posted results that were not terminated: trials, change-endpoint
# trials, pi1, median enrollment, share posting an analysis of the primary change endpoint,
# and the share of those posted analyses the mechanical classifier calls 'unadj'.
#
# Run from 3_analysis/. Writes output/by_phase.csv.

library(dplyr, warn.conflicts = FALSE)
library(readr)

trials <- read_csv("../data/trials.csv", show_col_types = FALSE)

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
                                 TRUE ~ "Not applicable"))


# ---- all phases ----------------------------------------------------------------------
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

