# Numeric rows of the paper's tables, as LaTeX tabular bodies.
#
# Each file holds only the rows (cells separated by &, rows ended by \\). The caption, column
# headers and notes are written in trials.tex and the additional files, which \input's these files, so the numbers in the
# paper come straight from the analysis outputs.
#
#   output/tables/prevalence.tex   Table 1: change endpoints and non-adjustment, by sponsor type
#   output/tables/cost.tex         Table 2: annual savings, both ends of the range, by scenario
#   output/tables/strata.tex       Additional file 2: strata, SAP-posting and coded trials, codes
#   output/tables/af4_*.tex        Additional file 4: supplementary analyses
#
# Run from 3_analysis/ after scripts 01-08.

library(dplyr, warn.conflicts = FALSE)
library(readr)

pi1 <- read_csv("output/pi1.csv", show_col_types = FALSE)
pi2 <- read_csv("output/pi2.csv", show_col_types = FALSE)
cost <- read_csv("output/cost.csv", show_col_types = FALSE)
strata <- read_csv("output/strata.csv", show_col_types = FALSE)
trial_table <- read_csv("output/trial_table.csv", show_col_types = FALSE)
vr_summary <- read_csv("output/vr_summary.csv", show_col_types = FALSE)

dir.create("output/tables", showWarnings = FALSE)

pct <- function(x, digits = 1) formatC(100 * x, format = "f", digits = digits)
thousands <- function(x) formatC(x, format = "d", big.mark = ",")
write_rows <- function(rows, file) writeLines(paste0(rows, " \\\\"), file.path("output/tables", file))


# ---- Table 1: prevalence ---------------------------------------------------------------
sponsors <- c("Industry", "Non-industry", "All")
coded <- trial_table |>
  count(sponsor = sponsor_type) |>
  bind_rows(tibble(sponsor = "All", n = nrow(trial_table)))

prevalence <- tibble(sponsor = sponsors) |>
  left_join(pi1, by = "sponsor") |>
  left_join(pi2 |> select(sponsor, pi2, pi2_low, pi2_high), by = "sponsor") |>
  left_join(coded, by = "sponsor") |>
  mutate(row = paste(sponsor,
                     thousands(trials),
                     sprintf("%s (%s)", thousands(change_endpoint), pct(pi1)),
                     pct(pi1_enrollment),
                     thousands(n),
                     sprintf("%s (%s--%s)", pct(pi2), pct(pi2_low), pct(pi2_high)),
                     sep = " & "))

write_rows(prevalence$row, "prevalence.tex")


# ---- Table 2: cost -----------------------------------------------------------------------
vr_of <- function(subset) pct(vr_summary$mean_VR[vr_summary$subset == subset])
# Each sensitivity row names the input it changes and that input's new value.
labels <- c(main = "Main estimate",
            industry_spending_as_reported = "\\quad Industry spending: classified Phase 3",
            pi2_low = "\\quad $\\pi_2$: lower bound of 95\\% CI",
            pi2_high = "\\quad $\\pi_2$: upper bound of 95\\% CI",
            vr_low = sprintf("\\quad $VR$: %s\\%% (study population)", vr_of("Phase 3 / 2-3 change-endpoint population")),
            vr_high = sprintf("\\quad $VR$: %s\\%% (all trials)", vr_of("All trials")),
            variable_cost_75 = "\\quad Variable-cost share: 0.75")

money <- function(x) formatC(x, format = "f", digits = 0)
cost_rows <- lapply(names(labels), function(s) {
  by_trial <- cost |> filter(scenario == s, assumption == "equal_cost_per_trial")
  by_participant <- cost |> filter(scenario == s, assumption == "equal_cost_per_participant")
  paste(labels[[s]],
        money(by_trial$Industry), money(by_trial$`Non-industry`), money(by_trial$Total),
        money(by_participant$Industry), money(by_participant$`Non-industry`), money(by_participant$Total),
        sep = " & ")
})

sensitivity_heading <- "\\multicolumn{7}{l}{\\emph{One input changed from the main estimate:}}"
write_rows(c(cost_rows[[1]], sensitivity_heading, unlist(cost_rows[-1])), "cost.tex")


# ---- Additional file 2: strata -----------------------------------------------------------
class_label <- c(no_analysis = "None posted", adj = "Adjusted", unadj = "Unadjusted",
                 ambiguous = "Ambiguous", other = "Other")
