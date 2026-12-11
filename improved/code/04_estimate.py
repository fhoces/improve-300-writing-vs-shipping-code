"""04_estimate.py: binned event study on matched pairs (Equation 34) for weekly commits: Autocomplete, the pooled
Sync Effect and the pooled Async Effect (the Commits column of Tables 5 and 6).

Reads WORK/panel.csv, WORK/devs.csv, WORK/pairs_<tool>.csv. Writes to OUT:
  table6_commits.csv   row, bin, coef_pct, se_pct, pairs, pair_weeks (Table 6 layout; counts as in Table OA-6)
  units_commits.csv    row, tool, pairs, pair_weeks (each tool's units inside a pooled row)
Sample (Appendix D.3, TXT 5042-5081): active span (weeks outside a member's span are censored, so the pair-week
drops), final six weeks of the panel dropped, event grid -52 to +52 around each member's own anchor, both members
observed at week -1, both with a positive pre-period mean. Normalization (Equation 31, TXT 5096-5114): each member's
outcome over its own mean of weeks -11 to -1; async outcomes over the treated developer's pre-period mean of
commits, control outcome 0 (TXT 1383-1386). Dependent variable winsorized at the 1st and 99th percentiles over the
grid (async: 99th percentile of positive values in weeks 0 and later, upper tail only; TXT 5188-5195).
Regression (Equation 34, TXT 5150-5166): bins 0, 1-10, 11-20, 21-30, indicators for weeks before -11 and after +30,
pair fixed effects (within transformation), errors clustered by pair (developer by tool in the pooled rows,
TXT 5131-5133, 5186).
"""
import argparse
import importlib
import os

import numpy as np
import pandas as pd

from common import GRID_HI, GRID_LO, PRE_FIRST, PRE_LAST, last_observed_week, read_flag, read_table, write_table

lookup = importlib.import_module("02_sample").lookup

# Row of Table 6 -> list of (tool, outcome series). Sync pool: commits outside agent pull requests for the two
# async tools (TXT 5179-5182); async pool: commits inside each agent's pull requests (TXT 5182-5183).
ROWS = {
    "Autocomplete": [("autocomplete", "commits")],
    "Sync Effect": [("claude_code", "commits"), ("github_sync", "commits"),
                    ("github_agent", "human"), ("codex", "human")],
    "Async Effect": [("github_agent", "agent_github_agent"), ("codex", "agent_codex")],
}
ASYNC_ROWS = {"Async Effect"}
REGS = ["b0", "b1_10", "b11_20", "b21_30", "g_pre", "g_post"]
BIN_LABEL = {"b0": "week 0", "b1_10": "weeks 1-10", "b11_20": "weeks 11-20", "b21_30": "weeks 21-30",
             "g_pre": "before -11", "g_post": "after +30"}


def observed(devs, ids, weeks, span_rule, last_obs):
    first = devs["span_first"].reindex(ids).to_numpy()
    last = devs["span_last"].reindex(ids).to_numpy()
    ok = (weeks >= 0) & (weeks <= last_obs)
    if span_rule == "censor":
        ok &= (weeks >= first) & (weeks <= last)
    return ok


def build_unit(tool, series, pairs, panel_ix, devs, is_async, span_rule, async_ctl_obs, last_obs):
    ks = np.arange(GRID_LO, GRID_HI + 1)
    n = len(pairs)
    k = np.tile(ks, n)
    tid = np.repeat(pairs["treated_id"].to_numpy(), len(ks))
    cid = np.repeat(pairs["control_id"].to_numpy(), len(ks))
    tw = np.repeat(pairs["t_star"].to_numpy(), len(ks)) + k
    cw = np.repeat(pairs["t_p"].to_numpy(), len(ks)) + k
    df = pd.DataFrame({"unit": np.repeat(tool + ":" + pairs["treated_id"].astype(str).to_numpy(), len(ks)),
                       "k": k, "obs_t": observed(devs, tid, tw, span_rule, last_obs),
                       "obs_c": observed(devs, cid, cw, span_rule, last_obs)})
    den = "commits" if is_async else series
    df["y_t"] = lookup(panel_ix, tid, tw, series)
    df["y_c"] = 0.0 if is_async else lookup(panel_ix, cid, cw, series)
    df["den_t"] = lookup(panel_ix, tid, tw, den)
    df["den_c"] = lookup(panel_ix, cid, cw, "commits" if is_async else series)
    pre = df[(df["k"] >= PRE_FIRST) & (df["k"] <= PRE_LAST)]
    g = pre.groupby("unit")
    info = pd.DataFrame({"m_t": g["den_t"].mean(), "m_c": g["den_c"].mean(),
                         "npre_t": g["obs_t"].sum(), "npre_c": g["obs_c"].sum()})
    at1 = df[df["k"] == -1].set_index("unit")
    info["ok1"] = at1["obs_t"] & at1["obs_c"]
    keep = info[info["ok1"] & (info["m_t"] > 0) & (info["m_c"] > 0)]
    # Pre window inside both spans for every kept pair: history floor at or before -11 and week -1 observed.
    assert (keep["npre_t"] == 11).all() and (keep["npre_c"] == 11).all(), "pre-period week outside a span"
    df = df[df["unit"].isin(keep.index)].copy()
    df["m_t"] = df["unit"].map(keep["m_t"])
    df["m_c"] = df["unit"].map(keep["m_c"])
    df["n_t"] = df["y_t"] / df["m_t"]
    df["n_c"] = 0.0 if is_async else df["y_c"] / df["m_c"]
    if not is_async:  # Equation 31: each member's normalized series averages 1 over weeks -11 to -1
        p = df[(df["k"] >= PRE_FIRST) & (df["k"] <= PRE_LAST)].groupby("unit")[["n_t", "n_c"]].mean()
        assert np.allclose(p.to_numpy(), 1.0), "normalized pre-period mean is not 1"
    both = df["obs_t"] & (df["obs_c"] if (not is_async or async_ctl_obs == "pair") else True)
    df = df[both]
    df["d"] = df["n_t"] - df["n_c"]
    return df[["unit", "k", "d"]]


