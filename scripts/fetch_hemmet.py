"""
Hämtar hela guilden från Blizzards API till HEMMET-sidan.

  python scripts/fetch_hemmet.py                                   (Frienship, Stitches → data/hc)
  python scripts/fetch_hemmet.py --realm nekrosh --guild "HEMMET" --out data/hemmet

Namespace väljs automatiskt: Anniversary (classicann), Era/Hardcore (classic1x) eller
progression (classic). Det som både har guilden och levande profiler vinner.

Per medlem: profil (level, ilvl, senaste inloggning), statistik (HP m.m.),
PvP (honorable kills, rank), utrustning, rykten (Exalted), porträtt och i Forever även
spelstatistiken (stat), klara achievements med datum (ach) och yrken (prof). Allt utom profilen hämtas bara för
dem som loggat in sedan förra körningen (resten återanvänds ur members.json, se unchanged()).
Skriver till utmappen (standard data/hc):

  members.json           allt sidan visar
  snapshots/<datum>.json levels, HKs och spelstatistik just i dag (historiken byggs av dessa)
  items.json             cache: item-ID → item level och ikon
  events.jsonl           dings, in- och utloggningar och HKs med tidsstämpel
  state.json             förra körningens läge (för att hitta nya händelser)

Kör var 30:e minut (schemalagt): snapshoten ersätts under dagen, händelserna läggs till.
Ju tätare körningar, desto exaktare dings och passlängder.
Kräver BNET_ID och BNET_SECRET i .env.
"""
import argparse
import base64
import datetime
import email.utils
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "hc"

# ---------- inställningar ----------
# Frienship (Hardcore) är testguilden tills HEMMET finns i spelet
REGION, REALM, GUILD = "eu", "stitches", "frienship"
# Namespace väljs i configure(). "profile-classic" svarar ofta också men kan vara en gammal
# kopia (inloggningar som stannat) utan porträtt.
PROFILE_NS = f"profile-classicann-{REGION}"
STATIC_NS = f"static-classicann-{REGION}"
WORKERS = 20   # Blizzard tillåter 100 anrop/s; i Actions är svarstiden lång, så fler trådar ger mest
AVATARS, ICONS = OUT / "avatars", OUT / "icons"

CLASSES = {1: "warrior", 2: "paladin", 3: "hunter", 4: "rogue", 5: "priest", 7: "shaman", 8: "mage", 9: "warlock", 11: "druid"}
HEAL_RE = re.compile(r"(?:healing done|damage and healing done)[^.]*?by up to (\d+)")
ROLES = {"Protection": "tank", "Feral Combat": "tank", "Holy": "healer", "Discipline": "healer", "Restoration": "healer"}
SET_MIN = 5
QUALITY = {"POOR": 0, "COMMON": 1, "UNCOMMON": 2, "RARE": 3, "EPIC": 4, "LEGENDARY": 5}
# Blizzards slot-typ → samma slot-index som Warcraft Logs (det build_outfits.py förväntar sig)
SLOTS = {"HEAD": 0, "NECK": 1, "SHOULDER": 2, "SHIRT": 3, "CHEST": 4, "WAIST": 5, "LEGS": 6, "FEET": 7,
         "WRIST": 8, "HANDS": 9, "FINGER_1": 10, "FINGER_2": 11, "TRINKET_1": 12, "TRINKET_2": 13,
         "BACK": 14, "MAIN_HAND": 15, "OFF_HAND": 16, "RANGED": 17, "TABARD": 18}


def env():
    # GitHub Actions har ingen .env: där kommer nycklarna som miljövariabler (Secrets)
    values = {k: os.environ[k] for k in ("BNET_ID", "BNET_SECRET") if os.environ.get(k)}
    if not (ROOT / ".env").exists():
        return values
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip()
    return values


