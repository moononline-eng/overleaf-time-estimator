"""
Plots the results from overleaf_tid.py.
Run in the same folder (with the venv activated):
    pip install matplotlib
    python overleaf_plot.py
Reads output/sammanfattning.csv + output/updates_raw.json, saves output/overleaf_tid.png
"""
import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

GAP_MIN = 20   # same as in overleaf_tid.py
PAD_MIN = 5
OUT = Path(__file__).parent / "output"  # same folder overleaf_tid.py writes to

# --- Summary ---
rows = list(csv.DictReader(open(OUT / "sammanfattning.csv", encoding="utf-8")))
people = [r["Person"] for r in rows]
hours = [float(r["Uppskattad tid (h)"]) for r in rows]
chars = [int(r["Tecken tillagda"]) for r in rows]

# --- Sessions from the raw data ---
updates = json.load(open(OUT / "updates_raw.json", encoding="utf-8"))
ivs = defaultdict(list)
for u in updates:
    for usr in u["meta"].get("users", []) or [None]:
        n = "Okänd" if not usr else (
            f"{usr.get('first_name', '')} {usr.get('last_name', '')}".strip()
            or usr.get("email") or usr.get("id"))
        ivs[n].append((u["meta"]["start_ts"], u["meta"]["end_ts"]))

sessions = {}
for p, lst in ivs.items():
    lst.sort()
    out, (cs, ce) = [], lst[0]
    for a, b in lst[1:]:
        if a - ce <= GAP_MIN * 60_000:
            ce = max(ce, b)
        else:
            out.append((cs, ce)); cs, ce = a, b
    out.append((cs, ce))
    sessions[p] = out

colors = {p: plt.cm.tab10(i % 10) for i, p in enumerate(people)}
fig = plt.figure(figsize=(13, 10), constrained_layout=True)
gs = fig.add_gridspec(3, 2)

# 1. Hours per person
ax = fig.add_subplot(gs[0, 0])
ax.barh(people, hours, color=[colors[p] for p in people])
ax.invert_yaxis()
ax.set_title("Uppskattad aktiv tid i Overleaf (h)")
for i, h in enumerate(hours):
    ax.text(h, i, f" {h}", va="center")

# 2. Characters added
ax = fig.add_subplot(gs[0, 1])
ax.barh(people, chars, color=[colors[p] for p in people])
ax.invert_yaxis()
ax.set_title("Tecken tillagda")
for i, c in enumerate(chars):
    ax.text(c, i, f" {c}", va="center")

# 3. Cumulative time over dates
ax = fig.add_subplot(gs[1, :])
for p in people:
    t, acc = [], 0
    for a, b in sessions.get(p, []):
        acc += (b - a) / 3_600_000 + PAD_MIN / 60
        t.append((datetime.fromtimestamp(b / 1000), acc))
    if t:
        ax.step([x for x, _ in t], [y for _, y in t], where="post",
                label=p, color=colors[p], lw=2)
ax.set_title("Ackumulerad tid över projektet (h)")
ax.legend()
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
ax.grid(alpha=0.3)

# 4. Timeline: when each person worked
ax = fig.add_subplot(gs[2, :])
for i, p in enumerate(people):
    bars = [(mdates.date2num(datetime.fromtimestamp(a / 1000)),
             max((b - a) / 86_400_000, 1 / 288))  # at least 5 min wide so it is visible
            for a, b in sessions.get(p, [])]
    ax.broken_barh(bars, (i - 0.35, 0.7), color=colors[p])
ax.set_yticks(range(len(people)), people)
ax.invert_yaxis()
ax.xaxis_date()
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b %H:%M"))
ax.set_title("Arbetssessioner (varje stapel = ett pass)")
ax.grid(axis="x", alpha=0.3)

fig.savefig(OUT / "overleaf_tid.png", dpi=150)
print("Sparade output/overleaf_tid.png")
plt.show()