strata_rows <- strata |>
  mutate(rate = paste0(pct(rate_applied), if_else(rate_source == "stratum", "", "\\tnote{c}")),
         row = paste(paste0("\\quad ", class_label[mech_class]), thousands(trials), thousands(with_sap),
                     coded, ADJ, UNADJ, not_determinate, EXCLUDE, rate, sep = " & "))
# a heading row per sponsor type, then its strata
strata_lines <- unlist(lapply(unique(strata_rows$sponsor), function(s)
  c(sprintf("\\multicolumn{9}{l}{%s}", s), strata_rows$row[strata_rows$sponsor == s])))
write_rows(strata_lines, "strata.tex")


# ---- Additional file 4: supplementary analyses -------------------------------------------
read_out <- function(name) read_csv(file.path("output", paste0(name, ".csv")), show_col_types = FALSE)
heading <- function(text, columns) sprintf("\\multicolumn{%d}{l}{\\emph{%s}}", columns, text)

# (a) trials with and without a posted SAP: one panel per sponsor type; columns are trials with
#     a posted analysis with / without a SAP, and trials without a posted analysis with / without
profile <- read_out("profile")
groups <- c("posted_sap", "posted_no_sap", "sap_only", "no_sap")
whole <- function(x) formatC(x, format = "f", digits = 0, big.mark = ",")
one_decimal <- function(x) formatC(x, format = "f", digits = 1)
characteristics <- list(
  list("Trials", "trials", thousands),
  list("Median enrollment", "median_enrollment", whole),
  list("Median completion year", "median_completion_year", \(x) formatC(x, format = "d")),
  list("Completed 2017 or later (\\%)", "pct_after_2017_rule", \(x) pct(x, 0)),
  list("Phase 2/3 (\\%)", "pct_phase_2_3", \(x) pct(x, 0)),
  list("Double-blind (\\%)", "pct_double_blind", \(x) pct(x, 0)),
  list("Parallel assignment (\\%)", "pct_parallel", \(x) pct(x, 0)),
  list("Treatment purpose (\\%)", "pct_treatment", \(x) pct(x, 0)),
  list("Mean number of primary outcomes", "mean_primary_outcomes", one_decimal))
profile_lines <- unlist(lapply(c("Industry", "Non-industry"), function(s)
  c(heading(s, 5),
    sapply(characteristics, function(ch) paste(
      c(paste0("\\quad ", ch[[1]]),
        sapply(groups, \(g) ch[[3]](profile[[ch[[2]]]][profile$sponsor == s & profile$group == g]))),
      collapse = " & ")))))
write_rows(profile_lines, "af4_profile.tex")

# (b) non-adjustment by trial characteristics, within sponsor type
observables <- read_out("by_observables") |>
  filter(level != "unknown") |>
  mutate(cell = sprintf("%s (%s)", pct(share_unadj), thousands(trials)))
characteristic_label <- c(era = "Primary completion", size = "Enrollment", double_blind = "Double-blind")
# size levels are cut() intervals such as "(253.667,527]": show them as whole-number ranges
size_range <- function(level) {
  bounds <- as.numeric(strsplit(gsub("[][()]", "", level), ",")[[1]])
  low <- if (startsWith(level, "[")) ceiling(bounds[1]) else floor(bounds[1]) + 1
  sprintf("%s--%s", thousands(low), thousands(floor(bounds[2])))
}
level_label <- function(characteristic, level) {
  if (characteristic == "double_blind") return(if_else(level == "TRUE", "Yes", "No"))
  if (characteristic == "era") return(if_else(level == "2017 on", "2017 or later", "Before 2017"))
  if (characteristic == "size" && grepl("^[[(]", level)) return(paste(size_range(level), "participants"))
  paste0(toupper(substr(level, 1, 1)), substring(level, 2))
}
level_order <- function(characteristic, levels) {
  if (characteristic == "size" && all(grepl("^[[(]", levels)))
    return(levels[order(sapply(levels, \(l) as.numeric(strsplit(gsub("[][()]", "", l), ",")[[1]][1])))])
  if (characteristic == "size") return(rev(sort(levels)))   # "at or below median" first
  if (characteristic == "era") return(sort(levels, decreasing = TRUE))  # "before 2017" first
  sort(levels)
}
observable_lines <- unlist(lapply(unique(observables$source), function(src) {
  block <- observables |> filter(source == src)
  c(heading(if (grepl("^posted", src)) "Trials with a posted analysis: share classified unadjusted"
            else "Trials with a SAP only: share hand-coded unadjusted", 3),
    unlist(lapply(unique(block$characteristic), function(ch) {
      rows <- block |> filter(characteristic == ch)
      levels <- level_order(ch, unique(rows$level))
      c(paste0(characteristic_label[[ch]], " & & "),
        sapply(levels, function(lv) paste(
          paste0("\\quad ", level_label(ch, lv)),
          coalesce(rows$cell[rows$sponsor == "Industry" & rows$level == lv][1], "--"),
          coalesce(rows$cell[rows$sponsor == "Non-industry" & rows$level == lv][1], "--"),
          sep = " & ")))
    })))
}))
write_rows(observable_lines, "af4_observables.tex")

