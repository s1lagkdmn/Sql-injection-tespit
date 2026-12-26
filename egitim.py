"""Veriyi temizler, dört algoritmayı karşılaştırır, en iyisini kaydeder.

Kullanım: python egitim.py
"""
import json
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from sqli.ozellikler import ElleOzellikler, model_metni, normallestir, sablon

KOK = Path(__file__).parent
VERI = KOK / "data" / "Modified_SQL_Dataset.csv"
MODEL_YOLU = KOK / "models" / "en_iyi_model.joblib"
METRIK_YOLU = KOK / "models" / "metrikler.json"
TOHUM = 42


def veriyi_hazirla():
    """Temiz veri ile her adımda kaç satır kaldığını döndürür."""
    df = pd.read_csv(VERI).dropna()
    adimlar = [("Ham veri", len(df))]
    df["norm"] = df["Query"].map(normallestir)
    df = df[df["norm"] != ""]
    df = df[df.groupby("norm")["Label"].transform("nunique") == 1]
    adimlar.append(("Çelişkili etiketliler çıkarıldı", len(df)))
    df = df.drop_duplicates("norm")
    adimlar.append(("Normalleştirme sonrası tekrarlar çıkarıldı", len(df)))
    # 'insert', 'like', 's' gibi tek başına zararsız kelimeler saldırı etiketli: etiket gürültüsü
    gurultu = (df["Label"] == 1) & (df["norm"].str.fullmatch(r"\w+") | (df["norm"] == "#name?"))
    df = df[~gurultu]
    adimlar.append(("Tek kelimelik hatalı saldırı etiketleri çıkarıldı", len(df)))
    df["grup"] = df["Query"].map(sablon)
    return df.reset_index(drop=True), adimlar


def boru_hatti(siniflandirici):
    return Pipeline([
        ("ozellik", FeatureUnion([
            ("tfidf", TfidfVectorizer(preprocessor=model_metni, analyzer="char", ngram_range=(1, 3),
                                      min_df=5, max_features=8000, sublinear_tf=True)),
            ("elle", ElleOzellikler()),
        ])),
        ("model", siniflandirici),
    ])


def adaylar():
    return {
        "Naive Bayes": MultinomialNB(alpha=0.1),
        "Lojistik Regresyon": LogisticRegression(alpha=0.1, max_iter=2000, class_weight="balanced"),
        "Doğrusal SVM": CalibratedClassifierCV(LinearSVC(C=1, class_weight="balanced"), cv=3),
        "Random Forest": RandomForestClassifier(n_estimators=150, min_samples_leaf=2, class_weight="balanced",
                                                random_state=TOHUM, n_jobs=1),
    }


def olc(y, p):
    t = (p >= 0.5).astype(int)
    return {"dogruluk": accuracy_score(y, t), "kesinlik": precision_score(y, t), "duyarlilik": recall_score(y, t),
            "f1": f1_score(y, t), "roc_auc": roc_auc_score(y, p), "pr_auc": average_precision_score(y, p)}


def _egit_olc(ad, X, y, egitim, test):
    m = boru_hatti(adaylar()[ad]).fit(X[egitim], y[egitim])
    return ad, olc(y[test], m.predict_proba(X[test])[:, 1]), m


