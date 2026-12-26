"""Elle yazılmış 40 örnekte dört modeli ve kural kontrolünü dener.

Bu örnekler eğitimde kullanılmaz; veri seti dışındaki davranışı gösterir.
"""
import json
from pathlib import Path

import pandas as pd

import egitim
from sqli.kurallar import hizli_kontrol


def degerlendir(modeller):
    z = pd.read_csv(Path(__file__).parent / "data" / "zor_ornekler.csv")
    z["Hızlı kontrol (kural)"] = [int(hizli_kontrol(q)["durum"] == "tehlikeli") for q in z["Query"]]
    for ad, m in modeller.items():
        z[ad] = m.predict_proba(z["Query"].to_numpy(dtype=object))[:, 1].round(3)
    ozet = []
    for ad in ["Hızlı kontrol (kural)", *modeller]:
        t = (z[ad] >= 0.5).astype(int)
        ozet.append({"ad": ad, "dogru": int((t == z["Label"]).sum()), "toplam": len(z),
                     "yanlis_alarm": int(((t == 1) & (z["Label"] == 0)).sum()),
                     "kacirilan": int(((t == 0) & (z["Label"] == 1)).sum())})
    return z, ozet


def calistir():
    """Eğitimi yapar, zor test özetini metrik dosyasına ekler."""
    cikti, modeller, bolum = egitim.main()
    z, ozet = degerlendir(modeller)
    cikti["zor_test"] = ozet
    egitim.METRIK_YOLU.write_text(json.dumps(cikti, ensure_ascii=False, indent=2), encoding="utf-8")
    return cikti, modeller, bolum, z


if __name__ == "__main__":
    cikti, _, _, z = calistir()
    pd.set_option("display.width", 250)
    print(z.to_string(index=False))
    print(pd.DataFrame(cikti["zor_test"]).to_string(index=False))