def token():
    e = env()
    auth = base64.b64encode(f"{e['BNET_ID']}:{e['BNET_SECRET']}".encode()).decode()
    req = urllib.request.Request("https://oauth.battle.net/token", data=b"grant_type=client_credentials",
                                 headers={"Authorization": f"Basic {auth}", "User-Agent": "guildsite-dev"})
    for attempt in range(4):   # inloggningen får inte fälla hela körningen på ett tillfälligt nätfel
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))["access_token"]
        except (OSError, http.client.HTTPException, ValueError):
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))


TOKEN = None


def get(path, namespace=None):
    namespace = namespace or PROFILE_NS
    url = f"https://{REGION}.api.blizzard.com{path}?" + urllib.parse.urlencode({"namespace": namespace, "locale": "en_GB"})
    for attempt in range(4):
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "guildsite-dev"})
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
        except (OSError, http.client.HTTPException, ValueError):
            # nätverksfel, timeout mitt i svaret eller avhugget/trasigt svar: försök igen
            time.sleep(1.5 * (attempt + 1))
    return None


def slug(name):
    return urllib.parse.quote(name.lower())


def guild_path():
    """Forever har ingen realm i adressen: /data/wow/guild/hemmet i stället för /data/wow/guild/<realm>/hemmet."""
    return f"/data/wow/guild/{REALM}/{GUILD}" if REALM else f"/data/wow/guild/{GUILD}"


def full_name(c):
    """Forever har för- och efternamn, och samma förnamn finns många gånger: där är namnet båda."""
    return f"{c['name']} {c['surname']}" if c.get("surname") else c["name"]


def char_path(c):
    if REALM:
        return f"/profile/wow/character/{REALM}/{slug(c['name'])}"
    href = (c.get("key") or {}).get("href")   # rostern länkar till karaktären, t.ex. /profile/wow/character/bonk-donkus
    if href:
        return urllib.parse.urlparse(href).path
    return f"/profile/wow/character/{slug(full_name(c)).replace('%20', '-')}"


def download(url, dest, max_age_h=None, changed=False):
    """Hämtar en bild om den saknas (eller är äldre än max_age_h timmar).
    changed=True: frågar Blizzard om bilden ändrats sedan vi hämtade den (304 om inte). Renderingarna har samma
    adress när gearen byts, så det är enda sättet att få den nya bilden direkt."""
    headers = {"User-Agent": "guildsite-dev"}
    if dest.exists():
        if changed:
            headers["If-Modified-Since"] = email.utils.formatdate(dest.stat().st_mtime, usegmt=True)
        elif max_age_h is None or time.time() - dest.stat().st_mtime < max_age_h * 3600:
            return True
    try:
        dest.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30).read())
        return True
    except urllib.error.HTTPError as e:
        return e.code == 304 or dest.exists()
    except (OSError, http.client.HTTPException):
        return dest.exists()


# Fälten som bara kan ändras när karaktären är inloggad: återanvänds från förra körningen om inget hänt
REUSE = ("active", "stat", "ach", "prof", "hp", "power", "powerType", "stats", "hk", "pvpRank", "gear", "sets", "heal", "spec", "sor", "role", "exalted", "avatar", "renderUrl")
FRUSNA = ("Need rolls made on loot", "Greed rolls made on loot")   # försvann ur API:ets statistik 2026-11-17, se fetch()
REFRESH_H = 24   # oförändrade hämtas ändå helt efter 24–48 h (förskjutet per karaktär så att det sprids ut)
# Ett öppet pass hämtas helt varje körning, så att en utloggning som bara ändrar HKs märks. Pass där
# utloggningen aldrig syntes (ingen XP, inga HKs) står öppna för alltid, därför bara så här länge.
OPEN_H = 12


