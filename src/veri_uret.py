#!/usr/bin/env python3
"""Tedarik sektörü sentetik sipariş verisi üreticisi (Görev 3 / Genişletilmiş Simülasyon).

Özellikler:
- Sabit tohum (seed) ile tam tekrarlanabilirlik.
- Dış piyasa web kaynaklarıyla (TCMB kurları, küresel emtialar, liman duyuruları) birebir eşleşen alanlar:
  * ilgili_emtia (TradingEconomics / MarketWatch emtia piyasası ile eşleşir)
  * para_birimi (TCMB gösterge kurları ile eşleşir)
  * teslimat_limani (Denizcilik GM liman duyuruları ile eşleşir)
- Dışarıdan dinamik parametre veya JSON konfigürasyon dosyası ile liste/aralık alabilme:
  * --urunler: Özel ürün adları listesi
  * --emtialar: Özel emtia listesi
  * --tedarikciler: Özel tedarikçi firmaları
  * --bolgeler: Özel teslimat bölgeleri
  * --fiyat-min / --fiyat-max: Birim fiyat sınırları
  * --tarih-baslangic / --tarih-bitis: Tarih penceresi
  * --config: Tüm bu parametreleri barındıran harici JSON yapılandırma dosyası

Kullanım:
    python src/veri_uret.py
    python src/veri_uret.py --seed 42 --satir 240
    python src/veri_uret.py --fiyat-min 20 --fiyat-max 1500 --tarih-baslangic 2026-01-01 --tarih-bitis 2026-12-31
    python src/veri_uret.py --config data/ornek_konfigurasyon.json
"""

import argparse
import csv
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

VARSAYILAN_TOHUM = 42
VARSAYILAN_SATIR = 240
VARSAYILAN_BASLANGIC = date(2026, 1, 1)
VARSAYILAN_BITIS = date(2026, 9, 30)

# Kategori -> (min_miktar, max_miktar, min_birim_fiyat, max_birim_fiyat, agirlik, ilgili_emtia, ornek_urunler)
VARSAYILAN_KATEGORI_HARITASI = {
    "Hammadde": {
        "min_m": 200, "max_m": 2000, "min_f": 15.0, "max_f": 80.0, "agirlik": 0.30,
        "emtia": "Alüminyum",
        "urunler": ["Alüminyum Külçe", "Alüminyum Rulo Sac", "Alüminyum Profil Ekstrüzyon"]
    },
    "Ambalaj": {
        "min_m": 500, "max_m": 5000, "min_f": 2.0, "max_f": 12.0, "agirlik": 0.25,
        "emtia": "Plastik / Polietilen",
        "urunler": ["Kraft Oluklu Koli", "Yüksek Yoğunluklu PE Naylon", "Streç Film Rulosu"]
    },
    "Elektronik": {
        "min_m": 20, "max_m": 300, "min_f": 150.0, "max_f": 900.0, "agirlik": 0.15,
        "emtia": "Bakır",
        "urunler": ["Bakır Bobin Teli", "Endüstriyel Röle Kartı", "Güç Kontrol Devresi"]
    },
    "Kimyasal": {
        "min_m": 50, "max_m": 800, "min_f": 40.0, "max_f": 220.0, "agirlik": 0.15,
        "emtia": "Ham Petrol / Nafta",
        "urunler": ["Endüstriyel Çözücü Solvent", "Polimerik Reçine", "Endüstriyel Yağlayıcı"]
    },
    "Yedek Parça": {
        "min_m": 10, "max_m": 200, "min_f": 60.0, "max_f": 500.0, "agirlik": 0.15,
        "emtia": "Çelik",
        "urunler": ["Paslanmaz Çelik Rulman", "Karbon Çeliği Dişli", "Hidrolik Çelik Valf"]
    },
}

