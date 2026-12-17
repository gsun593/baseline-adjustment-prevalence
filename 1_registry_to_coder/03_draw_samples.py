"""Step 3. Draw the two hand-coding samples (Phase 3 and Phase 2/3 trials).

Block A: trials with a change primary endpoint that post NO statistical analysis but DO
         post a statistical analysis plan (SAP). The SAP is coded to see what was planned.
Block B: validation sample for the mechanical classifier of POSTED analyses. Trials that
         post an analysis AND a SAP, stratified by mechanical class x sponsor.

The samples were drawn in stages during the project. This script replays every stage with
the original seeds, so it regenerates exactly the samples that were coded:

  Stage 1 (2026-12-07)  Block A: random permutation of the all-phase Block A frame
                        (seed 20261207). Keep Phase 3 / 2-3 trials in permutation order:
                        draws 1-100 = main, 101-115 = reserve. (The first k eligible units of
                        a uniform permutation are a simple random sample of eligible units.)
  Stage 2 (2026-12-09)  Block B: per stratum (mechanical class x sponsor), a seeded
                        permutation; draw the allocated number. The 'ambiguous' stratum
                        (mixed / regression model, baseline role unstated) reuses the 20
                        trials already coded under an earlier design: the first 20
                        Phase 3 / 2-3 draws of a permutation (seed 20261208) of all-phase
                        trials with an ambiguous posted analysis and a SAP. Strata are then
                        interleaved in random order (seed 20261209) so that a trial's
                        position says nothing about its class.
  Stage 3 (2026-12-14)  Expansion, sized by a power calculation:
                        Block A: + the next 100 industry trials of the stage-1 permutation
                        (after draw 100, skipping registry-TERMINATED trials).
                        Block B: + every remaining non-industry 'adj' trial (census) and
                        + the next 16 non-industry 'ambiguous' trials of the seed-20261208
                        permutation, interleaved (seed '20261214-ext1'), numbered 101 onward.

Coder labels are the block letter plus draw_order (A1, A2, ..., B1, B2, ...).
Registry-TERMINATED trials stay in the sample files and are dropped in the analysis.

Output: data/sample_blockA.csv, data/sample_blockB.csv
"""
import random

import pandas as pd

from registry import DATA

PHASE_3 = ["PHASE3", "PHASE2/PHASE3"]
AMBIGUOUS = ["mixed_unstated", "regression_unstated"]

# Block B allocation: (mechanical class, industry) -> number drawn in stage 2
B_ALLOCATION = {("adj", True): 30, ("adj", False): 10,
                ("unadj", True): 15, ("unadj", False): 15,
                ("other", True): 5, ("other", False): 5}


def shuffled(frame, seed):
    """Rows of `frame` in the order of a seeded random permutation."""
    order = list(range(len(frame)))
    random.Random(seed).shuffle(order)
    return frame.iloc[order].reset_index(drop=True)


trials = pd.read_csv(DATA / "trials.csv", keep_default_na=False)
trials["industry"] = trials.industry.eq("True") | trials.industry.eq(True)
trials["has_sap"] = trials.has_sap.eq("True") | trials.has_sap.eq(True)
terminated = set(trials.nct[trials.status == "TERMINATED"])

# Sampling frames (built from the broad change screen, sorted by NCT number)
frame_A = trials[(trials.posted_class == "no_analysis") & trials.has_sap].sort_values("nct")
frame_ambiguous_all_phases = trials[trials.posted_class.isin(AMBIGUOUS) & trials.has_sap].sort_values("nct")
frame_B = trials[trials.phase.isin(PHASE_3) & trials.posted_class.isin(["adj", "unadj", "other"] + AMBIGUOUS)
                 & trials.has_sap].sort_values("nct").copy()
frame_B["mech_class"] = frame_B.posted_class.replace({c: "ambiguous" for c in AMBIGUOUS})


# ---------------------------------------------------------------------------
# Block A
# ---------------------------------------------------------------------------
ranked_A = shuffled(frame_A, 20261207)
eligible_A = ranked_A[ranked_A.phase.isin(PHASE_3)].copy()
eligible_A["draw_order"] = range(1, len(eligible_A) + 1)

