"""Step 7. Extract, per trial arm, the posted standard deviations needed to estimate the
variance reduction from baseline adjustment (used in 3_analysis/04_variance_reduction.R).

For one outcome measure and one arm we need three SDs of the same measure:
  s_b  at baseline,  s_f  at follow-up,  s_d  of the change from baseline.
They identify the baseline / follow-up correlation without assuming equal variances.

Where the three values come from (all trials in the snapshot, any phase):
  within   one outcome measure whose rows (classes / categories) include a baseline
           value, a follow-up value and an absolute change (percent change is skipped:
           its SD is on another scale). With several follow-up times, the one whose time
           label matches the change row is used, else the last.
  paired   a level outcome (baseline + follow-up rows) and a separate change outcome of
           the same measure: same arms and unit, nearly the same title once change / time
           words are removed (Jaccard >= 0.75 on remaining words, no differing period or
           population words), matching follow-up time when one is given.
Only outcomes with paramType MEAN and dispersion 'Standard Deviation' are used; global
impression of change ratings are skipped (they rate change, they are not a change).

One outcome per trial: the first usable PRIMARY outcome, else the first usable SECONDARY.
'Usable' = at least one arm whose three SDs are mutually consistent (implied |r| < 1).

Follow-up length: the outcome's registered time frame, read as the longest time it
mentions (days, weeks, months or years), in weeks; blank if it gives no usable time.

Output: data/vr_arms.csv  one row per arm: nct, group, outcome, outcome_type, source,
        s_b, s_f, s_d, time_frame, followup_weeks
"""
import re

import pandas as pd

import registry as R

BASELINE = re.compile(r"\bbaseline\b|\bday ?-?(0|1)\b|\bweek ?0\b|\bscreening\b|\bpre-?(dose|treatment|operative|study)\b|\bvisit ?1\b", re.I)
CHANGE = re.compile(r"\bchange|\bdifference|\bdelta\b|\bcfb\b", re.I)
RATING_OF_CHANGE = re.compile(r"impression of (change|improvement)|global (rating|impression)|\bp?gic\b|\bcgi-?i\b", re.I)
PERCENT = re.compile(r"percent|%", re.I)
NUMBER = re.compile(r"(\d+(?:\.\d+)?)")
TIME = re.compile(r"\b(day|week|month|year)s?\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)[\s-]*(day|week|month|year)s?\b", re.I)
WEEKS_PER = {"day": 1 / 7, "week": 1, "month": 52.18 / 12, "year": 52.18}

TITLE_STOPWORDS = set("change changes from baseline in to at the of and mean absolute week weeks month months day days visit end "
                      "score scores total treatment period double blind randomization study participants with by for a an".split())
PERIOD_WORDS = {"open-label", "open", "label", "extension", "titration", "maintenance", "follow-up", "adult", "child", "older",
                "caregiver", "parent", "pre-dialysis", "post-dialysis", "postdose", "predose", "placebo", "run-in"}


def to_number(x):
    try:
        return float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None


def rows_of(outcome):
    """(row label, {groupId: SD}) for every class / category row of an outcome measure."""
    out = []
    for cls in outcome.get("classes", []):
        for cat in cls.get("categories", []):
            label = " ".join(x for x in (cls.get("title", ""), cat.get("title", "")) if x).strip()
            sds = {m["groupId"]: to_number(m.get("spread")) for m in cat.get("measurements", [])}
            out.append((label, sds))
    return out


def time_of(label):
    numbers = NUMBER.findall(label)
    return numbers[-1] if numbers else None


def followup_weeks(time_frame):
    """Longest time mentioned in a registered time frame, in weeks (None if none)."""
    weeks = [float(m[1] or m[2]) * WEEKS_PER[(m[0] or m[3]).lower()] for m in TIME.findall(time_frame or "")]
    return round(max(weeks), 1) if weeks else None


def is_sd_mean(outcome):
    return outcome.get("paramType") == "MEAN" and outcome.get("dispersionType") == "Standard Deviation"


def within_outcome(outcome):
    """(baseline row, follow-up row, change row) from one outcome measure, or None."""
    rows = [r for r in rows_of(outcome) if r[0]]
    baseline = [r for r in rows if BASELINE.search(r[0]) and not CHANGE.search(r[0])]
    change = [r for r in rows if CHANGE.search(r[0]) and not PERCENT.search(r[0])]
    followup = [r for r in rows if not BASELINE.search(r[0]) and not CHANGE.search(r[0]) and not PERCENT.search(r[0])]
    if not baseline or not change or not followup:
        return None
    change_row = change[-1]
    t = time_of(change_row[0])
    same_time = [r for r in followup if t and time_of(r[0]) == t]
    return baseline[0], (same_time[-1] if same_time else followup[-1]), change_row