# Tedarikçi: (gecikme_olasiligi, kismi_teslim_olasiligi, ortalama_teslim_gun, fiyat_carpani, para_birimi)
VARSAYILAN_TEDARIKCILER = {
    "Anadolu Tedarik A.Ş.": (0.08, 0.04, 6, 1.00, "TRY"),
    "Ege Lojistik Ltd.": (0.15, 0.06, 8, 0.95, "EUR"),
    "Marmara Endüstri": (0.10, 0.05, 7, 1.05, "USD"),
    "Akdeniz Ticaret": (0.25, 0.08, 10, 0.92, "USD"),
    "Karadeniz Hammadde": (0.20, 0.07, 9, 0.97, "TRY"),
    "Trakya Paketleme": (0.12, 0.05, 5, 1.03, "EUR"),
}

# Bölge ve ilgili Denizcilik Limanı eşleşmesi (Web Kaynağı 3 ile entegre)
BOLGE_LIMAN_HARITASI = {
    "Marmara": "Ambarlı Limanı (İstanbul)",
    "Ege": "Alsancak Limanı (İzmir)",
    "İç Anadolu": "Derince Aktarma / Kocaeli",
    "Akdeniz": "Mersin Uluslararası Limanı",
    "Karadeniz": "Samsunport Limanı",
}

AY_AGIRLIK = {1: 0.8, 2: 0.9, 3: 1.0, 4: 1.0, 5: 1.1, 6: 1.1, 7: 0.9, 8: 0.8, 9: 1.3, 10: 1.1, 11: 1.0, 12: 1.2}

# Referans TCMB Kur Çevrim Tabanı (Dış web verisi çekilmeden önceki simülasyon taban göstergesi)
SABIT_KUR_TABANI = {
    "TRY": 1.00,
    "USD": 34.50,
    "EUR": 37.80,
}

ALANLAR = [
    "siparis_id",
    "siparis_tarihi",
    "tedarikci",
    "urun_kategorisi",
    "urun_adi",
    "ilgili_emtia",
    "depo_bolgesi",
    "teslimat_limani",
    "miktar",
    "para_birimi",
    "birim_fiyat_tl",
    "toplam_tutar_tl",
    "teslim_suresi_gun",
    "teslimat_durumu",
]


def gun_havuzu(baslangic, bitis):
    """Tarih aralığındaki günleri ve talep ağırlıklarını döndürür."""
    gunler, agirliklar = [], []
    gun = baslangic
    while gun <= bitis:
        agirlik = AY_AGIRLIK.get(gun.month, 1.0)
        if gun.weekday() >= 5:  # Hafta sonu daha seyrek
            agirlik *= 0.2
        gunler.append(gun)
        agirliklar.append(agirlik)
        gun += timedelta(days=1)
    return gunler, agirliklar


