# Variance reduction (VR) from baseline adjustment, from registry summary statistics,
# without assuming equal baseline and follow-up variance.
#
# For one arm, with posted SDs at baseline (s_b), at follow-up (s_f) and of the change (s_d):
#   correlation          r  = (s_b^2 + s_f^2 - s_d^2) / (2 s_b s_f)
#   variance ratio       K  = s_f^2 / s_b^2
#   adjusted / change-score variance = s_f^2 (1 - r^2) / s_d^2
#   VR = 1 - that ratio  (the sample-size reduction at equal precision)
# For comparison, VR if K were 1: (1 - r) / 2.
# Arms whose SDs imply |r| >= 1 (SDs from different samples, rounding) are dropped.
# A trial's VR is the mean over its arms; the headline is the mean over trials.
# External check on r: Walters et al. (2019), 464 correlations from 20 RCTs, mean 0.50.
#
# Heterogeneity: VR by disease area (top-level MeSH; a trial can be in several areas) and by
# follow-up length (the outcome's registered time frame, in weeks).
#
# Run from 3_analysis/. Writes output/vr_summary.csv, output/vr_by_area.csv,
# output/vr_by_followup.csv.

library(dplyr, warn.conflicts = FALSE)
library(readr)

arms <- read_csv("../data/vr_arms.csv", show_col_types = FALSE)
trials <- read_csv("../data/trials.csv", show_col_types = FALSE)
areas <- read_csv("../data/condition_areas.csv", show_col_types = FALSE)

arms <- arms |>
  mutate(r = (s_b^2 + s_f^2 - s_d^2) / (2 * s_b * s_f),
         K = s_f^2 / s_b^2,
         VR = 1 - s_f^2 * (1 - r^2) / s_d^2,
         VR_if_K_is_1 = (1 - r) / 2)

cat(sprintf("Arms: %d; dropped with |r| >= 1: %d\n", nrow(arms), sum(abs(arms$r) >= 1)))

by_trial <- arms |>
  filter(abs(r) < 1) |>
  group_by(nct, outcome_type) |>
  summarise(across(c(VR, VR_if_K_is_1, r, K), mean), followup_weeks = first(followup_weeks), .groups = "drop") |>
  left_join(trials |> select(nct, phase_group, industry, change_primary), by = "nct") |>
  mutate(phase_3 = phase_group %in% c("Phase 3", "Phase 2/3"))

summarise_vr <- function(data, subset) {
  data |>
    summarise(subset = subset,
              trials = n(),
              mean_VR = mean(VR),
              median_VR = median(VR),
              VR_q25 = quantile(VR, 0.25),
              VR_q75 = quantile(VR, 0.75),
              mean_r = mean(r),
              median_K = median(K),
              mean_VR_if_K_is_1 = mean(VR_if_K_is_1))
}

vr_summary <- bind_rows(
  by_trial |> summarise_vr("All trials"),
  by_trial |> filter(outcome_type == "PRIMARY") |> summarise_vr("Primary outcome used"),
  by_trial |> filter(phase_3) |> summarise_vr("Phase 3 / 2-3"),
  by_trial |> filter(phase_3, change_primary) |> summarise_vr("Phase 3 / 2-3 change-endpoint population"),
  by_trial |> filter(industry) |> summarise_vr("Industry, all phases"),
  by_trial |> filter(!industry) |> summarise_vr("Non-industry, all phases"),
  by_trial |> group_by(phase_group) |> group_modify(~ summarise_vr(.x, "")) |> ungroup() |>
    mutate(subset = paste("Phase group:", phase_group)) |> select(-phase_group)
)

print(vr_summary, width = Inf)
write_csv(vr_summary, "output/vr_summary.csv")


# ---- heterogeneity --------------------------------------------------------------------
vr_by_area <- by_trial |>
  inner_join(areas, by = "nct", relationship = "many-to-many") |>
  group_by(area) |>
  summarise_vr("") |>
  select(-subset) |>
  filter(trials >= 10) |>
  arrange(desc(mean_VR))

vr_by_followup <- by_trial |>
  mutate(followup = cut(followup_weeks, c(-Inf, 4, 12, 26, 52, Inf),
                        labels = c("up to 4 weeks", "5-12 weeks", "13-26 weeks", "27-52 weeks", "over 52 weeks"))) |>
  group_by(followup) |>
  summarise_vr("") |>
  select(-subset)

print(vr_by_area, n = Inf, width = Inf)
print(vr_by_followup, width = Inf)
write_csv(vr_by_area, "output/vr_by_area.csv")
write_csv(vr_by_followup, "output/vr_by_followup.csv")