# stage 1: draws 1-100 main, 101-115 reserve
eligible_A["set"] = None
eligible_A["wave"] = None
eligible_A.loc[eligible_A.draw_order <= 100, ["set", "wave"]] = ["main", "orig"]
eligible_A.loc[eligible_A.draw_order.between(101, 115), ["set", "wave"]] = ["reserve", "orig"]

# stage 3: the next 100 industry trials after draw 100 (industry reserves become main)
next_industry = eligible_A[(eligible_A.draw_order > 100) & eligible_A.industry
                           & ~eligible_A.nct.isin(terminated)].head(100)
eligible_A.loc[next_industry.index, ["set", "wave"]] = ["main", "ext1"]

sample_A = eligible_A[eligible_A.set.notna()]
sample_A = sample_A[["nct", "draw_order", "set", "wave", "industry"]]


# ---------------------------------------------------------------------------
# Block B
# ---------------------------------------------------------------------------
# The earlier design's permutation of ambiguous trials (all phases), restricted to Phase 3 / 2-3
old_ambiguous = shuffled(frame_ambiguous_all_phases, 20261208)
old_ambiguous = old_ambiguous[old_ambiguous.phase.isin(PHASE_3)].copy()
old_ambiguous["old_draw"] = range(1, len(old_ambiguous) + 1)

# stage 2: allocated draws per stratum
strata = []
for (mech_class, industry), n in B_ALLOCATION.items():
    stratum = frame_B[(frame_B.mech_class == mech_class) & (frame_B.industry == industry)]
    drawn = shuffled(stratum, f"20261209-{mech_class}-{industry}").head(n).copy()
    drawn["stratum_draw"] = range(1, len(drawn) + 1)
    drawn["stratum_size"] = len(stratum)
    strata.append(drawn)

reused = old_ambiguous[old_ambiguous.old_draw <= 20]
ambiguous = frame_B[frame_B.nct.isin(reused.nct)].copy()
ambiguous["stratum_draw"] = ambiguous.nct.map(dict(zip(reused.nct, reused.old_draw)))
ambiguous["stratum_size"] = (frame_B.mech_class == "ambiguous").sum()
strata.append(ambiguous)

stage_2 = shuffled(pd.concat(strata, ignore_index=True), 20261209)
stage_2["draw_order"] = range(1, len(stage_2) + 1)
stage_2["wave"] = "orig"

# stage 3: census of non-industry 'adj', plus the next 16 non-industry 'ambiguous'
adj_non_industry = frame_B[(frame_B.mech_class == "adj") & ~frame_B.industry]
census = shuffled(adj_non_industry, "20261209-adj-False")
census["stratum_draw"] = range(1, len(census) + 1)
census["stratum_size"] = len(adj_non_industry)
census = census[~census.nct.isin(stage_2.nct) & ~census.nct.isin(terminated)]

# 'next' = continue the old ambiguous permutation, counting draws among its first 115 eligible
ambiguous_frame = frame_B[frame_B.mech_class == "ambiguous"].set_index("nct")
continuation = old_ambiguous[(old_ambiguous.old_draw <= 115) & old_ambiguous.nct.isin(ambiguous_frame.index)
                             & ~old_ambiguous.industry & ~old_ambiguous.nct.isin(stage_2.nct)
                             & ~old_ambiguous.nct.isin(terminated)].head(16)
more_ambiguous = ambiguous_frame.loc[continuation.nct].reset_index()
more_ambiguous["stratum_draw"] = continuation.old_draw.values
more_ambiguous["stratum_size"] = len(ambiguous_frame)

stage_3 = shuffled(pd.concat([census, more_ambiguous], ignore_index=True), "20261214-ext1")
stage_3["draw_order"] = range(stage_2.draw_order.max() + 1, stage_2.draw_order.max() + 1 + len(stage_3))
stage_3["wave"] = "ext1"

sample_B = pd.concat([stage_2, stage_3], ignore_index=True)
sample_B = sample_B[["nct", "draw_order", "wave", "industry", "mech_class", "stratum_draw", "stratum_size"]]


# ---------------------------------------------------------------------------
sample_A.to_csv(DATA / "sample_blockA.csv", index=False)
sample_B.to_csv(DATA / "sample_blockB.csv", index=False)
print(f"Block A: {len(sample_A)} rows ({(sample_A.set == 'main').sum()} main); "
      f"Block B: {len(sample_B)} rows")
