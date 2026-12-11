"""Execution test of the row 300 code on MADE UP files (FOR EXECUTION ONLY).

Writes made-up inputs and every output of the scripts under test/_run/, checks them, writes only "passed" or
"failed" per check to test/RESULT.txt, then deletes test/_run/ (use --keep to look at it; every table there carries
the MADE UP header line). No number from the made-up files is printed or written anywhere else.
"""
import argparse
import datetime as dt
import os
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(HERE, "..", "code")
sys.path.insert(0, CODE)
from common import MADE_UP, WINDOWS, shift_back_one_year  # noqa: E402

PLANTED = {"Autocomplete": 0.30, "Sync Effect": 1.50, "Async Effect": 0.60}
results = []


def check(label, ok):
    results.append(f"{label}: {'passed' if ok else 'failed'}")


def run(script, *args):
    r = subprocess.run([sys.executable, os.path.join(CODE, script), *args], capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-3000:])
    return r.returncode == 0


def rd(path):
    with open(path) as f:
        first = f.readline().strip()
    return pd.read_csv(path, skiprows=1 if first == MADE_UP else 0, dtype=str), first == MADE_UP


def gweek(s):
    s = pd.to_datetime(pd.Series(s), utc=True).dt.tz_localize(None).dt.normalize()
    return ((s - pd.Timestamp("2020-01-01")).dt.days // 7).to_numpy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--seed", type=int, default=20261210)
    ap.add_argument("--coverage", type=int, default=0, help="number of extra made-up draws for a coverage check")
    a = ap.parse_args()
    base = os.path.join(HERE, "_run")
    shutil.rmtree(base, ignore_errors=True)
    inp, work, out = (os.path.join(base, x) for x in ("inputs", "work", "out"))
    subprocess.run([sys.executable, os.path.join(HERE, "make_madeup.py"), inp, "--seed", str(a.seed)], check=True,
                   capture_output=True)

    ok = all([run("01_panel.py", "--inputs", inp, "--work", work),
              run("02_sample.py", "--inputs", inp, "--work", work),
              run("03_match.py", "--inputs", inp, "--work", work),
              run("04_estimate.py", "--work", work, "--out", out),
              run("05_cumulate.py", "--out", out)])
    check("1. the five scripts finish (default switches; includes the assertions in 04: each kept member's "
          "normalized commits average exactly 1 over weeks -11 to -1, every pre-period week inside both spans, "
          "pooled pairs equal the sum of their tools' units)", ok)
    if not ok:
        finish(base, a.keep)
        return

    # Raw made-up inputs, read independently of the code.
    cm, _ = rd(os.path.join(inp, "commits.csv"))
    pr, _ = rd(os.path.join(inp, "prs.csv"))
    ev, _ = rd(os.path.join(inp, "events.csv"))
    pool, _ = rd(os.path.join(inp, "pool.csv"))
    cm["in_list"] = cm["in_list"].astype(int)
    lst = cm[cm["in_list"] == 1].drop_duplicates(["dev_id", "sha"]).copy()
    lst["week"] = gweek(lst["author_date"])
    wk = lst.groupby(["dev_id", "week"]).size()
    pr = pr.drop_duplicates(["dev_id", "pr_url"]).copy()
    pr["week"] = gweek(pr["created_at"])
    prw = pr[pr["agent"].isin(["none", "codex"])].groupby(["dev_id", "week"]).size()
    first_pos = lst.groupby("dev_id")["week"].min()
    day_max = lst.groupby(["dev_id", lst["author_date"].str[:10]]).size().groupby("dev_id").max()

    panel, mu = rd(os.path.join(work, "panel.csv"))
    check("2. weekly commits equal the distinct shas of the commit list (fork copies collapsed)",
          panel["commits"].astype(int).sum() == len(lst))

    counts, _ = rd(os.path.join(work, "sample_counts.csv"))
    counts = counts.set_index("tool")
    ac = rd(os.path.join(work, "treated_autocomplete.csv"))[0]
    na = lambda v: pd.isna(v) or v == ""
    check("3. sample steps: out-of-window autocomplete events and late starters dropped; the subscription "
          "rule applied only to autocomplete and GitHub Sync",
          not ac["dev_id"].str.startswith("ow").any() and not ac["dev_id"].str.startswith("lt").any()
          and all(na(counts.loc[t, "active_at_adoption"]) for t in ("claude_code", "github_agent", "codex"))
          and all(float(counts.loc[t, "active_at_adoption"]) < float(counts.loc[t, "history_floor"])
                  for t in ("autocomplete", "github_sync")))

    good_pool = set(pool["dev_id"]) & set(first_pos.index) - {d for d, m in day_max.items() if m > 1000}
    all_ok = {"unique": True, "pseudo": True, "excluded": True, "nearest": True, "bot": True}
    for tool in WINDOWS:
        pairs, _ = rd(os.path.join(work, f"pairs_{tool}.csv"))
        tr, _ = rd(os.path.join(work, f"treated_{tool}.csv"))
        pairs = pairs.merge(tr[["dev_id", "adoption_date"]], left_on="treated_id", right_on="dev_id")
        all_ok["unique"] &= pairs["control_id"].is_unique
        all_ok["bot"] &= "pb_bot" not in set(pairs["control_id"])
        for r in pairs.itertuples():
            ad = dt.date.fromisoformat(r.adoption_date)
            sh = shift_back_one_year(ad)
            all_ok["pseudo"] &= int(r.t_p) == (sh - dt.date(2020, 1, 1)).days // 7 and \
                int(r.t_star) == (ad - dt.date(2020, 1, 1)).days // 7
        lo, hi = WINDOWS[tool]
        e = ev[ev["tool"] == tool]
        e = e[(pd.to_datetime(e["adoption_date"]).dt.date >= lo) & (pd.to_datetime(e["adoption_date"]).dt.date <= hi)]
        excl = set(e["dev_id"])
        all_ok["excluded"] &= not (set(pairs["control_id"]) & excl)
        # Replay the greedy match in its processing order with eligibility computed here from the raw files.
        used = set()
        elig_cache = {}
        for r in pairs.sort_values("order", key=lambda s: s.astype(int)).itertuples():
            tp = int(r.t_p)
            if tp not in elig_cache:
                el = {}
                for dv in good_pool - excl:
                    if wk.get((dv, tp), 0) > 0 and prw.get((dv, tp), 0) > 0 and first_pos[dv] <= tp - 11:
                        el[dv] = sum(wk.get((dv, tp + k), 0) for k in range(-11, 0))
                elig_cache[tp] = el
            el = elig_cache[tp]
            x = sum(wk.get((r.treated_id, int(r.t_star) + k), 0) for k in range(-11, 0))
            avail = {dv: v for dv, v in el.items() if dv not in used}
            best = min(abs(v - x) for v in avail.values())
            all_ok["nearest"] &= (r.control_id in avail) and abs(avail[r.control_id] - x) == best
            used.add(r.control_id)
    check("4. no control used twice within a tool", all_ok["unique"])
    check("5. each pair's pseudo-adoption week is the grid week of the adoption date one calendar year earlier",
          all_ok["pseudo"])
    check("6. no control adopts the same tool in its treated window; the bot-scale account is never a control",
          all_ok["excluded"] and all_ok["bot"])
    check("7. each control is, at its turn in the processing order, an available eligible control with the smallest "
          "difference in pre-period commits (replayed from the raw files)", all_ok["nearest"])

    t6, m6 = rd(os.path.join(out, "table6_commits.csv"))
    for c in ("coef_pct", "se_pct"):
        t6[c] = t6[c].astype(float)
    inside = []
    for row, b in PLANTED.items():
        for bn in ("weeks 1-10", "weeks 11-20", "weeks 21-30"):
            r = t6[(t6["row"] == row) & (t6["bin"] == bn)].iloc[0]
            inside.append(abs(r["coef_pct"] / 100 - b) <= 1.96 * r["se_pct"] / 100)
    check("8. each planted effect (Autocomplete, Sync, Async; bins 1-10, 11-20, 21-30) inside its 95 percent "
          "interval (fixed seed)", all(inside))

    cu, mc = rd(os.path.join(out, "cumulative.csv"))
    w = t6[t6["bin"] == "weeks 21-30"].set_index("row")["coef_pct"]
    run_sums = np.cumsum([w["Autocomplete"], w["Sync Effect"], w["Async Effect"]])
    check("9. cumulative rows equal the running sums of the weeks 21-30 coefficients, multipliers 1 plus the sum",
          np.allclose(cu["cumulative_pct"].astype(float), run_sums)
          and np.allclose(cu["multiplier"].astype(float), 1 + run_sums / 100))

    un, mu2 = rd(os.path.join(out, "units_commits.csv"))
    un["pairs"] = un["pairs"].astype(int)
    pp = t6.drop_duplicates("row").set_index("row")["pairs"].astype(int)
    check("10. pooled pairs equal the sum of the stacked tools' pairs (Sync: four tools; Async: two)",
          all(pp[r] == un.loc[un["row"] == r, "pairs"].sum() for r in pp.index)
          and (un["row"] == "Sync Effect").sum() == 4 and (un["row"] == "Async Effect").sum() == 2)
    check("11. every table written from made-up inputs carries the MADE UP header line",
          all([mu, m6, mc, mu2]) and all(rd(os.path.join(work, f))[1] for f in os.listdir(work)
                                         if f.endswith(".csv")))

    out2 = os.path.join(base, "out_switches")
    ok2 = all([run("04_estimate.py", "--work", work, "--out", out2, "--span", "none", "--ssc", "none",
                   "--async-control-obs", "treated"), run("05_cumulate.py", "--out", out2)])
    check("12. 04 and 05 finish with --span none --ssc none --async-control-obs treated", ok2)
    work3 = os.path.join(base, "work_seeds")
    shutil.copytree(work, work3)
    ok3 = run("03_match.py", "--inputs", inp, "--work", work3, "--order-seed", "7", "--tie-seed", "8")
    same = ok3 and all(
        set(rd(os.path.join(work3, f"pairs_{t}.csv"))[0]["treated_id"]) ==
        set(rd(os.path.join(work, f"pairs_{t}.csv"))[0]["treated_id"]) for t in WINDOWS)
    check("13. 03 finishes with other seeds (--order-seed 7 --tie-seed 8) and matches the same adopters", same)
    ok4 = run("05_cumulate.py", "--out", os.path.join(base, "paper"), "--paper")
    pc = pd.read_csv(os.path.join(base, "paper", "cumulative_printed.csv"))
    check("14. --paper: the printed Table 6 values give 30.2, 183.4 and 244.1 percent and 1.302, 2.834, 3.441",
          ok4 and np.allclose(pc["cumulative_pct"], [30.2, 183.4, 244.1]) and
          np.allclose(pc["multiplier"], [1.302, 2.834, 3.441]))
    # The planted-effect check again on two other made-up draws (other generator seeds).
    hits = []
    for sd in (a.seed + 1, a.seed + 2):
        b2 = os.path.join(base, f"draw{sd}")
        i2, w2, o2 = (os.path.join(b2, x) for x in ("inputs", "work", "out"))
        subprocess.run([sys.executable, os.path.join(HERE, "make_madeup.py"), i2, "--seed", str(sd)], check=True,
                       capture_output=True)
        ok5 = all([run("01_panel.py", "--inputs", i2, "--work", w2), run("02_sample.py", "--inputs", i2, "--work", w2),
                   run("03_match.py", "--inputs", i2, "--work", w2), run("04_estimate.py", "--work", w2, "--out", o2)])
        if not ok5:
            hits.append(False)
            continue
        t, _ = rd(os.path.join(o2, "table6_commits.csv"))
        for row, b in PLANTED.items():
            r = t[(t["row"] == row) & (t["bin"] == "weeks 21-30")].iloc[0]
            hits.append(abs(float(r["coef_pct"]) / 100 - b) <= 1.96 * float(r["se_pct"]) / 100)
    check("8b. weeks 21-30 planted effects inside their 95 percent intervals on two other made-up draws", all(hits))
    if a.coverage:
        from concurrent.futures import ThreadPoolExecutor
        seeds = [a.seed + 100 + i for i in range(a.coverage)]
        with ThreadPoolExecutor(4) as ex:
            res = list(ex.map(lambda sd: one_draw(base, sd), seeds))
        flat = {row: [h[row] for h in res if h is not None] for row in PLANTED}
        failed_runs = sum(h is None for h in res)
        for row, hs in flat.items():
            cov = np.mean(hs) if hs else 0
            check(f"15. coverage of the 95 percent interval of the weeks 21-30 coefficient, {row}, over {len(hs)} "
                  f"made-up draws, lies in 0.88 to 1.00", failed_runs == 0 and 0.88 <= cov <= 1.0)
    finish(base, a.keep)


def one_draw(base, sd):
    b2 = os.path.join(base, f"cov{sd}")
    i2, w2, o2 = (os.path.join(b2, x) for x in ("inputs", "work", "out"))
    subprocess.run([sys.executable, os.path.join(HERE, "make_madeup.py"), i2, "--seed", str(sd)], check=True,
                   capture_output=True)
    ok = all([run("01_panel.py", "--inputs", i2, "--work", w2), run("02_sample.py", "--inputs", i2, "--work", w2),
              run("03_match.py", "--inputs", i2, "--work", w2), run("04_estimate.py", "--work", w2, "--out", o2)])
    if not ok:
        return None
    t, _ = rd(os.path.join(o2, "table6_commits.csv"))
    hit = {}
    for row, b in PLANTED.items():
        r = t[(t["row"] == row) & (t["bin"] == "weeks 21-30")].iloc[0]
        hit[row] = abs(float(r["coef_pct"]) / 100 - b) <= 1.96 * float(r["se_pct"]) / 100
    shutil.rmtree(b2, ignore_errors=True)
    return hit


def finish(base, keep):
    with open(os.path.join(HERE, "RESULT.txt"), "w") as f:
        f.write("Execution test on MADE UP files (FOR EXECUTION ONLY). No number from them is recorded.\n\n")
        f.write("\n".join(results) + "\n")
        if any(r.startswith("8b.") for r in results):
            f.write("\nNote on 8b: it asks that all six intervals (three rows, two draws) cover the planted effect. "
                    "With six independent\n95 percent intervals that fails about one time in four by chance alone. "
                    "Check 15 (--coverage N: further draws,\none interval per row and draw) is the test of coverage.\n")
    if not keep:
        shutil.rmtree(base, ignore_errors=True)
    print("\n".join(results))


if __name__ == "__main__":
    main()
