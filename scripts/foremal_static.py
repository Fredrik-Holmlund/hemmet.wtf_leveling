"""
Fyller på hallens föremål för hand: stats, armor, effekter och enchants för alla som står i Hall of Fame.

  python scripts/foremal_static.py     → data/forever/foremal.json, enchants i data/hemmet/hallen.json
                                         och ikonerna i data/hemmet/icons/ (de behövs bara för lokala byggen)

Hämtningen sparar samma sak i items.json för alla som byter gear, så det här behövs bara om något saknas.
"""
import json
import sys
import unicodedata
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import fetch_hemmet as F
from hallen import FOREVER, ROOT, läs, spara

SRC = ROOT / "data" / "hemmet"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    F.TOKEN = F.token()
    fil, L, items = FOREVER / "foremal.json", läs(SRC / "hallen.json"), läs(SRC / "items.json")
    namn = {str(m["id"]): m["name"] for m in läs(SRC / "members.json")["members"] if m.get("profile")}

    def utrustning(i):
        n = urllib.parse.quote(unicodedata.normalize("NFC", namn[i]).lower().replace(" ", "-"))
        e = F.get(f"/profile/wow/character/{n}/equipment", "profile-forever-eu") or {}
        return e.get("equipped_items", []) if str((e.get("character") or {}).get("id")) == i else []   # namnet kan ha bytt ägare

    text = läs(fil) if fil.exists() else {}
    vilka = [i for i in L["vitrin"] if i in namn]
    with ThreadPoolExecutor(8) as ex:
        for i, saker in zip(vilka, ex.map(utrustning, vilka)):
            text.update({str(x["item"]["id"]): F.item_text(x) for x in saker})
            ench = {x["item"]["id"]: F.enchant(x) for x in saker}
            for g in L["vitrin"][i]["g"]:
                g[4] = ench.get(g[1]) or g[4]
    fil.write_text(json.dumps(dict(sorted(text.items(), key=lambda x: int(x[0]))), ensure_ascii=False, indent=0), encoding="utf-8")
    spara(SRC / "hallen.json", L)
    F.STATIC_NS, F.ICONS = "static-forever-eu", SRC / "icons"
    F.ICONS.mkdir(exist_ok=True)
    F.item_info({str(g[1]) for v in L["vitrin"].values() for g in v["g"]}, dict(items))
    print(f"{len(text)} föremål i filen, {len(list(F.ICONS.glob('*.jpg')))} ikoner")


if __name__ == "__main__":
    main()