def winsorize(d, k, is_async):
    if is_async:
        hi = np.percentile(d[(k >= 0) & (d > 0)], 99)
        return np.minimum(d, hi)
    lo, hi = np.percentile(d, [1, 99])
    return np.clip(d, lo, hi)


def regress(df, ssc):
    k = df["k"].to_numpy()
    X = np.column_stack([k == 0, (k >= 1) & (k <= 10), (k >= 11) & (k <= 20), (k >= 21) & (k <= 30),
                         k < PRE_FIRST, k > 30]).astype(float)
    y = df["d"].to_numpy()
    unit = df["unit"].to_numpy()
    codes, uniq = pd.factorize(unit)
    G = len(uniq)
    # Within transformation for the pair fixed effects.
    cnt = np.bincount(codes)
    ym = np.bincount(codes, weights=y) / cnt
    Xm = np.column_stack([np.bincount(codes, weights=X[:, j]) / cnt for j in range(X.shape[1])])
    yd = y - ym[codes]
    Xd = X - Xm[codes]
    XtX = Xd.T @ Xd
    beta = np.linalg.solve(XtX, Xd.T @ yd)
    u = yd - Xd @ beta
    S = np.column_stack([np.bincount(codes, weights=Xd[:, j] * u, minlength=G) for j in range(X.shape[1])])
    bread = np.linalg.inv(XtX)
    V = bread @ (S.T @ S) @ bread
    N, K = len(y), X.shape[1]
    if ssc == "fixest":
        # fixest default as read from its documentation (fixef.K = "nested", cluster.adj = TRUE); not verified
        # against fixest itself: the pair fixed effects are nested in the pair clusters and are not counted in K.
        V *= G / (G - 1) * (N - 1) / (N - K)
    return beta, np.sqrt(np.diag(V)), G, N


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--span", choices=["censor", "none"], default="censor",
                    help="censor: weeks outside a member's active span are dropped (baseline, TXT 5049-5055); "
                         "none: kept as zeros (robustness of Appendix E.2, TXT 5616-5619)")
    ap.add_argument("--ssc", choices=["fixest", "none"], default="fixest", help="small-sample correction")
    ap.add_argument("--async-control-obs", choices=["pair", "treated"], default="pair",
                    help="async rows: pair-week kept when both members are observed (pair) or the treated only")
    a = ap.parse_args()
    made_up = read_flag(a.work)
    panel, _ = read_table(os.path.join(a.work, "panel.csv"), dtype={"dev_id": str})
    devs, _ = read_table(os.path.join(a.work, "devs.csv"), dtype={"dev_id": str})
    panel_ix = panel.set_index(["dev_id", "week"]).sort_index()
    devs = devs.set_index("dev_id")
    last_obs = last_observed_week()

    table, units = [], []
    for row, members in ROWS.items():
        is_async = row in ASYNC_ROWS
        parts = []
        for tool, series in members:
            pairs, _ = read_table(os.path.join(a.work, f"pairs_{tool}.csv"),
                                  dtype={"treated_id": str, "control_id": str})
            u = build_unit(tool, series, pairs, panel_ix, devs, is_async, a.span, a.async_control_obs, last_obs)
            units.append({"row": row, "tool": tool, "pairs": u["unit"].nunique(), "pair_weeks": len(u)})
            parts.append(u)
        df = pd.concat(parts, ignore_index=True)
        df["d"] = winsorize(df["d"].to_numpy(), df["k"].to_numpy(), is_async)
        beta, se, G, N = regress(df, a.ssc)
        # Pooled rows: each developer-by-tool unit has its own pair; pairs add up over the stacked tools.
        assert G == sum(x["pairs"] for x in units if x["row"] == row), "pooled pairs differ from the sum of units"
        for j, r in enumerate(REGS):
            table.append({"row": row, "bin": BIN_LABEL[r], "coef_pct": 100 * beta[j], "se_pct": 100 * se[j],
                          "pairs": G, "pair_weeks": N})
    write_table(pd.DataFrame(table), os.path.join(a.out, "table6_commits.csv"), made_up)
    write_table(pd.DataFrame(units), os.path.join(a.out, "units_commits.csv"), made_up)
    print("04_estimate: table6_commits.csv and units_commits.csv written to", a.out)


if __name__ == "__main__":
    main()
