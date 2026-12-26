"""Kural tabanlı şüpheli unsur tespiti: anlık ön kontrol ve sonuç açıklamaları için."""
import re
from urllib.parse import unquote

# (kod, başlık, açıklama, önem 1-4, desen)
_TANIMLAR = [
    ("yikici", "Yıkıcı veya yığılmış komut", "Noktalı virgülden sonra ikinci bir komut çalıştırmayı deniyor.", 4,
     r";\s*(?:drop|delete|truncate|alter|insert|update|create|exec(?:ute)?|shutdown|declare)\b[^;]*"),
    ("sistem", "Sistem komutu / dosya erişimi", "Sunucuda komut çalıştırma veya dosya okuma-yazma işlevi içeriyor.", 4,
     r"\bxp_\w+|\bload_file\s*\(|\binto\s+(?:out|dump)file\b"),
    ("union", "UNION tabanlı veri çekme", "Başka tablolardan veri çekmek için ikinci bir SELECT ekliyor.", 3,
     r"\bunion(?:\s|/\*.*?\*/|\()+(?:all\s+|distinct\s+)?\(*\s*select\b"),
    ("zaman", "Zaman tabanlı kör enjeksiyon", "Yanıtı geciktirerek veritabanından bilgi sızdırmayı deniyor.", 3,
     r"\b(?:pg_sleep|sleep|benchmark)\s*\(|\bwaitfor\s+delay\b|\bdbms_(?:pipe\.receive_message|lock\.sleep)\b"),
    ("hata", "Hata tabanlı enjeksiyon", "Hata mesajı üzerinden veri sızdıran bir fonksiyon kullanıyor.", 3,
     r"\b(?:extractvalue|updatexml)\s*\(|\butl_inaddr\.\w+|\bctxsys\.\w+(?:\.\w+)?|\bprocedure\s+analyse\b"),
    ("sema", "Veritabanı şeması keşfi", "Tablo, kullanıcı veya sürüm bilgisi içeren sistem nesnelerine erişiyor.", 3,
     r"\binformation_schema\b|\bsys(?:objects|columns|users|\.\w+)\b|\ball_(?:tables|users)\b|\bmysql\.\w+|@@\w+"),
    ("totoloji", "Her zaman doğru koşul", "OR/AND ile sabit bir karşılaştırma ekleyerek koşulu etkisiz kılıyor.", 3,
     r"\b(?:or|and|having|where)\b[\s(]*(['\"]?)([\w%]+)\1\s*(?:=|like)\s*(['\"]?)\2(?![\w.])\3?|(?:\|\||&&)\s*(\d+)\s*=\s*\4\b"),
    ("tirnak", "Tırnak ile metinden çıkma", "Tırnağı kapatıp ardından SQL ifadesi ekliyor.", 2,
     r"['\"]\s*\)*\s*(?:or|and|union|having|order\s+by|group\s+by|where|like|rlike|;|\|\||--|#)(?!\w)"),
    ("yorum", "SQL yorum işareti", "Sorgunun geri kalanını devre dışı bırakmak için kullanılabilir.", 2,
     r"--(?=\s|$|['\"])|(?<=['\"\d)\s])#(?=\s|$)|/\*.*?(?:\*/|$)"),
    ("kodlama", "Karakter gizleme", "İçeriği hex veya CHR() ile gizliyor.", 2,
     r"\b0x[0-9a-f]{4,}|\bcha?r\s*\(\s*\d+[\s,\d]*\)"),
]
KURALLAR = [(k, b, a, o, re.compile(d, re.I | re.S)) for k, b, a, o, d in _TANIMLAR]
SEVIYELER = {0: "Yok", 1: "Düşük", 2: "Orta", 3: "Yüksek", 4: "Kritik"}


def coz(metin: str) -> str:
    """URL kodlamasını (en fazla iki kat) çözer: %27 -> '"""
    for _ in range(2):
        yeni = unquote(metin)
        if yeni == metin:
            break
        metin = yeni
    return metin


def unsurlari_bul(metin: str) -> list[dict]:
    """Çözülmüş metinde kurallara uyan parçaları konumlarıyla döndürür."""
    bulgular = []
    for kod, baslik, aciklama, onem, desen in KURALLAR:
        for m in desen.finditer(metin):
            if m.group().strip():
                bulgular.append({"kod": kod, "baslik": baslik, "aciklama": aciklama, "onem": onem,
                                 "parca": m.group().strip(), "bas": m.start(), "son": m.end()})
    return sorted(bulgular, key=lambda b: (b["bas"], -b["onem"]))


def hizli_kontrol(sorgu: str) -> dict:
    """Modeli çalıştırmayan, yalnızca düzenli ifadelere dayanan hafif kontrol."""
    bulgular = unsurlari_bul(coz(sorgu))
    en_yuksek = max((b["onem"] for b in bulgular), default=0)
    farkli = len({b["kod"] for b in bulgular})
    puan = min(100, en_yuksek * 22 + max(0, farkli - 1) * 10)
    durum = "tehlikeli" if en_yuksek >= 3 or farkli >= 2 else "supheli" if bulgular else "temiz"
    return {"durum": durum, "puan": puan, "ipuclari": list(dict.fromkeys(b["baslik"] for b in bulgular))}


def parcala(metin: str, bulgular: list[dict]) -> list[dict]:
    """Metni arayüzde vurgulanacak {metin, supheli} parçalarına böler."""
    isaret = [False] * len(metin)
    for b in bulgular:
        isaret[b["bas"]:b["son"]] = [True] * (b["son"] - b["bas"])
    parcalar = []
    for harf, s in zip(metin, isaret):
        if parcalar and parcalar[-1]["supheli"] == s:
            parcalar[-1]["metin"] += harf
        else:
            parcalar.append({"metin": harf, "supheli": s})
    return parcalar
