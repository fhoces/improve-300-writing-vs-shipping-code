"""Shared constants and helpers for the row 300 code (Demirer, Musolff and Yang, NBER WP 35275, revision of
September 2026). Line numbers "TXT n" refer to the text of that revision (census database/text/300/2.txt)."""
import datetime as dt
import os

import numpy as np
import pandas as pd

MADE_UP = "MADE UP, FOR EXECUTION ONLY"

# Weekly grid: fixed seven-day blocks anchored at 2020-01-01 (TXT 4989, footnote 44).
GRID_ANCHOR = dt.date(2020, 1, 1)
# Data run from January 2020 through May 2026 (TXT 844, 4437).
PANEL_END = dt.date(2026, 5, 31)
END_TRIM_WEEKS = 6  # final six calendar weeks dropped after the active span is computed (TXT 5056-5060)

TOOLS = ["autocomplete", "github_sync", "claude_code", "github_agent", "codex"]
# Treated windows, Table OA-3 (TXT 4029-4068). Month ranges read as first to last day.
WINDOWS = {
    "autocomplete": (dt.date(2022, 1, 1), dt.date(2022, 12, 31)),
    "github_sync": (dt.date(2025, 5, 1), dt.date(2025, 12, 31)),
    "claude_code": (dt.date(2025, 2, 1), dt.date(2025, 12, 31)),
    "github_agent": (dt.date(2025, 5, 1), dt.date(2025, 12, 31)),
    "codex": (dt.date(2025, 5, 1), dt.date(2025, 12, 31)),
}
# Tools observed in Microsoft records: commit and pull request required in the adoption week (TXT 4382-4386, 4975-4986).
SUBSCRIPTION_TOOLS = {"autocomplete", "github_sync"}
# Agent activity counted only from each agent's public release (TXT 4660-4664, 4674-4677).
AGENT_RELEASE = {"github_agent": dt.date(2025, 5, 19), "codex": dt.date(2025, 5, 16)}

PRE_FIRST, PRE_LAST = -11, -1      # pre-period, weeks -11 to -1 (TXT 5107-5110)
GRID_LO, GRID_HI = -52, 52          # event grid (TXT 5063-5071)
BOT_TOTAL, BOT_DAY = 100_000, 1_000  # bot scale (TXT 1013-1014, 4430-4434)


def week_of(dates):
    """Grid week index of each date (0 = the block starting 2020-01-01)."""
    d = pd.to_datetime(pd.Series(dates)).dt.tz_localize(None).dt.normalize()
    return ((d - pd.Timestamp(GRID_ANCHOR)).dt.days // 7).astype("int64").to_numpy()


def week_of_date(d):
    return (d - GRID_ANCHOR).days // 7


def last_observed_week(panel_end=PANEL_END, trim=END_TRIM_WEEKS):
    """Last grid week kept: the week containing the panel end, less the final six weeks."""
    return week_of_date(panel_end) - trim


def shift_back_one_year(d):
    """Calendar year back; February 29 maps to March 1 (footnote 44, TXT 4991-4993)."""
    try:
        return d.replace(year=d.year - 1)
    except ValueError:  # February 29
        return dt.date(d.year - 1, 3, 1)


def read_table(path, **kw):
    """Read a CSV that may carry the MADE UP header line; return (frame, made_up flag)."""
    with open(path) as f:
        first = f.readline().strip()
    made_up = first.startswith("MADE UP")
    df = pd.read_csv(path, skiprows=1 if made_up else 0, **kw)
    return df, made_up


def write_table(df, path, made_up):
    """Write a CSV; a table built from made-up inputs carries the MADE UP header line."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        if made_up:
            f.write(MADE_UP + "\n")
        df.to_csv(f, index=False)


def read_flag(work):
    p = os.path.join(work, "MADE_UP_FLAG")
    return os.path.exists(p)


def set_flag(work, made_up):
    p = os.path.join(work, "MADE_UP_FLAG")
    if made_up:
        with open(p, "w") as f:
            f.write(MADE_UP + "\n")
    elif os.path.exists(p):
        os.remove(p)
