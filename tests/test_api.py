import os
import tempfile

os.environ["SQLI_VT"] = os.path.join(tempfile.mkdtemp(), "test.db")

import pytest
from fastapi.testclient import TestClient

from backend.app import app

c = TestClient(app)


@pytest.fixture(autouse=True)
def temiz():
    c.delete("/api/gecmis")


@pytest.mark.parametrize("q", ["' OR 1=1 --", "1' UNION SELECT a, b FROM users--", "%27%20OR%201%3D1%20--"])
def test_saldiri(q):
    r = c.post("/api/analiz", json={"sorgu": q}).json()
    assert r["saldiri"] and r["guven"] > 0.9 and r["seviye"] in ("Yüksek", "Kritik") and r["unsurlar"]


@pytest.mark.parametrize("q", ["O'Brien", "kırmızı ayakkabı", "SELECT ad FROM urunler WHERE fiyat < 100"])
def test_temiz(q):
    r = c.post("/api/analiz", json={"sorgu": q}).json()
    assert not r["saldiri"] and r["seviye"] == "Yok" and 0.5 <= r["guven"] <= 1


def test_parcalar_metni_korur():
    q = "x' OR 1=1 -- 😀 son"
    r = c.post("/api/analiz", json={"sorgu": q}).json()
    assert "".join(p["metin"] for p in r["parcalar"]) == q


def test_hizli_kontrol_kaydetmez():
    assert c.post("/api/hizli-kontrol", json={"sorgu": "1; DROP TABLE x"}).json()["durum"] == "tehlikeli"
    assert c.post("/api/hizli-kontrol", json={"sorgu": "merhaba"}).json()["durum"] == "temiz"
    assert c.get("/api/gecmis").json()["toplam"] == 0


def test_gecmis_ara_filtrele_temizle():
    for q in ["' OR 1=1 --", "kitap", "defter"]:
        c.post("/api/analiz", json={"sorgu": q})
    assert len(c.get("/api/gecmis").json()["kayitlar"]) == 3
    assert [k["sorgu"] for k in c.get("/api/gecmis", params={"ara": "KİTAP".replace("İ", "i")}).json()["kayitlar"]] == ["kitap"]
    assert len(c.get("/api/gecmis", params={"sonuc": "saldiri"}).json()["kayitlar"]) == 1
    assert len(c.get("/api/gecmis", params={"sonuc": "temiz"}).json()["kayitlar"]) == 2
    assert c.get("/api/gecmis", params={"ara": "' OR '1'='1"}).json()["kayitlar"] == []
    assert c.delete("/api/gecmis").json()["silinen"] == 3
    assert c.get("/api/gecmis").json()["toplam"] == 0


@pytest.mark.parametrize("q", ["", "   ", "a" * 5001])
def test_gecersiz_girdi(q):
    assert c.post("/api/analiz", json={"sorgu": q}).status_code == 422


def test_modeller_ve_arayuz():
    r = c.get("/api/modeller").json()
    assert len(r["modeller"]) >= 3 and r["en_iyi"] in [m["ad"] for m in r["modeller"]]
    assert c.get("/").status_code == 200
