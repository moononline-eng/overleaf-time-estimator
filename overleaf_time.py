"""
Estimates working time and contribution per person from an Overleaf project's history.

Run:  pip install requests
      python overleaf_time.py

Fill in PROJECT_ID and SESSION_COOKIE below (NEVER share the cookie with anyone,
it gives full access to your account. Log out of Overleaf afterwards so it stops being valid).
"""
import csv
import json
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import requests

PROJECT_ID = "put id here"          # from the URL: overleaf.com/project/<ID>
SESSION_COOKIE = "put cookie here"           # value of the overleaf_session2 cookie
OUT = Path(__file__).parent / "output"  # all results are written here
OUT.mkdir(exist_ok=True)
BASE = "https://www.overleaf.com"       # change if you use another Overleaf instance

GAP_MIN = 20       # a pause longer than this = new work session
PAD_MIN = 5        # extra minutes per session (reading/thinking before the first edit)
BIG_PASTE = 600    # a single paste with more characters than this gets flagged
FETCH_DIFFS = True # False = time only (faster), True = also characters per person

s = requests.Session()
s.cookies.set("overleaf_session2", SESSION_COOKIE, domain=".overleaf.com")
s.headers["User-Agent"] = "Mozilla/5.0"
proj = f"{BASE}/project/{PROJECT_ID}"


def name_of(u):
    if not u:
        return "Unknown"
    n = f"{u.get('first_name', '')} {u.get('last_name', '')}".strip()
    return n or u.get("email") or u.get("id", "Unknown")


# 1. Fetch all updates (the history is paginated)
updates, before = [], None
while True:
    params = {"min_count": 50}
    if before:
        params["before"] = before
    r = s.get(f"{proj}/updates", params=params)
    r.raise_for_status()
    data = r.json()
    updates += data.get("updates", [])
    before = data.get("nextBeforeTimestamp")
    if not before:
        break
    time.sleep(0.3)

json.dump(updates, open(OUT / "updates_raw.json", "w", encoding="utf-8"), indent=2)
print(f"Fetched {len(updates)} updates.")
if updates:
    first = min(u["meta"]["start_ts"] for u in updates) / 1000
    print("Oldest change:", datetime.fromtimestamp(first))
    print("(If this is only ~24 h ago, the project owner has a free account -> the history is truncated.)\n")

# 2. Time: group each person's edits into sessions
intervals = defaultdict(list)
for u in updates:
    for usr in u["meta"].get("users", []) or [None]:
        intervals[name_of(usr)].append((u["meta"]["start_ts"], u["meta"]["end_ts"]))

time_min, sessions = {}, {}
for person, ivs in intervals.items():
    ivs.sort()
    total, n = 0, 0
    cs, ce = ivs[0]
    for a, b in ivs[1:]:
        if a - ce <= GAP_MIN * 60_000:
            ce = max(ce, b)
        else:
            total += (ce - cs) / 60_000 + PAD_MIN
            n += 1
            cs, ce = a, b
    total += (ce - cs) / 60_000 + PAD_MIN
    n += 1
    time_min[person], sessions[person] = total, n

# 3. Characters per person + flag large pastes
added = defaultdict(int)
removed = defaultdict(int)
pastes = []
if FETCH_DIFFS:
    for i, u in enumerate(updates):
        for path in u.get("pathnames", []):
            r = s.get(f"{proj}/diff",
                      params={"pathname": path, "from": u["fromV"], "to": u["toV"]})
            if r.status_code != 200:
                continue
            for chunk in r.json().get("diff", []):
                meta = chunk.get("meta", {})
                who = [name_of(x) for x in meta.get("users", [])] or ["Unknown"]
                if "i" in chunk:
                    for w in who:
                        added[w] += len(chunk["i"])
                    if len(chunk["i"]) >= BIG_PASTE:
                        pastes.append((datetime.fromtimestamp(meta.get("start_ts", 0) / 1000),
                                       ", ".join(who), path, len(chunk["i"]),
                                       chunk["i"][:80].replace("\n", " ")))
                elif "d" in chunk:
                    for w in who:
                        removed[w] += len(chunk["d"])
            time.sleep(0.2)
        print(f"\rDiffs: {i + 1}/{len(updates)}", end="")
    print("\n")

# 4. Results
people = sorted(time_min, key=time_min.get, reverse=True)
with open(OUT / "summary.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Person", "Estimated time (h)", "Sessions", "Characters added", "Characters removed"])
    print(f"{'Person':25} {'Time (h)':>8} {'Sess.':>6} {'+chars':>9} {'-chars':>9}")
    for p in people:
        row = [p, round(time_min[p] / 60, 1), sessions[p], added[p], removed[p]]
        w.writerow(row)
        print(f"{p:25} {row[1]:>8} {row[2]:>6} {row[3]:>9} {row[4]:>9}")

if pastes:
    with open(OUT / "large_pastes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Time", "Person", "File", "Characters", "Start of text"])
        w.writerows(sorted(pastes))
    print(f"\n{len(pastes)} large pastes (>= {BIG_PASTE} characters) -> output/large_pastes.csv")

print("\nDone: output/summary.csv, output/updates_raw.json")