def unchanged(m, prev, open_session):
    """Inte inloggad sedan förra körningen och profilen ser likadan ut: resten av datan är densamma."""
    if not prev or not prev.get("profile") or not prev.get("fetched") or open_session:
        return False
    if any(m.get(k) != prev.get(k) for k in ("lastLogin", "level", "xp", "ilvl")):
        return False
    if "stat" not in prev:   # hämtad innan spelstatistiken sparades: hämta helt en gång
        return False
    if prev.get("avatar") and not (AVATARS / f"{m['id']}.jpg").exists():   # Actions-cachen kan ha tappats
        return False
    return time.time() - prev["fetched"] < (REFRESH_H + m["id"] % REFRESH_H) * 3600


def fetch_member(entry, prev=None, open_session=False):
    """Allt om en karaktär. Profilen saknas för karaktärer som inte loggat in på länge.
    Inloggade sedan sist, eller mitt i ett pass, hämtas helt. Övriga bara profilen (ett anrop)."""
    c = entry["character"]
    base = char_path(c)
    m = {
        "name": full_name(c), "id": c["id"], "level": c["level"], "rank": entry.get("rank"),
        "cls": CLASSES.get(c["playable_class"]["id"], "warrior"), "race": c["playable_race"]["id"],
    }
    profile = get(base)
    if not profile:
        m["profile"] = False
        return m
    m.update({
        "profile": True,
        # Profilen sparas när man loggar ut, men rostern får nya levels medan man spelar (och profilen kan stå kvar
        # i dagar, t.ex. efter en disconnect). Den högsta vinner. plevel = profilens, för att se när ett pass är slut
        "level": max(m["level"], profile.get("level") or 0), "plevel": profile.get("level"),
        "gender": 1 if (profile.get("gender") or {}).get("type") == "MALE" else 0,
        "lastLogin": profile.get("last_login_timestamp"),
        # equipped_item_level försvann ur profilen natten mot 2026-11-25: senast kända står kvar (och unchanged() funkar)
        "ilvl": profile.get("equipped_item_level") or (prev or {}).get("ilvl"),
        "xp": profile.get("experience"),   # ändras när profilen sparas, dvs. vid utloggning
        "title": (profile.get("active_title") or {}).get("display_string"),
    })
    if unchanged(m, prev, open_session):
        m.update({k: prev.get(k) for k in REUSE}, fetched=prev["fetched"])
        return m
    m["fetched"] = int(time.time())
    stats = get(base + "/statistics") or {}
    m["hp"] = stats.get("health")
    m["power"], m["powerType"] = stats.get("power"), (stats.get("power_type") or {}).get("name")
    m["stats"] = {k: stats.get(k, {}).get("effective") if isinstance(stats.get(k), dict) else stats.get(k)
                  for k in ("strength", "agility", "stamina", "intellect", "spirit", "attack_power", "spell_power", "armor")}
    for k in ("melee_crit", "ranged_crit", "spell_crit"):
        v = stats.get(k)
        m["stats"][k] = round(v.get("value", 0), 2) if isinstance(v, dict) else v
    # Senast något hände i spelet (kills, quests, skills ...). Levlarna har ingen tidsstämpel, men statistiken har,
    # och den ligger nära utloggningen. Används i stället för körningens tid för dings och utloggningar
    stat_tree = get(base + "/achievements/statistics") or {}
    ach = json.dumps(stat_tree)
    ts = sorted({int(x) for x in re.findall(r'"last_updated_timestamp": ?(\d+)', ach)})
    m["active"] = ts[-1] if ts else None
    # När det senaste passet började: profilen syns först efter utloggningen, så reloggar man inom samma halvtimme
    # syns bara den nya inloggningen och det långa passet före försvinner. Statistiken som ändrats sedan förra
    # hämtningen visar det: bakåt från den senaste ändringen, så länge det är högst 90 minuter mellan två.
    old, m["start"] = (prev or {}).get("active") or 0, None
    for x in reversed([x for x in ts if x > old]):
        if m["start"] and m["start"] - x > 90 * 60_000:
            break
        m["start"] = x
    # Hela statistiken (kills, dödsfall, camps, fiskar, rolls ...), namn → antal. En rad finns först när man gjort
    # det minst en gång, så nya rader dyker upp av sig själva. Sparas även i dagens snapshot för historiken
    m["stat"] = {}
    def walk(c):
        for st in c.get("statistics", []):
            m["stat"][st["name"]] = int(st["quantity"]) if float(st.get("quantity") or 0).is_integer() else st["quantity"]
        for sc in c.get("sub_categories", []):
            walk(sc)
    # Need- och greed-rolls försvann ur API:ets statistik 16–17 november, för alla som loggade in (oklart om spelet slutade räkna):
    # behåll det senast kända värdet, så att Needy och Greedy står kvar som de var
    for k in FRUSNA:
        if k in ((prev or {}).get("stat") or {}):
            m["stat"].setdefault(k, prev["stat"][k])
    for c in stat_tree.get("categories", []):
        walk(c)
    # Klara achievements, namn → när (ms). Namnet, eftersom samma achievement finns med ett id per faktion
    achs = get(base + "/achievements")
    m["ach"] = None if achs is None else {a["achievement"]["name"]: a["completed_timestamp"]
                                          for a in achs.get("achievements", []) if a.get("completed_timestamp")}
    # Yrken, även Fishing, Cooking och First Aid: namn → [skill, tak]
    profs = get(base + "/professions")
    m["prof"] = None if profs is None else {
        p["profession"]["name"]: [max((t.get("skill_points") or 0) for t in p.get("tiers") or [{}]),
                                  max((t.get("max_skill_points") or 0) for t in p.get("tiers") or [{}])]
        for k in ("primaries", "secondaries") for p in profs.get(k, [])}
    pvp = get(base + "/pvp-summary") or {}
    m["hk"], m["pvpRank"] = pvp.get("honorable_kills", 0), pvp.get("pvp_rank", 0)
    equip = get(base + "/equipment") or {}
    m["gear"] = [{
        "slot": SLOTS.get(i["slot"]["type"]), "id": i["item"]["id"], "name": i.get("name"),
        "quality": QUALITY.get((i.get("quality") or {}).get("type"), 1),
        **({"ench": e} if (e := enchant(i)) else {}),
    } for i in equip.get("equipped_items", []) if i["slot"]["type"] in SLOTS]
    TEXT.update({str(i["item"]["id"]): item_text(i) for i in equip.get("equipped_items", [])})
    # Kompletta set: alla delar på sig. Minst fem delar, så att par som två matchande vapen inte räknas
    m["sets"] = sorted(s["item_set"]["name"] for s in equip.get("equipped_item_sets", [])
                       if len(s.get("items", [])) >= SET_MIN and all(i.get("is_equipped") for i in s["items"]))
    # Healing power: API:t har inget eget fält. Forever anger healing som stat på föremålen, som i TBC (SPELL_HEALING_DONE,
    # och SPELL_POWER som gäller både skada och healing), och äldre föremål som "Equip: Increases healing done ... by up to N".
    # Enchants och setbonusar räknas inte.
    m["heal"] = sum((st.get("value") or 0) for i in equip.get("equipped_items", []) for st in (i.get("stats") or [])
                    if (st.get("type") or {}).get("type") in ("SPELL_HEALING_DONE", "SPELL_POWER")) +         sum(int(x) for i in equip.get("equipped_items", []) for s in (i.get("spells") or [])
            for x in HEAL_RE.findall(s.get("description") or ""))
    # Spec och roll: trädet med flest talangpoäng i den aktiva uppsättningen
    specs = get(base + "/specializations") or {}
    active = next((g for g in specs.get("specialization_groups", []) if g.get("is_active")), None) or {}
    trees = sorted(active.get("specializations", []), key=lambda s: -(s.get("spent_points") or 0))
    m["spec"] = trees[0]["specialization_name"] if trees and trees[0].get("spent_points") else None
    m["role"] = ROLES.get(m["spec"], "dps")
    if m["cls"] == "priest" and specs:   # Spirit of Redemption i någon av uppsättningarna: Blizzard räknar varje död två gånger (se änglar() i hallen.py)
        m["sor"] = any((t.get("talent") or {}).get("name") == "Spirit of Redemption" for g in specs.get("specialization_groups", [])
                       for s in g.get("specializations", []) for t in s.get("talents", []))
    # Rykten: vilka faktioner karaktären är Exalted med (Classic-API:t har inga yrken, men rykten)
    reps = get(base + "/reputations")
    m["exalted"] = None if reps is None else sorted(
        r["faction"]["name"] for r in reps.get("reputations", []) if (r.get("standing") or {}).get("name") == "Exalted")
    # Porträttet: Blizzards egen rendering av karaktären (uppdateras när gearen byts)
    media = get(base + "/character-media") or {}
    avatar = next((a["value"] for a in media.get("assets", []) if a["key"] == "avatar"), None)
    m["avatar"] = bool(avatar) and download(avatar, AVATARS / f"{m['id']}.jpg", changed=True)
    # helkroppsbilden (genomskinlig png, 1600×1200): laddas ner i fetch_renders()
    m["renderUrl"] = next((a["value"] for a in media.get("assets", []) if a["key"] == "main-raw"), None)
    return m


