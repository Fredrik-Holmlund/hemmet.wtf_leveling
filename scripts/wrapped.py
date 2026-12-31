"""
HEMMET 2026 Wrapped: guildens år kort för kort, och varje karaktärs eget år (hallen.hemmet.wtf/wrapped/).

Byggs av build_hemmet.py vid varje körning fram till nyår och låses sedan, i två steg:
1. Innan årets första hämtning sparar "--frys" medlemmarna och ögonblicksbilden som de såg ut sist under 2026.
2. Bygget efter den hämtningen räknar fram året ur dem och sparar resultatet med porträtt och helkroppsbilder.
Allt ligger i data/hemmet/wrapped-2026/. Finns data.json där räknas inget om: vem som går med, lämnar eller byter gear
2027 påverkar inte sidan. Mallen och bakgrunderna går fortfarande att ändra. Ta aldrig bort mappen: året går inte att räkna fram igen.

Bakgrunderna: lägg en bild per kort i assets/raw/wrapped/<kort>.png (eller .jpg/.webp), se README där.
De skalas till ach/wrapped/<kort>.webp. Kort utan egen bild använder spelets bilder som redan finns.

Lokalt, med porträtt från den publicerade sidan och helkroppsbilder direkt från Blizzard:
  python scripts/wrapped.py --lana
"""
import argparse
import collections
import datetime
import json
import re
import shutil
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "hemmet"
RAW = ROOT / "assets" / "raw" / "wrapped"
TZ = ZoneInfo("Europe/Stockholm")
SLUT = int(datetime.datetime(2027, 1, 1, tzinfo=TZ).timestamp() * 1000)   # året tar slut här
DAG = 86_400_000
FORSTA_KVALLEN = 319   # "Ikväll är vi 319 karaktärer i ett varmt hem på planeten Azeroth." (Discord, 5 november)
SVERIGE = 10_600_000   # Sveriges befolkning, ungefär

# Siffrorna per karaktär: nyckel → statistikrader som summeras
STATS = {
    "kills": ["Total kills that grant experience or honor"],
    "mobs": ["Creatures killed"],
    "deaths": ["Total deaths"],
    "quests": ["Quests completed"],
    "abandoned": ["Quests abandoned"],
    "fish": ["Fish caught"],
    "hugs": ["Number of hugs"],
    "hearth": ["Number of times hearthed"],
    "flights": ["Flight paths taken"],
    "critters": ["Critters killed"],
    "camps": ["Times camped"],
    "food": ["Food eaten"],
    "drinks": ["Beverages consumed"],
    "pots": ["Health potions consumed", "Mana potions consumed", "Elixirs consumed", "Flasks consumed"],
    "hk": ["Total Honorable Kills"],
    "dungeons": ["Total 5-player dungeons entered"],
    "bgs": ["Battlegrounds played"],
    "bgwins": ["Battlegrounds won"],
    "bandages": ["Bandages used"],
    "falling": ["Deaths from falling"],
    "drowning": ["Deaths from drowning"],
    "lava": ["Deaths from fire and lava"],
    "fatigue": ["Deaths from fatigue"],
    "pvpdeaths": ["Total deaths from other players"],
    "hogger": ["Deaths from Hogger"],
    "lol": ["Total times LOL'd"],
    "cheers": ["Total cheers"],
    "waves": ["Total waves"],
    "facepalm": ["Total facepalms"],
    "violin": ["Total times playing world's smallest violin"],
    "res_priest": ["Resurrected by priests"],
    "res_shaman": ["Spirit returned to body by shamans"],
    "res_paladin": ["Redeemed by paladins"],
    "res_druid": ["Rebirthed by druids", "Revived by druids"],
    "res_ss": ["Resurrected by soulstones"],
    "summons": ["Summons accepted"],
    "duelwin": ["Duels won"],
    "duelloss": ["Duels lost"],
    "portals": ["Mage Portals taken"],
    "mounts": ["Mounts owned"],
    "onyxia": ["Onyxia kills (Onyxia's Lair)"],
    "wildking": ["The Wild King kills (Hyjal Summit)"],
    "sonya": ["Sonya Darkhallow Kills (Barrow Deeps)"],
}
BOSS = re.compile(r"^(.+?) [Kk]ills \((.+)\)$")   # "Edwin VanCleef Kills (Deadmines)"


