"""Kamuya açık SQLi veri setini data/ klasörüne indirir."""
from pathlib import Path
from urllib.request import urlopen

ADRES = "https://huggingface.co/datasets/zrmarine/sql_injection/resolve/main/Modified_SQL_Dataset.csv"
HEDEF = Path(__file__).parent / "data" / "Modified_SQL_Dataset.csv"

if __name__ == "__main__":
    if HEDEF.exists():
        print("Veri seti zaten var:", HEDEF)
    else:
        HEDEF.parent.mkdir(exist_ok=True)
        with urlopen(ADRES, timeout=60) as yanit:
            HEDEF.write_bytes(yanit.read())
        print("İndirildi:", HEDEF)