# Topplistorna i sidan (samma urval som BOARDS i app.js): de tre bästa per lista, totalt och per klass, får en helkroppsbild
BOARDS = [lambda m: m.get("ilvl"), lambda m: m.get("hk"), lambda m: m.get("pvpRank"),
          lambda m: (m.get("stats") or {}).get("attack_power"), lambda m: (m.get("stats") or {}).get("spell_power"),
          lambda m: m.get("heal"), lambda m: m.get("hp")]


def fetch_renders(members):
    """Helkroppsbilder för alla, till pallarna och Wrapped (hallen.hemmet.wtf/wrapped/). De som kan hamna på en pall
    kollas varje körning, så att ny gear syns direkt. Övriga hämtas om när bilden är en vecka gammal."""
    out = OUT / "renders"
    out.mkdir(exist_ok=True)
    pall = set()
    for board in BOARDS:
        for group in [members] + [[m for m in members if m["cls"] == c] for c in set(CLASSES.values())]:
            ranked = sorted((m for m in group if (board(m) or 0) > 0), key=lambda m: -board(m))
            pall |= {m["id"] for m in ranked[:3]}
    wanted = {m["id"]: m["renderUrl"] for m in members if m.get("renderUrl")}
    def one(kv):
        i, url = kv
        return download(url, out / f"{i}.png", changed=True) if i in pall else download(url, out / f"{i}.png", max_age_h=168)
    with ThreadPoolExecutor(WORKERS) as ex:
        ok = sum(ex.map(one, wanted.items()))
    for f in out.glob("*.png"):
        if int(f.stem) not in wanted:
            f.unlink()
    print(f"{ok} helkroppsbilder")


