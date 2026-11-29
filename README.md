# Overleaf Time Estimator

Estimates how much time each collaborator spent on an Overleaf project, and how much text each person contributed, based on the project's edit history.

- `overleaf_tid.py` fetches the history and computes the estimates.
- `overleaf_plot.py` turns the results into charts.

## Requirements

- Python 3.8+
- `requests` (for fetching) and `matplotlib` (for plotting)

```bash
python -m venv venv
source venv/bin/activate
pip install requests matplotlib
```

## Setup

Open `overleaf_tid.py` and fill in:

| Setting | Where to find it |
|---|---|
| `PROJECT_ID` | The project URL: `overleaf.com/project/<ID>` |
| `SESSION_COOKIE` | Your browser's `overleaf_session2` cookie for overleaf.com (DevTools → Application/Storage → Cookies) |
| `BASE` | Only change this if you use a self-hosted Overleaf instance |

> **Warning:** the session cookie gives full access to your Overleaf account. Never commit it or share it. Log out of Overleaf when you are done so the cookie stops working.

Optional tuning:

| Setting | Default | Meaning |
|---|---|---|
| `GAP_MIN` | `20` | A pause longer than this many minutes starts a new work session |
| `PAD_MIN` | `5` | Extra minutes added per session (reading/thinking before the first edit) |
| `BIG_PASTE` | `600` | A single insertion of at least this many characters is flagged as a large paste |
| `FETCH_DIFFS` | `True` | `False` = time estimate only (much faster); `True` = also count characters per person |

## Usage

```bash
python overleaf_tid.py   # fetch history and compute estimates
python overleaf_plot.py  # draw charts from the results
```

All results are written to the `output/` folder next to the scripts:

| File | Contents |
|---|---|
| `sammanfattning.csv` | Per person: estimated time (h), number of sessions, characters added and removed |
| `updates_raw.json` | The raw history fetched from Overleaf |
| `stora_inklistringar.csv` | Large pastes: time, person, file, length and the start of the text (only created if there are any) |
| `overleaf_tid.png` | Charts: hours per person, characters added, cumulative time, and a timeline of work sessions |

`output/` contains your collaborators' names and activity, so keep it out of version control.

## How the estimate works

1. Every edit in the history has a start and end time. Each person's edits are sorted and merged into **sessions**. If the gap between two edits is `GAP_MIN` minutes or less, they belong to the same session.
2. Each session counts as its duration plus `PAD_MIN` minutes. A person's estimated time is the sum of their sessions.
3. If `FETCH_DIFFS` is enabled, the script fetches the diff for every update and counts inserted and deleted characters per person.

## Limitations

- **Only time spent editing is counted.** Reading, compiling, or working outside Overleaf is not visible in the history.
- **Free Overleaf plans keep only about 24 hours of history.** If the oldest change the script prints is that recent, the project owner is on a free plan and the results cover only that window.
- Character counts measure volume, not quality. Pasted text counts the same as typed text, which is why large pastes are flagged separately.
- The script uses Overleaf's internal web endpoints, not a public API, so it may break if Overleaf changes them.
