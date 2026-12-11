"""02_sample.py: treated sample of each tool, with the count after each step (the steps of Table OA-4).

Reads INPUTS/events.csv and WORK/panel.csv, WORK/devs.csv. Writes to WORK:
  treated_<tool>.csv   dev_id, adoption_date, t_star (grid week of adoption), pre_commits (weeks -11 to -1)
  sample_counts.csv    tool and the count after each step
Steps (TXT 4355-4400, 1008-1016): unconditional; in window (Table OA-3); with commit data (commit list found,
not bot scale); history floor (a week with positive commits at or before event week -11); active at adoption
(commit and pull request in the adoption week, subscription tools only); top-1% trim on pre-period commits.
"""
import argparse
import datetime as dt
import os

import numpy as np
import pandas as pd

from common import (PRE_FIRST, PRE_LAST, SUBSCRIPTION_TOOLS, TOOLS, WINDOWS, read_flag, read_table, week_of,
                    write_table)


def lookup(panel_ix, devs, weeks, col):
    """Value of a panel column at (dev, week) pairs; absent pairs are 0."""
    idx = pd.MultiIndex.from_arrays([np.asarray(devs), np.asarray(weeks, dtype="int64")])
    return panel_ix[col].reindex(idx).fillna(0).to_numpy()


def window_sum(panel_ix, devs, anchors, col, lo=PRE_FIRST, hi=PRE_LAST):
    devs = np.asarray(devs)
    anchors = np.asarray(anchors, dtype="int64")
    total = np.zeros(len(devs))
    for k in range(lo, hi + 1):
        total += lookup(panel_ix, devs, anchors + k, col)
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--trim-pct", type=float, default=99.0,
                    help="drop adopters above this percentile of pre-period commits (TXT 4390-4392)")
    a = ap.parse_args()
    made_up = read_flag(a.work)

    ev, m = read_table(os.path.join(a.inputs, "events.csv"), dtype={"dev_id": str})
    made_up = made_up or m
    panel, _ = read_table(os.path.join(a.work, "panel.csv"), dtype={"dev_id": str})
    devs, _ = read_table(os.path.join(a.work, "devs.csv"), dtype={"dev_id": str})
    panel_ix = panel.set_index(["dev_id", "week"]).sort_index()
    devs = devs.set_index("dev_id")

    ev["adoption_date"] = pd.to_datetime(ev["adoption_date"]).dt.date
    ev = ev.sort_values("adoption_date").drop_duplicates(["dev_id", "tool"])  # earliest event per tool

    counts = []
    for tool in TOOLS:
        t = ev[ev["tool"] == tool].copy()
        row = {"tool": tool, "unconditional": len(t)}
        lo, hi = WINDOWS[tool]
        t = t[(t["adoption_date"] >= lo) & (t["adoption_date"] <= hi)]
        row["in_window"] = len(t)
        ok = devs.reindex(t["dev_id"])
        t = t[(ok["n_commits"].fillna(0).to_numpy() > 0) & (ok["bot"].fillna(1).to_numpy() == 0)]
        row["with_commit_data"] = len(t)
        t["t_star"] = week_of(t["adoption_date"])
        first = devs.loc[t["dev_id"], "span_first"].to_numpy()
        t = t[first <= t["t_star"].to_numpy() + PRE_FIRST]
        row["history_floor"] = len(t)
        if tool in SUBSCRIPTION_TOOLS:
            c0 = lookup(panel_ix, t["dev_id"], t["t_star"], "commits")
            p0 = lookup(panel_ix, t["dev_id"], t["t_star"], "prs_list")
            t = t[(c0 > 0) & (p0 > 0)]
            row["active_at_adoption"] = len(t)
        else:
            row["active_at_adoption"] = None  # not applied (TXT 4384-4389)
        t["pre_commits"] = window_sum(panel_ix, t["dev_id"], t["t_star"], "commits")
        if len(t):
            cut = np.percentile(t["pre_commits"], a.trim_pct)
            t = t[t["pre_commits"] <= cut]
        row["after_trim"] = len(t)
        counts.append(row)
        write_table(t[["dev_id", "adoption_date", "t_star", "pre_commits"]].sort_values("dev_id"),
                    os.path.join(a.work, f"treated_{tool}.csv"), made_up)
    counts = pd.DataFrame(counts)
    counts["active_at_adoption"] = counts["active_at_adoption"].astype("Int64")
    write_table(counts, os.path.join(a.work, "sample_counts.csv"), made_up)
    print("02_sample: treated samples written for", len(TOOLS), "tools")


if __name__ == "__main__":
    main()
