"""

Bygger HEMMET-sidan av det fetch_hemmet.py hämtat.



  python scripts/build_hemmet.py                                   (huvudsidan)

  python scripts/build_hemmet.py --src data/hemmet --name glitch    (en egen testsida)



Läser data/hc/ (Frienship tills HEMMET finns i spelet) och skriver till hemmet/:

  avatars.webp   alla porträtt i en sprite (ett artefakt/CDN-vänligt anrop i stället för hundratals)

  icons.webp     alla item-ikoner i en sprite

  index.html     hemmet.template.html + app.js + datan inbakad

"""

import argparse

import datetime

import json

import math
import numpy as np
import re

import shutil

from pathlib import Path



from PIL import Image, ImageChops, ImageEnhance, ImageFilter



from render_model import render as render_model



ROOT = Path(__file__).resolve().parent.parent

SRC, SITE = ROOT / "data" / "hc", ROOT / "hemmet"

AV, IC = 84, 40          # pixelstorlek per porträtt och ikon i spritarna

AV_COLS, IC_COLS = 16, 32





def sprite(files, size, cols, out):

    rows = max(1, math.ceil(len(files) / cols))

    sheet = Image.new("RGB", (cols * size, rows * size), (6, 10, 20))

    for i, f in enumerate(files):

        im = Image.open(f).convert("RGB").resize((size, size), Image.LANCZOS)

        sheet.paste(im, ((i % cols) * size, (i // cols) * size))

    sheet.save(out, "WEBP", quality=82, method=6)

    return rows





RAW = ROOT / "assets" / "raw" / "interface"

# Achievement-ikoner (spelets egna, från wow.export) → en sprite; namnet är nyckeln i sidan

ACH_ICONS = [f"achievement_level_{n}" for n in (10, 20, 30, 40, 50, 60)] + [

    "achievement_reputation_08", "achievement_quests_completed_07", "achievement_zone_westfall_01",

    "achievement_zone_stranglethorn_01", "achievement_zone_dunmorogh", "achievement_zulgurub_jindo",

    "achievement_zone_duskwood", "achievement_zone_tanaris_01", "achievement_pvp_a_01", "achievement_pvp_a_14",

    "achievement_zone_blackrock_01", "achievement_zone_elwynnforest", "achievement_zone_ironforge",

]

EXTRA_ICONS = ["inv_chest_plate03", "inv_sword_04", "inv_wand_07", "inv_jewelry_talisman_07", "inv_shield_05",

               "achievement_pvp_a_03", "achievement_pvp_a_07", "achievement_pvp_a_10",
               # Forevers egna ikoner (Blizzards fil-id): Thunderfury, epic-delar, vapensköld, Riverglades och Hyjal
               "fd_135349", "fd_133073", "fd_133077", "fd_132738", "fd_4504543", "fd_1032150", "fd_409547"]

# Zonernas målningar som bakgrund på tavlan

ZONE_ICONS = {

    "elwynn": "elwynnforest", "westfall": "westfall_01", "redridge": "redridgemountains", "duskwood": "duskwood",

    "hillsbrad": "hillsbradfoothills", "stv": "stranglethorn_01", "dustwallow": "dustwallowmarsh", "tanaris": "tanaris_01",

    "hinterlands": "hinterlands_01", "ungoro": "ungorocrater_01", "steppes": "burningsteppes_01",

    "wpl": "westernplaguelands_01", "winterspring": "winterspring",

}

RENDER_H = 520           # höjd på pallarnas helkroppsbilder

RENDER_REF = 780         # så många px i Blizzards bild motsvarar hela höjden (en lång night elf)

EYE, EYE_FRAMES = 44, 80   # rutstorlek och antal rutor i ögats animation

FRAMES = ["ui-achievement-achievementbackground", "ui-achievement-iconframe", "ui-achievement-alert-background-mini", "ui-achievement-bling", "ui-achievement-shields"]





def build_wow_art():

    out = SITE / "ach"

    out.mkdir(exist_ok=True)

    # topplistornas ikoner (spelets föremålsikoner, jpg) och rangmärkena för PvP-trappan ligger i samma sprite

    names = ACH_ICONS + EXTRA_ICONS

    files = [next(p for p in (RAW / "icons" / f"{n}.png", RAW / "icons" / f"{n}.jpg") if p.exists()) for n in names]

    onyxia = ROOT / "assets" / "art" / "boss-onyxia.webp"

    names = list(names)

    if onyxia.exists():   # bossporträttet från guildsidan, beskuret till en ikon

        im = Image.open(onyxia).convert("RGB")

        s = min(im.size)

        crop = out / "_onyxia.png"

        im.crop(((im.width - s) // 2, 0, (im.width + s) // 2, s)).resize((64, 64), Image.LANCZOS).save(crop)

        files.append(crop)

        names.append("onyxia")

    sprite(files, 64, 8, out / "icons.webp")

    for zid, icon in ZONE_ICONS.items():

        Image.open(RAW / "icons" / f"achievement_zone_{icon}.png").convert("RGB").save(out / f"zone-{zid}.webp", "WEBP", quality=88)

    for f in FRAMES:

        Image.open(RAW / "achievementframe" / f"{f}.png").save(out / f"{f.replace('ui-achievement-', '')}.webp", "WEBP", quality=88)

    # Dungeon Finder-ögat: 80 rutor ur spelets flipbook (ögat tittar runt och blinkar) → en remsa för CSS-animationen

    book = Image.open(RAW / "hud" / "uigroupfinderflipbook.png").convert("RGBA")

    strip = Image.new("RGBA", (EYE_FRAMES * EYE, EYE))

    for i in range(EYE_FRAMES):

        x, y = 1 + (i % 11) * EYE, 311 + (i // 11) * EYE

        strip.paste(book.crop((x, y, x + EYE, y + EYE)), (i * EYE, 0))

    strip.save(out / "lfg-eye.webp", "WEBP", lossless=True)

    # Group Finder-fönstret ur spelets bildark: panelen med äventyrarna (ljusad, originalet är nästan svart),

    # och de runda rollikonerna (tank, healer, dps i den ordningen)

    lfg = Image.open(RAW / "lfgframe" / "groupfinderc60.png").convert("RGBA")

    ImageEnhance.Brightness(lfg.crop((0, 0, 450, 450)).convert("RGB")).enhance(2.2).save(out / "lfg-panel.webp", "WEBP", quality=86, method=6)

    roles = Image.new("RGBA", (26 * 3, 26))

    for i, box in enumerate(((976, 1, 1002, 27), (948, 1, 974, 27), (903, 45, 929, 71))):

        roles.paste(lfg.crop(box), (i * 26, 0))

    roles.save(out / "lfg-roles.webp", "WEBP", lossless=True)

    # Meeting stone till gruppsöket: spelets 3D-modell ritad till en bild (görs en gång, tar några sekunder)

    stone = out / "meetingstone.webp"

    if not stone.exists():

        d = ROOT / "assets" / "raw" / "world" / "meetingstone"

        render_model(d / "meetingstone01.gltf", {"meetingstone01": d / "meetingstone01.png", "bindstonesign07": d / "bindstonesign07.png"},

                     out_h=560, yaw=90).save(stone, "WEBP", quality=88, method=6)

    # Alliance-bannern (blått och guld, sidans färger) som fond bakom pallens etta

    banner = out / "banner.webp"

    if not banner.exists():

        d = ROOT / "assets" / "raw" / "world" / "banner"

        render_model(d / "tournament_banner_human02_nocol.gltf", {"tournament_banner_human01": d / "tournament_banner_human01.png"},

                     out_h=620, yaw=270, pitch=4).save(banner, "WEBP", quality=88, method=6)

    # Lådan från Explorers' League som pallsteg (ritad lite uppifrån så att locket syns: figurerna står på den)

    crate = out / "crate.webp"

    if not crate.exists():

        d = ROOT / "assets" / "raw" / "world" / "crate"

        render_model(d / "10el_explorersleague_box03.gltf", {"10el_explorersleague_boxstack03_4252503": d / "10el_explorersleague_boxstack03_4252503.png"},

                     out_h=300, yaw=0, pitch=12).save(crate, "WEBP", quality=90, method=6)

    # den handritade pilen (svart på genomskinligt) i guld

    arrow = Image.open(ROOT / "assets" / "raw" / "interface" / "arrow.png").convert("RGBA")

    gold = Image.new("RGBA", arrow.size, (240, 210, 122, 255))

    gold.putalpha(arrow.getchannel("A"))

    gold.save(out / "arrow.webp", "WEBP", lossless=True)

    # loggan (H:et i sigillet, vit bakgrund borttagen) i två storlekar: sidan och flikikonen

    logo = Image.open(ROOT / "assets" / "raw" / "logo" / "hemmet-h.png").convert("RGBA")

    logo.resize((240, round(240 * logo.height / logo.width)), Image.LANCZOS).save(out / "logo.webp", "WEBP", quality=92)

    # korten bakom "Se vad som väntar": Elwynns karta (resan) och Molten Core (raiding), i full upplösning

    for f in ("leveling", "raiding"):

        im = Image.open(ROOT / "assets" / "raw" / "choose" / f"{f}.png").convert("RGB")

        im.resize((900, round(900 * im.height / im.width)), Image.LANCZOS).save(out / f"choose-{f}.webp", "WEBP", quality=86)

    icon = Image.new("RGBA", (max(logo.size),) * 2)

    icon.alpha_composite(logo, ((icon.width - logo.width) // 2, (icon.height - logo.height) // 2))

    icon.resize((64, 64), Image.LANCZOS).save(out / "logo-64.png")

    return {n: i for i, n in enumerate(names)}





# Bedrifter: Forevers achievements och yrken (scripts/ach_static.py) och statistikraderna som titlarna bygger på
FOREVER = ROOT / "data" / "forever"
TITLE_STATS = ["Total kills that grant experience or honor", "Need rolls made on loot", "Greed rolls made on loot",
               "Times camped", "Fish caught", "Mounts owned", "Health potions consumed", "Mana potions consumed",
               "Elixirs consumed", "Flasks consumed", "Total deaths", "Number of times hearthed", "Number of hugs",
               "Critters killed", "Quests completed", "Flight paths taken"]


# Blizzards beskrivningar på svenska (Alliance-sidan där det står båda). Okända står kvar på engelska
SV = [
    (r"Reach level (\d+) for the first time on a (\w+)\.", r"Nå level \1 med en \2."),
    (r"Reach (\d+) skill in (\w+) for the first time\.", r"Nå \2 \1."),
    (r"Reach the rank of (.+?)(?: or .+)? in the Player vs\. Player Honor System\.", r"Nå rangen \1 i PvP."),
    (r"Reach exalted reputation with the (?:\w+ \w+|Defilers|Frostwolf Clan|Darkspear Raiders) or (.+)\.", r"Exalted med \1."),
    (r"Complete Week (\d+) of the Field of Honor Journey\.", r"Klara vecka \1 av Field of Honor."),
    (r"Complete the following dungeons\.", "Klara dungeonsen i paketet."),
    (r"Defeat the following encounters in (?:the )?(.+)\.", r"Fäll bossarna i \1."),
    (r"Defeat Onyxia\.", "Fäll Onyxia."),
    (r"Complete the questline beginning with (.+), and ending with (.+)\.", r"Klara questkedjan från \1 till \2."),
    (r"Have a character with the Explore Azeroth achievement\.", "Utforska hela Azeroth."),
    (r"Complete the zone map for all existing zones in Eastern Kingdoms and Kalimdor on a single character\.", "Utforska varje zon i Eastern Kingdoms och Kalimdor."),
    (r"Complete the maps of (.+) on a single character:", r"Utforska hela \1."),
    (r"Explore (.+), revealing the covered areas of the world map\.", r"Utforska hela \1."),
]


def sv(desc):
    for pat, to in SV:
        if re.fullmatch(pat, desc or ""):
            return re.sub(pat, to, desc)
    return desc


def build_forever():
    """Achievement-definitionerna och yrkesikonerna till sidan, ikonerna i en sprite (ach/forever.webp)."""
    if not (FOREVER / "achievements.json").exists():
        return None
    achs = json.loads((FOREVER / "achievements.json").read_text(encoding="utf-8"))
    profs = json.loads((FOREVER / "professions.json").read_text(encoding="utf-8"))
    icons = sorted({a["icon"] for a in achs.values() if a["icon"]} | set(profs.values()))
    files = [FOREVER / "ach-icons" / f"{i}.jpg" for i in icons]
    files = [p for p in files if p.exists()]
    pos = {int(p.stem): k for k, p in enumerate(files)}
    sprite(files, 56, 16, SITE / "ach" / "forever.webp")
    return {
        "a": [[n, a["cat"], a["sub"], sv(a["desc"]), pos.get(a["icon"], -1), a["order"]] for n, a in achs.items()],
        "p": {n: pos.get(i, -1) for n, i in profs.items()}, "cols": 16, "stats": TITLE_STATS, "map": build_tour_map(),
    }


# Turisternas karta: spelets kontinentkartor (wow.export, interface/worldmap) med varje zons markering som mask.
# Zonens ruta på kontinenten räknas ut ur UiMapAssignment (världskoordinater: x norrut, y västerut).
WORLDMAP = ROOT / "assets" / "raw" / "worldmap"
TOUR_CROP = {"kalimdor": (290, 710), "azeroth": (300, 720)}   # bara landet, inte hela havet (x-led i 1002 px)
TOUR_HL = {"Alterac Mountains": "alterac", "Arathi Highlands": "arathi", "Azshara": "aszhara", "The Barrens": "barrens",
           "Dustwallow Marsh": "dustwallow", "Elwynn Forest": "elwynn", "Hillsbrad Foothills": "hilsbrad", "Mount Hyjal": "hyjal",
           "Riverglades": "riverlands", "Shen'dralas": "shendralas", "Stranglethorn Vale": "stranglethorn",
           "Tirisfal Glades": "tirisfal", "The Hinterlands": "hinterlands", "Redridge Mountains": "redridge",
           "Silverpine Forest": "silverpine", "Un'Goro Crater": "ungorocrater"}


def build_tour_map():
    """Kartorna (ach/tour-<kontinent>.webp), en mask per zon (ach/tour/<zon>.webp) och guildflaggan (ach/flag.webp).
    Till sidan: zon → [kontinent, vänster, topp, bredd, höjd, flaggans x, y] i procent av den beskurna kartan."""
    if not (WORLDMAP / "UiMapAssignment.csv").exists():
        return None
    import csv
    maps = {r["ID"]: r for r in csv.DictReader(open(WORLDMAP / "UiMap.csv", encoding="utf-8"), delimiter=";")}
    reg = {}
    for r in csv.DictReader(open(WORLDMAP / "UiMapAssignment.csv", encoding="utf-8"), delimiter=";"):
        if r["UiMin"] == "0,0" and r["UiMax"] == "1,1":
            reg.setdefault(r["UiMapID"], [float(v) for v in r["Region"].split(",")])
    (SITE / "ach" / "tour").mkdir(parents=True, exist_ok=True)
    out = {}
    for cid, fn in (("1414", "kalimdor"), ("1415", "azeroth")):
        full = Image.new("RGB", (1024, 768))
        for i in range(12):
            full.paste(Image.open(WORLDMAP / fn / f"{fn}{i + 1}.png").convert("RGB"), ((i % 4) * 256, (i // 4) * 256))
        x0c, x1c = TOUR_CROP[fn]
        W, H = x1c - x0c, 668
        full.crop((x0c, 0, x1c, H)).resize((W * 2, H * 2), Image.LANCZOS).save(SITE / "ach" / f"tour-{fn}.webp", "WEBP", quality=86, method=6)
        cx0, cy0, _, cx1, cy1, _ = reg[cid]
        for zid, z in maps.items():
            name = z["Name_lang"]
            # Riverglades är ny i Forever och finns inte ritad på kontinentkartan: den står bara bland rutorna
            if z["ParentUiMapID"] != cid or z["Type"] != "3" or zid not in reg or name == "Riverglades":
                continue
            hl = WORLDMAP / "highlight" / f"{TOUR_HL.get(name, name.lower().replace(' ', '').replace("'", ''))}highlight.png"
            if not hl.exists():
                continue
            x0, y0, _, x1, y1, _ = reg[zid]
            L, R = (cy1 - y1) / (cy1 - cy0) * 1002 - x0c, (cy1 - y0) / (cy1 - cy0) * 1002 - x0c
            T, B = (cx1 - x1) / (cx1 - cx0) * H, (cx1 - x0) / (cx1 - cx0) * H
            # markeringen ligger i grönkanalen (spelet lägger den additivt): förstärkt till en alfamask
            # Bilden täcker zonkartans ruta i bredd men bara 668/1002 av höjden (zonkartorna är 3:2, texturen kvadratisk)
            g = Image.open(hl).convert("RGB").getchannel("G")
            # (några, t.ex. Silithus, går längre ner: då räcker bilden så långt formen gör)
            g = g.crop((0, 0, g.width, max(round(g.height * 668 / 1002), g.point(lambda v: 255 if v > 2 else 0).getbbox()[3])))
            hi = max(1, g.getextrema()[1])
            # förstärkt så att zonen är helt tänd inuti, och mjuk mot kanten (dimman lättar, ingen hård kant)
            mask = g.point(lambda v: min(255, round(v / hi * 255 * 2.2))).filter(ImageFilter.GaussianBlur(1.6))
            arr = np.asarray(mask, float)
            ys, xs = np.nonzero(arr > 128)
            fx, fy = (xs.mean() / g.width, ys.mean() / g.height) if len(xs) else (.5, .5)
            m = Image.new("RGBA", mask.size, (255, 255, 255, 0)); m.putalpha(mask)
            key = re.sub(r"[^a-z]", "", name.lower())
            m.save(SITE / "ach" / "tour" / f"{key}.webp", "WEBP", lossless=True)
            out[name] = [fn, *(round(v, 2) for v in (L / W * 100, T / H * 100, (R - L) / W * 100, (B - T) / H * 100,
                                                     (L + fx * (R - L)) / W * 100, (T + fy * (B - T)) / H * 100)), key]
    flag = SITE / "ach" / "flag.webp"
    if not flag.exists():
        d = ROOT / "assets" / "raw" / "world" / "guildflag"
        cloth = Image.open(d / "guildflagtest.png").convert("RGBA")
        border = Image.open(d / "guildflagtest_border.png").getchannel("A")
        tex = Image.composite(ImageChops.multiply(cloth, Image.new("RGBA", cloth.size, (240, 200, 100, 255))),
                              ImageChops.multiply(cloth, Image.new("RGBA", cloth.size, (46, 92, 170, 255))), border)
        tex.paste(cloth.crop((192, 0, 256, 256)), (192, 0))   # stången behåller sin egen färg
        logo = Image.open(ROOT / "assets" / "raw" / "logo" / "hemmet-h.png").convert("RGBA")
        logo.thumbnail((100, 100))
        tex.alpha_composite(logo, (96 - logo.width // 2, 100 - logo.height // 2))
        tex.putalpha(cloth.getchannel("A"))
        tex.save(d / "_hemmet.png")
        render_model(d / "guildflagtest.gltf", {"guildflagtest": d / "_hemmet.png"}, out_h=180, yaw=270, pitch=4).save(flag, "WEBP", quality=90)
    return out


def kompakt(members, history, av_index, ic_index, renders, ach_idx, slut=None):
    """Medlemmarna och händelserna i sidans korta format. slut (ms): bara händelser före den tiden (den frysta resan)."""
    out = []

    for m in members:

        s = m.get("stats") or {}

        out.append({

            "n": m["name"], "c": m["cls"], "r": m["race"], "g": m.get("gender"), "l": m["level"], "rk": m.get("rank"),

            "ll": m.get("lastLogin"), "il": m.get("ilvl"), "hp": m.get("hp"), "hk": m.get("hk"), "pr": m.get("pvpRank"),

            "t": m.get("title"), "ap": s.get("attack_power"), "sp": s.get("spell_power"),

            "spec": m.get("spec"), "role": m.get("role"), "hl": m.get("heal"), "rd": m["id"] if m["id"] in renders else None,

            "cr": max([v for v in (s.get("melee_crit"), s.get("ranged_crit"), s.get("spell_crit")) if v is not None], default=None),

            "a": av_index.get(m["id"], -1),

            "gear": [[g["slot"], g["name"], g["quality"], g.get("itemLevel"), ic_index.get(g.get("icon"), -1)]

                     for g in sorted(m.get("gear", []), key=lambda g: g["slot"])],

            "h": [(h.get(m["name"]) or {}).get("level") for h in history],
            # Bedrifter: klara achievements (index → ms), yrken (namn → [skill, tak]), titlarnas statistik och antal Exalted
            "fa": {ach_idx[n]: t for n, t in (m.get("ach") or {}).items() if n in ach_idx} if m.get("ach") is not None else None,
            "pf": m.get("prof"), "st": [(m.get("stat") or {}).get(k, 0) for k in TITLE_STATS] if m.get("stat") is not None else None,
            "ex": len(m["exalted"]) if m.get("exalted") is not None else None,

        })

    # Händelser: [tid, medlemsindex, typ, värde]  typ 0 level · 1 login · 2 logout (värde = inloggningen) · 3 hk · 4 rep (värde = faktionen) · 5 epic · 6 set (värde = namnet)

    idx = {m["name"]: i for i, m in enumerate(members)}

    kinds = {"level": 0, "login": 1, "logout": 2, "hk": 3, "rep": 4, "epic": 5, "set": 6}

    events = []

    log = SRC / "events.jsonl"

    if log.exists():

        for line in log.read_text(encoding="utf-8").splitlines():

            e = json.loads(line)

            if e["n"] in idx and (not slut or e["t"] < slut):

                events.append([e["t"], idx[e["n"]], kinds[e["k"]], e.get("v", e.get("s")), e.get("xp")])

    events.sort(key=lambda e: e[0])   # inloggningar och dings har egna tidsstämplar, så loggen är inte i ordning
    return out, events


def fryst_resa(payload, tpl_html, forever):
    """Efter nyår: resan som den såg ut när 2026 tog slut. Medlemmarna, porträtten och bilderna är de som Wrapped låste
    (data/hemmet/wrapped-2026/, läses bara), och historiken klipps vid årsskiftet. Bara ikonerna sparas här, en gång."""
    import wrapped
    låst, egen, ut = SRC / "wrapped-2026", SRC / "resan-2026", SITE / "resan-2026"
    kar = {k[0]: k for k in json.loads((låst / "data.json").read_text(encoding="utf-8"))["k"]}
    data = json.loads((låst / "members.json").read_text(encoding="utf-8"))
    members = data["members"]
    if not (egen / "icons.json").exists():
        egen.mkdir(exist_ok=True)
        icons = sorted({g["icon"] for m in members for g in m.get("gear", []) if g.get("icon") and (SRC / "icons" / f"{g['icon']}.jpg").exists()})
        sprite([SRC / "icons" / f"{n}.jpg" for n in icons], IC, IC_COLS, egen / "icons.webp")
        (egen / "icons.json").write_text(json.dumps(icons), encoding="utf-8")   # sist: den säger att kopian är hel
    ic_index = {n: i for i, n in enumerate(json.loads((egen / "icons.json").read_text(encoding="utf-8")))}
    ut.mkdir(exist_ok=True)
    shutil.copy2(egen / "icons.webp", ut / "icons.webp")
    snaps = sorted(p for p in (SRC / "snapshots").glob("*.json") if p.stem < "2027")
    history = [json.loads(p.read_text(encoding="utf-8")) for p in snaps]
    if (låst / "snapshot.json").exists():   # nyårsaftons egen bild skrivs över den första timmen på det nya året
        history[-1] = json.loads((låst / "snapshot.json").read_text(encoding="utf-8"))
    av = {m["id"]: kar[m["name"]][4] for m in members if m["name"] in kar}
    renders = {m["id"] for m in members if m["name"] in kar and kar[m["name"]][5]}
    out, events = kompakt(members, history, av, ic_index, renders, {a[0]: k for k, a in enumerate(forever["a"])}, wrapped.SLUT)
    nu = int(datetime.datetime.strptime(data["generated"], "%Y-%m-%d %H:%M").replace(tzinfo=datetime.timezone.utc).timestamp() * 1000)
    payload = {**payload, "generated": data["generated"], "dates": [p.stem for p in snaps], "events": events, "members": out, "fryst": nu}
    html = tpl_html.replace("__DATA__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    html = html.replace('"renders/"', '"wrapped/2026/renders/"')
    html = html.replace('url("avatars.webp")', 'url("wrapped/2026/avatars.webp")').replace('url("icons.webp")', 'url("resan-2026/icons.webp")')
    (SITE / "index.html").write_text(html, encoding="utf-8")
    print(f"Resan: fryst vid nyår, {len(out)} medlemmar · {len(events)} händelser")


def main():

    global SRC

    ap = argparse.ArgumentParser()

    ap.add_argument("--src", help="datamapp från fetch_hemmet.py (standard data/hc)")

    ap.add_argument("--name", default="", help="egen testsida, t.ex. glitch → hemmet/glitch.html med egna spritar (standard index.html)")

    ap.add_argument("--media", help="mapp med avatars/, icons/ och renders/ om de ligger någon annanstans än i --src (demon lånar GLI TCH:s)")

    ap.add_argument("--demo", action="store_true", help="förhandsvisning med exempeldata: sidan fryser \"nu\" vid datans tidpunkt och byter till \"vad som kommer\"-texter")

    ap.add_argument("--recruit", action="store_true", help="rekryteringssidan (med --demo): hero, FAQ och Flytta in; demon i en overlay")

    args = ap.parse_args()

    if args.src:

        SRC = ROOT / args.src

    MEDIA = ROOT / args.media if args.media else SRC

    pre = f"{args.name}-" if args.name else ""

    page = f"{args.name}.html" if args.name else "index.html"

    data = json.loads((SRC / "members.json").read_text(encoding="utf-8"))

    snaps = sorted((SRC / "snapshots").glob("*.json"))

    dates = [s.stem for s in snaps]

    history = [json.loads(s.read_text(encoding="utf-8")) for s in snaps]



    members = data["members"]

    avatars = [m for m in members if (MEDIA / "avatars" / f"{m['id']}.jpg").exists()]

    av_index = {m["id"]: i for i, m in enumerate(avatars)}

    sprite([MEDIA / "avatars" / f"{m['id']}.jpg" for m in avatars], AV, AV_COLS, SITE / f"{pre}avatars.webp")



    icons = sorted({g["icon"] for m in members for g in m.get("gear", []) if g.get("icon") and (MEDIA / "icons" / f"{g['icon']}.jpg").exists()})

    ic_index = {n: i for i, n in enumerate(icons)}

    sprite([MEDIA / "icons" / f"{n}.jpg" for n in icons], IC, IC_COLS, SITE / f"{pre}icons.webp")



    # Helkroppsbilder för pallarna: beskurna till figuren och nedskalade (originalen är 1600×1200 med mycket luft)

    rdir = SITE / f"{pre}renders"

    rdir.mkdir(exist_ok=True)

    renders = set()

    wanted = {m["id"] for m in members}   # bara bilder för dem som finns med på sidan

    for src in (MEDIA / "renders").glob("*.png") if (MEDIA / "renders").exists() else []:

        if int(src.stem) not in wanted:

            continue

        dst = rdir / f"{src.stem}.webp"

        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:

            im = Image.open(src).convert("RGBA")

            box = im.getbbox()

            if not box:

                continue

            # Behåll Blizzards skala så att en gnome inte blir lika lång som en night elf: alla bilder får samma

            # höjd räknat från fötterna (RENDER_REF px i originalet), med luft ovanför de korta.

            top = min(box[1], box[3] - RENDER_REF)

            im = im.crop((box[0], top, box[2], box[3]))

            im = im.resize((max(1, round(im.width * RENDER_H / im.height)), RENDER_H), Image.LANCZOS)

            im.save(dst, "WEBP", quality=82, method=4)   # 6 är 50 gånger långsammare och bara 2 % mindre

        renders.add(int(src.stem))

    for f in rdir.glob("*.webp"):

        if int(f.stem) not in renders:

            f.unlink()



    # Kompakt data till sidan

    forever = build_forever()
    ach_idx = {a[0]: k for k, a in enumerate(forever["a"])} if forever else {}
    out, events = kompakt(members, history, av_index, ic_index, renders, ach_idx)
    payload = {

        "guild": data["guild"], "realm": data["realm"], "generated": data["generated"], "dates": dates, "events": events,

        "max": 60,   # WoW Forever stannar på 60 för gott

        "av": {"size": AV, "cols": AV_COLS}, "ic": {"size": IC, "cols": IC_COLS}, "achIcons": build_wow_art(),

        "members": out, "forever": forever,

    }

    if args.recruit:

        payload["recruit"] = True

    if args.demo:   # tidpunkten datan "hämtades": sidan räknar "för 12 min sedan" från den, inte från dagens datum

        payload["demo"] = {"now": int(datetime.datetime.strptime(data["generated"], "%Y-%m-%d %H:%M").timestamp() * 1000)}



    # Heron: första bilden i assets/raw/hero/ (t.ex. en laddningsskärm eller en egen skärmdump från Elwynn)

    hero_src = sorted(p for p in (ROOT / "assets" / "raw" / "hero").glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))

    if hero_src:

        im = Image.open(hero_src[0]).convert("RGB")

        if im.width > 2400:

            im = im.resize((2400, round(im.height * 2400 / im.width)), Image.LANCZOS)

        im.save(SITE / "hero.webp", "WEBP", quality=82)

        payload["hero"] = True

        print(f"Hero-bild: {hero_src[0].name}")



    # (Outland-konsten behövs inte: Forever har inga levels över 60)



    tpl = (SITE / "hemmet.template.html").read_text(encoding="utf-8")

    app = (SITE / "app.js").read_text(encoding="utf-8")

    html = tpl.replace("__APP__", app).replace("__DATA__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))

    html = html.replace('"renders/"', f'"{pre}renders/"')

    html = html.replace('url("avatars.webp")', f'url("{pre}avatars.webp")').replace('url("icons.webp")', f'url("{pre}icons.webp")')

    if args.name:   # egen sida: guildens namn i titeln så att sidorna går att skilja åt

        if args.recruit:   # rekryteringssidan heter bara HEMMET, med kort beskrivning för delade länkar

            html = html.replace('content="<HEMMET> - en guild för spelare från många gamla gäng. PUGs among friends i WoW Forever."', 'content="En Guild of Guilds i WoW Forever."', 1)

            html = html.replace("<title>HEMMET</title>", "<title>HEMMET - svensk guild i WoW Forever</title>", 1)   # det folk söker på

            # Google Analytics (bara hemmet.wtf): först i <head> som Google vill

            html = html.replace('<meta charset="utf-8">', '''<meta charset="utf-8">

<!-- Google tag (gtag.js) -->

<script async src="https://www.googletagmanager.com/gtag/js?id=G-7J22MCW321"></script>

<script>

  window.dataLayer = window.dataLayer || [];

  function gtag(){dataLayer.push(arguments);}

  gtag('js', new Date());



  gtag('config', 'G-7J22MCW321');

</script>''', 1)

        else:

            html = html.replace("<title>HEMMET</title>", "<title>HEMMET · Förhandsvisning</title>" if args.demo else f"<title>HEMMET · {data['guild']}</title>", 1)

    if args.demo and not args.recruit:   # ledningsdemon: bara för den som fått länken, inte sökmotorer

        html = html.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n<meta name="robots" content="noindex, nofollow">', 1)

    if args.recruit:   # hemmet.wtf ska synas på Google: en kanonisk adress

        html = html.replace('<link rel="icon"', '<link rel="canonical" href="https://hemmet.wtf/">\n<link rel="icon"', 1)

    (SITE / page).write_text(html, encoding="utf-8")
    # Bedrifter: samma sida i bedrifter/, som visar bara den delen. <base> så att bilder och länkar pekar på roten
    if forever and not args.name:
        (SITE / "bedrifter").mkdir(exist_ok=True)
        sub = html.replace('<meta charset="utf-8">', '<html lang="sv" data-page="bedrifter">\n<meta charset="utf-8">\n<base href="../">', 1)
        sub = sub.replace("<title>HEMMET</title>", "<title>HEMMET · Bedrifter</title>", 1)
        (SITE / "bedrifter" / "index.html").write_text(sub, encoding="utf-8")
        # HEMMET 2026 Wrapped (hallen.hemmet.wtf/wrapped/): guildens år och varje karaktärs, fryses vid nyår
        import wrapped
        wrapped.build(SRC, av_index, renders, {"size": AV, "cols": AV_COLS}, karta=forever.get("map"))
        # Resan fryses samtidigt som Wrapped. Bedrifter ovan byggs vidare av den färska datan
        if (SRC / "wrapped-2026" / "data.json").exists():
            try:
                fryst_resa(payload, tpl.replace("__APP__", app), forever)
            except Exception as e:  # noqa: BLE001   då ligger den levande resan kvar: hämtningen får aldrig stanna av det här
                print(f"::warning::Resan kunde inte frysas: {e!r}")

    print(f"{len(members)} medlemmar · {len(avatars)} porträtt · {len(icons)} ikoner · {len(dates)} snapshots · "

          f"{(SITE / page).stat().st_size // 1024} KB {page}")





if __name__ == "__main__":

    main()