def enchant(i):
    """Permanenta enchanten på ett föremål, som spelet skriver den."""
    return next((e["display_string"].removeprefix("Enchanted: ") for e in i.get("enchantments") or []
                 if (e.get("enchantment_slot") or {}).get("type") == "PERMANENT" and e.get("display_string")), None)


TEXT = {}   # item-id → raderna i tooltipen, ur karaktärernas utrustning (föremålets egen adress ger ofta 404)


def item_text(p):
    """Raderna i föremålets tooltip: skada, armor, stats och effekter. Visas i hallen."""
    w = p.get("weapon") or {}
    return [r for r in [(w.get("damage") or {}).get("display_string"), (w.get("dps") or {}).get("display_string"),
                        ((p.get("armor") or {}).get("display") or {}).get("display_string"),
                        *(((s.get("display") or {}).get("display_string")) for s in p.get("stats") or []),
                        *(s.get("description") for s in p.get("spells") or [])] if r]


def item_info(ids, cache):
    """Item level och ikon för items vi inte redan har."""
    # också de vars ikonfil saknas (items.json ligger i repot, ikonerna i Actions-cachen)
    todo = [i for i in ids if str(i) not in cache
            or (cache[str(i)].get("icon") and not (ICONS / f"{cache[str(i)]['icon']}.jpg").exists())]
    def one(i):
        d = get(f"/data/wow/item/{i}", STATIC_NS) or {}
        media = get(f"/data/wow/media/item/{i}", STATIC_NS) or {}
        url = next((a["value"] for a in media.get("assets", []) if a["key"] == "icon"), None)
        icon = url.rsplit("/", 1)[-1].rsplit(".", 1)[0] if url else None
        if icon:
            download(url, ICONS / f"{icon}.jpg")
        return i, {"itemLevel": d.get("level"), "inventoryType": (d.get("inventory_type") or {}).get("type"), "icon": icon}
    with ThreadPoolExecutor(WORKERS) as ex:
        for n, (i, info) in enumerate(ex.map(one, todo), 1):
            cache[str(i)] = info
            if n % 100 == 0:
                print(f"  items {n}/{len(todo)}")
    return cache