def title_words(title):
    return {w for w in re.findall(r"[a-z][a-z0-9-]+", title.lower()) if w not in TITLE_STOPWORDS}


def level_rows(outcome):
    """(baseline row, follow-up rows) of a level-only outcome, or None."""
    rows = [r for r in rows_of(outcome) if r[0]]
    if any(CHANGE.search(label) for label, _ in rows) or CHANGE.search(outcome.get("title", "")):
        return None
    baseline = [r for r in rows if BASELINE.search(r[0])]
    followup = [r for r in rows if not BASELINE.search(r[0]) and not PERCENT.search(r[0])]
    return (baseline[0], followup) if baseline and followup else None


def change_rows(outcome):
    """Rows of a change-only outcome, or None."""
    title = outcome.get("title", "")
    if PERCENT.search(title) or not CHANGE.search(title) or RATING_OF_CHANGE.search(title):
        return None
    rows = rows_of(outcome)
    if any(BASELINE.search(label) and not CHANGE.search(label) for label, _ in rows if label):
        return None   # mixed outcome: handled by within_outcome()
    return rows


def paired_outcomes(outcomes):
    """Yield (change outcome, level outcome, (baseline row, follow-up row, change row))."""
    candidates = [o for o in outcomes if is_sd_mean(o)]
    levels = [(o, level_rows(o)) for o in candidates]
    for outcome_type in ("PRIMARY", "SECONDARY"):
        for change_outcome in candidates:
            changes = change_rows(change_outcome)
            if not changes or change_outcome.get("type") != outcome_type:
                continue
            words_c = title_words(change_outcome.get("title", ""))
            for level_outcome, level in levels:
                if not level or level_outcome is change_outcome:
                    continue
                if level_outcome.get("unitOfMeasure", "").lower() != change_outcome.get("unitOfMeasure", "").lower():
                    continue
                words_l = title_words(level_outcome.get("title", ""))
                if not words_c or not words_l or len(words_c & words_l) / len(words_c | words_l) < 0.75:
                    continue
                if (words_c ^ words_l) & PERIOD_WORDS:
                    continue
                baseline, followups = level
                change_row = changes[-1]
                t = time_of(change_outcome.get("title", "") + " " + (change_row[0] or ""))
                same_time = [r for r in followups if t and time_of(r[0]) == t]
                if t and not same_time and len(followups) > 1:
                    continue
                if set(baseline[1]) != set(change_row[1]):
                    continue
                yield change_outcome, level_outcome, (baseline, same_time[-1] if same_time else followups[-1], change_row)


def arms(nct, outcome, source, baseline, followup, change):
    out = []
    for group in baseline[1]:
        if group not in followup[1] or group not in change[1]:
            continue
        s_b, s_f, s_d = baseline[1][group], followup[1][group], change[1][group]
        if all(x and x > 0 for x in (s_b, s_f, s_d)):
            out.append({"nct": nct, "group": group, "outcome": outcome.get("title", "")[:120],
                        "outcome_type": outcome.get("type"), "source": source, "s_b": s_b, "s_f": s_f, "s_d": s_d,
                        "time_frame": outcome.get("timeFrame", "")[:120],
                        "followup_weeks": followup_weeks(outcome.get("timeFrame", ""))})
    return out


def consistent(arm):
    """The three SDs imply a correlation strictly between -1 and 1."""
    r = (arm["s_b"] ** 2 + arm["s_f"] ** 2 - arm["s_d"] ** 2) / (2 * arm["s_b"] * arm["s_f"])
    return -1 < r < 1


def trial_arms(st):
    nct, outcomes = R.nct_id(st), R.outcome_measures(st)
    for outcome_type in ("PRIMARY", "SECONDARY"):
        for outcome in outcomes:
            if outcome.get("type") != outcome_type or not is_sd_mean(outcome) or RATING_OF_CHANGE.search(outcome.get("title", "")):
                continue
            rows = within_outcome(outcome)
            if rows:
                found = arms(nct, outcome, "within", *rows)
                if any(consistent(a) for a in found):
                    return found
    for change_outcome, level_outcome, rows in paired_outcomes(outcomes):
        found = arms(nct, change_outcome, "paired: " + level_outcome.get("title", "")[:80], *rows)
        if any(consistent(a) for a in found):
            return found
    return []


def main():
    rows = [arm for st in R.iter_trials() for arm in trial_arms(st)]
    out = pd.DataFrame(rows)
    out.to_csv(R.DATA / "vr_arms.csv", index=False)
    print(f"{len(out)} arms from {out.nct.nunique()} trials written to data/vr_arms.csv")


if __name__ == "__main__":
    main()
