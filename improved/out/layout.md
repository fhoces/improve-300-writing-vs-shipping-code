# Input layout for the row 300 code

Four CSV files in one folder (the `--inputs` switch). Dates are ISO 8601; times may carry a time zone (read as
UTC). A file may start with the line `MADE UP, FOR EXECUTION ONLY`; every table built from such a file then carries
the same first line. "TXT n" is a line of the text of the September 2026 revision of NBER Working Paper 35275.

The code starts after the authors' collection steps (Appendix C): identifying adopters from CLAUDE.md commits,
agent pull requests and Microsoft records, reassigning GitHub Agent bot commits to the developers named in their
Co-authored-by trailers, and downloading the commit and pull request lists. Those steps are not built.

## events.csv: adoption events (TXT 876-908, Table 2; Appendix C.2)

| column | type | meaning | TXT |
|---|---|---|---|
| dev_id | text | GitHub numeric user id (the same id in every file) | 4447-4487 |
| tool | text | one of `autocomplete`, `github_sync`, `claude_code`, `github_agent`, `codex` | 876-908 |
| adoption_date | date | autocomplete: Copilot subscription start; github_sync: first use of Copilot agent mode (both from Microsoft records); claude_code: first commit to a CLAUDE.md file; github_agent: first pull request by copilot-swe-agent[bot] naming the developer; codex: first pull request on a `codex/` branch | 876-908, 916-990 |

All developers with an event for a tool, including control-pool members who adopt it (they are then never controls
for that tool, TXT 5000-5001). The earliest event per developer and tool is used.

## commits.csv: commits (Appendix C.4.1, C.4.3, C.4.15)

| column | type | meaning | TXT |
|---|---|---|---|
| dev_id | text | author (for GitHub Agent bot commits: each developer named as co-author, one line each) | 4499-4507, 4664-4672 |
| sha | text | commit sha; copies of one sha (forks) collapse to one commit per developer | 4509-4520 |
| repo | text | owner/repo of the copy | 4509-4520 |
| author_date | datetime | commit author date; sets the grid week | 4557-4560 |
| agent_pr | text | `none`, or `github_agent` / `codex` when the commit lies inside that agent's pull request | 4545-4556, 4674-4681 |
| in_list | 0 or 1 | 1 when the commit is in the developer's commit list (List commits endpoint, default branch); 0 for agent commits seen only inside agent pull requests | 4499-4507 |

Series built from it (01_panel.py): `commits` (distinct shas with in_list 1: matching, active span, history floor,
trim, the Autocomplete, Claude Code and GitHub Sync outcomes, and the async denominator), `human` (in_list 1 and
outside agent pull requests: the sync outcome of GitHub Agent and Codex adopters), `agent_github_agent` and
`agent_codex` (inside that agent's pull requests from its release date, 2025-05-19 and 2025-05-16: the async
outcomes).

## prs.csv: pull requests (Appendix C.4.2, C.4.6)

| column | type | meaning | TXT |
|---|---|---|---|
| dev_id | text | developer | 4526-4535 |
| pr_url | text | pull request address; duplicates collapse | 4534-4535 |
| created_at | datetime | creation time; sets the grid week | 4577-4586 |
| agent | text | `none` (developer-initiated), `codex` (on a codex/ branch, opened by the developer), `github_agent` (opened by the bot, attributed to the developer) | 4577-4586 |

Used only for the activity requirement (a commit and a pull request in the adoption or pseudo-adoption week): the
pull requests authored by the developer's login, `none` and `codex`.

## pool.csv: control pool (Appendix C.3)

| column | type | meaning | TXT |
|---|---|---|---|
| dev_id | text | an account of the control pool (GHArchive screen: twenty or more pushes over 2021-2025, plus a stratified sample of the others) | 4475-4487 |

Pool members need lines in commits.csv and prs.csv covering the year before each tool's treated window.