def configure(args):
    """Realm, guild, utmapp och namespace från kommandoraden (standard: Frienship)."""
    global REALM, GUILD, OUT, AVATARS, ICONS, PROFILE_NS, STATIC_NS
    REALM, GUILD = slug(args.realm).replace("%20", "-"), slug(args.guild).replace("%20", "-")
    OUT = (ROOT / args.out) if args.out else OUT
    AVATARS, ICONS = OUT / "avatars", OUT / "icons"
    if args.ns:
        PROFILE_NS, STATIC_NS = f"profile-{args.ns}-{REGION}", f"static-{args.ns}-{REGION}"
        if args.ns == "forever":
            REALM = ""
        return
    realm = REALM
    for kind in ("forever", "classicann", "classic1x", "classic"):
        REALM = "" if kind == "forever" else realm   # Forever har inga realmer i adresserna
        try:
            roster = get(f"{guild_path()}/roster", f"profile-{kind}-{REGION}")
        except urllib.error.HTTPError as e:
            if e.code != 403:   # 403 = namnrymden finns inte (än), se api_vakt.py
                raise
            print(f"  {kind:<11} namnrymden finns inte")
            continue
        if not roster:
            print(f"  {kind:<11} ingen guild")
            continue
        # guilden finns: kolla att profilerna lever (gamla kopior har frusna inloggningar)
        sample = sorted(roster["members"], key=lambda e: -e["character"]["level"])[:5]
        logins = [(get(char_path(e["character"]), f"profile-{kind}-{REGION}") or {}).get("last_login_timestamp") or 0 for e in sample]
        age_days = (time.time() * 1000 - max(logins)) / 864e5 if max(logins) else None
        print(f"  {kind:<11} {len(roster['members'])} i rostern, senaste inloggning för {age_days:.0f} dagar sedan" if age_days is not None else f"  {kind:<11} {len(roster['members'])} i rostern, inga profiler")
        if age_days is not None and age_days < 30:
            PROFILE_NS, STATIC_NS = f"profile-{kind}-{REGION}", f"static-{kind}-{REGION}"
            print(f"Använder {PROFILE_NS}")
            return
    sys.exit("Hittar ingen aktiv guild med de namnen. Stavning? Realm skrivs utan mellanslag, t.ex. nekrosh.")