# (c) coder agreement and sensitivity analyses
agreement <- read_out("coder_agreement")
write_rows(paste(agreement$trial_set, agreement$version, agreement$trials,
                 pct(agreement$exact_agreement), formatC(agreement$kappa_4_levels, format = "f", digits = 2),
                 agreement$adj_vs_unadj_trials, pct(agreement$adj_vs_unadj_agreement),
                 formatC(agreement$adj_vs_unadj_kappa, format = "f", digits = 2), sep = " & "),
           "af4_agreement.tex")
sensitivity <- read_out("pi2_sensitivity")
spec_label <- c("Main" = "Main estimate",
                "Codes before reconciliation" = "Author's codes before reconciliation",
                "Vague SAPs as UNCLEAR" = "Vague SAPs recoded as unclear",
                "Undecided codes as ADJ" = "Unclear and no-methods trials recoded as adjusted",
                "Undecided codes as UNADJ" = "Unclear and no-methods trials recoded as unadjusted",
                "Empty cell (industry x other) at 0%" = "Empty industry stratum at 0\\%",
                "Empty cell (industry x other) at 100%" = "Empty industry stratum at 100\\%")
stopifnot(all(sensitivity$spec %in% names(spec_label)))
write_rows(paste(spec_label[sensitivity$spec], pct(sensitivity$Industry),
                 pct(sensitivity$`Non-industry`), pct(sensitivity$All), sep = " & "),
           "af4_sensitivity.tex")

# (d) variance reduction by disease area and by length of follow-up (all 442 trials)
vr_row <- function(label, d) paste(label, d$trials, pct(d$mean_VR), pct(d$median_VR),
                                   sprintf("%s--%s", pct(d$VR_q25), pct(d$VR_q75)),
                                   formatC(d$mean_r, format = "f", digits = 2), sep = " & ")
by_area <- read_out("vr_by_area")
by_followup <- read_out("vr_by_followup") |>
  mutate(followup = coalesce(followup, "Not stated"),
         followup = gsub("-", "--", paste0(toupper(substr(followup, 1, 1)), substring(followup, 2))))
write_rows(c(heading("Disease area", 6), vr_row(paste0("\\quad ", by_area$area), by_area),
             heading("Length of follow-up", 6), vr_row(paste0("\\quad ", by_followup$followup), by_followup)),
           "af4_vr.tex")

# (e) change endpoints and posted analyses, by phase and sponsor type
phase_order <- c("Phase 1", "Phase 1/2", "Phase 2", "Phase 2/3", "Phase 3", "Phase 4", "Not applicable")
by_phase <- read_out("by_phase") |>
  mutate(phase_label = factor(phase_label, levels = phase_order)) |>
  arrange(phase_label, sponsor)
write_rows(paste(if_else(by_phase$sponsor == "Industry", as.character(by_phase$phase_label), ""),
                 by_phase$sponsor, thousands(by_phase$trials),
                 sprintf("%s (%s)", thousands(by_phase$change_endpoint), pct(by_phase$pi1)),
                 whole(by_phase$median_enrollment_change), pct(by_phase$pct_posted_analysis),
                 pct(by_phase$pct_mechanical_unadj_of_posted), sep = " & "),
           "af4_phases.tex")

cat(readLines("output/tables/prevalence.tex"), sep = "\n")
cat(readLines("output/tables/cost.tex"), sep = "\n")
