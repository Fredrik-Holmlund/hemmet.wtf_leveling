"""
Hall of Fame (hallen.hemmet.wtf/hallen/): vem i HEMMET som var först med vad, och de tomma socklarna.

  python scripts/hallen.py --src data/hemmet            varje körning: uppdaterar liggaren och bygger hemmet/hallen/
  python scripts/hallen.py --src data/hemmet --fran-git  en gång: bygger liggaren ur alla gamla hämtningar i git
  python scripts/hallen.py --src data/hemmet --lista     skriver ut alla förstaplatser

Liggaren, data/hemmet/hallen.json, är hallens minne och committas av hämtningen:
  folk   alla som någonsin bott i guilden: namn (även gamla), klass, ras, kön, level och när de flyttade in och ut
  plats  belagda förstaplatser, [tid, id, värde]. Rader läggs till men tas aldrig bort. På sidan syns bara de som bor här
  vitrin det man ser när man klickar på någon: gear, spec och siffror. Den som flyttar ut behåller det sista
Bilden av den som står på en sockel sparas i data/hemmet/hallen/<id>.webp när platsen tas, och byts sedan inte.

Vad som räknas som belagt:
  - Karaktären bodde i HEMMET när det hände.
  - Achievements gäller hela kontot, så alts får dem också. Därför måste karaktären själv ha gjort det: dingat till 60,
    ha skillen, ha hk, ha ryktet, eller ha en boss-kill i statistiken senast dygnet efter.
  - Zoner: den som var där har tiden på sekunden, alts på samma konto får den avrundad till hel minut.
  - Levels: bara 25, 45 och 60, där Blizzard har en exakt tid. Level 10 räknas inte: första hämtningen satte den på alla.
"""
import argparse
import collections
import datetime
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "hemmet"
FOREVER = ROOT / "data" / "forever"
STATYER = ROOT / "assets" / "hallen"      # 3D-statyerna, packade av prototyp/hallen/statyer/packa_hallen.py
TZ = ZoneInfo("Europe/Stockholm")
TIM, DAG = 3_600_000, 86_400_000
SLUT_2026 = int(datetime.datetime(2027, 1, 1, tzinfo=TZ).timestamp() * 1000)
RELEASE = int(datetime.datetime(2026, 11, 5, tzinfo=TZ).timestamp() * 1000)
SLACK = 2 * TIM          # rostern hämtas var 30:e minut, så in- och utflyttning är ungefärliga
KVAR = 10                # så många belagda per förstaplats sparas (level 60 och raiderna: alla)

KLASS = {"warrior": "Warrior", "paladin": "Paladin", "hunter": "Hunter", "rogue": "Rogue", "priest": "Priest",
         "shaman": "Shaman", "mage": "Mage", "warlock": "Warlock", "druid": "Druid"}
# raid → (achievement, sista bossen i statistiken, så många av oss på samma minut räknas som en guildgrupp)
RAIDS = {"hyjal": ("Conqueror of the Wilds", "The Wild King kills (Hyjal Summit)", 10),
         "deeps": ("Conqueror of the Deeps", "Sonya Darkhallow Kills (Barrow Deeps)", 5),
         "onyxia": ("Conqueror of the Lair", "Onyxia kills (Onyxia's Lair)", 10)}
RAIDNAMN = {"onyxia": ("Onyxia's Lair", "Onyxia"), "deeps": ("Barrow Deeps", "Sonya Darkhallow"), "hyjal": ("Hyjal Summit", "The Wild King")}   # en ny raid läggs till sist här och i RAIDS, den sista öppnas först
# PvP-rekorden: titel → rad i spelstatistiken. Den som flyttat ut behåller sin siffra
PVPREK = {"Flest Honorable Kills": "Total Honorable Kills", "Flest vunna battlegrounds": "Battlegrounds won",
          "Flest flaggor i Warsong Gulch": "Warsong Gulch flags captured", "Flest baser i Arathi Basin": "Arathi Basin bases assaulted",
          "Flest torn i Alterac Valley": "Alterac Valley towers captured", "Flest vunna Alterac Valley": "Alterac Valley victories",
          "Flest flaggor på Darkspear Islands": "Darkspear Islands flags captured", "Flest kills ute i världen": "World Honorable Kills",
          "Flest vunna dueller": "Duels won"}
ARTISAN = {"Artisan Alchemist": "Alchemy", "Artisan Blacksmith": "Blacksmithing", "Artisan Enchanter": "Enchanting",
           "Artisan Engineer": "Engineering", "Artisan Leatherworker": "Leatherworking", "Artisan Tailor": "Tailoring"}
# Saknar achievement: dagen skillen nådde 300 syns i dagssnapshoten
SKILL = {"Herbalism": "Highest Herbalism skill", "Mining": "Highest Mining skill", "Skinning": "Highest Skinning skill",
         "Cooking": "Cooking skill", "Fishing": "Fishing skill", "First Aid": "First Aid skill"}
RANK = {"Rank 3": "Sergeant", "Rank 7": "Knight-Lieutenant", "Rank 10": "Lieutenant Commander", "Rank 13": "Field Marshal", "Rank 14": "Grand Marshal"}
PVP_REP = {"Master of Alterac Valley": "Stormpike Guard", "Master of Arathi Basin": "The League of Arathor",
           "Master of Warsong Gulch": "Silverwing Sentinels", "Master of Darkspear Islands": "Theramore Expeditionary Force"}
SÄSONG = ["Field of Honor: Week 4", "Field of Honor: Week 7", "Field of Honor: Week 10"]
SPELUNKER = ["Novice Spelunker", "Experienced Spelunker", "Master Spelunker"]
UTFORSKA = ["Explore Kalimdor", "Explore Eastern Kingdoms", "Explore Azeroth"]
DUNGEONSET = {"Feralheart Raiment", "Beastmaster Armor", "Sorcerer's Regalia", "Soulforge Armor", "Vestments of the Virtuous",
              "Darkmantle Armor", "The Five Thunders", "Deathmist Raiment", "Battlegear of Heroism"}


# ikoner till det som inte har någon egen i spelet
PVPIKON = dict(zip(PVPREK, (132486, 236671, 132483, 236712, 236351, 236711, 441150, 237272, 132147)))
REKIKON = {"Hela vägen": 236567, "Blixten": 135812, "Raketen": 135815, "Slutspurten": 132307, "Maratondagen": 236565, "Längsta streaken": 236383, "Nattugglan": 135736, "Morgonpigg": 135819}
REPIKON = {"Stormpike Guard": 236711, "The League of Arathor": 236712, "Silverwing Sentinels": 236396, "Theramore Expeditionary Force": 441150,
           "Darnassus": 236740, "Azeroth Commerce Authority": 133785, "Magram Clan Centaur": 132261, "Gelkis Clan Centaur": 132261}


def läs(p):
    return json.loads(p.read_text(encoding="utf-8"))


def spara(fil, L):
    tmp = fil.with_suffix(".tmp")   # en halvskriven liggare får aldrig committas
    tmp.write_text(json.dumps(L, ensure_ascii=False, separators=(",", ":")).replace('],"', '],\n"').replace('},"', '},\n"'), encoding="utf-8")
    tmp.replace(fil)


def stat(m, k):
    return (m.get("stat") or {}).get(k) or 0


# siffrorna till vänster när man klickar på någon: rubrik → rad i spelstatistiken
SIFFROR = {"Kills": "Total kills", "Deaths": "Total deaths", "Quests": "Quests completed", "Dungeons": "Total 5-player dungeons entered",
           "Honorable Kills": "Total Honorable Kills", "Kramar": "Number of hugs"}


# Med Spirit of Redemption dör en Priest två gånger: Blizzard räknar både kroppen och ängeln, så dödsfallen ökar med jämna tal. De dagarna
# halveras dödsfallen i dungeons, raids och battlegrounds, och lika mycket av det totala. Talangen (sor) hämtas och sparas i liggaren.
DÖDSRADER = {"dungeon": ["Total deaths in 5-player dungeons"], "raid": [f"Total deaths in {n}-player raids" for n in (10, 20, 40)],
             "bg": [f"Deaths in {b}" for b in ("Alterac Valley", "Arathi Basin", "Darkspear Islands", "Warsong Gulch")]}


