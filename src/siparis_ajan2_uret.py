#!/usr/bin/env python3
"""data/tedarik_siparisleri.csv dosyasından Ajan 2 sipariş CSV'sini üretir.

Emtia ve liman adları Ajan 1 çıktısındaki adlarla birebir aynıdır. Kategori -> emtia,
bölge -> liman ve para birimi ataması sentetik veri için yapılmış varsayımlardır.
"""

from pathlib import Path

import pandas as pd

EMTIA_ESLEME = {
    "Yedek Parça": "Alüminyum",
    "Elektronik": "Bakır",
    "Hammadde": "Çelik",
    "Ambalaj": "Plastik / Polietilen",
    "Kimyasal": "Ham Petrol / Nafta",
}
LIMAN_ESLEME = {
    "Marmara": "Ambarlı Limanı (İstanbul)",
    "Ege": "Alsancak Limanı (İzmir)",
    "Akdeniz": "Mersin Uluslararası Limanı",
    "Karadeniz": "Samsunport Limanı",
    "İç Anadolu": "Derince Aktarma / Kocaeli",
}
PARA_BIRIMLERI = ("TRY", "USD", "EUR")


def uret(kaynak: Path, hedef: Path) -> pd.DataFrame:
    df = pd.read_csv(kaynak, encoding="utf-8")
    df["ilgili_emtia"] = df["urun_kategorisi"].map(EMTIA_ESLEME)
    df["teslimat_limani"] = df["depo_bolgesi"].map(LIMAN_ESLEME)
    df["para_birimi"] = [PARA_BIRIMLERI[i % len(PARA_BIRIMLERI)] for i in range(len(df))]
    if df[["ilgili_emtia", "teslimat_limani"]].isna().any().any():
        raise ValueError("Eşlemesi olmayan urun_kategorisi veya depo_bolgesi değeri var.")
    df.to_csv(hedef, index=False, encoding="utf-8", lineterminator="\n")
    return df


if __name__ == "__main__":
    veri = Path(__file__).resolve().parent.parent / "data"
    sonuc = uret(veri / "tedarik_siparisleri.csv", veri / "siparisler_ajan2.csv")
    print(f"{len(sonuc)} satır yazıldı: {veri / 'siparisler_ajan2.csv'}")
