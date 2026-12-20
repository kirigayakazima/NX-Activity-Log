import json, os, sys, glob
from datetime import datetime, timezone, timedelta
sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.abspath(__file__))
p = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob(os.path.join(BASE, "..", "snapshots", "export-*.json")))[-1]
print("export:", os.path.basename(p))
d = json.load(open(p, encoding="utf-8"))
TZ = timezone(timedelta(hours=8))
def f(ts): return datetime.fromtimestamp(int(ts), TZ).strftime("%m-%d %H:%M:%S")
u = d["users"][0]
ok = {"launch_login":0, "launch_launched":0, "play_focus_next":0, "play_focus_strict":0, "play_login_logout":0, "play_launched_closed":0, "play_last_first":0}
tot = len(u["titles"])
print(f"{'title':<34} {'sum.L':>5} {'#Login':>6} {'#Launch':>7} {'sum.pt':>7} {'focusN':>7} {'acct':>6} {'L-C':>6}")
for t in u["titles"]:
    ev = t["events"]; s = t["summary"]
    typ = [e["type"] for e in ev]
    st = lambda e: int(e["steadyTimestamp"])
    n_login = typ.count("Account Login"); n_launched = typ.count("Launched")
    # focus -> next Lost Focus
    focus_next = 0
    for i, e in enumerate(ev):
        if e["type"] == "Gained Focus":
            for e2 in ev[i+1:]:
                if e2["type"] == "Lost Focus":
                    focus_next += st(e2) - st(e); break
    # strict pairing
    focus_strict = 0; open_gain = None
    for e in ev:
        if e["type"] == "Gained Focus": open_gain = e
        elif e["type"] == "Lost Focus" and open_gain is not None:
            focus_strict += st(e) - st(open_gain); open_gain = None
    # login -> next logout
    acct = 0
    for i, e in enumerate(ev):
        if e["type"] == "Account Login":
            for e2 in ev[i+1:]:
                if e2["type"] == "Account Logout":
                    acct += st(e2) - st(e); break
    launch_close = 0
    for i, e in enumerate(ev):
        if e["type"] == "Launched":
            for e2 in ev[i+1:]:
                if e2["type"] == "Closed":
                    launch_close += st(e2) - st(e); break
    rng = st(ev[-1]) - st(ev[0]) if ev else 0
    if s["launches"] == n_login: ok["launch_login"] += 1
    if s["launches"] == n_launched: ok["launch_launched"] += 1
    if s["playtime"] == focus_next: ok["play_focus_next"] += 1
    if s["playtime"] == focus_strict: ok["play_focus_strict"] += 1
    if s["playtime"] == acct: ok["play_login_logout"] += 1
    if s["playtime"] == launch_close: ok["play_launched_closed"] += 1
    if s["playtime"] == rng: ok["play_last_first"] += 1
    flag = "" if (s["launches"] == n_login and s["playtime"] == focus_next) else "  <-- MISMATCH"
    name = t["name"] if all(ord(c) >= 32 and c != "\ufffd" for c in t["name"]) else "<garbled>"
    print(f"{name[:34]:<34} {s['launches']:>5} {n_login:>6} {n_launched:>7} {s['playtime']:>7} {focus_next:>7} {acct:>6} {launch_close:>6}{flag}")
print("\nHypothesis matches out of", tot, ":", ok)
