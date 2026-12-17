# pi1: share of Phase 3 / Phase 2-3 randomized trials (with posted results, not terminated)
# whose primary endpoint is a change from baseline.
#
# pi1_enrollment: the same share weighted by enrollment (share of Phase 3 participants in
# change-endpoint trials), a proxy for the share of Phase 3 spending (used by script 05).
#
# Run from 3_analysis/. Writes output/pi1.csv.

library(dplyr, warn.conflicts = FALSE)
library(readr)

trials <- read_csv("../data/trials.csv", show_col_types = FALSE)

phase3 <- trials |>
  filter(phase_group %in% c("Phase 3", "Phase 2/3"), status != "TERMINATED") |>
  mutate(sponsor = if_else(industry, "Industry", "Non-industry"))


# ---- pi1 by sponsor --------------------------------------------------------------
pi1 <- bind_rows(phase3, phase3 |> mutate(sponsor = "All")) |>
  group_by(sponsor) |>
  summarise(trials = n(), change_endpoint = sum(change_primary), pi1 = change_endpoint / trials,
            pi1_enrollment = sum(enrollment[change_primary], na.rm = TRUE) / sum(enrollment, na.rm = TRUE))

print(pi1)
write_csv(pi1, "output/pi1.csv")
