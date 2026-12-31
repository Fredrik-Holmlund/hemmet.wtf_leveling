"""
Parses från guildens raidloggar på Warcraft Logs, till raidtexten på hemmet.wtf.

  python scripts/parses.py --src data/hemmet

Varje logg sparas i parses.json som antal, utan namn, så att bara nya loggar behöver hämtas. En logg räknas om när den
har växt, när den är ett dygn gammal och sedan en gång i veckan: procenten ändras när fler i världen laddar upp sina.
Samma kill räknas en gång, även om två har loggat den. Bara de som är med i guilden räknas.

Poängen hos Warcraft Logs (1000 i timmen) delas med racet på raiding-sidan, så här stannar vi vid POÄNGTAK.
Kräver WCL_ID och WCL_SECRET, i .env eller som Secrets. Nyckeln måste vara insläppt på forever.warcraftlogs.com.
"""
import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUILD, POÄNGTAK, DYGN = 834435, 600, 86400
RÄKNAS = (90, 95, 99)


def nycklar():
    v = {k: os.environ.get(k, "") for k in ("WCL_ID", "WCL_SECRET")}
    if (ROOT / ".env").exists():
        for rad in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
            k, lika, värde = rad.partition("=")
            if lika and k.strip() in v:
                v[k.strip()] = värde.strip().strip('"')
    return v["WCL_ID"].strip(), v["WCL_SECRET"].strip()


def skicka(url, data, auth, typ):
    hdr = {"Authorization": auth, "Content-Type": typ, "User-Agent": "Mozilla/5.0"}
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=hdr), timeout=30) as svar:
        return json.load(svar)


class Loggar:
    def __init__(self, id_, hemlighet):
        bas = base64.b64encode(f"{id_}:{hemlighet}".encode()).decode()
        self.auth = "Bearer " + skicka("https://www.warcraftlogs.com/oauth/token", b"grant_type=client_credentials",
                                       "Basic " + bas, "application/x-www-form-urlencoded")["access_token"]
        self.poäng = 0

    def fråga(self, fält):
        q = "{rateLimitData{pointsSpentThisHour} reportData{%s}}" % fält
        r = skicka("https://forever.warcraftlogs.com/api/v2/client", json.dumps({"query": q}).encode(), self.auth, "application/json")
        if r.get("errors"):
            raise ValueError(r["errors"][0].get("message"))
        self.poäng = r["data"]["rateLimitData"]["pointsSpentThisHour"]
        return r["data"]["reportData"]

    def lista(self, från):
        ut, sida, mer = [], 1, True
        while mer and sida <= 10:
            r = self.fråga(f"reports(guildID:{GUILD},startTime:{från * 1000},limit:100,page:{sida}){{has_more_pages data{{code startTime endTime}}}}")["reports"]
            ut, sida, mer = ut + r["data"], sida + 1, r["has_more_pages"]
        return ut

    def kills(self, kod):
        r = self.fråga(f'report(code:"{kod}"){{startTime fights(killType:Kills){{id encounterID size startTime}}}}')["report"]
        return [[f["encounterID"], f["size"], (r["startTime"] + f["startTime"]) // 1000, f["id"]]
                for f in r["fights"] or [] if f["encounterID"] > 0 and (f["size"] or 0) >= 10]

    def procent(self, kod, ids):
        """(namn, procent) för alla i killsen. Healers räknas på healing, alla andra på skada."""
        r = self.fråga(f'report(code:"{kod}"){{rankings(fightIDs:{json.dumps(ids)})}}')["report"]["rankings"] or {}
        return [(c["name"], c["rankPercent"]) for f in r.get("data", []) for roll in f["roles"].values()
                for c in roll["characters"] if "id_2" not in c and c.get("rankPercent") is not None]


def uppdatera(P, wcl, namn, nu):
    for r in wcl.lista(nu - 21 * DYGN if P else 0):
        slut, l = int(r["endTime"]) // 1000, P.get(r["code"])
        if l is None or l["slut"] != slut:
            P[r["code"]] = {"slut": slut, "kills": (l or {}).get("kills"), "hamtad": 0, "antal": (l or {}).get("antal", {})}
    # De som aldrig har hämtats går först, sedan de som var längst sedan
    for kod, l in sorted(P.items(), key=lambda x: (x[1]["hamtad"], x[1]["slut"])):
        ny = not l["hamtad"]
        if not ny and (l["kills"] == [] or not (nu - l["hamtad"] > 7 * DYGN or l["hamtad"] < l["slut"] + DYGN < nu)):
            continue
        if wcl.poäng > POÄNGTAK:
            print(f"Parses: {wcl.poäng:.0f} poäng använda, resten tas nästa gång")
            break
        if ny:
            andras = [k for k2, x in P.items() if k2 != kod for k in x["kills"] or []]
            l["kills"] = [k for k in wcl.kills(kod) if not any(k[:2] == a[:2] and abs(k[2] - a[2]) < 90 for a in andras)]
        rader = [p for n, p in wcl.procent(kod, [k[3] for k in l["kills"]]) if n.lower() in namn] if l["kills"] else []
        l["antal"], l["hamtad"] = {str(g): sum(p >= g for p in rader) for g in RÄKNAS}, nu


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/hemmet")
    src = ROOT / ap.parse_args().src
    fil = src / "parses.json"
    P = json.loads(fil.read_text(encoding="utf-8")) if fil.exists() else {}
    namn = {m["name"].lower() for m in json.loads((src / "members.json").read_text(encoding="utf-8"))["members"]}
    try:
        wcl = Loggar(*nycklar())
        uppdatera(P, wcl, namn, int(time.time()))
    except (OSError, ValueError, KeyError, TypeError) as e:   # det som hann hämtas sparas ändå
        print(f"::warning::Parses gick inte att hämta: {e}")
    if P:
        fil.write_text("{\n" + ",\n".join(f"{json.dumps(k)}:{json.dumps(v, separators=(',', ':'))}" for k, v in sorted(P.items())) + "\n}\n", encoding="utf-8", newline="\n")
    print("Parses:", len(P), "loggar,", {g: sum(l["antal"].get(str(g), 0) for l in P.values()) for g in RÄKNAS})


if __name__ == "__main__":
    main()
