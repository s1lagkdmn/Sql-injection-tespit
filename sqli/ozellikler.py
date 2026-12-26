"""Ham sorgu metnini makine öğrenmesine uygun hale getiren dönüşümler."""
import re

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

from sqli.kurallar import KURALLAR, coz

_YORUM = re.compile(r"/\*.*?\*/", re.S)
_ISARET_BOSLUK = re.compile(r"\s*([^\w\s])\s*")
_BOSLUK = re.compile(r"\s+")
_SAYI = re.compile(r"\d+")
_DIZGE = re.compile(r"'[^']*'|\"[^\"]*\"")
_ANAHTAR = re.compile(r"\b(?:select|union|insert|update|delete|drop|from|where|having|order by|group by|exec|and|or)\b")


def normallestir(metin: str) -> str:
    """Küçük harf + URL çözme + işaret çevresindeki boşlukları silme.

    Veri setindeki saldırılarda işaretlerin çevresine fazladan boşluk eklenmiştir;
    bu adım, modelin saldırıyı değil biçimi öğrenmesini engeller.
    """
    m = _YORUM.sub(" /**/ ", coz(str(metin)).lower())
    return _BOSLUK.sub(" ", _ISARET_BOSLUK.sub(r"\1", m)).strip()


def model_metni(metin: str) -> str:
    """TF-IDF girdisi: rastgele sayılar ezberlenmesin diye rakam dizileri 0 yapılır."""
    return _SAYI.sub("0", normallestir(metin))


def sablon(metin: str) -> str:
    """Aynı kalıptan türeyen örnekleri gruplamak için: sayı ve dizgeler maskelenir."""
    return _DIZGE.sub("'s'", model_metni(metin))


class ElleOzellikler(BaseEstimator, TransformerMixin):
    """Güvenlik bilgisine dayanan yapısal özellikler (0-1 aralığına yakın ölçekli)."""

    ADLAR = ["tek_tirnak", "tek_tirnak_eksik", "cift_tirnak_eksik", "parantez_dengesiz", "noktali_virgul",
             "ozel_karakter_orani", "rakam_orani", "anahtar_kelime"] + [f"kural_{k[0]}" for k in KURALLAR]

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        return np.array([self._cikar(x) for x in X], dtype=float)

    def get_feature_names_out(self, girdi=None):
        return np.array(self.ADLAR)

    @staticmethod
    def _cikar(ham):
        m = normallestir(ham)
        n = max(len(m), 1)
        return [
            min(m.count("'"), 5) / 5, m.count("'") % 2, m.count('"') % 2,
            float(m.count("(") != m.count(")")), min(m.count(";"), 3) / 3,
            sum(not c.isalnum() and not c.isspace() for c in m) / n,
            sum(c.isdigit() for c in m) / n,
            min(len(_ANAHTAR.findall(m)), 6) / 6,
        ] + [float(bool(k[4].search(m))) for k in KURALLAR]
