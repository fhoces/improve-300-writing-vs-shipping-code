"""Write MADE UP input files (events, commits, pull requests, pool) for an execution test of the row 300 code.

Every file starts with the line "MADE UP, FOR EXECUTION ONLY". Nothing in them describes real developers. Planted
effects (relative to each developer's own weekly commit rate, from the adoption week on): autocomplete +30%;
sync tools +150% on commits outside agent pull requests; async agents add commits inside agent pull requests at
60% of the developer's rate. Usage: python3 make_madeup.py DIR [--seed N]
"""
import argparse
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "code"))
from common import GRID_ANCHOR, MADE_UP, PANEL_END, week_of_date  # noqa: E402

PLANTED = {"autocomplete": 0.30, "sync": 1.50, "async": 0.60}


def d(s):
    return dt.date.fromisoformat(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--seed", type=int, default=20261210)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    os.makedirs(a.dir, exist_ok=True)
    W = week_of_date(PANEL_END)

    devs = []  # (dev_id, start_week, end_week, tool or None, adoption date or None)

    def add(prefix, n, start, end, tool=None, lo=None, hi=None):
        for i in range(n):
            adate = None
            if tool:
                adate = lo + dt.timedelta(days=int(rng.integers((hi - lo).days + 1)))
            devs.append([f"{prefix}{i:04d}", week_of_date(start), min(week_of_date(end), W), tool, adate])

    add("ac", 200, d("2020-03-01"), d("2023-12-31"), "autocomplete", d("2022-02-01"), d("2022-11-30"))
    add("gs", 130, d("2023-06-01"), d("2026-05-31"), "github_sync", d("2025-05-20"), d("2025-10-31"))
    add("cc", 90, d("2023-06-01"), d("2026-05-31"), "claude_code", d("2025-03-01"), d("2025-10-31"))
    add("ga", 90, d("2023-06-01"), d("2026-05-31"), "github_agent", d("2025-05-20"), d("2025-10-31"))
    add("cx", 90, d("2023-06-01"), d("2026-05-31"), "codex", d("2025-05-20"), d("2025-10-31"))
    # Codex adopters who are also in the control pool (late adoption): never a codex control, may serve other tools.
    add("cp", 12, d("2023-01-01"), d("2026-05-31"), "codex", d("2025-08-15"), d("2025-10-31"))
    add("pa", 450, d("2020-01-15"), d("2023-06-30"))   # control pool, one year before autocomplete
    add("pb", 450, d("2023-01-01"), d("2026-05-31"))   # control pool, one year before the 2025 tools
    add("lt", 10, d("2022-05-01"), d("2023-12-31"), "autocomplete", d("2022-06-01"), d("2022-06-30"))  # fail floor
    add("ow", 10, d("2020-03-01"), d("2023-12-31"), "autocomplete", d("2023-02-01"), d("2023-03-31"))  # out of window
    devs = pd.DataFrame(devs, columns=["dev_id", "start", "end", "tool", "adoption_date"])
    devs["rate"] = rng.gamma(15.0, 10.0 / 15.0, len(devs))

    crow, prow = [], []
    sha_n = [0]

    def new_sha():
        sha_n[0] += 1
        return f"{sha_n[0]:012x}"

    for r in devs.itertuples():
        tstar = week_of_date(r.adoption_date) if r.tool else None
        kind = None
        if r.tool == "autocomplete":
            kind = "autocomplete"
        elif r.tool in ("claude_code", "github_sync", "github_agent", "codex"):
            kind = "sync"
        for w in range(r.start, r.end + 1):
            lam = r.rate
            if tstar is not None and w >= tstar:
                lam *= 1 + PLANTED["autocomplete" if kind == "autocomplete" else "sync"]
            n = rng.poisson(lam)
            base = GRID_ANCHOR + dt.timedelta(weeks=int(w))
            days = rng.integers(0, 7, n)
            for x in range(n):
                crow.append((r.dev_id, new_sha(), f"o{r.dev_id}/r{x % 3}",
                             (base + dt.timedelta(days=int(days[x]))).isoformat() + "T12:00:00Z", "none", 1))
            if rng.random() < 0.6:
                prow.append((r.dev_id, f"https://x/pr/{r.dev_id}/{w}", (base + dt.timedelta(days=3)).isoformat()
                             + "T12:00:00Z", "none"))
            if r.tool in ("github_agent", "codex") and tstar is not None and w >= tstar:
                na = rng.poisson(PLANTED["async"] * r.rate)
                for x in range(na):
                    day = r.adoption_date if w == tstar else base + dt.timedelta(days=int(rng.integers(0, 7)))
                    crow.append((r.dev_id, new_sha(), f"o{r.dev_id}/r0", day.isoformat() + "T13:00:00Z", r.tool,
                                 int(rng.random() < 0.5)))
        if r.tool in ("github_agent", "codex"):  # the adoption event: the first agent pull request
            prow.append((r.dev_id, f"https://x/agentpr/{r.dev_id}", r.adoption_date.isoformat() + "T12:00:00Z",
                         r.tool))
    commits = pd.DataFrame(crow, columns=["dev_id", "sha", "repo", "author_date", "agent_pr", "in_list"])
    # Fork copies: same sha in another repository (must collapse to one commit).
    dup = commits.sample(frac=0.03, random_state=1).copy()
    dup["repo"] = "fork/" + dup["repo"]
    # A bot-scale account in the pool: 1,200 commits on one day.
    bot = pd.DataFrame({"dev_id": "pb_bot", "sha": [f"b{i:011x}" for i in range(1200)], "repo": "ob/r",
                        "author_date": "2024-03-05T10:00:00Z", "agent_pr": "none", "in_list": 1})
    commits = pd.concat([commits, dup, bot], ignore_index=True)
    prs = pd.DataFrame(prow, columns=["dev_id", "pr_url", "created_at", "agent"])
    prs = pd.concat([prs, prs.head(50)], ignore_index=True)  # duplicate listings
    ev = devs[devs["tool"].notna()][["dev_id", "tool", "adoption_date"]]
    pool = pd.DataFrame({"dev_id": list(devs.loc[devs["dev_id"].str[:2].isin(["pa", "pb", "cp"]), "dev_id"])
                         + ["pb_bot", "pb_nodata"]})

    for name, df in [("events", ev), ("commits", commits), ("prs", prs), ("pool", pool)]:
        with open(os.path.join(a.dir, f"{name}.csv"), "w") as f:
            f.write(MADE_UP + "\n")
            df.to_csv(f, index=False)
    print("made-up inputs written to", a.dir)


if __name__ == "__main__":
    main()
