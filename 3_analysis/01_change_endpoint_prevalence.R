# pi1: share of Phase 3 / Phase 2-3 randomized trials (with posted results, not terminated)
# whose primary endpoint is a change from baseline.
#
# Plausible interval. The change-endpoint definition was checked in a blind audit
# (data/regex_audit_labels.csv):
#   - of 150 randomly sampled trials the definition keeps, some are not change endpoints:
#     the lower end multiplies pi1 by the Wilson lower bound of that precision;
#   - of the 134 trials the tightening dropped (a census), some are change endpoints or unclear:
#     the upper end adds them back.
#
# pi1_enrollment: the same share weighted by enrollment (share of Phase 3 participants in
# change-endpoint trials), a proxy for the share of Phase 3 spending (used by script 05).
#
# Run from 3_analysis/. Writes output/pi1.csv.

library(dplyr, warn.conflicts = FALSE)
library(readr)

trials <- read_csv("../data/trials.csv", show_col_types = FALSE)
audit <- read_csv("../data/regex_audit_labels.csv", show_col_types = FALSE)

phase3 <- trials |>
  filter(phase_group %in% c("Phase 3", "Phase 2/3"), status != "TERMINATED") |>
  mutate(sponsor = if_else(industry, "Industry", "Non-industry"))


# ---- pi1 by sponsor --------------------------------------------------------------
pi1 <- bind_rows(phase3, phase3 |> mutate(sponsor = "All")) |>
  group_by(sponsor) |>
  summarise(trials = n(), change_endpoint = sum(change_primary), pi1 = change_endpoint / trials,
            pi1_enrollment = sum(enrollment[change_primary], na.rm = TRUE) / sum(enrollment, na.rm = TRUE))


# ---- audit of the change-endpoint definition -------------------------------------
# v2_keep = the trial was in the random sample of kept trials; v3_keep = kept by the final rule
kept_sample <- audit |> filter(v2_keep)
dropped <- audit |> filter(!v3_keep)

n_kept_change <- sum(kept_sample$label == "change")
wilson <- function(k, n, z = qnorm(0.975)) {
  p <- k / n
  centre <- (p + z^2 / (2 * n)) / (1 + z^2 / n)
  half_width <- z * sqrt(p * (1 - p) / n + z^2 / (4 * n^2)) / (1 + z^2 / n)
  c(centre - half_width, centre + half_width)
}
precision_ci <- wilson(n_kept_change, nrow(kept_sample))
n_dropped_possible_change <- sum(dropped$label %in% c("change", "unclear"))
n_population <- sum(phase3$change_primary)

cat(sprintf("Audit: %d of %d kept trials are change endpoints (Wilson 95%% CI %.3f-%.3f)\n",
            n_kept_change, nrow(kept_sample), precision_ci[1], precision_ci[2]))
cat(sprintf("Audit: of %d dropped trials, %d change and %d unclear\n",
            nrow(dropped), sum(dropped$label == "change"), sum(dropped$label == "unclear")))

pi1 <- pi1 |>
  mutate(plausible_low = pi1 * precision_ci[1],
         plausible_high = pi1 * (1 + n_dropped_possible_change / n_population))

print(pi1)
write_csv(pi1, "output/pi1.csv")
