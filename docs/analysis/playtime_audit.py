# -*- coding: utf-8 -*-
"""Audit playtime recorded by NX-Activity-Log (hardened custom build).

For an export.json produced by the custom build this script:
  * splits every recorded session into account-bound and unassigned (no Account event);
  * recomputes playtime from Gained Focus -> Lost Focus (steady clock) and launches per title;
  * compares that with title.summary and reports differences;
  * lists titles that share the same display name (e.g. one emulator under two title IDs);
  * prints the overall totals.

Usage:  python playtime_audit.py [path-to-export.json]
Default export: the newest snapshots/export-*.json next to this script.
"""
import glob
import json
import os
import sys
from collections import defaultdict, Counter
from datetime import datetime, timezone, timedelta

sys.stdout.reconfigure(encoding="utf-8")
TZ = timezone(timedelta(hours=8))
BASE = os.path.dirname(os.path.abspath(__file__))


def pick_export():
    if len(sys.argv) > 1:
        return sys.argv[1]
    cands = sorted(glob.glob(os.path.join(BASE, "..", "snapshots", "export-*.json")))
    if not cands:
        sys.exit("no export-*.json found in ../snapshots; pass a path explicitly")
    return cands[-1]


def fmt(ts):
    return datetime.fromtimestamp(int(ts), TZ).strftime("%Y-%m-%d %H:%M:%S")


def dur(sec):
    sec = int(sec)
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}h{m:02d}m{s:02d}s"


def parse_sessions(events):
    """Rebuild sessions the same way as PlayData::getPDSessions in the custom build."""
    out, i, n = [], 0, len(events)
    while i < n:
        if events[i]["type"] != "Launched":
            i += 1
            continue
        j = i + 1
        while j < n and events[j]["type"] not in ("Closed", "Launched"):
            j += 1
        has_close = j < n and events[j]["type"] == "Closed"
        last = j if has_close else (j - 1 if j > i + 1 else i)
        has_account = any(events[k]["type"] in ("Account Login", "Account Logout") for k in range(i + 1, last + 1))
        playtime, gain = 0, None
        for k in range(i + 1, last + 1):
            t = events[k]["type"]
            if t == "Gained Focus":
                if gain is None:
                    gain = events[k]
            elif t == "Lost Focus" and gain is not None:
                playtime += int(events[k]["steadyTimestamp"]) - int(gain["steadyTimestamp"])
                gain = None
        out.append(dict(start=events[i]["clockTimestamp"],
                        end=events[j]["clockTimestamp"] if has_close else None,
                        closed=has_close, account_bound=has_account, playtime=playtime))
        i = j + 1 if has_close else j
    return out


def safe_name(t):
    """Display name for console output; garbled binary names are masked."""
    nm = t["name"]
    if any(ord(c) < 32 or c == "\ufffd" for c in nm):
        return f"<garbled name, {len(nm)} chars, id {t['id']}>"
    return nm


def main():
    path = pick_export()
    data = json.load(open(path, encoding="utf-8"))
    print(f"export: {os.path.relpath(path, BASE)}")
    print(f"exportVersion={data['exportVersion']}  exported={fmt(data['exportTimestamp'])} (UTC+8)")
    for user in data["users"]:
        titles = user["titles"]
        print(f"\n=== user {user['name']}: {len(titles)} titles ===")
        acct_pt = acct_n = free_pt = free_n = 0
        mismatches = []
        by_name = defaultdict(list)
        for t in titles:
            ev = t["events"]
            ss = parse_sessions(ev)
            a = [s for s in ss if s["account_bound"]]
            f = [s for s in ss if not s["account_bound"]]
            acct_pt += sum(s["playtime"] for s in a); acct_n += len(a)
            free_pt += sum(s["playtime"] for s in f); free_n += len(f)
            calc = sum(s["playtime"] for s in ss)
            s = t["summary"]
            if calc != s["playtime"] or len(ss) != s["launches"]:
                mismatches.append((t["id"], safe_name(t), Counter(e["type"] for e in ev), calc, len(ss), s))
            if "\ufffd" not in t["name"]:
                by_name[t["name"]].append(t["id"])
            # per-title line for titles that have unassigned sessions
            if f:
                print(f"  {t['id']}  {safe_name(t)[:34]:<34} bound: {len(a):>3} sess/{dur(sum(x['playtime'] for x in a)):>10}   unassigned: {len(f):>3} sess/{dur(sum(x['playtime'] for x in f)):>10}   summary={dur(s['playtime'])}")
        total = acct_pt + free_pt
        print(f"\n  account-bound sessions : {acct_n:>4}  playtime {acct_pt:>7}s = {dur(acct_pt)}")
        print(f"  unassigned sessions    : {free_n:>4}  playtime {free_pt:>7}s = {dur(free_pt)}")
        print(f"  TITLES {len(titles)}  events {sum(len(t['events']) for t in titles)}  total {dur(total)} ({total}s)")

        print("\n  -- titles where summary != recomputed (steady-clock focus spans / session count) --")
        for tid, name, c, calc, nsess, s in mismatches:
            print(f"    {tid} {name[:34]:<34} recalc={calc}s/{nsess} launches  summary={s['playtime']}s/{s['launches']} launches  L={c.get('Launched',0)} C={c.get('Closed',0)} GF={c.get('Gained Focus',0)} LF={c.get('Lost Focus',0)} acct={c.get('Account Login',0)}/{c.get('Account Logout',0)}")
        if not mismatches:
            print("    (none)")
        print("\n  -- display names shared by several title IDs --")
        for nm, ids in sorted(by_name.items()):
            if len(ids) > 1:
                print(f"    {nm}: {', '.join(ids)}")
        if not any(len(v) > 1 for v in by_name.values()):
            print("    (none)")
        print("\n  -- titles with a garbled (non UTF-8) name --")
        for t in titles:
            if "\ufffd" in t["name"]:
                print(f"    {t['id']}  name has {t['name'].count(chr(0xfffd))} replacement chars, {len(t['events'])} events, summary={t['summary']}")


if __name__ == "__main__":
    main()