def main():
    bas = time.time()
    df, adimlar = veriyi_hazirla()
    X, y, g = df["Query"].to_numpy(dtype=object), df["Label"].to_numpy(), df["grup"].to_numpy()

    # Aynı şablondan türeyen örnekler eğitim ve teste birlikte düşmez.
    egitim, test = next(StratifiedGroupKFold(5, shuffle=True, random_state=TOHUM).split(X, y, g))
    kat = [(egitim[a], egitim[b]) for a, b in
           StratifiedGroupKFold(3, shuffle=True, random_state=TOHUM).split(X[egitim], y[egitim], g[egitim])]

    isler = [(ad, a, b, "cv") for ad in adaylar() for a, b in kat] + [(ad, egitim, test, "test") for ad in adaylar()]
    sonuc = Parallel(n_jobs=4)(delayed(_egit_olc)(ad, X, y, a, b) for ad, a, b, _ in isler)

    modeller, egitilmis = [], {}
    for ad in adaylar():
        cv = [r[1] for r, i in zip(sonuc, isler) if r[0] == ad and i[3] == "cv"]
        _, metrik, m = next(r for r, i in zip(sonuc, isler) if r[0] == ad and i[3] == "test")
        egitilmis[ad] = m
        m.predict_proba(X[test][:1])
        t = time.perf_counter()
        for q in X[test][:50]:
            m.predict_proba([q])
        gecikme = (time.perf_counter() - t) / 50 * 1000
        k = confusion_matrix(y[test], (m.predict_proba(X[test])[:, 1] >= 0.5).astype(int)).ravel()
        modeller.append({"ad": ad, **{a: round(float(v), 5) for a, v in metrik.items()},
                         "cv_f1": round(float(np.mean([c["f1"] for c in cv])), 5),
                         "cv_f1_std": round(float(np.std([c["f1"] for c in cv])), 5),
                         "cv_duyarlilik": round(float(np.mean([c["duyarlilik"] for c in cv])), 5),
                         "gecikme_ms": round(gecikme, 2),
                         "karisiklik": dict(zip(["tn", "fp", "fn", "tp"], map(int, k)))})

    # Seçim test setine bakmadan, yalnızca çapraz doğrulama F1 ortalamasına göre yapılır.
    sirali = sorted(modeller, key=lambda m: -m["cv_f1"])
    en_iyi, ikinci = sirali[0], sirali[1]

    def tr(x, b=2):
        return f"{x:.{b}f}".replace(".", ",")

    neden = (f"{en_iyi['ad']}, eğitim verisindeki 3 katlı çapraz doğrulamada en yüksek ortalama F1 değerini aldı "
             f"(%{tr(en_iyi['cv_f1'] * 100)}; ikinci sıradaki {ikinci['ad']}: %{tr(ikinci['cv_f1'] * 100)}). "
             f"F1, kaçırılan saldırıları ve yanlış alarmları birlikte cezalandırdığı için ana ölçüt seçildi. "
             f"Ayrılan test setinde {en_iyi['karisiklik']['fn']} saldırıyı kaçırdı ve "
             f"{en_iyi['karisiklik']['fp']} yanlış alarm verdi.")
    test_birinci = max(modeller, key=lambda m: m["f1"])
    if test_birinci is not en_iyi:
        neden += (f" {test_birinci['ad']} test setinde biraz daha yüksek F1 aldı (%{tr(test_birinci['f1'] * 100)}); "
                  f"ancak test sonucu seçimde kullanılmaz, yoksa test seti tarafsızlığını yitirir. "
                  f"{en_iyi['ad']} sorgu başına {tr(en_iyi['gecikme_ms'], 1)} ms, "
                  f"{test_birinci['ad']} {tr(test_birinci['gecikme_ms'], 1)} ms sürüyor.")
    cikti = {"egitim_tarihi": datetime.now().isoformat(timespec="seconds"), "en_iyi": en_iyi["ad"], "neden": neden,
             "veri": {"adimlar": adimlar, "egitim": len(egitim), "test": len(test),
                      "test_saldiri": int(y[test].sum()), "grup": int(df["grup"].nunique())}, "modeller": modeller}
    MODEL_YOLU.parent.mkdir(exist_ok=True)
    joblib.dump(egitilmis[en_iyi["ad"]], MODEL_YOLU, compress=3)
    METRIK_YOLU.write_text(json.dumps(cikti, ensure_ascii=False, indent=2), encoding="utf-8")
    print(pd.DataFrame(modeller).drop(columns="karisiklik").to_string(index=False))
    print(neden, f"\nSüre: {time.time() - bas:.0f} sn")
    return cikti, egitilmis, (X, y, egitim, test)


if __name__ == "__main__":
    main()
