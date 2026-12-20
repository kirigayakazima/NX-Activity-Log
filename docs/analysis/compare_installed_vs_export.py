# -*- coding: utf-8 -*-
"""Compare titles in an NX-Activity-Log export against the save folders seen on the Switch.

Inputs:
  ../reference/device-saves/installed.txt  one save-folder name per line (Saves/Installed games, pulled 2026-12-20)
  ../snapshots/export-*.json               default: newest; or pass a path as argv[1]

NOTE: the device-save list was captured BEFORE the custom v2 build was installed. Back then the
export only contained titles that had account events, which is why titles without account events
(emulators, forwarders) showed up as "installed save folders without any export title".
"""
import json, os, sys, re, difflib, glob

sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.abspath(__file__))
path = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob(os.path.join(BASE, "..", "snapshots", "export-*.json")))[-1]
d = json.load(open(path, encoding="utf-8"))
print("export:", os.path.basename(path))
u = d["users"][0]
export_names = [t["name"] for t in u["titles"]]
installed = [l.strip() for l in open(os.path.join(BASE, "..", "reference", "installed-save-folders.txt"), encoding="utf-8-sig") if l.strip()]
print("Installed save folders:", len(installed), "| export titles:", len(u["titles"]))


def norm(s):
    s = s.replace("：", ": ").replace("™", "").replace("＆", "&")
    s = re.sub(r"[:\-–—~'’.,!?()（）\[\]【】·◆]", " ", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


en = {norm(n): n for n in export_names if "\ufffd" not in n}
matched = {}
unmatched = []
for n in installed:
    k = norm(n)
    if k in en:
        matched[n] = en[k]
        continue
    best = difflib.get_close_matches(k, list(en.keys()), n=1, cutoff=0.85)
    if best:
        matched[n] = en[best[0]]
    else:
        unmatched.append(n)
print("\n== Installed save folders WITH an export title match: %d ==" % len(matched))
for k, v in matched.items():
    if k != v:
        print(f"   ~ '{k}'  =>  '{v}'")
print("\n== Installed save folders WITHOUT any export title: %d ==" % len(unmatched))
for n in unmatched:
    print("   -", n)
print("\n== Export titles with no close installed save folder ==")
inst = set(norm(x) for x in installed)
for t in u["titles"]:
    if "\ufffd" in t["name"]:
        print("   ? <garbled name>", t["id"])
        continue
    k = norm(t["name"])
    if k not in inst and not difflib.get_close_matches(k, list(inst), n=1, cutoff=0.85):
        print("   -", t["id"], t["name"], "| launches", t["summary"]["launches"])
