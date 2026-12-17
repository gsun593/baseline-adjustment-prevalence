# Agreement between the human coder and the blind LLM second coder.
#
# The LLM coder coded all 295 trials that were hand-coded when it ran. 18 of them later failed
# the tightened change definition, leaving 277 in the study population. Agreement is reported
# for both sets; the paper uses the 277 in-scope trials, like every other estimate.
#
# Two versions of the human code:
#   before reconciliation  the human code as coded, before the slip corrections made after
#                          the comparison: the independent reliability figure to report
#   after reconciliation   the final code used in the estimates
# Measures: exact agreement on all six codes; Cohen's kappa on four levels
# (ADJ / UNADJ / not determinate = UNCLEAR, NO_METHODS, DESCRIPTIVE / EXCLUDE); and agreement
# and kappa on ADJ vs UNADJ where both coders gave a determinate code.
#
# Run from 3_analysis/. Writes output/coder_agreement.csv.

library(dplyr, warn.conflicts = FALSE)
library(readr)

codes <- read_csv("../data/codes.csv", show_col_types = FALSE)
llm <- read_csv("../data/llm_codes.csv", show_col_types = FALSE)
trials <- read_csv("../data/trials.csv", show_col_types = FALSE)

in_scope <- trials |> filter(status != "TERMINATED", change_primary) |> pull(nct)

cohen_kappa <- function(a, b) {
  levels <- union(a, b)
  a <- factor(a, levels)
  b <- factor(b, levels)
  observed <- mean(a == b)
  expected <- sum(prop.table(table(a)) * prop.table(table(b)))
  (observed - expected) / (1 - expected)
}

four_levels <- function(code) {
  case_when(code %in% c("UNCLEAR", "NO_METHODS", "DESCRIPTIVE") ~ "NOT_DETERMINATE", TRUE ~ code)
}

both <- llm |>
  left_join(codes, by = "nct") |>
  mutate(llm_4 = four_levels(llm_code),
         in_scope = nct %in% in_scope)

cat(sprintf("Quotes verified against their source: %d of %d (in-scope trials: %d of %d)\n",
            sum(both$n_quotes_verified), sum(both$n_quotes),
            sum(both$n_quotes_verified[both$in_scope]), sum(both$n_quotes[both$in_scope])))

agreement <- function(data, human_column, version, trial_set) {
  data <- data |> mutate(human = .data[[human_column]], human_4 = four_levels(human))
  determinate <- data |> filter(human_4 %in% c("ADJ", "UNADJ"), llm_4 %in% c("ADJ", "UNADJ"))
  tibble(trial_set = trial_set,
         version = version,
         trials = nrow(data),
         exact_agreement = mean(data$human == data$llm_code),
         kappa_4_levels = cohen_kappa(data$human_4, data$llm_4),
         adj_vs_unadj_trials = nrow(determinate),
         adj_vs_unadj_agreement = mean(determinate$human_4 == determinate$llm_4),
         adj_vs_unadj_kappa = cohen_kappa(determinate$human_4, determinate$llm_4))
}

scoped <- both |> filter(in_scope)
results <- bind_rows(
  agreement(scoped, "code_before_reconciliation", "Before reconciliation", "In scope"),
  agreement(scoped, "code", "After reconciliation", "In scope"),
  agreement(both, "code_before_reconciliation", "Before reconciliation", "All double-coded"),
  agreement(both, "code", "After reconciliation", "All double-coded")
)
print(results, width = Inf)
write_csv(results, "output/coder_agreement.csv")

cat("\nConfusion table, in-scope trials, before reconciliation (rows = human, columns = LLM):\n")
print(table(human = scoped$code_before_reconciliation, llm = scoped$llm_code))
