# -*- coding: utf-8 -*-
"""Analyse an NX-Activity-Log export.json snapshot pulled from the SD card.

Usage: python diagnose_activity_log.py [path-to-export.json]
Default: the newest ../snapshots/export-*.json.
This script reports what the raw export contains (event counts, structural anomalies,
garbled names, clock drift). It does NOT know about the custom build's unassigned-session
fix; use playtime_audit.py for the post-fix accounting.
"""
import json, sys, os, re, unicodedata, glob, argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta

sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.abspath(__file__))
_ap = argparse.ArgumentParser()
_ap.add_argument("export", nargs="?", help="path to export.json (default: newest in ../snapshots)")
_args = _ap.parse_args()
if _args.export:
    EXPORT = _args.export
else:
    _cands = sorted(glob.glob(os.path.join(BASE, "..", "snapshots", "export-*.json")))
    if not _cands:
        sys.exit("no snapshots/export-*.json found; pass an export path explicitly")
    EXPORT = _cands[-1]
NOW = int(datetime.now(timezone.utc).timestamp())

with open(EXPORT, "r", encoding="utf-8") as f:
    data = json.load(f)

TZ = timezone(timedelta(hours=8))
def fmt(ts):
    return datetime.fromtimestamp(int(ts), TZ).strftime("%Y-%m-%d %H:%M:%S")

def dur(sec):
    sec = int(sec)
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    if h:
        return f"{h}h{m:02d}m{s:02d}s"
    if m:
        return f"{m}m{s:02d}s"
    return f"{s}s"

print("=" * 78)
print("EXPORT SNAPSHOT")
print("=" * 78)
print(f"exportVersion   : {data['exportVersion']}")
print(f"exportString    : {data['exportString']}")
print(f"exportTimestamp : {data['exportTimestamp']} -> {fmt(data['exportTimestamp'])} (+08:00)")
print(f"age vs now      : {dur(NOW - data['exportTimestamp'])} ({(NOW-data['exportTimestamp'])/86400:.1f} days)")
print(f"users           : {len(data['users'])}")
for u in data["users"]:
    print(f"  user {u['name']} id={u['id']} titles={len(u['titles'])}")

grand = Counter()
all_events = []
per_title = []
for u in data["users"]:
    for t in u["titles"]:
        evs = t.get("events", [])
        c = Counter(e["type"] for e in evs)
        grand.update(c)
        for i, e in enumerate(evs):
            all_events.append(dict(tid=t["id"], tname=t["name"], idx=i, **e))
        per_title.append((u, t, evs, c))

print("\n" + "=" * 78)
print("EVENT TYPE TOTALS (all users)")
print("=" * 78)
for k, v in sorted(grand.items()):
    print(f"  {k:<16} {v}")
print(f"  {'TOTAL':<16} {sum(grand.values())}")

