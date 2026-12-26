# Makine Öğrenmesiyle SQL Injection Tespiti

Bir metnin SQL Injection içerip içermediğini tahmin eden makine öğrenmesi modeli, FastAPI servisi ve dört ekranlı web arayüzü.

## Ekranlar

Dört ekran tek sayfada (`frontend/index.html`) çalışır; üst menüden geçiş yapılır.

| Girdi Analizi | Analiz Sonucu |
|---|---|
| ![Girdi Analizi](reports/ekranlar/1_girdi.png) | ![Analiz Sonucu](reports/ekranlar/2_sonuc.png) |

| Model Performansı | Analiz Geçmişi |
|---|---|
| ![Model Performansı](reports/ekranlar/3_modeller.png) | ![Analiz Geçmişi](reports/ekranlar/4_gecmis.png) |

## Kurulum ve çalıştırma

Gereken: Python 3.13.

**Windows, kısa yol:** `baslat.bat` dosyasına çift tıklayın. Paketleri kurar, servisi başlatır ve http://localhost:8000 adresini açar.

**Elle kurulum:** Projeyi kısa bir yola koyun (ör. `C:\projeler\sqli-tespit`); çok uzun yollarda Windows paket kurulumunu engelleyebilir.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn backend.app:app --port 8000
```

Eğitilmiş model depoda olduğu için uygulama hemen çalışır.

## Modeli yeniden eğitme

```powershell
.venv\Scripts\python veri_indir.py
.venv\Scripts\python zor_test.py
```

`zor_test.py` dört modeli eğitir, en iyisini `models/` klasörüne kaydeder ve elle yazılmış 40 örnekte dener. Testler: `.venv\Scripts\python -m pytest tests`

## Klasörler

| Yol | İçerik |
|---|---|
| `notebooks/` | Veri analizi ve model geliştirme |
| `sqli/` | Metin dönüşümleri ve kural tabanlı kontrol |
| `egitim.py`, `zor_test.py` | Eğitim ve veri seti dışı deneme |
| `backend/`, `frontend/` | Servis ve web arayüzü |
| `reports/` | PDF rapor, grafikler, ekran görüntüleri |

## API

| Uç nokta | Görev |
|---|---|
| `POST /api/analiz` | Tam analiz: saldırı var/yok, güven, tehlike seviyesi, şüpheli unsurlar |
| `POST /api/hizli-kontrol` | Yazarken kullanılan hafif kontrol; model çalışmaz, kayıt tutulmaz |
| `GET /api/gecmis?ara=&sonuc=` | Geçmişi listeler (`hepsi`, `saldiri`, `temiz`) |
| `DELETE /api/gecmis` | Geçmişi temizler |
| `GET /api/modeller` | Tüm modellerin ölçütleri |

Etkileşimli belge: http://localhost:8000/docs

## Veri seti

[zrmarine/sql_injection](https://huggingface.co/datasets/zrmarine/sql_injection), `Modified_SQL_Dataset.csv`. Sayfasında lisans belirtilmediği için dosya depoya eklenmedi; `veri_indir.py` indirir.

## Sınırlar

Bu bir eğitim projesidir. Gerçek uygulamalarda asıl korunma parametreli sorgulardır; bu model onun yerine geçmez.
