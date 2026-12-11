# Improvement report: Writing Code vs. Shipping Code

| | |
|---|---|
| Study | Writing Code vs. Shipping Code: Productivity Effects across Generations of AI Coding Tools |
| Authors | Mert Demirer, Leon Musolff and Liyuan Yang, 2026 |
| Version used | NBER Working Paper 35275, version of 6 September 2026 |
| Census score before | 3 of 7: method described in detail, no code or data published |
| Census score after | 4 of 7: code written by the census project, not run on the authors' data; mark "our code" |
| Date | 10 December 2026 |
| Done by | Claude Opus 5.5 (search, plan, code and checks), under the census project's improvement protocol |
| Cost | 11.77 dollars at list prices: 4.85 for the search and plan, 6.92 for the code and checks |

## 1. Summary
The paper measures how three generations of AI coding tools (autocomplete, then sync agents, then async agents) changed
developers' weekly commits. Its main output is the cumulative effect: 30, 180 and 240 percent (Table 6 sums to 30.2,
183.4 and 244.1). The authors published no code and the data are private. This repository adds Python code for the
chain from the raw records to those sums. The study moves from 3 to 4 of 7: code now exists, though it cannot be run
without the data.

## 2. What the authors published
The paper only. Footnote 45 says the matching seeds are recorded for replication, with no address; the census
project's lead ruled that this does not name code. See `original/README.md`.

## 3. What was improved
Five scripts: the weekly commit panel, the treated samples with the counts after each step of the appendix table, the
matching of each adopter to a control active one year earlier, the event-study regression (the paper's equation 34) for
autocomplete and the pooled sync and async rows, and the running sums. The seeds are switches.

## 4. How it was checked
Nothing can be compared with the paper: the data are private. The paper's own numbers add up: 30.2 + 153.2 = 183.4,
183.4 + 60.7 = 244.1, and 1 + 2.441 = 3.44 against the 3.4 times of Figure 1; the pair counts of the appendix are
asserted in the code. A test on made-up files ran every script end to end and passed 17 of its 18 checks (`test/RESULT.txt`): matching
replayed from the raw files, normalized pre-period means exactly 1, planted effects inside their 95 percent intervals,
and coverage of the intervals over 40 draws between 0.88 and 1.00 for each row. One check (8b) asks six 95 percent
intervals on two further draws all to cover their planted effects; that fails about one time in four by chance alone,
and it failed here. The census project ran the test again from this
repository's copy, with the same result. No number from the made-up files is kept.

## 5. What it does not do
It does not reproduce Table 6. It covers the main output's chain only: not the other outcomes, the per-tool rows, the
weekly event study or the collection of GitHub data.

## 6. Choices the paper does not state
All in `improved/out/choices.tsv`. The main ones: the seeds (the authors' values are unknown); weeks outside a member's
active span censored; the small-sample correction of the clustered errors as fixest's documented default; for the
async rows, a control outcome of 0 and values normalized by the treated developer's pre-period commits.

## 7. How to get the data
The authors' data are private. The repository holds no data.

## 8. How to run it
Python 3; the commands are in `improved/README.md`.

## 9. Files
`original/README.md`: what the authors published. `improved/code/`: the scripts. `improved/out/`: the input layout,
the choices and the checks. `improved/test/`: the test on made-up files.
