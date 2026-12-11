# Code for "Writing Code vs. Shipping Code" (Demirer, Musolff and Yang), written from the paper

Study: Mert Demirer, Leon Musolff and Liyuan Yang, "Writing Code vs. Shipping Code: Productivity Effects Across
Generations of AI Coding Tools", NBER Working Paper 35275, May 2026, revised September 2026. The authors publish
no code and no data. This folder holds code written from the paper (Appendix C.4 and Appendix D) for its main
output: the effect of three generations of AI coding tools on weekly commits (Table 6, Commits column, weeks 21-30:
30.2, 153.2 and 60.7 percent) and their running sums, 30.2, 183.4 and 244.1 percent (Figure 1: 3.4x).

The code has not been run on the authors' data, which no one outside the authors and Microsoft holds. It was run
only on made-up files (test/), to show that it runs end to end and recovers planted effects. "TXT n" is a line of
the text of the September 2026 revision.

## Scripts (code/)

| script | does | writes |
|---|---|---|
| common.py | constants (weekly grid anchored at 2020-01-01, treated windows of Table OA-3, release dates of the agents, panel end), readers and writers | |
| 01_panel.py | commits deduplicated by sha; weekly counts per developer: commit list, commits outside agent pull requests, commits inside GitHub Agent and Codex pull requests; weekly pull requests; active span (first to last week with commits); bot-scale flag | WORK/panel.csv, WORK/devs.csv |
| 02_sample.py | treated sample of each tool: in window, with commit data, history floor, commit and pull request in the adoption week (autocomplete and GitHub Sync only), top-1% trim; counts after each step (Table OA-4) | WORK/treated_<tool>.csv, WORK/sample_counts.csv |
| 03_match.py | pseudo-adoption week one calendar year earlier; eligible controls; sequential greedy one-to-one matching on commits over weeks -11 to -1, random order, random tie-break | WORK/pairs_<tool>.csv, WORK/match_counts.csv |
| 04_estimate.py | event grid -52 to +52, pair rules, normalization by own pre-period mean (Equation 31), winsorizing, Equation 34 with pair fixed effects and errors clustered by pair, for Autocomplete, the pooled Sync Effect (Claude Code, GitHub Sync, GitHub Agent and Codex, the last two on commits outside agent pull requests) and the pooled Async Effect (GitHub Agent and Codex, commits inside agent pull requests, control outcome 0) | OUT/table6_commits.csv, OUT/units_commits.csv |
| 05_cumulate.py | running sums of the three weeks 21-30 coefficients and multipliers (1 plus the sum); `--paper` does the same on the printed values | OUT/cumulative.csv |

Not built (outside the main output): lines, files, pull request, repository and release outcomes, the per-tool rows,
the weekly (unbinned) event study, heterogeneity, placebo tools, the production-function calibration, the
marketplace series, and the collection of the data from the GitHub API and from Microsoft.

## Inputs

Four CSV files, described column by column in out/layout.md: events.csv (adoption events), commits.csv, prs.csv
(pull requests), pool.csv (control pool).

How to get them:
- GitHub data (commit and pull request lists, commit contents, agent pull requests, CLAUDE.md commits): public,
  through the GitHub REST API calls described in Appendix C (List commits by author, the commit endpoint, the
  pull request Search API, the pull requests of copilot-swe-agent[bot] and of codex/ branches), with the control
  pool screened from GHArchive (Appendix C.3). The authors collected 388 million commits for adopters and complete
  lists for 20.8 million pool accounts over months under API rate limits; at that scale the scripts need a large
  machine or a split by tool.
- Copilot subscription and usage records (the autocomplete and GitHub Sync adoption dates): confidential Microsoft
  data (TXT 852-858). Only Microsoft, through the authors, can grant access. Without them the Autocomplete row and
  the GitHub Sync part of the Sync row cannot be built, so the main output cannot be reached from public data.

## How to run

```
cd code
python3 01_panel.py   --inputs INPUTS --work WORK
python3 02_sample.py  --inputs INPUTS --work WORK
python3 03_match.py   --inputs INPUTS --work WORK [--order-seed 1 --tie-seed 2]
python3 04_estimate.py --work WORK --out OUT [--span censor|none] [--ssc fixest|none] [--async-control-obs pair|treated]
python3 05_cumulate.py --out OUT          # or: --out OUT --paper (printed values)
```

Python 3 with pandas and numpy.

## Switches

| switch | default | meaning | TXT |
|---|---|---|---|
| --order-seed, --tie-seed | 1, 2 | seeds of the processing order and the tie-break; the authors' seeds are "recorded for replication" but not published | 5038-5039 |
| --span | censor | censor: weeks outside a member's active span drop out; none: kept as zeros (the robustness run of Appendix E.2) | 5049-5060, 5616-5619 |
| --ssc | fixest | small-sample correction of the clustered errors, as fixest's default is documented (not verified against fixest) | 5195 |
| --async-control-obs | pair | async rows: a pair-week enters when both members are observed, or the treated only | 5042-5048, 5072-5075 |
| --trim-pct (02) | 99 | percentile above which adopters are trimmed by pre-period commits | 4390-4392 |

Every choice the paper leaves open is in out/choices.tsv, with the lines of the paper it rests on.

## Test (test/)

`python3 test/run_test.py` writes made-up inputs (every file starts "MADE UP, FOR EXECUTION ONLY") with planted
effects, runs the five scripts, checks them, writes only "passed" or "failed" per check to test/RESULT.txt and
deletes everything it wrote under test/_run/. `--coverage N` adds N more made-up draws for a coverage check of the
95 percent intervals. No number from the made-up files is kept.

## Other files

- out/layout.md: the input layout. out/choices.tsv: the choices. out/checks.txt: arithmetic on the printed values
  and the checks of the output layout against the paper. out/cumulative_printed.csv: that arithmetic as a table.
- gate/: the pages saved on 2026-12-10 while searching for the authors' materials (SOURCES.tsv gives address,
  date and hash). gate/author.pdf and gate/author.txt are a full copy of the paper and are never published.