# ---------- achievements att ta ----------
# Våra egna mål, mätta i spelstatistiken: nyckel → (kategori, titel, text, ikon, rader i statistiken, trappsteg). När ett steg är taget
# visas nästa. Höj aldrig ett steg som redan finns, lägg till ett nytt sist. Ikonerna ligger i data/forever/hallen-ikoner/
DUNGBOSS = lambda r: " kills (" in r.lower() and r not in {rad for _, rad, _ in RAIDS.values()}
MÅL = {
    "quests": ("Levelingresan", "Hela byns hantlangare", "Klara {} quests.", 134328, ["Quests completed"], [2000, 2500]),
    "flyg": ("Levelingresan", "Frequent flyer", "Ta {} flight paths.", 132239, ["Flight paths taken"], [2000, 4000]),
    "nycklar": ("Raiding", "Nyckelknippan", "Döda slutbossen tio gånger i alla {} dungeons. Ja, även i den i Orgrimmar.", 135828, "@dungeons", [27]),
    "lila": ("Gear", "Masterlootern", "Loota {} epics.", 135277, ["Epic items looted"], [500, 1000]),
    "fisk": ("Professions", "En kast till", "Fånga {} fiskar.", 133888, ["Fish caught"], [25_000, 50_000]),
    "hk": ("PvP", "Hordens sämsta dag", "Ta {} Honorable Kills.", 132486, ["Total Honorable Kills"], [100_000, 250_000]),
    "flagga": ("PvP", "Flaggtjuven", "Ta {} flaggor i Warsong Gulch.", 132483, ["Warsong Gulch flags captured"], [2000, 5000]),
    "hearth": ("Hemmaliv", "Hemma bäst", "Använd din Hearthstone {} gånger.", 134414, ["Number of times hearthed"], [1000, 2500]),
    "kram": ("Hemmaliv", "Världens längsta famn", "Dela ut {} kramar.", 236685, ["Number of hugs"], [50_000, 100_000]),
    "fall": ("Hemmaliv", "Slow Fall är för andra", "Ramla ihjäl {} gånger.", 136106, ["Deaths from falling"], [100, 250]),
}
# Exalted, bara det som ingen har än. Nyckeln till de andra är rep:<faction>
EXALTED = {"Argent Dawn": ("Plaguelands städar sig inte själv.", 133440), "Timbermaw Hold": ("Många furbolgs. Väldigt många furbolgs.", 134174),
           "Wintersaber Trainers": ("Samma tre quests, tills du får din tiger.", 132252), "Thorium Brotherhood": ("Ta med malm. Mycket malm.", 134173),
           "Stormwind": ("Hela stan ska veta vem du är.", 132483), "Ironforge": ("De bjuder på ölen sedan.", 132792), "Gnomeregan": ("De små behöver oss.", 136243)}
# Det vi gör ihop: nyckel → (kategori, titel, text, ikon, rader som summeras eller en egen räkning i gemensamt(), trappsteg).
# Stegen är satta ur takten 10-31 december 2026, så att det första tar ungefär tre månader
RES = ["Resurrected by priests", "Redeemed by paladins", "Revived by druids", "Rebirthed by druids", "Spirit returned to body by shamans", "Resurrected by soulstones"]
GEMENSAMT = {
    "60": ("HEMMET", "Ett fullt hus", "{} av oss på level 60.", 236567, "@60", [500, 650]),
    "gm": ("HEMMET", "En av varje", "En Grand Marshal i alla {} klasser.", 236608, "@gm", [9]),
    "quests": ("HEMMET", "Vi tar den på vägen", "Klara {} quests.", 134328, ["Quests completed"], [750_000, 1_000_000]),
    "hearth": ("HEMMET", "Alla vägar leder hem", "Hearths: {} stycken.", 134414, ["Number of times hearthed"], [100_000, 250_000]),
    "död": ("HEMMET", "Vi dör inte ensamma", "Dö {} gånger.", 237273, ["Total deaths"], [300_000, 500_000]),
    "karta": ("HEMMET", "Resebyrån", "{} av oss har utforskat hela Azeroth.", 237387, "@karta", [50, 100]),
    "creatures": ("Levelingresan", "Skadedjursbekämparna", "Döda {} creatures. Vargarna i Elwynn räknas.", 237272, ["Creatures killed"], [20_000_000, 40_000_000]),
    "abandon": ("Levelingresan", "Den var ändå tråkig", "Överge {} quests.", 134331, ["Quests abandoned"], [100_000, 200_000]),
    "hyjal": ("Raiding", "Kungen är död.. igen..", "Döda The Wild King {} gånger.", 409547, ["The Wild King kills (Hyjal Summit)"], [2000, 5000]),
    "deeps": ("Raiding", "Sov gott, Sonya!", "Döda Sonya Darkhallow {} gånger.", 1417431, ["Sonya Darkhallow Kills (Barrow Deeps)"], [1500, 4000]),
    "onyxia": ("Raiding", "Aldrig nog med huvuden!", "Döda Onyxia {} gånger.", 254650, ["Onyxia kills (Onyxia's Lair)"], [3000, 7500]),
    "umbrinoth": ("Raiding", "Monstret under sängen", "Fäll Umbrinoth {} gånger.", 136122, "@umbrinoth", [10, 50]),
    "lila": ("Gear", "Allt är lila", "Loota {} epics.", 135277, ["Epic items looted"], [8000, 20_000]),
    "lfm": ("Raiding", "LFM 1 tank", "Kliv in i en dungeon {} gånger.", 132341, ["Total 5-player dungeons entered"], [100_000, 200_000]),
    "wipe": ("Raiding", "My bad", "Dö {} gånger i dungeons och raids.", 236399, DÖDSRADER["dungeon"] + DÖDSRADER["raid"], [80_000, 150_000]),
    "res": ("Raiding", "Upp och hoppa", "Bli uppväckt {} gånger av en kompis.", 135955, RES, [35_000, 75_000]),
    "fisk": ("Professions", "Tomt i sjön", "Fånga {} fiskar.", 133888, ["Fish caught"], [250_000, 500_000]),
    "de": ("Professions", "Den gick till Strange Dust", "Disenchanta {} föremål.", 136244, ["Items disenchanted"], [60_000, 100_000]),
    "bandage": ("Professions", "Plåster på allt", "Använd {} bandage.", 133688, ["Bandages used"], [120_000, 200_000]),
    "flask": ("Professions", "Flask på allt", "Drick {} flasks.", 134821, ["Flasks consumed"], [7500, 20_000]),
    "prof": ("Professions", "Hantverkarhuset", "Få {} professions till 300.", 136241, "@prof", [1500, 2000]),
    "hk": ("PvP", "Vi mot Horde", "Ta {} Honorable Kills.", 132486, ["Total Honorable Kills"], [1_500_000, 3_000_000]),
    "bg": ("PvP", "Bättre lag", "Vinn battlegrounds {} gånger.", 236671, ["Battlegrounds won"], [20_000, 50_000]),
    "flagga": ("PvP", "Den är vår nu", "Ta {} flaggor i Warsong Gulch.", 132483, ["Warsong Gulch flags captured"], [5000, 10_000]),
    "avvinst": ("PvP", "Vi 1, Drek'Thar 0", "Vinn Alterac Valley {} gånger.", 236711, ["Alterac Valley victories"], [6000, 15_000]),
    "torn": ("PvP", "Det brinner, det brinner!", "Ta {} torn i Alterac Valley.", 236351, ["Alterac Valley towers captured"], [2500, 5000]),
    "abvinst": ("PvP", "2 000 resources", "Vinn Arathi Basin {} gånger.", 236712, ["Arathi Basin victories"], [2500, 6000]),
    "baser": ("PvP", "Lumber Mill, alltid Lumber Mill", "Ta {} baser i Arathi Basin.", 132486, ["Arathi Basin bases assaulted"], [2500, 6000]),
    "wsgvinst": ("PvP", "3-0 och hem igen", "Vinn Warsong Gulch {} gånger.", 236396, ["Warsong Gulch victories"], [6500, 15_000]),
    "retur": ("PvP", "Den där är också vår", "Lämna tillbaka {} flaggor i Warsong Gulch.", 132483, ["Warsong Gulch flags returned"], [1500, 3000]),
    "öarna": ("PvP", "Sol, bad och Horde", "Vinn Darkspear Islands {} gånger.", 441150, ["Darkspear Islands victories"], [2000, 5000]),
    "drek": ("PvP", "Drek'Thar 1, vi 0", "Dö {} gånger för Drek'Thar.", 237273, ["Deaths from Drek'Thar"], [1500, 3000]),
    "duell": ("PvP", "Utanför Goldshire", "Vinn {} dueller.", 132147, ["Duels won"], [6000, 12_000]),
    "flyg": ("Exploration", "Fönsterplats, tack", "Ta {} flight paths.", 132239, ["Flight paths taken"], [250_000, 500_000]),
    "portal": ("Exploration", "Portal till Stormwind, tack", "Ta {} portaler hos en Mage.", 135757, ["Mage Portals taken"], [25_000, 50_000]),
    "summon": ("Exploration", "Kan någon summona?", "Tacka ja till {} summons.", 135752, ["Summons accepted"], [15_000, 30_000]),
    "stall": ("Exploration", "Fullt i stallet", "Äg {} mounts.", 132261, ["Mounts owned"], [2500, 4000]),
    "dryck": ("Hemmaliv", "Vad är det i glaset?", "Drick {} gånger.", 132795, ["Beverages consumed"], [1_000_000, 2_000_000]),
    "mat": ("Hemmaliv", "Maten är klar!", "Ät {} gånger.", 133974, ["Food eaten"], [500_000, 1_000_000]),
    "camp": ("Hemmaliv", "Flytta på dig, jag fryser", "Slå läger {} gånger.", 135805, ["Times camped"], [50_000, 100_000]),
    "kram": ("Hemmaliv", "Gruppkram", "Dela ut {} kramar.", 236685, ["Number of hugs"], [30_000, 50_000]),
    "lol": ("Hemmaliv", "Den var bra", "Skratta {} gånger.", 135819, ["Total times LOL'd"], [7500, 15_000]),
    "violin": ("Hemmaliv", "Världens minsta violin", "Spela den {} gånger. Synd om oss.", 135740, ["Total times playing world's smallest violin"], [100, 250]),
    "fall": ("Hemmaliv", "Vem hade Slow Fall?", "Ramla ihjäl {} gånger.", 136106, ["Deaths from falling"], [3500, 7500]),
    "hogger": ("Hemmaliv", "Hogger minns oss", "Dö {} gånger för Hogger.", 134172, ["Deaths from Hogger"], [100, 250]),
    "critters": ("Hemmaliv", "Förlåt, lilla kanin", "Döda {} critters.", 134010, ["Critters killed"], [400_000, 750_000]),
}
# Umbrinoth finns inte i Blizzards statistik. Racet på raidingsidan har varje teams första kill, ur Warcraft Logs (publik adress och nyckel)
RACET = "https://dlpzoncjgsegjjkumomo.supabase.co/rest/v1/rpc/race"
RACETNYCKEL = "sb_publishable_BdIzPi--BqPDexiVqF4BSw_wdxA7wXN"
BARROW = [3483, 3484, 3485, 3486, 3487, 3489, 3490, 3491]   # Barrow Deeps utan den dolda bossen, samma som racet på raiding-sidan