def main():
    global TOKEN
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--realm", default=REALM)
    ap.add_argument("--guild", default=GUILD)
    ap.add_argument("--out", help="utmapp relativt projektet (standard data/hc)")
    ap.add_argument("--ns", help="tvinga namespace, t.ex. classic1x")
    args = ap.parse_args()
    TOKEN = token()
    configure(args)
    for d in (OUT, OUT / "snapshots", AVATARS, ICONS):
        d.mkdir(parents=True, exist_ok=True)

    roster = get(f"{guild_path()}/roster")
    entries = roster["members"]
    print(f"{roster['guild']['name']}: {len(entries)} i rostern, hämtar profiler …")
    # Förra körningen: vad vi redan vet, och vilka som har ett pass öppet (inloggade men inte utloggade än)
    prev_file, state_file = OUT / "members.json", OUT / "state.json"
    prev = {m["id"]: m for m in json.loads(prev_file.read_text(encoding="utf-8"))["members"]} if prev_file.exists() else {}
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    def one(e):
        c = e["character"]
        opened = (state.get(full_name(c)) or {}).get("open")
        return fetch_member(e, prev.get(c["id"]), bool(opened) and time.time() * 1000 - opened < OPEN_H * 36e5)
    members = []
    with ThreadPoolExecutor(WORKERS) as ex:
        for n, m in enumerate(ex.map(one, entries), 1):
            members.append(m)
            if n % 100 == 0:
                print(f"  {n}/{len(entries)}")
    with_profile = [m for m in members if m.get("profile")]
    fresh = sum(1 for m in with_profile if m["fetched"] != (prev.get(m["id"]) or {}).get("fetched"))
    print(f"{len(with_profile)} med profil, {len(members) - len(with_profile)} utan (inte inloggade på länge)")
    print(f"{fresh} hämtade helt, {len(with_profile) - fresh} oförändrade sedan förra körningen")

    cache_file = OUT / "items.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    cache = item_info({g["id"] for m in with_profile for g in m["gear"]}, cache)
    for i, rader in TEXT.items():
        if i in cache:
            cache[i]["text"] = rader
    cache_file.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    for m in with_profile:
        for g in m["gear"]:
            info = cache.get(str(g["id"])) or {}
            g["itemLevel"], g["icon"] = info.get("itemLevel"), info.get("icon")

    fetch_renders(with_profile)
    members.sort(key=lambda m: (-m["level"], m["name"]))
    now = datetime.datetime.now()
    (OUT / "members.json").write_text(json.dumps({
        "guild": roster["guild"]["name"], "realm": REALM or "Forever", "generated": now.strftime("%Y-%m-%d %H:%M"), "members": members,
    }, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / "snapshots" / f"{now:%Y-%m-%d}.json").write_text(json.dumps(
        {m["name"]: {"level": m["level"], "hk": m.get("hk"), "stat": m.get("stat")} for m in members}, ensure_ascii=False), encoding="utf-8")
    log_events(members, now)
    print(f"Klart: {OUT}")


# Klass-achievements har Blizzards exakta tid för level 25, 45 och 60 ("Reach level 60 for the first time on a Paladin")
CLASS_ACH = {25: "Novice", 45: "Experienced", 60: "Master"}


def exact_ding(m, lvl, after, before):
    """Exakt tid för dingen ur klass-achievementen, om den finns och ligger mellan förra dingen och nu.
    Achievementen gäller hela kontot, så en tid före karaktärens förra ding kommer från en annan karaktär."""
    ts = (m.get("ach") or {}).get(f"{CLASS_ACH.get(lvl)} {m['cls'].capitalize()}") if lvl in CLASS_ACH else None
    return ts if ts and after < ts <= before else None


def log_events(members, now):
    """Jämför med förra körningen och skriver det som hänt till events.jsonl.

    Blizzard sparar profilen när man loggar ut, så en ändrad XP/level efter en ny
    inloggning betyder att passet är slut. Med en körning var 30:e minut blir
    utloggningen känd på ungefär en halvtimme när:
      login   ny last_login_timestamp              (t = inloggningen)
      logout  profilen ändrad efter en inloggning  (t = senast aktiv, s = inloggningen)
      level   ny level                              (t = senast aktiv)
    Senast aktiv är statistikens senaste tidsstämpel under passet, annars denna körning.
      hk      nya honorable kills                   (v = antal)
      rep     ny faktion på Exalted                 (v = faktionens namn)
      epic    första gången med en epic på sig      (v = föremålets namn)
      set     första gången med ett komplett set    (v = setets namn)
    """
    state_file, log_file = OUT / "state.json", OUT / "events.jsonl"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    t = int(now.timestamp() * 1000)
    events = []
    for m in members:
        if not m.get("profile"):
            continue
        prev = state.get(m["name"])
        cur = {"level": m["level"], "plevel": m.get("plevel"), "login": m.get("lastLogin"), "xp": m.get("xp"), "hk": m.get("hk") or 0,
               "open": (prev or {}).get("open"), "ding": (prev or {}).get("ding", 0),   # ding = tid för senaste dingen
               # ryktena kunde inte hämtas: behåll förra läget så att inget tolkas som nytt nästa gång
               "exalted": m["exalted"] if m.get("exalted") is not None else (prev or {}).get("exalted")}
        # Epics och set som karaktären haft på sig någon gång: ett byte fram och tillbaka blir ingen ny händelse.
        # None = okänt än (set hämtas först när karaktären hämtas helt), och då är nästa kända läge utgångsläget
        for k, now_ in (("epics", m.get("gear") and {g["name"] for g in m["gear"] if g["quality"] >= 4}), ("sets", m.get("sets"))):
            old = (prev or {}).get(k)
            cur[k] = old if now_ is None else sorted(set(now_) | set(old or []))
        if prev:
            if cur["login"] and cur["login"] != prev.get("login"):
                events.append({"t": cur["login"], "n": m["name"], "k": "login"})
                cur["open"] = cur["login"]                       # ett pass pågår tills profilen ändras
            # profilens level, inte rosterns: rostern ändras mitt i passet och säger inget om utloggningen
            changed = cur["xp"] != prev.get("xp") or cur["plevel"] != prev.get("plevel", prev.get("level")) or cur["hk"] != prev.get("hk")
            a = m.get("active")
            tm = a if a and cur.get("open") and cur["open"] < a <= t else t
            if changed and cur.get("open"):
                start = min(cur["open"], m.get("start") or cur["open"])   # passet kan ha börjat före en relogg
                events.append({"t": tm, "n": m["name"], "k": "logout", "s": start})
                cur["open"] = None
            forra = cur["ding"]   # dings i samma hämtning jämförs mot dingen före hämtningen, inte mot varandra
            for lvl in range(prev.get("level", cur["level"]) + 1, cur["level"] + 1):
                # XP in i nivån avgör ordningen mellan dem som dingat i samma hämtning.
                # Nivåer som passerats helt (flera dings sedan förra körningen) kom tidigare.
                xp = cur["xp"] if lvl == cur["level"] else 10 ** 9
                exact = exact_ding(m, lvl, forra, t)
                events.append({"t": exact or tm, "n": m["name"], "k": "level", "v": lvl, "xp": xp, **({"x": 1} if exact else {})})
                cur["ding"] = max(cur["ding"], exact or tm)
            if cur["hk"] > prev.get("hk", 0):
                events.append({"t": tm, "n": m["name"], "k": "hk", "v": cur["hk"] - prev.get("hk", 0)})
            # Exalted: bara jämfört med ett känt förra läge (första gången är utgångsläget, inte nya rykten)
            if cur["exalted"] is not None and prev.get("exalted") is not None:
                for f in sorted(set(cur["exalted"]) - set(prev["exalted"])):
                    events.append({"t": t, "n": m["name"], "k": "rep", "v": f})
            # som rykten: första gången är utgångsläget
            for k, kind in (("epics", "epic"), ("sets", "set")):
                if prev.get(k) is not None and cur[k] is not None:
                    for v in sorted(set(cur[k]) - set(prev[k])):
                        events.append({"t": t, "n": m["name"], "k": kind, "v": v})
        state[m["name"]] = cur
    with open(log_file, "a", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    state_file.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    print(f"{len(events)} nya händelser sedan förra körningen")


if __name__ == "__main__":
    main()