SPECS = {
    "warrior": ["Arms", "Fury", "Protection"], "paladin": ["Holy", "Protection", "Retribution"],
    "hunter": ["Beast Mastery", "Marksmanship", "Survival"], "rogue": ["Assassination", "Combat", "Subtlety"],
    "priest": ["Discipline", "Holy", "Shadow Magic"], "shaman": ["Elemental Combat", "Enhancement", "Restoration"],
    "mage": ["Arcane", "Fire", "Frost"], "warlock": ["Affliction", "Demonology", "Destruction"],
    "druid": ["Balance", "Feral Combat", "Restoration"],
}


def dag(t):
    return datetime.datetime.fromtimestamp(t / 1000, TZ)


def summa(stat, rader):
    return sum((stat or {}).get(r, 0) or 0 for r in rader)


def bakgrunder():
    """assets/raw/wrapped/<kort>.* → ach/wrapped/<kort>.webp (bara när källan är nyare). Returnerar korten som har bild."""
    ut = SITE / "ach" / "wrapped"
    ut.mkdir(parents=True, exist_ok=True)
    finns = set()
    for src in RAW.glob("*") if RAW.exists() else []:
        if src.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            continue
        dst = ut / f"{src.stem}.webp"
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            im = Image.open(src).convert("RGB")
            maxw = 1080 if im.height > im.width else 1600   # stående kortbilder och liggande montage
            if im.width > maxw:
                im = im.resize((maxw, round(im.height * maxw / im.width)), Image.LANCZOS)
            im.save(dst, "WEBP", quality=80, method=4)
        finns.add(src.stem)
    return sorted(finns)


def frys(src, nu=None):
    """Körs före hämtningen. Första gången efter nyår: spara 2026 års sista medlemmar och ögonblicksbild innan de skrivs över.
    Servern går på UTC, så ögonblicksbilden för 31 december skrivs annars över under nyårsnattens första timme."""
    fryst = src / "wrapped-2026"
    if (nu or time.time() * 1000) < SLUT or (fryst / "members.json").exists():
        return
    fryst.mkdir(exist_ok=True)
    snaps = sorted(p for p in (src / "snapshots").glob("*.json") if p.stem < "2027")
    if snaps:
        shutil.copy2(snaps[-1], fryst / "snapshot.json")
    shutil.copy2(src / "members.json", fryst / "members.json")   # sist: den säger att kopian är hel
    print("Wrapped: 2026 års sista data är sparad, låses vid bygget")