def analyze_title(t, evs):
    """State-machine reconstruction of focus/login/closed state."""
    res = {}
    res["garbled"] = any(ch == "\ufffd" or ord(ch) < 32 for ch in t["name"])
    # focus intervals
    in_focus = None
    focus_intervals = []
    focus_anomalies = []
    for e in evs:
        ts = int(e["steadyTimestamp"])
        typ = e["type"]
        if typ == "Gained Focus":
            if in_focus is not None:
                focus_anomalies.append(("double-gain", in_focus, e))
                # previous focus never got a Lost Focus: close it at this point? PDM likely ignores
                focus_intervals.append((in_focus, e, "unterminated-until-next-gain"))
            in_focus = e
        elif typ == "Lost Focus":
            if in_focus is None:
                focus_anomalies.append(("lost-without-gain", None, e))
            else:
                focus_intervals.append((in_focus, e, "ok"))
                in_focus = None
        elif typ in ("Closed", "Account Logout"):
            if in_focus is not None:
                focus_anomalies.append((f"still-focused-at-{typ}", in_focus, e))
                focus_intervals.append((in_focus, e, f"auto-closed-by-{typ}"))
                in_focus = None
    dangling_focus = in_focus
    res["focus_anomalies"] = focus_anomalies
    res["dangling_focus"] = dangling_focus
    res["focus_ok_sum"] = sum(int(b["steadyTimestamp"]) - int(a["steadyTimestamp"]) for a, b, k in focus_intervals if k == "ok")
    res["focus_all_sum"] = sum(int(b["steadyTimestamp"]) - int(a["steadyTimestamp"]) for a, b, k in focus_intervals)

    # account sessions
    logged_in = None
    sessions = []
    acct_anomalies = []
    for e in evs:
        typ = e["type"]
        if typ == "Account Login":
            if logged_in is not None:
                acct_anomalies.append(("login-while-logged-in", logged_in, e))
                sessions.append(dict(start=logged_in, end=e, kind="overwritten-by-login"))
            logged_in = e
        elif typ == "Account Logout":
            if logged_in is None:
                acct_anomalies.append(("logout-without-login", None, e))
            else:
                sessions.append(dict(start=logged_in, end=e, kind="ok"))
                logged_in = None
    res["dangling_login"] = logged_in
    res["sessions"] = sessions
    res["acct_anomalies"] = acct_anomalies

    # launched / closed
    pending_launch = []
    launches = []
    for e in evs:
        if e["type"] == "Launched":
            if pending_launch:
                launches.append(dict(start=pending_launch[0], end=None, kind="unclosed-before-next-launch"))
                acct_anomalies.append(("launch-while-previous-unclosed", pending_launch[0], e))
            pending_launch = [e]
        elif e["type"] == "Closed":
            if pending_launch:
                launches.append(dict(start=pending_launch[0], end=e, kind="ok"))
                pending_launch = []
            else:
                acct_anomalies.append(("close-without-launch", None, e))
    if pending_launch:
        launches.append(dict(start=pending_launch[0], end=None, kind="dangling-launch"))
    res["launch_sessions"] = launches
    res["n_launch"] = sum(1 for e in evs if e["type"] == "Launched")
    res["n_closed"] = sum(1 for e in evs if e["type"] == "Closed")
    res["n_login"] = sum(1 for e in evs if e["type"] == "Account Login")
    res["n_logout"] = sum(1 for e in evs if e["type"] == "Account Logout")
    res["n_gain"] = sum(1 for e in evs if e["type"] == "Gained Focus")
    res["n_lost"] = sum(1 for e in evs if e["type"] == "Lost Focus")
    # ordering
    bad_steady = [i for i in range(1, len(evs)) if int(evs[i]["steadyTimestamp"]) < int(evs[i-1]["steadyTimestamp"])]
    bad_clock = [i for i in range(1, len(evs)) if int(evs[i]["clockTimestamp"]) < int(evs[i-1]["clockTimestamp"])]
    res["bad_steady"] = bad_steady
    res["bad_clock"] = bad_clock
    return res

print("\n" + "=" * 78)
print("GLOBAL TOTALS RECONCILED AGAINST SUMMARY")
print("=" * 78)
summ_launch = summ_play = 0
mismatch = []
for u, t, evs, c in per_title:
    r = analyze_title(t, evs)
    t["_r"] = r
    s = t["summary"]
    summ_launch += s["launches"]
    summ_play += s["playtime"]
    if s["launches"] != r["n_launch"] or s["playtime"] != r["focus_ok_sum"] or r["focus_ok_sum"] != r["focus_all_sum"]:
        mismatch.append((t, r))
