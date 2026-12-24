#!/usr/bin/env python3
"""Fetch the full Balatro Multiplayer Expanded Ranked leaderboard and write data.js
for Birb's Balatro Board. Usage: python3 refresh.py OUT_DIR"""
import json, os, sys, time, datetime, urllib.request, urllib.parse

BASE = "https://balatromp.com/api/proxy/stats/leaderboard"
PARAMS = {"modId": "MultiplayerPvP", "gameMode": "ranked:pvp_ranked_expanded", "pageSize": "200"}

def get(page):
    q = urllib.parse.urlencode({**PARAMS, "page": str(page)})
    for attempt in range(4):
        try:
            req = urllib.request.Request(f"{BASE}?{q}", headers={"User-Agent": "curl/8.5.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            if attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))

first = get(1)
entries, season, pages = list(first["entries"]), first.get("season"), first["totalPages"]
for p in range(2, pages + 1):
    entries += get(p)["entries"]
    time.sleep(0.3)

if len(entries) < first["total"] * 0.98:
    sys.exit(f"Only got {len(entries)} of {first['total']} players; not writing.")

clean = lambda s: str(s).replace("¦", "|").replace("\n", " ").strip()
lines = [f"{clean(e['displayName'])}¦{e['rating']}¦{e['wins']}¦{e['losses']}¦{e['gamesPlayed']}"
         for e in sorted(entries, key=lambda e: e["rank"])]
prev_raw, prev_at = "", None
if "--prev" in sys.argv:
    try:
        ps = open(sys.argv[sys.argv.index("--prev") + 1], encoding="utf-8").read()
        pd = json.loads(ps[ps.index("{"):ps.rindex("}") + 1])
        prev_raw = "\n".join("¦".join(r.split("¦")[:4]) for r in pd.get("raw", "").split("\n") if r)
        prev_at = pd.get("updatedAt") or pd.get("updated")
    except Exception as e:
        print("No usable previous data:", e)
now = datetime.datetime.now(datetime.timezone.utc)
data = {"updated": now.strftime("%Y-%m-%d"), "updatedAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "season": season, "raw": "\n".join(lines),
        "prevAt": prev_at, "prevRaw": prev_raw}
out = (sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else ".") + "/data.js"
with open(out, "w", encoding="utf-8") as f:
    f.write("window.LB = " + json.dumps(data, ensure_ascii=False) + ";\n")
print(f"Wrote {len(lines)} players, season {season}, to {out}")

hook = os.environ.get("DISCORD_WEBHOOK_URL")
if hook:
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import discord_post
        print("Discord post:", discord_post.post(data, hook))
    except Exception as e:
        print("Discord post failed (site still updated):", e)
