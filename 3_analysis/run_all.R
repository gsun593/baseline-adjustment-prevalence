# Run the whole statistical analysis, in order. Run from 3_analysis/; results go to output/.
source("01_change_endpoint_prevalence.R", echo = FALSE)
source("02_nonadjustment_prevalence.R", echo = FALSE)
source("03_coder_agreement.R", echo = FALSE)
source("04_variance_reduction.R", echo = FALSE)
source("05_cost_and_power.R", echo = FALSE)
source("06_who_does_not_adjust.R", echo = FALSE)
source("07_trial_table.R", echo = FALSE)
source("08_other_phases.R", echo = FALSE)
source("09_tables.R", echo = FALSE)

# record the software actually used
writeLines(capture.output(sessionInfo()), "output/session_info.txt")