def hämta_racet(L):
    """Går det inte att nå racet gäller det vi såg senast."""
    try:
        req = urllib.request.Request(RACET, data=b"{}", headers={"apikey": RACETNYCKEL, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as svar:
            alla = json.load(svar)["team"]
        team = [(t["namn"], b) for t in alla if (b := t["bossar"].get("3488"))]
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"Racet gick inte att hämta: {e}")
        return
    kvar = sorted((b["bast"], n) for n, b in team if b.get("bast") is not None and not b.get("kill"))
    L["umbrinoth"] = {"kills": sum(bool(b.get("kill")) for _, b in team), "bäst": kvar[0] if kvar else None}


def hämta_raidgrupper(L):
    """Antal ur raiding-sidans öppna lista, till skylten på hemmet.wtf. Går den inte att nå gäller det vi såg senast."""
    bas, hdr = RACET.split("rpc/")[0], {"apikey": RACETNYCKEL, "Content-Type": "application/json"}

    def fråga(väg, data=None):
        with urllib.request.urlopen(urllib.request.Request(bas + väg, data=data, headers=hdr), timeout=10) as svar:
            return json.load(svar)

    try:
        g = fråga("groups?select=size,signup,raid_days&status=eq.active")
        snabbast = fråga("rpc/speedruns", json.dumps({"raid_size": 10, "bosses": BARROW}).encode())
        L["raidgrupper"] = {"grupper": len(g), "oppna": sum(x["signup"] != "full" for x in g),
                            "tio": sum(x["size"] == 10 and bool(x["raid_days"]) for x in g),   # med fast dag, alltså varje vecka
                            "dagar": len({d for x in g for d in x["raid_days"] or []}),
                            "barrowmin": min((r["tid"] for r in snabbast), default=0) // 60}
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"Raidgrupperna gick inte att hämta: {e}")


def mått(m, rad):
    if rad == "@dungeons":
        return sum(v >= 10 for r, v in (m.get("stat") or {}).items() if DUNGBOSS(r))
    return int(sum(stat(m, r) for r in rad))


def gemensamt(rad, folk, members, h):
    if rad == "@60":
        return sum(f["lv"] >= 60 for f in folk.values())
    if rad == "@gm":
        return len({m["cls"] for m in members if (m.get("pvpRank") or 0) >= 14})
    if rad == "@umbrinoth":
        return h.umbrinoth.get("kills", 0)
    if rad == "@prof":
        return sum((v or [0])[0] >= 300 for m in members for v in (m.get("prof") or {}).values())
    if rad == "@karta":
        return sum("Explore Azeroth" in (m.get("ach") or {}) for m in members)
    return int(sum(stat(m, r) for m in members for r in rad))


def bofasta(L):
    """De som bor här nu, och deras rader i liggaren."""
    folk = {i: f for i, f in L["folk"].items() if f["bo"][-1][1] is None}
    return folk, {k: r for k, v in L["plats"].items() if (r := [x for x in v if x[1] in folk])}


def uppdatera_gemensamt(L, members, h):
    """När vi tillsammans når ett mål sparas tiden. Det förblir taget, även om någon flyttar ut."""
    folk, _ = bofasta(L)
    tagna = L.setdefault("gemensamt", {})
    for key, (*_, rad, steg) in GEMENSAMT.items():
        nu = gemensamt(rad, folk, members, h)
        for n in steg:
            if nu >= n:
                tagna.setdefault(f"{key}:{n}", h.nu)


def achievements(L, folk, plats, members, h):
    """Våra egna mål: vem som tog dem, eller vem som är närmast."""
    tusen = lambda n: f"{n:,}".replace(",", "\u00a0")
    ut = []
    for key, (kat, t, d, i, rad, steg) in MÅL.items():
        topp = sorted(((mått(m, rad), str(m["id"])) for m in members if str(m["id"]) in folk), key=lambda r: (-r[0], folk[r[1]]["n"]))
        for n in steg:
            x = {"k": kat, "t": t, "d": d.format(tusen(n)), "i": i, "h": [r[:3] for r in plats.get(f"mål:{key}:{n}", [])[:1]]}
            ut.append(x)
            if not x["h"]:
                x |= {"nu": topp[0][0], "av": n, "id": topp[0][1] if topp[0][0] else None, "fler": sum(v == topp[0][0] for v, _ in topp) - 1}
                break
    for f, (d, i) in EXALTED.items():
        if not plats.get(f"rep:{f}"):
            ut.append({"k": "Exploration", "t": f"Exalted med {f}", "d": d, "i": i, "h": []})
    tagna = L.get("gemensamt", {})
    for key, (kat, t, d, i, rad, steg) in GEMENSAMT.items():
        nu = gemensamt(rad, folk, members, h)
        for n in steg:
            x = {"k": kat, "g": 1, "t": t, "d": d.format(tusen(n)), "i": i, "h": [], "när": tagna.get(f"{key}:{n}")}
            ut.append(x)
            if not x["när"]:
                x |= {"nu": nu, "av": n}
                if key == "umbrinoth" and not nu and h.umbrinoth.get("bäst"):
                    x["rad"] = "Närmast: {1}, med {0} % kvar".format(*h.umbrinoth["bäst"])
                break
    return ut


# ---------- liggaren ----------
def uppdatera_vitrin(L, members, alla=False):
    """Gear och siffror för alla som står i hallen. Den som loggat ut utan kläder behåller det den hade."""
    vit = L.setdefault("vitrin", {})
    vilka = {r[0][1] for r in L["plats"].values() if r} | {p.stem for p in (STATYER / "figurer").glob("*.json")} | set(vit)
    for m in members:
        i = str(m["id"])
        if not (alla or i in vilka) or not m.get("profile"):
            continue
        v = vit.setdefault(i, {})
        ench = {(g[0], g[1]): g[4] for g in v.get("g", []) if g[4]}
        gear = [[g["slot"], g["id"], g["name"], g["quality"], g.get("ench") or ench.get((g["slot"], g["id"]))] for g in m.get("gear") or []]
        if {4, 6} <= {g[0] for g in gear} or not v.get("g"):
            v["g"] = gear
        if m.get("stat"):
            v["s"] = [int(stat(m, k)) for k in SIFFROR.values()]
        v["spec"] = m.get("spec") or v.get("spec")


def uppdatera_pvprek(L, members):
    for titel, rad in PVPREK.items():
        bäst = {i: v for v, i in L.setdefault("pvprek", {}).get(titel, [])}
        bäst.update({str(m["id"]): int(stat(m, rad)) for m in members if stat(m, rad)})
        L["pvprek"][titel] = sorted(([v, i] for i, v in bäst.items()), key=lambda r: (-r[0], r[1]))[:3]


def bodde(f, t):
    """Bodde karaktären i HEMMET vid t? None = inflyttad innan mätningen började."""
    return any((a is None or a - SLACK <= t) and (b is None or t <= b + SLACK) for a, b in f["bo"])


def uppdatera_folk(folk, members, nu):
    """Vem som bor här nu. Den som inte längre är i rostern får ett utflyttningsdatum men står kvar."""
    här = {str(m["id"]) for m in members}
    for m in members:
        f = folk.setdefault(str(m["id"]), {"namn": [], "bo": []})
        if not f["bo"] or f["bo"][-1][1] is not None:
            f["bo"].append([nu, None])
        if m["name"] not in f["namn"]:
            f["namn"].append(m["name"])
        f.update(n=m["name"], c=m["cls"], r=m["race"], lv=m["level"])
        if m.get("gender") is not None:
            f["g"] = m["gender"]
    kvar = [f for i, f in folk.items() if f["bo"][-1][1] is None and i not in här]
    if len(kvar) > len(folk) / 4:   # halva guilden flyttar inte på en halvtimme: då är det hämtningen som är trasig
        print(f"Hallen: {len(kvar)} saknas i rostern på en gång, ingen räknas som utflyttad")
        return
    for f in kvar:
        f["bo"][-1][1] = nu


class Historik:
    """events.jsonl och dagssnapshotsen, per karaktär (id) även efter namnbyten."""

    def __init__(self, src, folk):
        self.id = {n: i for i, f in folk.items() for n in f["namn"]}
        self.ev = collections.defaultdict(list)
        for rad in (src / "events.jsonl").read_text(encoding="utf-8").splitlines():
            e = json.loads(rad)
            if e["k"] in ("level", "epic", "set", "rep") and e["n"] in self.id:
                self.ev[self.id[e["n"]]].append(e)
        for lista in self.ev.values():
            lista.sort(key=lambda e: e["t"])
        self.kill = {r: {} for r in RAIDS}      # raid → id → första dagen med en kill
        self.skill = {s: {} for s in SKILL}     # yrke → id → dagen skillen blev 300 (bara om vi såg den under 300 först)
        self.rel = {}                           # id → level sista gången på releasedagen
        under = collections.defaultdict(set)
        self.präster = []                       # dag → id → statistik, till änglar()
        for p in sorted((src / "snapshots").glob("*.json")):
            präster = {}
            self.präster.append((p.stem, präster))
            for n, s in läs(p).items():
                i, st = self.id.get(n), s.get("stat")
                if not i:
                    continue
                if st and folk[i]["c"] == "priest":
                    präster[i] = st
                if p.stem == "2026-11-05":
                    self.rel[i] = s.get("level") or 1
                if not st:
                    continue
                for r, (_, rad, _) in RAIDS.items():
                    if st.get(rad):
                        self.kill[r].setdefault(i, p.stem)
                for y, rad in SKILL.items():
                    if (st.get(rad) or 0) < 300:
                        under[y].add(i)
                    elif i in under[y]:
                        self.skill[y].setdefault(i, p.stem)

    def första(self, i, k, villkor=lambda v: True):
        return next(((e["t"], e.get("v")) for e in self.ev[i] if e["k"] == k and villkor(e.get("v"))), None)


def ms(dag, timme=0):
    return int(datetime.datetime.fromisoformat(dag).replace(hour=timme, tzinfo=datetime.timezone.utc).timestamp() * 1000)


def anspråk(m, f, h):
    """Allt karaktären belagt har gjort medan den bodde här: (förstaplats, tid, värde, vikt). Vikten avgör mellan
    karaktärer på samma konto, som har samma achievement på samma minut."""
    i, ach, c = str(m["id"]), m.get("ach") or {}, m["cls"]
    ut = []

    def ta(key, t, v=None, vikt=0):
        if t and bodde(f, t):
            ut.append((key, t, v, vikt))

    # Levels: klass-achievementsen har Blizzards exakta tid för 25, 45 och 60. Dings på andra levels ser vi först när
    # rostern hämtas, och det räcker inte för att säga vem som var först. Level 60 bara när tiden hör till just den dingen
    for L, namn in ((25, "Novice"), (45, "Experienced")):
        if m["level"] >= L:
            ta(f"L{L}", ach.get(f"{namn} {KLASS[c]}"))
    sett, a = h.första(i, "level", lambda v: v >= 60), ach.get(f"Master {KLASS[c]}")
    if m["level"] >= 60:
        t = a if a and (not sett or 0 <= sett[0] - a < 2 * DAG) else sett and sett[0]
        ta("L60", t)
        ta(f"klass:{c}", t)

    # Raiderna: achievementen och en egen kill på sista bossen senast dygnet efter
    for r, (namn, rad, _) in RAIDS.items():
        t, dag = ach.get(namn), h.kill[r].get(i)
        if t and dag and stat(m, rad) and ms(dag) <= t + 36 * TIM:
            ta(f"raid:{r}", t)

    # Professions
    for namn, y in ARTISAN.items():
        if max(stat(m, f"Highest {y} skill"), ((m.get("prof") or {}).get(y) or [0])[0]) >= 300:
            ta(f"prof:{y}", ach.get(namn))
    for y in SKILL:
        if i in h.skill[y]:
            ta(f"prof:{y}", ms(h.skill[y][i], 12), "dag")   # bara dagen är känd

    # Exalted: PvP-faktionerna har achievements med exakt tid, de andra syns när vi hämtar
    for namn, fraktion in PVP_REP.items():
        if fraktion in (m.get("exalted") or []):
            ta(f"rep:{fraktion}", ach.get(namn))
    for e in h.ev[i]:
        if e["k"] == "rep" and e["v"] not in PVP_REP.values():
            ta(f"rep:{e['v']}", e["t"])

    # PvP: achievementen, på den karaktär på kontot som har hk
    hk = m.get("hk") or 0
    for namn in [*RANK, *SÄSONG]:
        if hk >= 100:
            ta(f"pvp:{namn}", ach.get(namn), None, hk)

    # Dungeons och questkedjan: karaktären på kontot som har kört mest
    for namn in SPELUNKER:
        ta(f"dung:{namn}", ach.get(namn), None, stat(m, "Total 5-player dungeons entered"))
    if m["level"] >= 55:
        ta("dung:Lord Valthalak Laid to Rest", ach.get("Lord Valthalak Laid to Rest"), None, stat(m, "Quests completed"))

    # Zonerna
    for namn, t in ach.items():
        if namn.startswith("Explore ") and t % 60_000:
            ta(("värld:" if namn in UTFORSKA else "zon:") + namn.removeprefix("Explore "), t)

    # Föremål
    for key, k, villkor in (("epic", "epic", lambda v: True), ("set", "set", lambda v: True),
                            ("set:dungeon", "set", lambda v: v in DUNGEONSET), ("set:fm", "set", lambda v: v.startswith("Field Marshal's")),
                            *((f"dset:{n}", "set", lambda v, n=n: v == n) for n in DUNGEONSET)):
        d = h.första(i, k, villkor)
        if d:
            ta(key, d[0], d[1])
    leg = next((g for g in m.get("gear") or [] if (g.get("quality") or 0) >= 5), None)
    if leg:
        ta("legendary", h.nu, leg["name"])

    # Våra egna mål: tiden är när vi såg det. Den som flyttar in med allt klart har inte gjort det här, så den första mätningen räknas inte
    if m.get("stat") and i in h.sedda:
        for key, (_, _, _, _, rad, steg) in MÅL.items():
            v = mått(m, rad)
            for n in steg:
                if v >= n and n not in h.sedda[i].get(key, []):
                    ta(f"mål:{key}:{n}", h.nu, v)
    return ut


def skriv_in(plats, folk, members, h):
    """Nya belagda förstaplatser in i liggaren. Det som redan står där rörs inte, men en tidigare tid går före."""
    nya = collections.defaultdict(list)
    for m in members:
        f = folk[str(m["id"])]
        for key, t, v, vikt in anspråk(m, f, h):
            nya[key].append([t, str(m["id"]), v, vikt])
    for key, rader in nya.items():
        if not key.startswith(("raid:", "L", "klass:", "zon:", "värld:")):
            bäst = {}   # samma minut = samma konto (eller samma grupp): den med högst vikt
            for r in rader:
                if key[:4] in ("pvp:", "dung") and (r[0] not in bäst or bäst[r[0]][3] < r[3]):
                    bäst[r[0]] = r
            rader = list(bäst.values()) or rader
        gamla = {r[1]: r for r in plats.get(key, [])}
        for t, i, v, _ in rader:
            if (key == "legendary" or key.startswith("mål:")) and i in gamla:   # tiden är när vi såg den första gången
                continue
            if i not in gamla or t < gamla[i][0]:
                gamla[i] = [t, i, v]
        alla = sorted(gamla.values(), key=lambda r: (r[0], r[1]))
        plats[key] = alla if key == "L60" or key.startswith("raid:") else alla[:KVAR]


# ---------- första gången: liggaren ur git ----------
def ur_git(src):
    """Alla hämtningar i git: vem som bodde här när, och sista kända data för alla (en hämtning per dag)."""
    rel = (src / "members.json").relative_to(ROOT).as_posix()
    logg = [r.split() for r in subprocess.run(["git", "log", "--reverse", "--format=%H %ct", "--", rel], cwd=ROOT,
                                              capture_output=True, text=True, check=True).stdout.splitlines()]
    p = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    folk, sist, förra = {}, {}, None
    dagens = {}
    for k, (h, t) in enumerate(logg):
        dagens[time.strftime("%Y-%m-%d", time.gmtime(int(t)))] = k
    dagens = set(dagens.values())
    # Hela filen läses bara en gång per dag, i de andra hämtningarna räcker det att se vilka som var med
    rad = re.compile(rb'\n  \{\n   "name": ("(?:[^"\\]|\\.)*"),\n   "id": (\d+),\n   "level": (\d+),\n   "rank": \w+,\n   "cls": "(\w+)",\n   "race": (\d+)')
    for k, (h, t) in enumerate(logg):
        p.stdin.write(f"{h}:{rel}\n".encode())
        p.stdin.flush()
        n = int(p.stdout.readline().split()[2])
        rå = p.stdout.read(n)
        p.stdout.read(1)
        if k in dagens:
            members = json.loads(rå)["members"]
        else:
            members = [{"name": json.loads(a), "id": int(b), "level": int(l), "cls": c.decode(), "race": int(r)} for a, b, l, c, r in rad.findall(rå)]
        uppdatera_folk(folk, members, int(t) * 1000)
        if förra is None:
            for f in folk.values():
                f["bo"][0][0] = None
        förra = members
        if k in dagens:
            for m in members:
                if m.get("profile") or m["id"] not in sist:
                    sist[m["id"]] = m
    p.stdin.close()
    return folk, list(sist.values())


# ---------- rekorden: samma som på Bedrifter, men loppet ska ha gått i mål här ----------
def rekord(folk, h, ach):
    dag_ = lambda t: datetime.datetime.fromtimestamp(t / 1000, TZ).date()
    dings = {i: [e for e in h.ev[i] if e["k"] == "level"] for i in folk}
    KL = {25: "Novice", 45: "Experienced", 60: "Master"}

    def ding(i, L):
        t = next((e["t"] for e in dings[i] if e["v"] == L), None)
        return t or (ach.get(i, {}).get(f"{KL[L]} {KLASS[folk[i]['c']]}") if L in KL else None)

    def dagar(i):
        per, förra = collections.Counter(), 1
        if not dings[i]:
            return per
        första = dag_(dings[i][0]["t"])
        sen = första > dag_(RELEASE)   # kom med senare: första dagens hopp räknas inte
        for e in dings[i]:
            if not (sen and dag_(e["t"]) == första):
                per[dag_(e["t"])] += e["v"] - förra
            förra = e["v"]
        if i in h.rel:
            per[dag_(RELEASE)] = max(per[dag_(RELEASE)], h.rel[i] - 1)
        return per

    def streak(i):
        d, bäst, run = sorted(k for k, v in dagar(i).items() if v > 0), 0, 0
        for k, x in enumerate(d):
            run = run + 1 if k and (x - d[k - 1]).days == 1 else 1
            bäst = max(bäst, run)
        return bäst

    def fart(a, b):
        def v(i):
            x, y = RELEASE if a == 1 else ding(i, a), ding(i, b)
            return y - x if x and y and y > x and bodde(folk[i], y) else 0
        return v

    timmar = lambda a, b: lambda i: sum(a <= datetime.datetime.fromtimestamp(e["t"] / 1000, TZ).hour < b for e in dings[i])
    lång = lambda v: f"{v // DAG} d {v % DAG // TIM} h" if v >= DAG else f"{v // TIM} h {v % TIM // 60_000} min"
    ut = []
    for titel, vad, f, fmt, lägst in [
        ("Hela vägen", "från releasen till level 60", fart(1, 60), lång, True),
        ("Blixten", "från releasen till level 25", fart(1, 25), lång, True),
        ("Raketen", "från level 25 till 45", fart(25, 45), lång, True),
        ("Slutspurten", "från level 45 till 60", fart(45, 60), lång, True),
        ("Maratondagen", "levels på en dag", lambda i: max(dagar(i).values(), default=0), lambda v: f"+{v}", False),
        ("Längsta streaken", "i rad med minst en ding", streak, lambda v: f"{v} d", False),
        ("Nattugglan", "dings mellan 00 och 05", timmar(0, 5), str, False),
        ("Morgonpigg", "dings mellan 05 och 09", timmar(5, 9), str, False),
    ]:
        rad = sorted(((f(i), i) for i in folk), key=lambda x: x[0] if lägst else -x[0])
        ut.append([titel, vad, [[i, fmt(v)] for v, i in rad if v > 0][:3]])
    return ut


# ---------- topplistorna: veckan, förra veckan och genom tiderna ----------
# kategori → listor: (titel, vad som räknas, rader i spelstatistiken). En funktion väljer bland alla rader som finns.
# "@level" och "@zoner" räknas ur level och achievements i stället
SLUTBOSS = {rad for _, rad, _ in RAIDS.values()}
XPKILLS = "XP kills"   # finns inte hos Blizzard: kills som ger XP eller honor, minus honorable kills (de ligger under PvP)
TOPP = {
    "Levelingresan": [("Uppåt", "levels", "@level"), ("Questmaskinen", "klarade quests", ["Quests completed"]),
                      ("Massmördaren", "kills som ger XP", [XPKILLS]),
                      ("Matälskaren", "mat och dryck", ["Food eaten", "Beverages consumed"])],
    "Raiding": [("Kungamördaren", "slutbossar i raids", sorted(SLUTBOSS)),
                ("Dungeonmästaren", "slutbossar i dungeons", lambda r: " kills (" in r.lower() and r not in SLUTBOSS),
                ("Lootmagneten", "lootade epics", ["Epic items looted"]),
                ("Golvinspektören", "dödsfall i raids", lambda r: re.fullmatch(r"Total deaths in \d+-player raids", r))],
    "Professions": [("Fiskekungen", "fångade fiskar", ["Fish caught"]),
                    ("Receptsamlaren", "inlärda recept", lambda r: re.search(r"(Recipes|Plans|Patterns|formulae|Schematics|Manuals) (learned|known)$", r)),
                    ("Krossaren", "disenchantade föremål", ["Items disenchanted"]),
                    ("Sjukstugan", "använda bandage", ["Bandages used"])],
    "PvP": [("Krigsherren", "honorable kills", ["Total Honorable Kills"]), ("Segermaskinen", "vunna battlegrounds", ["Battlegrounds won"]),
            ("Sista slaget", "killing blows i battlegrounds", ["Battleground Killing Blows"]),
            ("Flaggstången", "tagna flaggor", lambda r: r.endswith(" flags captured")),
            ("Fastighetsmäklaren", "tagna baser och torn", lambda r: r.endswith((" bases assaulted", " towers captured"))),
            ("Duellanten", "vunna dueller", ["Duels won"])],
    "Exploration": [("Kartritaren", "utforskade zoner", "@zoner"), ("Flygaren", "flygturer", ["Flight paths taken"]),
                    ("Hemlängtan", "hearths", ["Number of times hearthed"]), ("Portalresenären", "portaler hos en Mage", ["Mage Portals taken"])],
    "Hemmaliv": [("Lägerelden", "camps", ["Times camped"]), ("Kramgo", "kramar", ["Number of hugs"]),
                 ("Hoggers bästa vän", "dödsfall", ["Total deaths"]), ("Djurplågaren", "dödade critters", ["Critters killed"]),
                 ("Apoteket", "pots, elixirs och flasks", ["Health potions consumed", "Mana potions consumed", "Elixirs consumed", "Flasks consumed"]),
                 ("Fritt fall", "dödsfall från hög höjd", ["Deaths from falling"])],
}


def topplistor(src, folk, members, nu, extra):
    """Veckan börjar natten till onsdag. En vecka är skillnaden mellan två dagssnapshots, så den som kom med i guilden
    mitt i veckan räknas från nästa. Alla avslutade veckor räknas om varje gång, så segrarna behöver inte sparas."""
    dag = lambda t: datetime.datetime.fromtimestamp(t / 1000, datetime.timezone.utc).date()
    vecka = datetime.timedelta(days=7)
    start = dag(nu) - datetime.timedelta(days=(dag(nu).weekday() - 2) % 7)
    filer = sorted((src / "snapshots").glob("*.json"))
    idn = {n: i for i, f in folk.items() for n in f["namn"]}

    def läge(före):
        """Alla som de stod sista dagen före ett datum: id → (level, statistik)."""
        f = next((f for f in reversed(filer) if f.stem < före.isoformat()), None)
        return {idn[n]: (s.get("level") or 0, med_xp(utan_änglar(s.get("stat"), extra.get((f.stem, idn[n]))))) for n, s in läs(f).items() if n in idn} if f else None

    zontid = {str(m["id"]): [t for n, t in (m.get("ach") or {}).items() if n.startswith("Explore ") and n not in UTFORSKA and t % 60_000] for m in members}
    nuläge = {str(m["id"]): (m["level"], med_xp(m.get("stat"))) for m in members}

    def lista(vad, a, b, från, till):
        """Värdet per karaktär: b minus a, eller hela b när a är None (genom tiderna, och den första veckan). Och raderna som räknades."""
        if vad == "@zoner":
            return {i: sum(från <= dag(t) < till for t in ts) for i, ts in zontid.items()}, []
        if vad == "@level":
            return {i: lv - (a[i][0] if a else 1) for i, (lv, _) in b.items() if a is None or (i in a and a[i][0])}, []
        finns = {r for _, s in b.values() if s for r in s}
        rader = [r for r in finns if (vad(r) if callable(vad) else r in vad)]
        if a is not None:   # en rad som Blizzard började visa under veckan, för många på en gång, går inte att jämföra
            förr = {r for _, s in a.values() if s for r in s}
            rader = [r for r in rader if r in förr or sum(bool(s and s.get(r)) for _, s in b.values()) < len(b) * .3]
        ut = {}
        for i, (_, s) in b.items():
            if s and (a is None or (i in a and a[i][1])):
                ut[i] = sum(max(0, (s.get(r) or 0) - ((a[i][1].get(r) or 0) if a else 0)) for r in rader)
        return ut, rader

    veckor, d = [], start   # nyast först: (från, till, läget före, läget efter)
    slut_läge = nuläge
    while d + vecka > dag(RELEASE):
        före = läge(d) if d > dag(RELEASE) else None
        veckor.append((d, d + vecka, före, slut_läge))
        slut_läge, d = före, d - vecka
    topp = lambda v, n=5: [[i, x] for i, x in sorted(v.items(), key=lambda r: (-r[1], folk[r[0]]["n"])) if x > 0 and i in folk][:n]
    # linjerna: dagarna som ritas i varje period, och vilka som behöver följas
    släpp = dag(RELEASE) + datetime.timedelta(days=1)   # RELEASE är midnatt i Stockholm, alltså kvällen före i UTC
    dagar = {"v": [start + datetime.timedelta(days=n) for n in range((dag(nu) - start).days + 1)],
             "f": [start - vecka + datetime.timedelta(days=n) for n in range(8)],
             "a": [släpp + datetime.timedelta(days=n) for n in range(0, (dag(nu) - släpp).days + 1, 2)]}
    for p in ("v", "a"):   # strax efter midnatt: dagens punkt och nuläget är samma sak
        if len(dagar[p]) > 1 and (nu / DAG) % 1 < .25 and dagar[p][-1] == dag(nu):
            dagar[p].pop()
    följ, kurvor = set(), []
    ut = []
    for kat, listor in TOPP.items():
        rader = []
        for titel, text, vad in listor:
            mätt = [lista(vad, a, b, från, till) for från, till, a, b in veckor if b]
            per = [topp(v, None) for v, _ in mätt]
            ettor = [{i for i, x in v if x == v[0][1]} for v in per]   # delad förstaplats: alla som delar har vunnit
            kung = per[1][0][0] if len(per) > 1 and per[1] else None
            rad = next((k for k, v in enumerate(ettor[1:]) if kung not in v), len(per) - 1) if kung else 0
            alltid, alla_rader = lista(vad, None, nuläge, dag(RELEASE), dag(nu) + vecka)
            l = {"t": titel, "d": text, "v": per[0][:5], "f": per[1][:5] if len(per) > 1 else [], "a": topp(alltid) if vad != "@level" else [], "rad": rad, "s": {}}
            rader.append(l)
            for p, r in (("v", mätt[0][1]), ("f", mätt[1][1] if len(mätt) > 1 else []), ("a", alla_rader)):
                följ.update(i for i, _ in l[p])
                kurvor.append((l, p, vad, r))
        ut.append({"t": kat, "l": rader})
    ms_ = lambda x: int(datetime.datetime.combine(x, datetime.time(), datetime.timezone.utc).timestamp() * 1000)
    # Varje snapshot läses en gång till, men bara de som syns i en lista sparas i minnet
    hist = {}
    for f in filer:
        hist[f.stem] = {idn[n]: (s.get("level") or 0, med_xp(utan_änglar(s.get("stat"), extra.get((f.stem, idn[n]))))) for n, s in läs(f).items() if idn.get(n) in följ}
    def vid(d, i):
        k = next((k for k in reversed(hist) if k < d.isoformat()), None)
        return hist[k].get(i) if k else None
    for l, p, vad, r in kurvor:
        l["s"][p] = []
        for i, slutvärde in l[p]:
            första, linje = dagar[p][0], []
            def mät(x, d):
                if vad == "@zoner":
                    return sum(första <= dag(t) < d for t in zontid[i])
                return None if not x or (vad != "@level" and not x[1]) else x[0] if vad == "@level" else sum(x[1].get(k) or 0 for k in r)
            bas = 0 if p == "a" else mät(vid(första, i), första) or (1 if vad == "@level" else 0)
            for d in dagar[p]:
                v = mät(vid(d, i), d)
                v = (0 if d == släpp else None) if v is None else max(0, v - bas)
                linje.append(v if v is None else max([v, *(x for x in linje if x is not None)]))
            if p != "f":
                linje.append(slutvärde)   # nuläget
            l["s"][p].append([v if v is None else min(v, slutvärde) for v in linje])
    dygn = lambda d, från: (d - från).days
    nu_ = lambda från: round((nu - ms_(från)) / DAG, 2)
    return {"start": ms_(start), "slut": ms_(start + vecka), "släpp": ms_(släpp), "kat": ut,
            "x": {"v": [dygn(d, start) for d in dagar["v"]] + [nu_(start)], "f": list(range(8)), "a": [dygn(d, släpp) for d in dagar["a"]] + [nu_(släpp)]}}


def racet(femman, h):
    """Första femmans väg till 60, ding för ding. Samma lopp som i Wrapped: [id, tiden, [[dygn sedan releasen, level] …]]."""
    ut = []
    for t60, i, *_ in femman:
        k = {}
        for e in h.ev[i]:
            if e["k"] == "level" and e["t"] <= t60:
                if not k:
                    k[e["t"] - 1] = e["v"] - 1
                k[e["t"]] = max(k.get(e["t"], 0), e["v"])
        k[t60], högst, linje = 60, 0, []
        for t, v in sorted(k.items()):   # två hämtningar kan komma i fel ordning: levlar går bara uppåt
            högst = max(högst, v)
            linje.append([round((t - RELEASE) / DAG, 3), högst])
        ut.append([i, t60, linje])
    return ut


# ---------- sidan ----------
def pall_mb(ids):
    """Hur mycket som laddas när man kliver in i första rummet (three.js är ungefär 0,2 MB packat)."""
    filer = set()
    for i in ids:
        x = läs(STATYER / "figurer" / f"{i}.json")
        filer |= {STATYER / "kroppar" / f"{x['kropp']}.glb", *(STATYER / "figurer" / t for t in x["tex"].values())}
        for f in x["fäst"]:
            filer |= {STATYER / "delar" / f"{f.get('modell')}.glb", STATYER / "texturer" / f"{f.get('textur')}.webp"}
    return max(1, round(0.2 + sum(p.stat().st_size for p in filer if p.exists()) / 1e6))


def bild_från_blizzard(m, dst):
    """Helkroppsbilden ur sista kända adress, för den som flyttat ut innan hallen fanns. Beskuren som i build_hemmet."""
    import io
    import urllib.request
    import build_hemmet as bh
    if not m.get("renderUrl"):
        return
    try:
        rå = urllib.request.urlopen(urllib.request.Request(m["renderUrl"], headers={"User-Agent": "guildsite"}), timeout=30).read()
    except OSError as e:
        print(f"  ingen bild av {m['name']}: {e}")
        return
    im = Image.open(io.BytesIO(rå)).convert("RGBA")
    box = im.getbbox()
    if box:
        im = im.crop((box[0], min(box[1], box[3] - bh.RENDER_REF), box[2], box[3]))
        im.resize((max(1, round(im.width * bh.RENDER_H / im.height)), bh.RENDER_H), Image.LANCZOS).save(dst, "WEBP", quality=82, method=4)


def bröst(im):
    """Huvud och axlar till listorna: överdelen av figuren, centrerad där kroppen är tyngst"""
    im = im.convert("RGBA")
    im = im.crop(im.getchannel("A").point(lambda a: 255 if a > 60 else 0).getbbox())
    sida = int(im.height * .4)
    rad = im.getchannel("A").crop((0, 0, im.width, sida)).resize((im.width, 1), Image.BOX)
    vikt = list(rad.tobytes())
    mitt = sum(x * v for x, v in enumerate(vikt)) // max(1, sum(vikt))
    return im.crop((mitt - sida // 2, 0, mitt + sida // 2, sida)).resize((100, 100), Image.LANCZOS)


def med_xp(st):
    alla = "Total kills that grant experience or honor"
    if st and alla in st:
        st[XPKILLS] = max(0, st[alla] - (st.get("Total Honorable Kills") or 0))
    return st


def änglar(lägen, sor):
    """lägen: [(dag, {id: statistik})] för alla Priests, i tidsordning → {(dag, id): {rad: så mycket för mycket som har räknats hittills}}"""
    ut = collections.defaultdict(dict)
    for i in {i for _, alla in lägen for i in alla}:
        for rader in DÖDSRADER.values():   # samma karaktär kan ha talangen i raids men inte i battlegrounds
            dagar, sist = [], {}
            for dag, alla in lägen:
                if st := alla.get(i):
                    dagar.append((dag, {r: st[r] - sist.get(r, 0) for r in rader if (st.get(r) or 0) > sist.get(r, 0)}))
                    sist.update({r: max(st.get(r) or 0, sist.get(r, 0)) for r in rader})
            aktiva, extra = [d for _, d in dagar if d], collections.Counter()
            n = -1
            for dag, d in dagar:
                if d:
                    n += 1   # dagarna runt omkring avgör, så att den som byter talanger räknas rätt
                    nära = [v % 2 == 0 for x in aktiva[max(0, n - 3):n + 4] for v in x.values()]
                    if sum(nära) >= len(nära) * .6 if i in sor else len(nära) >= 5 and sum(nära) >= len(nära) * .8:
                        extra.update({r: v // 2 for r, v in d.items()})
                ut[dag, i].update(extra)
    return ut


def utan_änglar(st, extra):
    if not st or not extra:
        return st
    return {**st, **{r: max(0, st[r] - v) for r, v in extra.items() if r in st}, "Total deaths": max(0, (st.get("Total deaths") or 0) - sum(extra.values()))}


def grupp(rader, minst):
    """Första guildgruppen: de första som fick achievementen på samma minut, minst så här många."""
    per = collections.defaultdict(list)
    for t, i, _ in rader:
        per[t].append(i)
    return next(((t, ids) for t, ids in sorted(per.items()) if len(ids) >= minst), None)


def bygg(src, L, h, ach, klädda, members, alla=()):
    # Liggaren minns alla, men i hallen står bara de som bor här. Flyttar någon ut går platsen till nästa, och tillbaka om de kommer hem igen
    folk, plats = bofasta(L)
    defs = läs(FOREVER / "achievements.json")
    for d in defs.values():   # ikoner som inte är hämtade (scripts/ach_static.py) blir en tom ruta
        if not any((FOREVER / m / f"{d.get('icon')}.jpg").exists() for m in ("ach-icons", "hallen-ikoner")):
            d["icon"] = None
    profs = läs(FOREVER / "professions.json")
    ikon = lambda n: (defs.get(n) or {}).get("icon")
    P = lambda k: plats.get(k, [])
    först = lambda k: P(k)[0][:3] if P(k) else None

    def ruta(titel, key, ic, vad="", topp=1):
        return {"t": titel, "d": vad, "i": ic, "h": [r[:3] for r in P(key)[:topp]]}

    raid = {}
    for r, (a, _, minst) in RAIDS.items():
        g = grupp(L["plats"].get(f"raid:{r}", []), minst)
        if g:   # bara guildens egna grupper räknas, inte den som var där först med en pug
            raid[r] = {"grupp": [g[0], [i for i in g[1] if i in folk]], "var": len(g[1]), "i": ikon(a), "antal": len(h.kill[r]), "n": RAIDNAMN[r][0], "boss": RAIDNAMN[r][1]}
    raid = {r: raid[r] for r in RAIDNAMN if r in raid}
    fm = {}   # första Field Marshal i varje klass
    for r in sorted(P("fm")):
        fm.setdefault(folk[r[1]]["c"], r[:3])
    zoner = sorted(({"t": n.removeprefix("Explore "), "l": d["sub"], "i": d["icon"] or 237387, "h": [r[:3] for r in P("zon:" + n.removeprefix("Explore "))[:1]]}
                    for n, d in defs.items() if n.startswith("Explore ") and d.get("sub") in ("Eastern Kingdoms", "Kalimdor")),
                   key=lambda z: z["h"][0][0] if z["h"] else 9e15)
    rep = sorted((k for k in plats if k.startswith("rep:")), key=lambda k: P(k)[0][0])
    data = {
        "nu": h.nu,
        "pall": {"L60": P("L60")[:5]},
        "nivå": [ruta(f"Level {n}", f"L{n}", {25: 236563, 45: 236565}[n], "") for n in (25, 45)],
        "klass": [ruta(KLASS[c], f"klass:{c}", ikon(f"Master {KLASS[c]}")) for c in KLASS],
        "raid": raid,
        "prof": [ruta(y, f"prof:{y}", profs.get(y)) for y in [*ARTISAN.values(), *SKILL]],
        "rep": [ruta(k[4:], k, REPIKON.get(k[4:], 236681)) for k in rep],
        "pvp": [ruta(RANK[k], f"pvp:{k}", ikon(k), k) for k in RANK if P(f"pvp:{k}")]
               + [ruta(k, f"pvp:{k}", ikon(k)) for k in SÄSONG if P(f"pvp:{k}")],
        "fm": [{"t": KLASS[c], "i": ikon(f"Master {KLASS[c]}"), "h": [r]} for c, r in fm.items()],
        "pvprek": [{"t": t, "i": PVPIKON[t], "h": [[0, r[0][1], r[0][0]]], "topp": r} for t, rad in PVPREK.items()
                   if (r := sorted(([int(stat(m, rad)), str(m["id"])] for m in members if stat(m, rad) and str(m["id"]) in folk), key=lambda r: (-r[0], r[1]))[:3])],
        "rep_pvp": list(PVP_REP.values()),
        "skatt": [ruta("Första epicen", "epic", 135277), ruta("Första hela setet", "set", 132738),
                  ruta("Första hela dungeon-setet", "set:dungeon", 132747), ruta("Första Field Marshal-setet", "set:fm", 236607)]
                 + ([ruta("Första legendaryn", "legendary", 135271)] if P("legendary") else []),
        "dset": [ruta(n, f"dset:{n}", 132747) for n in sorted(DUNGEONSET) if P(f"dset:{n}")],
        "dung": [ruta(n, f"dung:{n}", ikon(n)) for n in [*SPELUNKER, "Lord Valthalak Laid to Rest"]],
        "värld": [ruta({"Azeroth": "Hela Azeroth"}.get(n.removeprefix("Explore "), "Hela " + n.removeprefix("Explore ")),
                       "värld:" + n.removeprefix("Explore "), ikon(n)) for n in UTFORSKA],
        "zoner": zoner,
        "rekord": rekord(folk, h, ach),
        "rekordikon": [{"i": REKIKON[t]} for t in REKIKON],
    }
    data["mål"] = achievements(L, folk, plats, members, h)
    data["mål"] += [{"k": "Gear", "t": f"Först med {n}", "d": "Hela setet på samma gång. Ingen av oss har fått ihop det än.", "i": 132747, "h": []} for n in sorted(DUNGEONSET) if not P(f"dset:{n}")]
    if not P("legendary"):
        data["mål"].insert(0, {"k": "Gear", "t": "Första legendaryn", "d": "Orange. Den första av oss som bär en.", "i": 135271, "h": []})
    if not P("pvp:Rank 14"):
        data["mål"].insert(0, {"k": "PvP", "t": "Grand Marshal", "d": "Rank 14. Den sista trappan.", "i": ikon("Rank 14"), "h": []})
    if not P("pvp:Field of Honor: Week 10"):
        data["mål"].insert(0, {"k": "PvP", "t": "Field of Honor: Week 10", "d": "Tio veckor. Någon måste orka.", "i": ikon("Field of Honor: Week 10"), "h": []})
    data["fryst"] = h.nu >= SLUT_2026
    data["topp"] = topplistor(src, folk, members, h.nu, h.extra)
    data["racet"] = racet(P("L60")[:5], h)

    # Alla som står på en sockel: bilden sparas när platsen tas
    på_sockel = set()
    def samla(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("h", "L60"):
                    på_sockel.update(r[1] for r in v)
                else:
                    samla(v)
        elif isinstance(x, list):
            for v in x:
                samla(v)
    samla(data)
    for r in raid.values():
        på_sockel.update(r["grupp"][1] if r["grupp"] else [])
    på_sockel.update(i for _, _, topp in data["rekord"] for i, _ in topp[:1])
    tvåor = {i for _, _, topp in data["rekord"] for i, _ in topp} | {i for x in data["pvprek"] for _, i in x["topp"]}
    topp_ids = {r[0] for k in data["topp"]["kat"] for l in k["l"] for p in ("v", "f", "a") for r in l[p]} | {x["id"] for x in data["mål"] if x.get("id")}
    tvåor |= topp_ids
    bilder = src / "hallen"
    bilder.mkdir(exist_ok=True)
    for i in på_sockel:
        ny, bild = SITE / "renders" / f"{i}.webp", bilder / f"{i}.webp"
        if not bild.exists() and ny.exists() and i in klädda:   # den som loggat ut utan kläder får sin bild en annan dag
            shutil.copy2(ny, bild)
    if alla:   # --fran-git
        for m in alla:
            if str(m["id"]) in på_sockel and not (bilder / f"{m['id']}.webp").exists():
                bild_från_blizzard(m, bilder / f"{m['id']}.webp")
    ut = SITE / "hallen"
    shutil.rmtree(ut, ignore_errors=True)
    (ut / "bilder").mkdir(parents=True)
    har = set()
    for i in på_sockel:
        if (bilder / f"{i}.webp").exists():
            shutil.copy2(bilder / f"{i}.webp", ut / "bilder" / f"{i}.webp")
            im = Image.open(bilder / f"{i}.webp")   
            bröst(im).save(ut / "bilder" / f"{i}-b.webp", "WEBP", quality=80, method=4)
            har.add(i)
    for i in topp_ids - har:   # alla i topplistorna: bara ansiktet, ur dagens bild
        if (SITE / "renders" / f"{i}.webp").exists():
            bröst(Image.open(SITE / "renders" / f"{i}.webp")).save(ut / "bilder" / f"{i}-b.webp", "WEBP", quality=80, method=4)
    data["bust"] = sorted(p.stem[:-2] for p in (ut / "bilder").glob("*-b.webp"))
    ikoner = ut / "ikoner"
    ikoner.mkdir()
    behövs = set(re.findall(r'"i": (\d+)', json.dumps(data)))
    for p in [*(FOREVER / "ach-icons").glob("*.jpg"), *(FOREVER / "hallen-ikoner").glob("*.jpg")]:
        if p.stem in behövs:
            shutil.copy2(p, ikoner / p.name)
    # Vitrinen: egen fil, hämtas först när någon kliver in i rummen
    items = läs(src / "items.json")
    text = läs(FOREVER / "foremal.json") if (FOREVER / "foremal.json").exists() else {}   # föremål hämtade innan texten sparades
    (ut / "foremal").mkdir()
    sak, vem = {}, {}
    gäster = {"plats": {}}   # alla andra i guilden: bara till sidan, liggaren sparar dem som står i hallen
    uppdatera_vitrin(gäster, members, alla=True)
    for i, v in {**gäster["vitrin"], **L.get("vitrin", {})}.items():
        if i not in folk:
            continue
        vem[i] = [v.get("spec"), v.get("s"), [[g[0], g[1], *([g[4]] if g[4] else [])] for g in v.get("g", [])]]
        for _, nr, n, q, _ in v.get("g", []):
            it = items.get(str(nr)) or {}
            bild = src / "icons" / f"{it.get('icon')}.jpg"
            sak[nr] = [n, q, it.get("icon") if bild.exists() else None, it.get("itemLevel"), it.get("text") or text.get(str(nr)) or []]
            if bild.exists():
                shutil.copy2(bild, ut / "foremal" / bild.name)
    (ut / "vitrin.json").write_text(json.dumps({"rubrik": list(SIFFROR), "sak": sak, "vem": vem}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    statyer = set()
    if STATYER.exists():
        shutil.copytree(STATYER, ut / "statyer")
        statyer = {p.stem for p in (STATYER / "figurer").glob("*.json")}
    elden = {x["h"][0][1] for x in data["klass"] if x["h"]}
    data["mb"] = pall_mb(elden & statyer) if {r[1] for r in data["pall"]["L60"]} <= statyer else 0

    # Väggen: alla på 60 i den ordning de kom, sedan resten
    sextio = {r[1]: r[0] for r in P("L60")}
    renders = {p.stem for p in (SITE / "renders").glob("*.webp")} if (SITE / "renders").exists() else set()
    data["folk"] = {i: [f["n"], f["c"], f["lv"], 0, 1 if i in har else 2 if i in renders else 0,
                        1 if i in statyer else 0, sextio.get(i, 0)]
                    for i, f in folk.items()}
    tpl = (SITE / "hallen.template.html").read_text(encoding="utf-8")
    js = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    (ut / "index.html").write_text(tpl.replace("__DATA__", js), encoding="utf-8")
    for f in ("hallen3d.js", "hallen_rum.js"):
        shutil.copy2(SITE / f, ut / f)
    print(f"Hallen: {len(plats)} förstaplatser tagna, {len(på_sockel)} på en sockel ({len(på_sockel - har)} utan bild), "
          f"{len(statyer)} statyer, {(ut / 'index.html').stat().st_size // 1024} KB")
    return data


def skylt(src, L, members, h):
    """Siffrorna till förstasidan på hemmet.wtf, som hämtar dem härifrån. Inga namn, bara antal."""
    ut, dygn, idag = SITE / "hallen", 86_400_000, datetime.datetime.fromtimestamp(h.nu / 1000, datetime.timezone.utc).date()
    f = next((f for f in sorted((src / "snapshots").glob("*.json"), reverse=True) if f.stem <= (idag - datetime.timedelta(days=7)).isoformat()), None)
    förr = {n: s.get("stat") or {} for n, s in läs(f).items()} if f else {}

    def veckan(rad):
        """Senaste sju dagarna, för dem som var med då. En rad som saknas i den gamla bilden går inte att jämföra."""
        return int(sum(max(0, stat(m, rad) - förr[m["name"]][rad]) for m in members if rad in förr.get(m["name"], {})))

    har = lambda rad: sum(stat(m, rad) > 0 for m in members)
    summa = lambda rad: int(sum(stat(m, rad) for m in members))
    x = {"nu": h.nu, "folk": len(members), "sextio": sum(m["level"] >= 60 for m in members),
         "dygn": sum((m.get("lastLogin") or 0) > h.nu - dygn for m in members),
         "gm": sum(m.get("pvpRank") == 14 for m in members), "hkv": veckan("Total Honorable Kills"),
         "bgv": veckan("Battlegrounds won"), "dungv": veckan("Total 5-player dungeons entered"),
         "kramar": summa("Number of hugs"), **(L.get("raidgrupper") or {}), "hyjal": har("The Wild King kills (Hyjal Summit)"),
         "onyxia": har("Onyxia kills (Onyxia's Lair)")}
    if (src / "parses.json").exists():
        for g in ("95", "99"):
            x["p" + g] = sum(l["antal"].get(g, 0) for l in läs(src / "parses.json").values())
    (ut / "skylt.json").write_text(json.dumps(x, separators=(",", ":")), encoding="utf-8")
    print("Skylten:", x)


def lista(L):
    folk = L["folk"]
    for key, rader in sorted(L["plats"].items()):
        t, i, v = rader[0][:3]
        f = folk[i]
        när = datetime.datetime.fromtimestamp(t / 1000, TZ).strftime("%d %b" if v == "dag" else "%d %b %H:%M")
        print(f"{key:<38} {när:<14} {f['n']}{' (utflyttad)' if f['bo'][-1][1] else ''}{f' · {v}' if v and v != 'dag' else ''}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/hemmet")
    ap.add_argument("--fran-git", action="store_true", help="bygg om liggaren ur alla gamla hämtningar (kräver hela git-historiken)")
    ap.add_argument("--lista", action="store_true")
    a = ap.parse_args()
    src = ROOT / a.src
    fil = src / "hallen.json"
    members = läs(src / "members.json")
    nu = int(datetime.datetime.strptime(members["generated"], "%Y-%m-%d %H:%M").replace(tzinfo=datetime.timezone.utc).timestamp() * 1000)
    members = members["members"]
    if a.fran_git:
        folk, alla = ur_git(src)
        L = {"folk": folk, "plats": {}}
    elif fil.exists():
        L, alla = läs(fil), members
    else:
        sys.exit("Ingen liggare än: kör en gång med --fran-git")
    uppdatera_folk(L["folk"], members, nu)
    if a.fran_git:   # nuläget går före den sista committen
        nya = {m["id"]: m for m in members if m.get("profile")}
        alla = [nya.get(m["id"], m) for m in alla] + [m for i, m in nya.items() if i not in {x["id"] for x in alla}]
    h = Historik(src, L["folk"])
    h.nu = nu
    sor = L.setdefault("sor", [])   # den som har haft talangen någon gång
    sor += sorted({str(m["id"]) for m in alla if m.get("sor")} - set(sor))
    h.extra = änglar([*h.präster, ("nu", {str(m["id"]): m["stat"] for m in alla if m["cls"] == "priest" and m.get("stat")})], set(sor))
    for m in {id(m): m for m in [*alla, *members]}.values():
        m["stat"] = utan_änglar(m.get("stat"), h.extra.get(("nu", str(m["id"]))))
    # Vilka mål någon hade klarat redan första gången vi mätte: det gjordes innan karaktären flyttade in
    h.sedda = L.setdefault("sedda", {})
    for m in alla:
        if m.get("stat") and str(m["id"]) not in h.sedda:
            h.sedda[str(m["id"])] = {k: x for k, (*_, rad, steg) in MÅL.items() if (x := [n for n in steg if mått(m, rad) >= n])}
    skriv_in(L["plats"], L["folk"], alla, h)
    # Field Marshals: alla, inte bara den första, till det gemensamma målet
    fm = {r[1]: r for r in L["plats"].get("fm", [])}
    for m in alla:
        t = (m.get("ach") or {}).get("Rank 13")
        if t and (m.get("hk") or 0) >= 1000 and (m.get("pvpRank") or 0) >= 10 and bodde(L["folk"][str(m["id"])], t):
            fm.setdefault(str(m["id"]), [t, str(m["id"]), None])
    L["plats"]["fm"] = sorted(fm.values())
    # Klass-achievementsens tider behövs till rekorden även för den som flyttat ut
    kl = L.setdefault("ach", {})
    for m in alla:
        t = {n: v for n, v in (m.get("ach") or {}).items() if n in {f"{x} {KLASS[m['cls']]}" for x in ("Novice", "Experienced", "Master")}
             and m["level"] >= {"N": 25, "E": 45, "M": 60}[n[0]]}
        if t:
            kl[str(m["id"])] = {**kl.get(str(m["id"]), {}), **t}
    uppdatera_pvprek(L, members)
    uppdatera_vitrin(L, alla)
    hämta_racet(L)
    hämta_raidgrupper(L)
    h.umbrinoth = L.get("umbrinoth") or {}
    uppdatera_gemensamt(L, members, h)
    spara(fil, L)
    if a.lista:
        return lista(L)
    klädda = {str(m["id"]) for m in members if {4, 6} <= {g["slot"] for g in m.get("gear") or []}}   # bröst och ben
    bygg(src, L, h, kl, klädda, members, alla if a.fran_git else ())
    try:
        skylt(src, L, members, h)
    except Exception as e:  # noqa: BLE001   förstasidan har reservsiffror, så hallen ska publiceras ändå
        print(f"::warning::Skylten till hemmet.wtf kunde inte byggas: {e!r}")


if __name__ == "__main__":
    main()