print(f"titles                          : {len(per_title)}")
print(f"summary.launches total          : {summ_launch}")
print(f"  count('Launched')             : {sum(r['n_launch'] for _u, _t, _e, _c in per_title)}")
print(f"  count('Account Login')        : {sum(r['n_login'] for _u, _t, _e, _c in per_title if (r := _t['_r']))}")
print(f"  count('Closed')               : {sum(r['n_closed'] for _u, _t, _e, _c in per_title if (r := _t['_r']))}")
print(f"  count('Account Logout')       : {sum(r['n_logout'] for _u, _t, _e, _c in per_title if (r := _t['_r']))}")
print(f"  count('Gained Focus')         : {sum(r['n_gain'] for _u, _t, _e, _c in per_title if (r := _t['_r']))}")
print(f"  count('Lost Focus')           : {sum(r['n_lost'] for _u, _t, _e, _c in per_title if (r := _t['_r']))}")
print(f"summary.playtime total (s)      : {summ_play} = {dur(summ_play)}")
print(f"  sum matched focus intervals   : {sum(t['_r']['focus_ok_sum'] for _u,t,_e,_c in per_title)}")
print(f"  sum all recorded focus spans  : {sum(t['_r']['focus_all_sum'] for _u,t,_e,_c in per_title)}")

print("\n" + "=" * 78)
print("SUMMARY / EVENT MISMATCHES")
print("=" * 78)
for t, r in mismatch:
    s = t["summary"]
    print(f"- {t['id']} {t['name'][:40] if not r['garbled'] else '<garbled name>'}")
    print(f"    summary.launches={s['launches']}  Launched={r['n_launch']}  AccountLogin={r['n_login']}  Closed={r['n_closed']}  AccountLogout={r['n_logout']}")
    print(f"    summary.playtime={s['playtime']}  matchedFocusSum={r['focus_ok_sum']}  allFocusSpanSum={r['focus_all_sum']}")
    for kind, a, b in r["focus_anomalies"]:
        print(f"    focus anomaly: {kind}: {a['type'] if a else '-'}@{fmt(a['clockTimestamp']) if a else '-'} -> {b['type']}@{fmt(b['clockTimestamp']) if b else '-'}")
    if r["dangling_focus"]:
        e = r["dangling_focus"]
        print(f"    dangling Gained Focus at {fmt(e['clockTimestamp'])} steady={e['steadyTimestamp']}")
    for kind, a, b in r["acct_anomalies"]:
        print(f"    account anomaly: {kind}: {a['type'] if a else '-'}@{fmt(a['clockTimestamp']) if a else '-'} -> {b['type']}@{fmt(b['clockTimestamp']) if b else '-'}")

print("\n" + "=" * 78)
print("TITLES WITH ANY STRUCTURAL ANOMALY")
print("=" * 78)
clean = 0
for u, t, evs, c in per_title:
    r = t["_r"]
    issues = []
    if r["focus_anomalies"] or r["dangling_focus"]:
        issues.append("focus")
    if r["acct_anomalies"] or r["dangling_login"]:
        issues.append("session")
    if r["n_launch"] != r["n_closed"]:
        issues.append(f"Launched({r['n_launch']})!=Closed({r['n_closed']})")
    if r["n_login"] != r["n_logout"]:
        issues.append(f"Login({r['n_login']})!=Logout({r['n_logout']})")
    if r["n_gain"] != r["n_lost"]:
        issues.append(f"Gained({r['n_gain']})!=Lost({r['n_lost']})")
    if r["bad_steady"] or r["bad_clock"]:
        issues.append("out-of-order")
    if r["garbled"]:
        issues.append("garbled-name")
    if issues:
        nm = "<garbled name>" if r["garbled"] else t["name"]
        print(f"- {t['id']} {nm}  [{'; '.join(issues)}]")
    else:
        clean += 1
print(f"clean titles: {clean}/{len(per_title)}")

print("\n" + "=" * 78)
print("UNCLOSED LAUNCHES (no Closed event)")
print("=" * 78)
for u, t, evs, c in per_title:
    for s in t["_r"]["launch_sessions"]:
        if s["kind"] != "ok":
            st = s["start"]
            print(f"- {t['id']} {t['name'] if not t['_r']['garbled'] else '<garbled>'}: Launched {fmt(st['clockTimestamp'])} steady={st['steadyTimestamp']} kind={s['kind']}")

