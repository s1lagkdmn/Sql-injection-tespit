"""SQL Injection tespit servisi. Çalıştırma: python -m uvicorn backend.app:app"""
import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Literal

import joblib
from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from sqli.kurallar import SEVIYELER, coz, hizli_kontrol, parcala, unsurlari_bul

KOK = Path(__file__).resolve().parent.parent
VT = Path(os.environ.get("SQLI_VT", KOK / "data" / "gecmis.db"))
MODEL = joblib.load(KOK / "models" / "en_iyi_model.joblib")
METRIKLER = json.loads((KOK / "models" / "metrikler.json").read_text(encoding="utf-8"))

app = FastAPI(title="SQL Injection Tespit API", version="1.0")


def baglan():
    vt = sqlite3.connect(VT)
    vt.row_factory = sqlite3.Row
    vt.execute("""CREATE TABLE IF NOT EXISTS analiz (
        id INTEGER PRIMARY KEY AUTOINCREMENT, sorgu TEXT NOT NULL, saldiri INTEGER NOT NULL,
        guven REAL NOT NULL, seviye TEXT NOT NULL, tarih TEXT NOT NULL)""")
    return vt


class Sorgu(BaseModel):
    sorgu: str = Field(max_length=5000)

    @field_validator("sorgu")
    @classmethod
    def bos_olamaz(cls, v):
        if not v.strip():
            raise ValueError("Sorgu boş olamaz.")
        return v


def olasilik(metinler):
    return MODEL.predict_proba(metinler)[:, 1]


def etkili_parcalar(metin, temel):
    """Her sözcüğü sırayla çıkarıp saldırı olasılığındaki düşüşü ölçer (modelden bağımsız açıklama)."""
    parcalar = list(re.finditer(r"\w+|[^\w\s]+", metin))[:60]
    if len(parcalar) < 2:
        return []
    p = olasilik([metin[:m.start()] + metin[m.end():] for m in parcalar])
    etki = sorted(((temel - float(x), m) for x, m in zip(p, parcalar)), key=lambda e: -e[0])
    return [{"parca": m.group(), "etki": round(e, 4)} for e, m in etki[:5] if e >= 0.01]


def tehlike(saldiri, p, bulgular):
    """Seviye: saldırı türünün önemi; kural bulunamadıysa model olasılığı."""
    if not saldiri:
        return 0
    return max((b["onem"] for b in bulgular), default=2 if p >= 0.9 else 1)


@app.post("/api/analiz")
def analiz(istek: Sorgu):
    metin = coz(istek.sorgu)
    p = float(olasilik([istek.sorgu])[0])
    saldiri = p >= 0.5
    bulgular = unsurlari_bul(metin)
    duzey = tehlike(saldiri, p, bulgular)
    sonuc = {
        "sorgu": istek.sorgu, "saldiri": saldiri, "guven": round(p if saldiri else 1 - p, 4),
        "saldiri_olasiligi": round(p, 4), "seviye": SEVIYELER[duzey], "seviye_no": duzey, "model": METRIKLER["en_iyi"],
        "unsurlar": [{k: b[k] for k in ("kod", "baslik", "aciklama", "parca")} for b in bulgular],
        "parcalar": parcala(metin, bulgular),
        "etkili_parcalar": etkili_parcalar(metin, p) if saldiri else [],
        "tarih": datetime.now().isoformat(timespec="seconds"),
    }
    with closing(baglan()) as vt, vt:
        sonuc["id"] = vt.execute(
            "INSERT INTO analiz (sorgu, saldiri, guven, seviye, tarih) VALUES (?, ?, ?, ?, ?)",
            (istek.sorgu, int(saldiri), sonuc["guven"], sonuc["seviye"], sonuc["tarih"])).lastrowid
    return sonuc


@app.post("/api/hizli-kontrol")
def hizli(istek: Sorgu):
    """Yazarken çağrılır: modeli çalıştırmaz, geçmişe kayıt yazmaz."""
    return hizli_kontrol(istek.sorgu)


@app.get("/api/gecmis")
def gecmis(ara: str = Query("", max_length=200), sonuc: Literal["hepsi", "saldiri", "temiz"] = "hepsi"):
    # Kullanıcı girdisi yalnızca parametre olarak geçer; bu uygulama da SQLi'ye kapalıdır.
    with closing(baglan()) as vt:
        toplam = vt.execute("SELECT COUNT(*) FROM analiz").fetchone()[0]
        satirlar = vt.execute(
            """SELECT * FROM analiz WHERE (? = '' OR instr(lower(sorgu), lower(?)) > 0)
               AND (? = 'hepsi' OR saldiri = (? = 'saldiri')) ORDER BY id DESC""",
            (ara, ara, sonuc, sonuc)).fetchall()
    return {"toplam": toplam, "kayitlar": [{**dict(s), "saldiri": bool(s["saldiri"])} for s in satirlar]}


@app.delete("/api/gecmis")
def gecmisi_temizle():
    with closing(baglan()) as vt, vt:
        return {"silinen": vt.execute("DELETE FROM analiz").rowcount}


@app.get("/api/modeller")
def modeller():
    return METRIKLER


app.mount("/", StaticFiles(directory=KOK / "frontend", html=True), name="arayuz")
