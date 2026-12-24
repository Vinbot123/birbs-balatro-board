"""Builds and sends the daily Discord summary for Birb's Balatro Board.
Called by refresh.py when the DISCORD_WEBHOOK_URL environment variable is set."""
import json, re, urllib.request

SITE = "https://vinbot123.github.io/birbs-balatro-board/"
TORB_ALIASES = {"vinbot": "Torb24"}


def _rows(raw, n):
    out = []
    for i, line in enumerate(r for r in (raw or "").split("\n") if r):
        f = line.split("¦")
        if len(f) >= n:
            out.append((i + 1, f))
    return out


def _keyed(raw):
    """name -> stats; repeated display names get a #2, #3 suffix so they don't merge."""
    out, seen = {}, {}
    for r, f in _rows(raw, 4):
        seen[f[0]] = seen.get(f[0], 0) + 1
        key = f[0] if seen[f[0]] == 1 else f"{f[0]}#{seen[f[0]]}"
        out[key] = {"name": f[0], "rank": r, "rating": int(f[1]), "w": int(f[2]), "l": int(f[3])}
    return out


def build(data):
    now = _keyed(data["raw"])
    prev = _keyed(data.get("prevRaw"))
    label_of = lambda n: TORB_ALIASES.get(n.lower(), n)
    order = sorted(now.items(), key=lambda kv: kv[1]["rank"])

    top = "\n".join(f"`{p['rank']:>2}` **{n}** · {p['rating']} · {p['w']}–{p['l']}" for n, p in [(label_of(p["name"]), p) for _, p in order[:5]])

    moves = []
    for n, p in now.items():
        q = prev.get(n)
        if q and (p["w"] - q["w"]) + (p["l"] - q["l"]) > 0:
            moves.append((p["rating"] - q["rating"], label_of(p["name"]), p["w"] - q["w"], p["l"] - q["l"]))
    up = sorted((m for m in moves if m[0] > 0), reverse=True)[:3]
    down = sorted(m for m in moves if m[0] < 0)[:3]
    fmt = lambda m: f"**{m[1]}** {'▲' if m[0] > 0 else '▼'}{abs(m[0])} (+{m[2]}W +{m[3]}L)"

    torbs = []
    for n, p in order:
        if re.fullmatch(r"torb\d+", p["name"], re.I) or p["name"].lower() in TORB_ALIASES:
            q = prev.get(n)
            label = label_of(p["name"])
            if q:
                dr, dw, dl = p["rating"] - q["rating"], p["w"] - q["w"], p["l"] - q["l"]
                change = "no games" if not (dw or dl or dr) else f"{'▲' if dr > 0 else '▼' if dr < 0 else '±'}{abs(dr)} +{dw}W +{dl}L"
            else:
                dw = dl = 0
                change = "new" if prev else ""
            torbs.append((label, p, change, dw, dl))
    tw, tl = sum(t[3] for t in torbs), sum(t[4] for t in torbs)
    torb_lines = "\n".join(f"**{t[0]}** · {t[1]['rating']} (#{t[1]['rank']})" + (f" · {t[2]}" if t[2] else "") for t in torbs)

    fields = [{"name": "Top 5", "value": top, "inline": False}]
    if prev:
        fields.append({"name": "Biggest climbers", "value": "\n".join(map(fmt, up)) or "Nobody climbed", "inline": True})
        fields.append({"name": "Biggest fallers", "value": "\n".join(map(fmt, down)) or "Nobody fell", "inline": True})
    if torbs:
        head = f"The Torb Army · +{tw}W +{tl}L" if prev else "The Torb Army"
        fields.append({"name": head, "value": torb_lines[:1024], "inline": False})

    return {
        "username": "Birb's Balatro Board",
        "embeds": [{
            "title": "Daily leaderboard update",
            "url": SITE,
            "color": 0xF5C542,
            "fields": fields,
            "footer": {"text": f"PvP · Expanded · Season {data.get('season') or '?'} · {len(now):,} ranked players"},
            "timestamp": data.get("updatedAt"),
        }],
    }


def post(data, url):
    body = json.dumps(build(data)).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "User-Agent": "BirbsBalatroBoard (https://vinbot123.github.io/birbs-balatro-board, 1.0)",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status
