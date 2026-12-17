# What non-adjustment costs, under two uses of the variance reduction.
#
# 1. Smaller trials at equal power. Annual savings, summed over sponsor type s:
#      savings_s = Phase 3 spending_s x variable-cost share x pi1_s x pi2_s x VR
#    pi1 and pi2 from scripts 01 and 02; VR = mean VR of Phase 3 / 2-3 trials (script 04).
# 2. Same trials, more power. A trial designed for power p0 reaches
#      power = Phi( (z_0.975 + z_p0) / sqrt(1 - VR) - z_0.975 )
#    for the effect size assumed in its sample size calculation. The share of all Phase 3 /
#    2-3 trials gaining that power is the share that have a change endpoint and do not adjust.
#
# Spending inputs (US$ billions per year)
#   Industry      PhRMA 2025 Annual Membership Survey, Table 3 (R&D by function, 2024):
#                 Phase III $28,588.5M of $104,344.0M total R&D; $31,261.3M (30%) is not
#                 classified by function. Central value: that 30% allocated in proportion
#                 to the classified spending. Conservative value: Phase III as reported.
#   Non-industry  NIH obligations for clinical trials and supportive activities, FY2021:
#                 $6.5B (GAO-23-105656, Table 1) x phase 3 share of NIH spending on phased
#                 trials, 32.1% (Zhou, Jackson & Ledley 2023). NIH only, so an underestimate
#                 of all non-industry spending.
#   Variable-cost share 90% (Simoens & Huys 2021, as in the paper); 75% as a scenario.
#
# The cost is reported as a range between two assumptions about how trial cost scales, applied
# to both sponsors alike:
#   equal_cost_per_trial        pi1 and pi2 as shares of trials (upper end)
#   equal_cost_per_participant  pi1 and pi2 as shares of enrollment (lower end)
# True cost rises with size but less than proportionally, so it lies between. (Non-industry
# enrollment is dominated by a few mass public-health trials with low cost per participant,
# so its lower end is especially loose.)
# Sensitivity: each remaining input is varied one at a time, at both ends of the range:
# Phase 3 industry spending as reported (unclassified R&D not allocated); pi2 at its bootstrap
# bounds; VR at the change-endpoint-population and all-trials means; variable-cost share 75%.
# output/cost.csv has one row per scenario and sponsor column, for each end of the range.
#
# Run from 3_analysis/ after scripts 01, 02 and 04. Writes output/cost.csv, output/power.csv.

library(dplyr, warn.conflicts = FALSE)
library(tidyr)
library(readr)

pi1 <- read_csv("output/pi1.csv", show_col_types = FALSE)
pi2 <- read_csv("output/pi2.csv", show_col_types = FALSE)
vr_summary <- read_csv("output/vr_summary.csv", show_col_types = FALSE)

phrma_phase3 <- 28588.5 / 1000
phrma_total <- 104344.0 / 1000
phrma_unclassified <- 31261.3 / 1000
industry_allocated <- phrma_phase3 / (phrma_total - phrma_unclassified) * phrma_total
nih_phase3 <- 6.5 * 0.321
variable_cost_share <- 0.9

vr <- vr_summary |> filter(subset == "Phase 3 / 2-3") |> pull(mean_VR)
vr_low <- vr_summary |> filter(subset == "Phase 3 / 2-3 change-endpoint population") |> pull(mean_VR)
vr_high <- vr_summary |> filter(subset == "All trials") |> pull(mean_VR)

cat(sprintf("Spending: industry %.1f (as reported %.1f), NIH %.2f; VR %.3f (range %.3f-%.3f)\n",
            industry_allocated, phrma_phase3, nih_phase3, vr, vr_low, vr_high))

shares <- pi1 |>
  filter(sponsor != "All") |>
  left_join(pi2, by = "sponsor") |>
  mutate(spending = if_else(sponsor == "Industry", industry_allocated, nih_phase3),
         spending_as_reported = if_else(sponsor == "Industry", phrma_phase3, nih_phase3))

# one row per sponsor and end of the range
inputs <- bind_rows(
  shares |> transmute(sponsor, assumption = "equal_cost_per_trial", spending, spending_as_reported,
                      pi1, pi2, pi2_low, pi2_high),
  shares |> transmute(sponsor, assumption = "equal_cost_per_participant", spending, spending_as_reported,
                      pi1 = pi1_enrollment, pi2 = pi2_enrollment,
                      pi2_low = pi2_enrollment_low, pi2_high = pi2_enrollment_high)
)


# ---- 1. savings (US$ millions per year) ---------------------------------------------
savings <- function(spending, pi1, pi2, vr, share = variable_cost_share) 1000 * spending * share * pi1 * pi2 * vr

cost <- inputs |>
  transmute(sponsor, assumption,
            main = savings(spending, pi1, pi2, vr),
            industry_spending_as_reported = savings(spending_as_reported, pi1, pi2, vr),
            pi2_low = savings(spending, pi1, pi2_low, vr),
            pi2_high = savings(spending, pi1, pi2_high, vr),
            vr_low = savings(spending, pi1, pi2, vr_low),
            vr_high = savings(spending, pi1, pi2, vr_high),
            variable_cost_75 = savings(spending, pi1, pi2, vr, share = 0.75)) |>
  pivot_longer(-c(sponsor, assumption), names_to = "scenario", values_to = "savings_musd") |>
  pivot_wider(names_from = sponsor, values_from = savings_musd) |>
  mutate(Total = Industry + `Non-industry`,
         scenario = factor(scenario, levels = unique(scenario)),
         assumption = factor(assumption, levels = c("equal_cost_per_trial", "equal_cost_per_participant"))) |>
  arrange(scenario, assumption)

print(cost, n = Inf)
write_csv(cost, "output/cost.csv")

cat(sprintf("Savings: main range $%.0fM-$%.0fM; across all one-at-a-time variations $%.0fM-$%.0fM\n",
            min(cost$Total[cost$scenario == "main"]), max(cost$Total[cost$scenario == "main"]),
            min(cost$Total), max(cost$Total)))


# ---- 2. power ------------------------------------------------------------------------
share_affected <- with(pi2 |> filter(sponsor == "All"), unadj_trials) /
  with(pi1 |> filter(sponsor == "All"), trials)

power <- tibble(design_power = c(0.8, 0.9)) |>
  mutate(power_adjusted = pnorm((qnorm(0.975) + qnorm(design_power)) / sqrt(1 - vr) - qnorm(0.975)),
         share_of_trials_affected = share_affected)

print(power)
write_csv(power, "output/power.csv")
