"""01_panel.py: weekly developer panel and active spans.

Reads INPUTS/commits.csv and INPUTS/prs.csv (layout in out/layout.md). Writes to WORK:
  panel.csv     one line per developer and grid week with any activity (sparse; absent weeks are zeros):
                commits (commit list, distinct sha), human (commit list, outside agent pull requests),
                agent_github_agent, agent_codex (commits inside that agent's pull requests, from its release),
                prs_list (pull requests authored by the login), prs_dev (developer-initiated pull requests)
  devs.csv      one line per developer with commit data: span_first, span_last (first and last week with
                positive commits on the full panel), bot (bot-scale flag), n_commits
Paper: TXT 4499-4520 (commit list, dedup by sha), 4526-4535 (pull request list), 4545-4556 (agent split),
4577-4586 (pull request panel), 4651-4681 (async agents), 5049-5060 (active span), 1013-1014, 4430-4434 (bot scale).
"""
import argparse
import os

import numpy as np
import pandas as pd

from common import AGENT_RELEASE, BOT_DAY, BOT_TOTAL, read_table, set_flag, week_of, write_table


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args()
    os.makedirs(a.work, exist_ok=True)

    c, m1 = read_table(os.path.join(a.inputs, "commits.csv"), dtype={"dev_id": str, "sha": str, "repo": str})
    p, m2 = read_table(os.path.join(a.inputs, "prs.csv"), dtype={"dev_id": str, "pr_url": str})
    made_up = m1 or m2
    set_flag(a.work, made_up)

    c["agent_pr"] = c["agent_pr"].fillna("none")
    c["author_date"] = pd.to_datetime(c["author_date"], utc=True).dt.tz_localize(None)
    # One record per developer and sha: fork copies collapse to one canonical repository (TXT 4509-4520).
    # A commit is agent-authored if any copy lies in an agent pull request (TXT 4545-4556).
    c["is_agent"] = (c["agent_pr"] != "none").astype(int)
    c = c.sort_values(["dev_id", "sha", "is_agent", "repo"], ascending=[True, True, False, True])
    c = c.groupby(["dev_id", "sha"], as_index=False).agg(
        repo=("repo", "first"), author_date=("author_date", "min"), agent_pr=("agent_pr", "first"),
        in_list=("in_list", "max"))
    # Agent activity counts only from the agent's public release (TXT 4660-4664, 4674-4677).
    for tool, rel in AGENT_RELEASE.items():
        early = (c["agent_pr"] == tool) & (c["author_date"] < pd.Timestamp(rel))
        c.loc[early, "agent_pr"] = "none"
    c["week"] = week_of(c["author_date"])
    c = c[c["week"] >= 0]

    lst = c[c["in_list"] == 1]
    # Bot scale on the commit list (TXT 1013-1014, 4430-4434).
    per_day = lst.groupby(["dev_id", lst["author_date"].dt.date]).size().groupby("dev_id").max()
    n_commits = lst.groupby("dev_id").size()

    parts = {
        "commits": lst,
        "human": lst[lst["agent_pr"] == "none"],
        "agent_github_agent": c[c["agent_pr"] == "github_agent"],
        "agent_codex": c[c["agent_pr"] == "codex"],
    }
    series = [d.groupby(["dev_id", "week"]).size().rename(k) for k, d in parts.items()]

    p["agent"] = p["agent"].fillna("none")
    p = p.drop_duplicates(["dev_id", "pr_url"])  # TXT 4534-4535
    p["week"] = week_of(p["created_at"])
    p = p[p["week"] >= 0]
    series.append(p[p["agent"].isin(["none", "codex"])].groupby(["dev_id", "week"]).size().rename("prs_list"))
    series.append(p[p["agent"] == "none"].groupby(["dev_id", "week"]).size().rename("prs_dev"))

    panel = pd.concat(series, axis=1).fillna(0).astype("int64").reset_index()
    write_table(panel, os.path.join(a.work, "panel.csv"), made_up)

    pos = panel[panel["commits"] > 0].groupby("dev_id")["week"]
    devs = pd.DataFrame({"span_first": pos.min(), "span_last": pos.max()})
    devs["n_commits"] = n_commits.reindex(devs.index).fillna(0).astype(int)
    devs["bot"] = ((devs["n_commits"] > BOT_TOTAL) |
                   (per_day.reindex(devs.index).fillna(0) > BOT_DAY)).astype(int)
    devs = devs.reset_index().rename(columns={"index": "dev_id"})
    write_table(devs, os.path.join(a.work, "devs.csv"), made_up)
    print(f"01_panel: {len(devs)} developers with commit data, {len(panel)} active developer-weeks")


if __name__ == "__main__":
    main()