def las(fryst, payload):
    """Sparar det färdiga året med sina bilder, så att det aldrig räknas om."""
    (fryst / "renders").mkdir(exist_ok=True)
    shutil.copy2(SITE / "avatars.webp", fryst / "avatars.webp")
    for k in payload["k"]:
        if k[5]:
            shutil.copy2(SITE / "renders" / f"{k[5]}.webp", fryst / "renders" / f"{k[5]}.webp")
    (fryst / "data.json").write_text(json.dumps({k: v for k, v in payload.items() if k != "bg"}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("Wrapped: 2026 är låst")


def skriv(payload):
    payload["bg"] = bakgrunder()
    tpl = (SITE / "wrapped.template.html").read_text(encoding="utf-8")
    ut = SITE / "wrapped" / "index.html"
    ut.parent.mkdir(exist_ok=True)
    ut.write_text(tpl.replace("__DATA__", json.dumps(payload, ensure_ascii=False, separators=(",", ":"))), encoding="utf-8")
    print(f"Wrapped: {len(payload['k'])} karaktärer · {payload['g']['levels']} levels · {len(payload['bg'])} egna bakgrunder · "
          f"{ut.stat().st_size // 1024} KB")


def skriv_last(fryst):
    """Bygger sidan ur det låsta året, med de låsta bilderna i wrapped/2026/."""
    bilder = SITE / "wrapped" / "2026"
    shutil.rmtree(bilder, ignore_errors=True)
    shutil.copytree(fryst / "renders", bilder / "renders")
    shutil.copy2(fryst / "avatars.webp", bilder / "avatars.webp")
    skriv({**json.loads((fryst / "data.json").read_text(encoding="utf-8")), "img": "wrapped/2026/"})


def build(src, av_index, renders, av_meta, bilder="", karta=None):
    """Räknar fram året och skriver hemmet/wrapped/index.html. av_index: id → plats i avatars.webp, renders: id:n med helkroppsbild."""
    fryst = src / "wrapped-2026"
    if (fryst / "data.json").exists():
        return skriv_last(fryst)
    sparad = (fryst / "members.json").exists()
    data = json.loads(((fryst if sparad else src) / "members.json").read_text(encoding="utf-8"))
    members = data["members"]
    snaps = sorted(p for p in (src / "snapshots").glob("*.json") if p.stem < "2027")
    hist = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in snaps}
    if (fryst / "snapshot.json").exists():
        hist[snaps[-1].stem] = json.loads((fryst / "snapshot.json").read_text(encoding="utf-8"))
    sista = hist[snaps[-1].stem] if snaps else {}
    stat = {m["name"]: (sista.get(m["name"]) or {}).get("stat") or m.get("stat") or {} for m in members}
    level = {m["name"]: (sista.get(m["name"]) or {}).get("level") or m["level"] for m in members}
    namn = {m["name"] for m in members}
    M = {m["name"]: m for m in members}
    inflyttad = {}   # första dagen karaktären fanns i guilden
    for d, s in hist.items():
        for n in s:
            inflyttad.setdefault(n, d)

    events = []
    for line in (src / "events.jsonl").read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e["n"] in namn and e["t"] < SLUT:
            events.append(e)
    events.sort(key=lambda e: e["t"])

    # Inloggade dagar. Speltid går inte att räkna: på level 60 ändras inget i profilen när man loggar ut,
    # så vi ser sällan när ett pass tar slut
    dagar, per_dag, forst = collections.defaultdict(set), collections.defaultdict(set), {}
    for e in events:
        forst.setdefault(e["n"], e["t"])
        if e["k"] == "login":
            d = dag(e["t"]).date()
            dagar[e["n"]].add(d)
            per_dag[d].add(e["n"])
    antal = collections.Counter(e["n"] for e in events if e["k"] == "login")
    flest = max(per_dag.items(), key=lambda x: len(x[1])) if per_dag else None

    # Dings: per dag (guilden) och per karaktär och dag (din största dag)
    dings_dag, min_dag, ding60 = collections.Counter(), collections.defaultdict(collections.Counter), {}
    for e in events:
        if e["k"] != "level":
            continue
        d = dag(e["t"]).strftime("%Y-%m-%d")
        dings_dag[d] += 1
        min_dag[e["n"]][d] += 1
        if e["v"] >= 60:
            ding60.setdefault(e["n"], e["t"])

    # Tiden för level 60: klassens Master-achievement (Blizzards exakta tid) om den hör till just den här dingen,
    # annars när vi såg dingen. Achievements gäller hela kontot, så en alt kan ha sin mains tid.
    t60 = {}
    for m in members:
        if level[m["name"]] < 60:
            continue
        a = (m.get("ach") or {}).get(f"Master {m['cls'].capitalize()}")
        sett = ding60.get(m["name"])
        if a and a < SLUT and (sett is None or 0 <= sett - a < 2 * DAG):
            t60[m["name"]] = a
        elif sett:
            t60[m["name"]] = sett
    ordning60 = sorted(t60, key=t60.get)
    # Förstafemman som den såg ut då: bara de som redan bodde här när de dingade
    da = [n for n in ordning60 if inflyttad.get(n, "9") <= dag(t60[n]).strftime("%Y-%m-%d")]
    femman = da[:5]
    senare = [n for n in ordning60 if t60[n] <= t60[femman[-1]] and n not in femman] if femman else []
    # femmans väg till 60, level för level (första punkten = levelen innan första dingen vi såg)
    kurva = {n: {} for n in femman}
    for e in events:
        if e["k"] == "level" and e["n"] in kurva and e["t"] <= t60[e["n"]]:
            k = kurva[e["n"]]
            if not k:
                k[e["t"] - 1] = e["v"] - 1
            k[e["t"]] = max(k.get(e["t"], 0), e["v"])
    for n in femman:
        kurva[n][t60[n]] = 60

    # Level 60 över tid, med dem som flyttat ut: när blev vi lika många som första kvällen?
    sextio_dag = [(d, sum(1 for v in s.values() if (v.get("level") or 0) >= 60)) for d, s in hist.items()]
    ikapp = next((d for d, k in sextio_dag if k >= FORSTA_KVALLEN), None)

    epics, sets = collections.Counter(), collections.defaultdict(list)
    for e in events:
        if e["k"] == "epic":
            epics[e["n"]] += 1
        elif e["k"] == "set" and e.get("v") not in sets[e["n"]]:
            sets[e["n"]].append(e["v"])

    def raid(ach, rad, grupp):
        """Första kill (vem som helst av oss) och första guildgruppen: minst `grupp` av oss med samma achievement-tid."""
        har = [(t, m["name"]) for m in members for n, t in (m.get("ach") or {}).items()
               if n == ach and t < SLUT and summa(stat[m["name"]], [rad]) > 0]
        alla = sum(1 for n in namn if summa(stat[n], [rad]) > 0)
        if not har:
            return {"alla": alla}
        har.sort()
        per = collections.defaultdict(list)
        for t, n in har:
            per[t].append(n)
        g = next(((t, ns) for t, ns in sorted(per.items()) if len(ns) >= grupp), None)
        return {"forst": [har[0][0], har[0][1]], "alla": alla, "grupp": [g[0], sorted(g[1])] if g else None}

    S = collections.Counter()
    for n in namn:
        S.update({k: summa(stat[n], r) for k, r in STATS.items()})

    def topp(nyckel, k=3):
        rad = ((n, summa(stat[n], STATS[nyckel])) for n in namn)
        return [[n, v] for n, v in sorted(rad, key=lambda x: (-x[1], x[0]))[:k] if v]

    klasser = collections.defaultdict(lambda: [0, 0])   # klass → [hearths, karaktärer]
    for m in members:
        klasser[m["cls"]][0] += summa(stat[m["name"]], STATS["hearth"])
        klasser[m["cls"]][1] += 1

    maxad = lambda m: [p for p, v in (m.get("prof") or {}).items() if v[1] and v[0] >= v[1] >= 300]
    exalted = collections.Counter(f for m in members for f in (m.get("exalted") or []))
    maxyrken = collections.Counter(p for m in members for p in maxad(m))
    pa60 = [n for n in namn if level[n] >= 60]

    # Turisterna: varje zon med den första av oss som utforskade den, i den ordningen
    zoner = []
    for z, pos in (karta or {}).items():
        ts = [(t, m["name"]) for m in members for a, t in (m.get("ach") or {}).items() if a == f"Explore {z}" and t < SLUT]
        if ts:
            t, n = min(ts)
            zoner.append([z, pos[0], round(float(pos[5]), 2), round(float(pos[6]), 2), t, n])
    zoner.sort(key=lambda z: z[4])
    ach_def = ROOT / "data" / "forever" / "achievements.json"
    alla_zoner = {n for n, a in json.loads(ach_def.read_text(encoding="utf-8")).items()
                  if n.startswith("Explore ") and a.get("sub") in ("Eastern Kingdoms", "Kalimdor")} if ach_def.exists() else set()

    inl = [e for e in events if e["k"] == "login"]
    forsta_dag = min(hist) if hist else None
    guild = {
        "forstaInloggning": [inl[0]["t"], inl[0]["n"]] if inl else None,
        "forstaKvallen": FORSTA_KVALLEN, "karaktarer": len(members), "pa60": len(pa60), "ikapp": ikapp,
        "levels": sum(max(0, level[n] - 1) for n in namn), "dings": sum(dings_dag.values()),
        "storstaDag": list(dings_dag.most_common(1)[0]) if dings_dag else None,
        "femman": [[n, t60[n], sorted(kurva[n].items())] for n in femman], "senare": [[n, t60[n], inflyttad.get(n)] for n in senare],
        "inloggningar": sum(antal.values()), "dagarTotalt": len(per_dag),
        "flestPaEnDag": [flest[0].isoformat(), len(flest[1])] if flest else None,
        "allaDagar": sum(1 for n in namn if len(dagar[n]) >= len(per_dag) - 1),
        "S": S, "sverige": SVERIGE,
        "top": {k: topp(k) for k in STATS},
        "klasser": klasser,
        # klasserna i guilden kontra på 60, och specarna bland dem på 60 (talangträdet med flest poäng just nu)
        "klassfordelning": sorted(([c, sum(1 for m in members if m["cls"] == c), sum(1 for m in members if m["cls"] == c and level[m["name"]] >= 60)]
                                   for c in SPECS), key=lambda r: -r[1]),
        "specs": sorted(([c, sp, sum(1 for m in members if m["cls"] == c and m.get("spec") == sp and level[m["name"]] >= 60)]
                         for c, lista in SPECS.items() for sp in lista), key=lambda r: -r[2]),
        "exalted": [sum(exalted.values()), exalted.most_common(3)],
        "yrken": [sum(maxyrken.values()), maxyrken.most_common()],
        "epics": [sum(epics.values()), [[n, v] for n, v in epics.most_common(3)], sum(1 for n in pa60 if not epics[n]), len(pa60)],
        "raids": {"onyxia": raid("Conqueror of the Lair", STATS["onyxia"][0], 10),
                  "hyjal": raid("Conqueror of the Wilds", STATS["wildking"][0], 10),
                  "barrow": raid("Conqueror of the Deeps", STATS["sonya"][0], 5)},
        "zoner": len({n for m in members for n in (m.get("ach") or {}) if n in alla_zoner}), "zonerAv": len(alla_zoner),
        "karta": zoner,
    }

    # Varje karaktärs väg genom levlarna: [levelen innan första dingen, timme då, timmar till nästa level, ...]
    # Timmar räknas från 5 november 00:00 svensk tid. Levlar som dingades i samma hämtning får 0.
    T0 = 1793833200000
    forsta = collections.defaultdict(dict)
    for e in events:
        if e["k"] == "level" and e["t"] < SLUT:
            forsta[e["n"]].setdefault(e["v"], e["t"])
    for n, t in t60.items():
        forsta[n].setdefault(60, t)
    def kurva(n):
        f = forsta.get(n)
        if not f:
            return None
        lv = sorted(f)
        tider = [min(f[v] for v in lv if v >= l) for l in range(lv[0], lv[-1] + 1)]
        h = [max(0, round((t - T0) / 36e5)) for t in tider]
        return [lv[0] - 1, h[0]] + [b - a for a, b in zip(h, h[1:])]

    # Varje karaktär (alla_dagar: release och framåt, en etta för varje dag man var inloggad)
    alla_dagar = sorted(per_dag)
    kar = []
    for m in members:
        n = m["name"]
        bast = min_dag[n].most_common(1)[0] if min_dag[n] else (None, 0)
        boss = max(((BOSS.match(k).group(1), BOSS.match(k).group(2), v) for k, v in stat[n].items()
                    if isinstance(v, int) and v > 0 and BOSS.match(k)), key=lambda x: x[2], default=None)
        kar.append([
            n, m["cls"], m["race"], level[n], av_index.get(m["id"], -1), m["id"] if m["id"] in renders else None,
            forst.get(n), t60.get(n), ordning60.index(n) + 1 if n in t60 else None,
            antal[n], len(dagar[n]), bast[0], bast[1], epics[n], sets[n], m.get("exalted") or [], maxad(m),
            list(boss) if boss else None, [summa(stat[n], r) for r in STATS.values()], kurva(n),
            "".join("1" if d in dagar[n] else "0" for d in alla_dagar).rstrip("0"),
        ])
    payload = {"g": guild, "k": kar, "keys": list(STATS), "av": av_meta, "img": bilder}
    if sparad:
        las(fryst, payload)
        return skriv_last(fryst)
    skriv(payload)


def lana():
    """För att se wrapped lokalt: porträtten och deras platser från den publicerade sidan, helkroppsbilderna direkt
    från Blizzard (till data/hemmet/renders/, samma ställe som hämtningen använder, beskurna som i build_hemmet)."""
    import build_hemmet as bh
    hamta = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "guildsite-dev"}), timeout=60).read()
    html = hamta("https://hallen.hemmet.wtf/").decode("utf-8")
    rad = next(r for r in html.splitlines() if r.startswith("const DATA = "))
    data = json.loads(rad[len("const DATA = "):].rstrip().rstrip(";"))
    (SITE / "avatars.webp").write_bytes(hamta("https://hallen.hemmet.wtf/avatars.webp"))
    m = json.loads((ROOT / "data" / "hemmet" / "members.json").read_text(encoding="utf-8"))["members"]
    ids = {x["name"]: x["id"] for x in m}
    av = {ids[x["n"]]: x["a"] for x in data["members"] if x["n"] in ids}
    raw, rdir = ROOT / "data" / "hemmet" / "renders", SITE / "renders"
    raw.mkdir(parents=True, exist_ok=True)
    rdir.mkdir(exist_ok=True)

    def one(x):
        png, dst = raw / f"{x['id']}.png", rdir / f"{x['id']}.webp"
        try:
            if not png.exists():
                png.write_bytes(hamta(x["renderUrl"]))
            if not dst.exists():
                im = Image.open(png).convert("RGBA")
                box = im.getbbox()
                if not box:
                    return None
                top = min(box[1], box[3] - bh.RENDER_REF)
                im = im.crop((box[0], top, box[2], box[3]))
                im = im.resize((max(1, round(im.width * bh.RENDER_H / im.height)), bh.RENDER_H), Image.LANCZOS)
                im.save(dst, "WEBP", quality=82, method=4)
            return x["id"]
        except Exception:
            return None
    with ThreadPoolExecutor(16) as ex:
        rd = {i for i in ex.map(one, [x for x in m if x.get("renderUrl")]) if i}
    return av, rd, data["av"], bh.build_tour_map()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/hemmet")
    ap.add_argument("--lana", action="store_true", help="låna porträtt från hallen.hemmet.wtf och helkroppsbilder från Blizzard")
    ap.add_argument("--frys", action="store_true", help="körs före hämtningen: spara 2026 års sista data (gör inget före nyår)")
    args = ap.parse_args()
    if args.frys:
        return frys(ROOT / args.src)
    av, rd, meta, karta = lana() if args.lana else ({}, set(), {"size": 84, "cols": 16}, None)
    build(ROOT / args.src, av, rd, meta, karta=karta)


if __name__ == "__main__":
    main()
