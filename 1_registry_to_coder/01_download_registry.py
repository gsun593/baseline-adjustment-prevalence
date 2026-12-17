"""Step 1. Download every randomized interventional trial with posted results from the
ClinicalTrials.gov API v2 (public, no authentication).

Output: data/trials.jsonl.gz        one JSON record per trial (not in the repository: too large)
        data/snapshot.json          API version and counts, for reproducibility
        data/snapshot_trials.csv    the trials in the snapshot, with the date each record was
                                    last updated: the record of the snapshot kept in the repository

The analysis uses the snapshot of 2026-12-07 (48,683 trials). Usage:
  python 01_download_registry.py              run the query: a new snapshot, new numbers
  python 01_download_registry.py --from-list  download exactly the trials in
                                              data/snapshot_trials.csv, to rebuild the
                                              paper's snapshot; reports records updated since
  python 01_download_registry.py --list-only  write data/snapshot_trials.csv from an existing
                                              data/trials.jsonl.gz without downloading
"""
import csv
import gzip
import json
import sys
import time

import requests

from registry import DATA, TRIALS_JSONL

API = "https://clinicaltrials.gov/api/v2/studies"
QUERY = "AREA[StudyType]INTERVENTIONAL AND AREA[DesignAllocation]RANDOMIZED AND AREA[HasResults]true"
FIELDS = ",".join([
    "protocolSection.identificationModule",
    "protocolSection.statusModule",
    "protocolSection.sponsorCollaboratorsModule",
    "protocolSection.conditionsModule",
    "protocolSection.designModule",
    "protocolSection.outcomesModule",
    "protocolSection.referencesModule",
    "resultsSection.baselineCharacteristicsModule",
    "resultsSection.outcomeMeasuresModule",
    "documentSection",
])


def get_page(session, params):
    for attempt in range(5):
        response = session.get(API, params=params, timeout=120)
        if response.status_code == 200:
            return response.json()
        time.sleep(5 * (attempt + 1))
    response.raise_for_status()


TRIAL_LIST = DATA / "snapshot_trials.csv"


def last_update(study):
    return study["protocolSection"]["statusModule"].get("lastUpdatePostDateStruct", {}).get("date", "")


def download(session, params, out):
    """Write every page of results for params to out; return the number of studies."""
    n_written, total = 0, None
    while True:
        page = get_page(session, params)
        total = total or page.get("totalCount")
        for study in page["studies"]:
            out.write(json.dumps(study) + "\n")
            n_written += 1
        if not page.get("nextPageToken"):
            return n_written
        params["pageToken"] = page["nextPageToken"]
        time.sleep(0.5)


def write_trial_list():
    with gzip.open(TRIALS_JSONL, "rt") as source, open(TRIAL_LIST, "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["nct", "last_update_posted"])
        rows = sorted((json.loads(line)["protocolSection"]["identificationModule"]["nctId"],
                       last_update(json.loads(line))) for line in source)
        writer.writerows(rows)
    print(f"{len(rows)} trials listed in {TRIAL_LIST}")


def from_list(session):
    """Rebuild the snapshot from the trial list, 200 trials per request."""
    with open(TRIAL_LIST) as f:
        listed = {row["nct"]: row["last_update_posted"] for row in csv.DictReader(f)}
    ncts = sorted(listed)
    n_written = 0
    with gzip.open(TRIALS_JSONL, "wt") as out:
        for start in range(0, len(ncts), 200):
            batch = ncts[start:start + 200]
            n_written += download(session, {"filter.ids": ",".join(batch), "fields": FIELDS,
                                            "pageSize": 200}, out)
            print(f"{n_written}/{len(ncts)}", flush=True)
    with gzip.open(TRIALS_JSONL, "rt") as f:
        current = {json.loads(line)["protocolSection"]["identificationModule"]["nctId"]:
                   last_update(json.loads(line)) for line in f}
    missing = sorted(set(ncts) - set(current))
    updated = sorted(n for n in current if current[n] != listed[n])
    print(f"{len(missing)} listed trials no longer available: {missing[:20]}")
    print(f"{len(updated)} records updated since the snapshot; their current versions were "
          "downloaded, so results can differ slightly from the paper (earlier versions are in "
          "each record's history of changes on ClinicalTrials.gov)")
    return n_written


def main():
    if "--list-only" in sys.argv:
        write_trial_list()
        return
    session = requests.Session()
    api_version = session.get("https://clinicaltrials.gov/api/v2/version").json()
    if "--from-list" in sys.argv:
        n_written, total, query = from_list(session), None, f"trials listed in {TRIAL_LIST.name}"
    else:
        with gzip.open(TRIALS_JSONL, "wt") as out:
            n_written = download(session, {"filter.advanced": QUERY, "fields": FIELDS,
                                            "pageSize": 500, "countTotal": "true"}, out)
        total, query = n_written, QUERY
        write_trial_list()
    snapshot = {"api": api_version, "query": query, "n_downloaded": n_written, "totalCount": total}
    (DATA / "snapshot.json").write_text(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
