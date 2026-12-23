#!/usr/bin/env python3
"""Bir prizin son N saatlik aç/kapa ve güç kayıtlarını Tuya'dan okuyup priz_gecmis.json'a yazar (teşhis için)."""
import json, os, sys
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from tuya_olcum import Tuya, HOSTS, TR, loglar, olcekler

ROOT = Path(__file__).resolve().parent.parent
did = os.environ.get("PRIZ_ID", "608610038caab5d7cb7e")
saat = int(os.environ.get("SAAT", "36"))
api = Tuya(os.environ["TUYA_ACCESS_ID"].strip(), os.environ["TUYA_ACCESS_SECRET"].strip(),
           HOSTS.get((os.environ.get("TUYA_REGION") or "eu").strip() or "eu", HOSTS["eu"]))
api.login()
sc = olcekler(api, did)


def oku(ad, yol):
    try:
        return api.get(yol)
    except Exception as e:
        print(f"{ad} okunamadı: {e}")
        return None


# Anlık durum ile cihazın desteklediği ayar/komutlar (yalnızca okuma)
durum = oku("durum", f"/v1.0/devices/{did}/status")
ozellik = oku("özellikler", f"/v1.0/devices/{did}/specifications")
model = oku("model", f"/v2.0/cloud/thing/{did}/shadow/properties")
simdi = datetime.now(TR)
# Tuya, cihazda bulunmayan bir kod istenirse tüm sorguyu reddeder (40000303); yalnızca var olanları iste
istenen = [k for k in (os.environ.get("KODLAR") or "").split(",") if k] or [x["code"] for x in durum or []] \
    or ["switch_1", "cur_power", "add_ele", "countdown_1"]
lg = []
for kod in istenen:
    try:
        lg += loglar(api, did, kod, int((simdi - timedelta(hours=saat)).timestamp() * 1000), int(simdi.timestamp() * 1000))
    except Exception as e:
        print(f"{kod}: kayıt okunamadı: {e}")
out = []
for l in sorted(lg, key=lambda x: int(x["event_time"])):
    v = l.get("value")
    if l["code"] == "cur_power": v = round(float(v) * 10 ** -sc.get("cur_power", 1), 1)
    if l["code"] == "add_ele": v = round(float(v) * 10 ** -sc.get("add_ele", 3), 3)
    out.append({"zaman": datetime.fromtimestamp(int(l["event_time"]) / 1000, TR).strftime("%Y-%m-%d %H:%M:%S"),
                "kod": l["code"], "deger": v, "kaynak": l.get("event_from"), "id": l.get("event_id")})
(ROOT / "priz_gecmis.json").write_text(json.dumps({"priz": did, "olusturma": simdi.strftime("%Y-%m-%d %H:%M"), "durum": durum,
    "ozellikler": ozellik, "tumDegerler": model, "kayitlar": out}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(len(out), "kayıt")
