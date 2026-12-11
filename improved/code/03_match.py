"""03_match.py: one-to-one matching of each adopter to a control active one year earlier (Appendix D.2).

Reads INPUTS/pool.csv, INPUTS/events.csv, WORK/panel.csv, WORK/devs.csv, WORK/treated_<tool>.csv. Writes to WORK:
  pairs_<tool>.csv   order (processing position), treated_id, control_id, t_star, t_p, pre_t, pre_c, diff
  match_counts.csv   tool, adopters, matched, unmatched
Design (TXT 4964-5039): pseudo-adoption week t_p = grid week containing the adoption date shifted back one
calendar year; eligible controls never adopt the tool in its treated window, have a commit and a pull request in
week t_p, and a week with positive commits at or before t_p - 11; adopters are processed in random order; each
takes the available eligible control with the smallest absolute difference in commits over weeks -11 to -1;
ties broken at random; without replacement within a tool. The authors' seeds (footnote 45) are not published:
--order-seed and --tie-seed stand in for them.
"""
import argparse
import bisect
import os

import numpy as np
import pandas as pd

from common import PRE_FIRST, TOOLS, WINDOWS, read_flag, read_table, shift_back_one_year, week_of_date, write_table

import importlib
_s = importlib.import_module("02_sample")
window_sum = _s.window_sum


def eligible_at(panel, panel_ix, devs, pool, excluded, tp):
    """Eligible controls at pseudo week tp with their pre-period commits."""
    wk = panel[(panel["week"] == tp) & (panel["commits"] > 0) & (panel["prs_list"] > 0)]
    cand = wk["dev_id"]
    cand = cand[cand.isin(pool) & ~cand.isin(excluded)]
    first = devs["span_first"].reindex(cand)
    cand = cand[(first.to_numpy() <= tp + PRE_FIRST)]
    pre = window_sum(panel_ix, cand.to_numpy(), np.full(len(cand), tp), "commits")
    return pd.DataFrame({"dev_id": cand.to_numpy(), "pre": pre})


def match_tool(tool, treated, panel, panel_ix, devs, pool, excluded, order_seed, tie_seed):
    tool_ix = TOOLS.index(tool)
    rng_order = np.random.default_rng([order_seed, tool_ix])
    rng_tie = np.random.default_rng([tie_seed, tool_ix])
    treated = treated.sort_values("dev_id").reset_index(drop=True)
    treated["t_p"] = [week_of_date(shift_back_one_year(d)) for d in treated["adoption_date"]]

    buckets = {}  # tp -> (sorted values, {value: sorted list of dev ids})
    for tp in sorted(treated["t_p"].unique()):
        el = eligible_at(panel, panel_ix, devs, pool, excluded, tp)
        b = {}
        for v, g in el.groupby("pre"):
            b[v] = sorted(g["dev_id"])
        buckets[tp] = (sorted(b), b)

    used = set()
    rows = []
    order = rng_order.permutation(len(treated))
    for pos, i in enumerate(order):
        r = treated.iloc[i]
        vals, b = buckets[r["t_p"]]
        x = r["pre_commits"]

        def avail(v):
            lst = [d for d in b[v] if d not in used]
            b[v] = lst  # purge used controls
            return lst

        j = bisect.bisect_left(vals, x)
        lo, hi = j - 1, j
        while lo >= 0 and not avail(vals[lo]):
            lo -= 1
        while hi < len(vals) and not avail(vals[hi]):
            hi += 1
        dl = abs(x - vals[lo]) if lo >= 0 else np.inf
        dh = abs(vals[hi] - x) if hi < len(vals) else np.inf
        if not np.isfinite(min(dl, dh)):
            rows.append((pos, r["dev_id"], None, r["t_star"], r["t_p"], x, np.nan, np.nan))
            continue
        cands = []
        if dl <= dh:
            cands += [(d, vals[lo]) for d in b[vals[lo]]]
        if dh <= dl:
            cands += [(d, vals[hi]) for d in b[vals[hi]]]
        cands = sorted(cands)
        ctl, pre_c = cands[rng_tie.integers(len(cands))]
        used.add(ctl)
        rows.append((pos, r["dev_id"], ctl, r["t_star"], r["t_p"], x, pre_c, abs(x - pre_c)))
    out = pd.DataFrame(rows, columns=["order", "treated_id", "control_id", "t_star", "t_p", "pre_t", "pre_c", "diff"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--order-seed", type=int, default=1, help="seed of the processing order (footnote 45; authors' value unknown)")
    ap.add_argument("--tie-seed", type=int, default=2, help="seed of the tie-break (footnote 45; authors' value unknown)")
    a = ap.parse_args()
    made_up = read_flag(a.work)

    pool, m = read_table(os.path.join(a.inputs, "pool.csv"), dtype={"dev_id": str})
    ev, m2 = read_table(os.path.join(a.inputs, "events.csv"), dtype={"dev_id": str})
    made_up = made_up or m or m2
    panel, _ = read_table(os.path.join(a.work, "panel.csv"), dtype={"dev_id": str})
    devs, _ = read_table(os.path.join(a.work, "devs.csv"), dtype={"dev_id": str})
    panel_ix = panel.set_index(["dev_id", "week"]).sort_index()
    devs = devs.set_index("dev_id")
    # Pool members with commit data, not bot scale (TXT 4481-4485).
    good = devs[(devs["n_commits"] > 0) & (devs["bot"] == 0)].index
    pool = pd.Index(pool["dev_id"]).intersection(good)
    ev["adoption_date"] = pd.to_datetime(ev["adoption_date"]).dt.date

    counts = []
    for tool in TOOLS:
        treated, _ = read_table(os.path.join(a.work, f"treated_{tool}.csv"), dtype={"dev_id": str})
        treated["adoption_date"] = pd.to_datetime(treated["adoption_date"]).dt.date
        lo, hi = WINDOWS[tool]
        e = ev[(ev["tool"] == tool) & (ev["adoption_date"] >= lo) & (ev["adoption_date"] <= hi)]
        excluded = set(e["dev_id"])
        pairs = match_tool(tool, treated, panel, panel_ix, devs, pool, excluded, a.order_seed, a.tie_seed)
        matched = pairs[pairs["control_id"].notna()]
        assert matched["control_id"].is_unique, "a control used twice within a tool"
        write_table(matched, os.path.join(a.work, f"pairs_{tool}.csv"), made_up)
        counts.append({"tool": tool, "adopters": len(treated), "matched": len(matched),
                       "unmatched": len(treated) - len(matched)})
    write_table(pd.DataFrame(counts), os.path.join(a.work, "match_counts.csv"), made_up)
    print("03_match: pairs written for", len(TOOLS), "tools")


if __name__ == "__main__":
    main()