def uret(
    satir_sayisi=VARSAYILAN_SATIR,
    tohum=VARSAYILAN_TOHUM,
    baslangic=VARSAYILAN_BASLANGIC,
    bitis=VARSAYILAN_BITIS,
    kategori_haritasi=None,
    tedarikciler=None,
    bolgeler=None,
    ozel_urunler=None,
    fiyat_min=None,
    fiyat_max=None,
    para_birimleri=None,
):
    rng = random.Random(tohum)
    kat_harita = kategori_haritasi or VARSAYILAN_KATEGORI_HARITASI
    ted_harita = tedarikciler or VARSAYILAN_TEDARIKCILER
    bolge_listesi = bolgeler or list(BOLGE_LIMAN_HARITASI.keys())

    gunler, agirliklar = gun_havuzu(baslangic, bitis)
    kat_adlari = list(kat_harita.keys())
    kat_agirliklar = [kat_harita[k].get("agirlik", 0.2) for k in kat_adlari]
    ted_adlari = list(ted_harita.keys())

    kayitlar = []
    for _ in range(satir_sayisi):
        tarih = rng.choices(gunler, weights=agirliklar, k=1)[0]
        tedarikci = rng.choice(ted_adlari)
        kategori = rng.choices(kat_adlari, weights=kat_agirliklar, k=1)[0]
        bolge = rng.choice(bolge_listesi)
        liman = BOLGE_LIMAN_HARITASI.get(bolge, f"{bolge} Ticaret Limanı")

        kat_bilgi = kat_harita[kategori]
        min_m = kat_bilgi.get("min_m", 100)
        max_m = kat_bilgi.get("max_m", 1000)

        # Fiyat aralığı kuralı (dışarıdan override edilebilir)
        min_f = fiyat_min if fiyat_min is not None else kat_bilgi.get("min_f", 10.0)
        max_f = fiyat_max if fiyat_max is not None else kat_bilgi.get("max_f", 100.0)
        if min_f > max_f:
            min_f, max_f = max_f, min_f

        emtia = kat_bilgi.get("emtia", "Genel Emtia")

        # Ürün adı seçimi
        if ozel_urunler:
            urun_adi = rng.choice(ozel_urunler)
        else:
            urun_havuzu = kat_bilgi.get("urunler", [f"{kategori} Standart Ürün"])
            urun_adi = rng.choice(urun_havuzu)

        ted_bilgi = ted_harita[tedarikci]
        gecikme_p = ted_bilgi[0]
        kismi_p = ted_bilgi[1]
        ort_teslim = ted_bilgi[2]
        fiyat_carpani = ted_bilgi[3]
        varsayilan_doviz = ted_bilgi[4] if len(ted_bilgi) > 4 else "TRY"

        if para_birimleri:
            doviz = rng.choice(para_birimleri)
        else:
            doviz = varsayilan_doviz

        miktar = rng.randint(min_m, max_m)
        baz_fiyat = rng.uniform(min_f, max_f) * fiyat_carpani
        birim_fiyat_tl = round(baz_fiyat, 2)
        toplam_tutar_tl = round(miktar * birim_fiyat_tl, 2)

        teslim = max(2, round(rng.gauss(ort_teslim, 1.5)))
        r = rng.random()
        if r < gecikme_p:
            durum = "Gecikmiş"
            teslim += rng.randint(3, 8)
        elif r < gecikme_p + kismi_p:
            durum = "Kısmi Teslim"
        else:
            durum = "Zamanında"

        kayitlar.append({
            "siparis_tarihi": tarih.isoformat(),
            "tedarikci": tedarikci,
            "urun_kategorisi": kategori,
            "urun_adi": urun_adi,
            "ilgili_emtia": emtia,
            "depo_bolgesi": bolge,
            "teslimat_limani": liman,
            "miktar": miktar,
            "para_birimi": doviz,
            "birim_fiyat_tl": f"{birim_fiyat_tl:.2f}",
            "toplam_tutar_tl": f"{toplam_tutar_tl:.2f}",
            "teslim_suresi_gun": teslim,
            "teslimat_durumu": durum,
        })

    # Tarihe göre sırala ve deterministik ID ver
    kayitlar.sort(key=lambda k: k["siparis_tarihi"])
    for sira, kayit in enumerate(kayitlar, start=1):
        kayit["siparis_id"] = f"SIP-{sira:04d}"

    return kayitlar


