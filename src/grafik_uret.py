import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import os

# Ensure visuals directory exists
os.makedirs('visuals', exist_ok=True)

# Gerçek CSV dosyasını ve sütun adlarını kullanıyoruz
csv_path = 'data/tedarik_siparisleri.csv'
if not os.path.exists(csv_path):
    print(f"Hata: {csv_path} bulunamadı.")
    exit(1)

df = pd.read_csv(csv_path)

# Tarih sütununu tarihe çevirip ay bilgisini çekelim
df['siparis_tarihi'] = pd.to_datetime(df['siparis_tarihi'])
df['ay'] = df['siparis_tarihi'].dt.to_period('M').astype(str)

# 1. Grafik: Zaman Serisi
aylik_siparis = df.groupby('ay').size()

plt.figure(figsize=(10, 6))
plt.plot(aylik_siparis.index, aylik_siparis.values, marker='o', linestyle='-', color='#1f77b4', linewidth=2)
plt.title('Aylara Göre Sipariş Sayısı (Zaman Serisi)', fontsize=14, fontweight='bold')
plt.xlabel('Aylar', fontsize=12)
plt.ylabel('Sipariş Sayısı (Adet)', fontsize=12)
plt.xticks(rotation=45)
plt.grid(True, linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig('visuals/zaman_serisi.png', dpi=300)
plt.close()

# 2. Grafik: Kırılım (Ürün Kategorisine Göre Toplam Tutar)
kategori_tutar = df.groupby('urun_kategorisi')['toplam_tutar_tl'].sum().sort_values(ascending=False)

plt.figure(figsize=(10, 6))
kategori_tutar.plot(kind='bar', color='#ff7f0e', edgecolor='black', alpha=0.8)
plt.title('Ürün Kategorisine Göre Toplam Tutar (Kırılım)', fontsize=14, fontweight='bold')
plt.xlabel('Kategoriler', fontsize=12)
plt.ylabel('Toplam Tutar (TL)', fontsize=12)
plt.xticks(rotation=45)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# TL eksenine binlik ayraç ve birim formatı
plt.gca().yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{x:,.0f} TL"))

plt.tight_layout()
plt.savefig('visuals/kirilim.png', dpi=300)
plt.close()

print("Grafikler başarıyla üretildi: visuals/zaman_serisi.png, visuals/kirilim.png")
