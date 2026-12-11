# Improvement of "Writing Code vs. Shipping Code" (Demirer, Musolff and Yang)

NBER Working Paper 35275, version of 6 September 2026.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds the code of one improvement made by the census of quantitative analyses of AI and the US economy.
It was carried out on 10 December 2026. It holds code and no data.

## What is original and what is improved

| Folder | What it holds | Who wrote it |
|---|---|---|
| `original/` | A README: the authors published no code; the data are private | (nothing of the authors' to copy) |
| `improved/` | Python code for the chain to the cumulative effects of Table 6 (the weekly commit panel, the matching of adopters to controls, the event study for autocomplete, sync agents and async agents, the sums); the input layout; a test on made-up files; the list of choices | the census project |

## How to get the data

The Microsoft Copilot records are held by Microsoft and shared with the authors under agreement; the GitHub activity
was collected by the authors. Nothing was obtained in this improvement. The input layout the code expects is in
`improved/out/layout.md`.

## Running

Python 3 with numpy, pandas and statsmodels. The commands are in `improved/README.md`; `python3 test/run_test.py` runs
the test on made-up files. The census project ran the test again from this repository's copy, with the same result.
