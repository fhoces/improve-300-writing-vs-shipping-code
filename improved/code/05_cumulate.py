"""05_cumulate.py: cumulative effect of the three generations (Figure 1 and the abstract).

Reads OUT/table6_commits.csv. Writes OUT/cumulative.csv: generation, effect_pct (weeks 21-30 coefficient),
cumulative_pct (running sum: Autocomplete; plus Sync; plus Async), multiplier (1 + cumulative / 100).
The paper states the cumulation only in words: "cumulative effects of adopting all tools up to and including a
given generation" (TXT 144), "respective cumulative effects of 30%, 180%, and 240%" (TXT 44), and TXT 1616-1619.
With --paper, the same arithmetic is run on the printed Table 6 values (30.2, 153.2, 60.7; TXT 1839-1955).
"""
import argparse
import os

import pandas as pd

from common import read_table, write_table

ORDER = [("Autocomplete", "Autocomplete"), ("Sync Effect", "Sync agents"), ("Async Effect", "Async agents")]
PRINTED = {"Autocomplete": 30.2, "Sync Effect": 153.2, "Async Effect": 60.7}  # Table 6, Commits, weeks 21-30


def cumulate(effects):
    rows, run = [], 0.0
    for key, label in ORDER:
        run += effects[key]
        rows.append({"generation": label, "effect_pct": effects[key], "cumulative_pct": run,
                     "multiplier": 1 + run / 100})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--paper", action="store_true", help="run on the printed Table 6 values instead")
    a = ap.parse_args()
    if a.paper:
        res = cumulate(PRINTED)
        write_table(res, os.path.join(a.out, "cumulative_printed.csv"), False)
        print(res.round(3).to_string(index=False))
        return
    t, made_up = read_table(os.path.join(a.out, "table6_commits.csv"))
    t = t[t["bin"] == "weeks 21-30"].set_index("row")["coef_pct"]
    res = cumulate(t.to_dict())
    write_table(res, os.path.join(a.out, "cumulative.csv"), made_up)
    print("05_cumulate: cumulative.csv written to", a.out)


if __name__ == "__main__":
    main()
