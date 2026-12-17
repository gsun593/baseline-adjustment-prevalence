# Supplementary table: every hand-coded trial in scope, with its code and the evidence for it.
#
# One row per in-scope coded trial (Block A main draws and Block B; registry status not
# TERMINATED; passes the tightened change definition). The second coder's code is shown
# alongside the final human code. Internal working notes are not included.
#
# Evidence: the human coder's quote. Some human entries are only a pointer (a section or page
# number). For those where the blind second coder reached the same code and its verified quote
# is readable, that quote is shown instead and evidence_source says so. The other pointer-only
# entries were replaced by coder-approved OCR quotes in step 6 (data/codes/evidence_additions.csv).
#
# Run from 3_analysis/. Writes output/trial_table.csv (internal labels) and
# output/additional_file_3.csv (the paper's Additional file 3).

library(dplyr, warn.conflicts = FALSE)
library(readr)

trials <- read_csv("../data/trials.csv", show_col_types = FALSE)
codes <- read_csv("../data/codes.csv", show_col_types = FALSE)
llm <- read_csv("../data/llm_codes.csv", show_col_types = FALSE)
exclusions <- read_csv("../data/codes/exclusion_reasons.csv", show_col_types = FALSE)
locations <- read_csv("../data/codes/quote_locations.csv", show_col_types = FALSE)
sample_A <- read_csv("../data/sample_blockA.csv", show_col_types = FALSE)
sample_B <- read_csv("../data/sample_blockB.csv", show_col_types = FALSE)

pointer_only <- c("A15", "A24", "A59", "A63", "A153", "A156", "A227",
                  "B43", "B55", "B91", "B92")

coded <- bind_rows(
  sample_A |> filter(set == "main") |> transmute(nct, block = "A: no posted analysis", posted_class = ""),
  sample_B |> transmute(nct, block = "B: posted analysis", posted_class = mech_class)
)

trial_table <- coded |>
  inner_join(trials |> filter(status != "TERMINATED", change_primary), by = "nct", suffix = c("", "_registry")) |>
  left_join(codes |> select(nct, label, code, ev_page, ev_quote), by = "nct") |>
  left_join(llm |> select(nct, second_coder_code = llm_code, llm_evidence_location, llm_evidence_quote), by = "nct") |>
  mutate(use_second_coder = label %in% pointer_only & code == second_coder_code,
         evidence_source = case_when(use_second_coder ~ "second coder (verified quote; same code)",
                                     TRUE ~ "human coder"),
         ev_page = if_else(use_second_coder, llm_evidence_location, ev_page),
         ev_quote = if_else(use_second_coder, llm_evidence_quote, ev_quote)) |>
  transmute(label, nct, block,
            sponsor_type = if_else(industry, "Industry", "Non-industry"), sponsor,
            phase, enrollment, conditions, primary_outcome,
            posted_analysis_class = posted_class,
            code, second_coder_code,
            evidence_source, evidence_location = ev_page, evidence_quote = ev_quote) |>
  arrange(substr(label, 1, 1), as.integer(substring(label, 2)))

cat(nrow(trial_table), "coded trials in the table\n")
print(count(trial_table, block, code))
print(count(trial_table, evidence_source))
write_csv(trial_table, "output/trial_table.csv")


# ---- Additional file 3: the same table in the paper's terms ----------------------------
# No internal sample labels; codes in words; the coders called the author and the LLM; the
# author's code before reconciliation alongside the final code; for excluded trials, the
# author's stated reason (data/codes/exclusion_reasons.csv); evidence locations as found in the
# posted documents (data/codes/quote_locations.csv).
code_words <- c(ADJ = "Adjusted", UNADJ = "Unadjusted", UNCLEAR = "Unclear",
                NO_METHODS = "No methods", DESCRIPTIVE = "Descriptive", EXCLUDE = "Excluded")
class_words <- c(adj = "Adjusted", unadj = "Unadjusted", ambiguous = "Ambiguous", other = "Other")

# every excluded trial needs a stated reason (data/codes/exclusion_reasons.csv), and only those
stopifnot(setequal(trial_table$nct[trial_table$code == "EXCLUDE"], exclusions$nct))

additional_file_3 <- trial_table |>
  left_join(codes |> select(nct, code_before_reconciliation), by = "nct") |>
  left_join(exclusions |> select(nct, exclusion_reason), by = "nct") |>
  # location of the quote shown, found in the posted documents (1_registry_to_coder/09); where
  # it could not be found, the location the coder recorded, if any
  mutate(quote_coder = if_else(evidence_source == "human coder", "author", "llm")) |>
  left_join(locations |> filter(match != "not found") |> select(nct, quote_coder = coder, located = location),
            by = c("nct", "quote_coder")) |>
  mutate(evidence_location = coalesce(located, evidence_location)) |>
  transmute(nct_id = nct, sponsor_type, lead_sponsor = sponsor, phase, enrollment, conditions,
            primary_outcome,
            posted_analysis = if_else(posted_analysis_class == "", "None posted",
                                      class_words[posted_analysis_class]),
            author_code = code_words[code],
            author_code_before_reconciliation = code_words[code_before_reconciliation],
            llm_code = code_words[second_coder_code],
            evidence_from = if_else(evidence_source == "human coder", "Author", "LLM (same code as author)"),
            evidence_location, evidence_quote, exclusion_reason) |>
  mutate(posted_analysis = factor(posted_analysis,
                                  levels = c("None posted", "Adjusted", "Unadjusted", "Ambiguous", "Other"))) |>
  arrange(sponsor_type, posted_analysis, nct_id)

stopifnot(!anyNA(additional_file_3$author_code), !anyNA(additional_file_3$posted_analysis))
write_csv(additional_file_3, "output/additional_file_3.csv", na = "")