print("\n" + "=" * 78)
print("ACCOUNT SESSION ANOMALIES")
print("=" * 78)
for u, t, evs, c in per_title:
    for s in t["_r"]["sessions"]:
        if s["kind"] != "ok":
            a, b = s["start"], s["end"]
            print(f"- {t['id']} {t['name'][:36]}: login {fmt(a['clockTimestamp'])} -> {b['type']} {fmt(b['clockTimestamp'])} ({s['kind']})")
    if t["_r"]["dangling_login"]:
        e = t["_r"]["dangling_login"]
        print(f"- {t['id']} {t['name'][:36]}: dangling login {fmt(e['clockTimestamp'])}")

print("\n" + "=" * 78)
print("GARBLED NAMES")
print("=" * 78)
for u, t, evs, c in per_title:
    if t["_r"]["garbled"]:
        nm = t["name"]
        non_ascii_controls = [ch for ch in nm if ord(ch) < 32]
        print(f"- id={t['id']} name_len(chars)={len(nm)} replacement_chars={nm.count(chr(0xfffd))} control_chars={len(non_ascii_controls)}")
        print(f"  first 40 codepoints: {' '.join(f'U+{ord(ch):04X}' for ch in nm[:40])}")
        print(f"  events={len(evs)} summary={t['summary']}")

print("\n" + "=" * 78)
print("CLOCK vs STEADY DRIFT")
print("=" * 78)
all_sorted = sorted(all_events, key=lambda e: (int(e["steadyTimestamp"]), e["clockTimestamp"]))
offsets = [(int(e["clockTimestamp"]) - int(e["steadyTimestamp"]), e) for e in all_sorted]
base = offsets[0][0]
print(f"base offset (clock-steady) : {base}")
prev = None
jumps = []
for off, e in offsets:
    if prev is not None and abs(off - prev[0]) > 2:
        jumps.append((prev, (off, e)))
    prev = (off, e)
print(f"offsets range: {min(o for o,_ in offsets)} .. {max(o for o,_ in offsets)} (spread {max(o for o,_ in offsets)-min(o for o,_ in offsets)} s)")
print(f"clock/steady offset jumps >2s: {len(jumps)}")
for (po, pe), (no, ne) in jumps[:40]:
    print(f"  jump {no-po:+d}s between {fmt(pe['clockTimestamp'])} ({pe['tid']} {pe['type']}) and {fmt(ne['clockTimestamp'])} ({ne['tid']} {ne['type']})")

print("\n" + "=" * 78)
print("GLOBAL TIMELINE: EVENTS AFTER EXPORT'S LAST EVENT / LATEST 12 TITLES")
print("=" * 78)
last_ev = max(all_events, key=lambda e: int(e["clockTimestamp"]))
print(f"last event in export : {fmt(last_ev['clockTimestamp'])} {last_ev['tid']} {last_ev['type']}")
print(f"export made          : {fmt(data['exportTimestamp'])}  (gap {dur(data['exportTimestamp']-last_ev['clockTimestamp'])})")
print(f"export age at run     : {dur(NOW-data['exportTimestamp'])}")
print("titles by last activity:")
for u, t, evs, c in sorted(per_title, key=lambda x: -int(x[1]["summary"]["lastPlayed"])):
    s = t["summary"]
    nm = "<garbled>" if t["_r"]["garbled"] else t["name"]
    print(f"  {fmt(s['lastPlayed'])}  launches={s['launches']:>2}  playtime={dur(s['playtime']):>10}  {t['id']}  {nm[:44]}")

print("\n" + "=" * 78)
print("FOCUS TIME / DURATION EXTREMES")
print("=" * 78)
durs = sorted(((t["summary"]["playtime"], t) for _, t, _, _ in per_title), key=lambda x: x[0], reverse=True)
for p, t in durs[:8]:
    print(f"  {dur(p):>10}  {t['id']}  {t['name'][:40]}")
print("  ...")
for p, t in durs[-5:]:
    print(f"  {dur(p):>10}  {t['id']}  {t['name'][:40]}")
