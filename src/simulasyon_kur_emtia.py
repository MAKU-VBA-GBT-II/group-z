import csv
import json
import os
from datetime import datetime
import xml.etree.ElementTree as ET
import urllib.request
import matplotlib.pyplot as plt

# Dinamik dizin yönetimi (Scriptin bulunduğu dizine göre data ve visuals klasörlerini ayarlar)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
VISUALS_DIR = os.path.join(BASE_DIR, "visuals")

def tcmb_kur_cek():
    url = "https://www.tcmb.gov.tr/kurlar/today.xml"
    fallback_url = "https://open.er-api.com/v6/latest/USD"
    kurlar = {}
    
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=15) as response:
            xml_data = response.read()
        root = ET.fromstring(xml_data)
        for currency in root.findall('Currency'):
            code = currency.get('CurrencyCode')
            if code in ["USD", "EUR"]:
                forex_selling = currency.find('ForexSelling')
                if forex_selling is not None and forex_selling.text:
                    kurlar[code] = float(forex_selling.text.replace(',', '.'))
        if "USD" in kurlar and "EUR" in kurlar:
            print("Kurlar TCMB üzerinden başarıyla çekildi.")
            return kurlar["USD"], kurlar["EUR"]
    except Exception as e:
        print(f"TCMB'den kur çekilemedi (SSL/Timeout): {e}. Yedek API'ye geçiliyor...")

    try:
        req = urllib.request.Request(fallback_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=15) as response:
            data = json.loads(response.read().decode())
            if data.get("result") == "success":
                usd_try = float(data["rates"]["TRY"])
                eur_usd = float(data["rates"]["EUR"])
                kurlar["USD"] = usd_try
                kurlar["EUR"] = round(usd_try / eur_usd, 4)
                print("Kurlar yedek API (open.er-api.com) üzerinden çekildi.")
                return kurlar["USD"], kurlar["EUR"]
    except Exception as e:
        raise RuntimeError(f"Kur verisi TCMB ve yedek API'den alinamadi: {e}") from e

    if "USD" not in kurlar or "EUR" not in kurlar:
        raise RuntimeError("Kur verisi eksik veya alinamadi.")
    return kurlar["USD"], kurlar["EUR"]

def emtia_fiyatlari_al():
    return {
        "Petrol": 75.0,
        "Çelik": 600.0,
        "Bakır": 9000.0,
        "Buğday": 220.0
    }