def main():
    parser = argparse.ArgumentParser(description="Tedarik Sektörü Genişletilmiş Sentetik Veri Simülasyonu")
    parser.add_argument("--seed", type=int, default=VARSAYILAN_TOHUM, help="Rastgelelik tohumu (varsayılan: 42)")
    parser.add_argument("--satir", type=int, default=VARSAYILAN_SATIR, help="Üretilecek satır sayısı (varsayılan: 240)")
    parser.add_argument("--cikti", default=None, help="Çıktı CSV dosya yolu (varsayılan: data/tedarik_siparisleri.csv)")
    parser.add_argument("--tarih-baslangic", default="2026-01-01", help="Başlangıç tarihi (YYYY-MM-DD)")
    parser.add_argument("--tarih-bitis", default="2026-09-30", help="Bitiş tarihi (YYYY-MM-DD)")
    parser.add_argument("--urunler", default=None, help="Virgülle ayrılmış özel ürün adları listesi")
    parser.add_argument("--tedarikciler", default=None, help="Virgülle ayrılmış özel tedarikçi adları")
    parser.add_argument("--bolgeler", default=None, help="Virgülle ayrılmış depo/liman bölgeleri")
    parser.add_argument("--para-birimleri", default=None, help="Virgülle ayrılmış para birimleri (TRY,USD,EUR)")
    parser.add_argument("--fiyat-min", type=float, default=None, help="Birim fiyat için alt sınır (TL)")
    parser.add_argument("--fiyat-max", type=float, default=None, help="Birim fiyat için üst sınır (TL)")
    parser.add_argument("--config", default=None, help="Dışarıdan yüklenecek JSON yapılandırma dosyası yolu")

    args = parser.parse_args()

    # Dış konfigürasyon dosyası varsa oku
    cfg = {}
    if args.config:
        cfg_path = Path(args.config)
        if cfg_path.exists():
            with open(cfg_path, encoding="utf-8") as cf:
                cfg = json.load(cf)
            print(f"[Yapılandırma] {cfg_path} dosyasından harici ayarlar yüklendi.")
        else:
            print(f"[Uyarı] Belirtilen yapılandırma dosyası bulunamadı: {cfg_path}")

    # Parametre öncelik sıralaması: CLI argümanı > JSON config > Varsayılan
    seed = args.seed if args.seed != VARSAYILAN_TOHUM or "seed" not in cfg else cfg["seed"]
    satir = args.satir if args.satir != VARSAYILAN_SATIR or "satir" not in cfg else cfg["satir"]

    t_basla_str = args.tarih_baslangic if args.tarih_baslangic != "2026-01-01" or "tarih_baslangic" not in cfg else cfg["tarih_baslangic"]
    t_bitis_str = args.tarih_bitis if args.tarih_bitis != "2026-09-30" or "tarih_bitis" not in cfg else cfg["tarih_bitis"]
    baslangic = date.fromisoformat(t_basla_str)
    bitis = date.fromisoformat(t_bitis_str)

    ozel_urunler = [u.strip() for u in args.urunler.split(",")] if args.urunler else cfg.get("urunler")
    ozel_bolgeler = [b.strip() for b in args.bolgeler.split(",")] if args.bolgeler else cfg.get("bolgeler")
    ozel_para = [p.strip() for p in args.para_birimleri.split(",")] if args.para_birimleri else cfg.get("para_birimleri")

    fiyat_min = args.fiyat_min if args.fiyat_min is not None else cfg.get("fiyat_min")
    fiyat_max = args.fiyat_max if args.fiyat_max is not None else cfg.get("fiyat_max")

    tedarikciler = None
    if args.tedarikciler:
        adlar = [t.strip() for t in args.tedarikciler.split(",")]
        tedarikciler = {ad: (0.12, 0.05, 7, 1.00, "TRY") for ad in adlar}
    elif "tedarikciler" in cfg:
        if isinstance(cfg["tedarikciler"], list):
            tedarikciler = {ad: (0.12, 0.05, 7, 1.00, "TRY") for ad in cfg["tedarikciler"]}
        elif isinstance(cfg["tedarikciler"], dict):
            tedarikciler = cfg["tedarikciler"]

    kayitlar = uret(
        satir_sayisi=satir,
        tohum=seed,
        baslangic=baslangic,
        bitis=bitis,
        bolgeler=ozel_bolgeler,
        ozel_urunler=ozel_urunler,
        fiyat_min=fiyat_min,
        fiyat_max=fiyat_max,
        tedarikciler=tedarikciler,
        para_birimleri=ozel_para,
    )

    if args.cikti == "-":
        yazar = csv.DictWriter(sys.stdout, fieldnames=ALANLAR, lineterminator="\n")
        yazar.writeheader()
        yazar.writerows(kayitlar)
        return

    kok = Path(__file__).resolve().parent.parent
    cikti = Path(args.cikti) if args.cikti else kok / "data" / "tedarik_siparisleri.csv"
    cikti.parent.mkdir(parents=True, exist_ok=True)

    with open(cikti, "w", newline="", encoding="utf-8") as f:
        yazar = csv.DictWriter(f, fieldnames=ALANLAR, lineterminator="\n")
        yazar.writeheader()
        yazar.writerows(kayitlar)

    print(f"[Başarılı] {len(kayitlar)} satır üretildi -> {cikti} (seed={seed})")


if __name__ == "__main__":
    main()