def tedarik_planini_hesapla(csv_yol=None, sok_yuzde_listesi=[0, 10, 25, 50]):
    if csv_yol is None:
        csv_yol = os.path.join(DATA_DIR, "tedarik_siparisleri.csv")
    
    siparisler = []
    baz_maliyet = 0.0
    try:
        with open(csv_yol, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                tutar = float(row["toplam_tutar_tl"])
                baz_maliyet += tutar
                siparisler.append(row)
    except Exception as e:
        print(f"CSV okuma hatası ({csv_yol}): {e}")
        baz_maliyet = 1000000.0

    usd_ref, eur_ref = tcmb_kur_cek()
    emtia_ref = emtia_fiyatlari_al()

    doviz_maruziyet_orani = 0.35

    senaryolar = []
    for sok in sok_yuzde_listesi:
        faktor = 1.0 + (doviz_maruziyet_orani * (sok / 100.0))
        uyarlanmis_maliyet = baz_maliyet * faktor

        senaryo = {
            "sok_orani_yuzde": float(sok),
            "kur_usd_try": round(usd_ref * (1.0 + sok / 100.0), 4),
            "kur_eur_try": round(eur_ref * (1.0 + sok / 100.0), 4),
            "emtia_fiyatlari": {k: round(v * (1.0 + sok / 100.0), 2) for k, v in emtia_ref.items()},
            "toplam_baz_maliyet_tl": round(baz_maliyet, 2),
            "toplam_uyarlanmis_maliyet_tl": round(uyarlanmis_maliyet, 2),
            "fark_tl": round(uyarlanmis_maliyet - baz_maliyet, 2)
        }
        senaryolar.append(senaryo)

    return {
        "referans_kur_usd_try": usd_ref,
        "referans_kur_eur_try": eur_ref,
        "doviz_maruziyet_orani": doviz_maruziyet_orani,
        "senaryolar": senaryolar
    }

def grafik_uret(sonuclar):
    os.makedirs(VISUALS_DIR, exist_ok=True)
    
    soklar = [s["sok_orani_yuzde"] for s in sonuclar["senaryolar"]]
    maliyetler = [s["toplam_uyarlanmis_maliyet_tl"] / 1_000_000.0 for s in sonuclar["senaryolar"]]

    plt.figure(figsize=(8, 5))
    plt.plot(soklar, maliyetler, marker='o', linestyle='-', color='#1f77b4', linewidth=2, markersize=8)
    plt.title("Kur ve Emtia Şok Simülasyonu - Toplam Maliyet Analizi", fontsize=12, fontweight='bold')
    plt.xlabel("Şok Oranı (%)", fontsize=10)
    plt.ylabel("Toplam Uyarlanmış Maliyet (Milyon TL)", fontsize=10)
    plt.grid(True, linestyle='--', alpha=0.6)
    plt.xticks(soklar, [f"%{int(s)}" for s in soklar])
    
    for i, txt in enumerate(maliyetler):
        plt.annotate(f"{txt:.3f}M TL", (soklar[i], maliyetler[i]), textcoords="offset points", xytext=(0,10), ha='center', fontsize=9)

    plt.tight_layout()
    plt.savefig(os.path.join(VISUALS_DIR, "kur_emtia_sok_simulasyonu.png"), dpi=300)
    plt.close()

def main():
    sim_veri = tedarik_planini_hesapla()
    
    zarf = {
        "mesaj_id": f"msg-sim-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "gonderen": "ajan2",
        "alici": "ajan3",
        "asama": "isleme",
        "zaman": datetime.now().astimezone().isoformat(),
        "kaynak": "data/tedarik_siparisleri.csv",
        "durum": "kabul",
        "icerik": {
            "ozet": {
                "aciklama": "Kur ve Emtia Şok Simülasyonu (%0, +%10, +%25, +%50)",
                "referans_kur_usd_try": sim_veri["referans_kur_usd_try"],
                "referans_kur_eur_try": sim_veri["referans_kur_eur_try"],
                "doviz_maruziyet_orani": sim_veri["doviz_maruziyet_orani"]
            },
            "cekirdek": sim_veri["senaryolar"]
        }
    }

    os.makedirs(DATA_DIR, exist_ok=True)
    with open(os.path.join(DATA_DIR, "simulasyon_sonuc.json"), "w", encoding="utf-8") as f:
        json.dump(zarf, f, ensure_ascii=False, indent=2)

    grafik_uret(sim_veri)

    print("\n--- KUR VE EMTİA ŞOK SİMÜLASYONU ÖZET TABLOSU ---")
    print(f"{'Şok Oranı':<12} | {'USD/TRY':<10} | {'EUR/TRY':<10} | {'Uyarlanmış Maliyet (TL)':<25} | {'Fark (TL)':<15}")
    print("-" * 85)
    for s in sim_veri["senaryolar"]:
        print(f"%{int(s['sok_orani_yuzde']):<10} | {s['kur_usd_try']:<10.2f} | {s['kur_eur_try']:<10.2f} | {s['toplam_uyarlanmis_maliyet_tl']:<25,.2f} | {s['fark_tl']:<15,.2f}")
    print("-" * 85)
    print(f"Çıktılar kaydedildi: {os.path.join(DATA_DIR, 'simulasyon_sonuc.json')} ve {os.path.join(VISUALS_DIR, 'kur_emtia_sok_simulasyonu.png')}")

if __name__ == "__main__":
    main()
