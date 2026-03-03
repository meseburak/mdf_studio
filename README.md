# 📊 MDF Studio - Ofis Mobilyası Fiyatlandırma Sistemi

MDF parçalarının maliyet ve satış fiyatını profesyonel hesaplamalarla belirleyen masaüstü uygulaması.

![MDF Studio - Ana Hesaplama Ekranı](1.png)
*Ana hesaplama ekranı: Plaka, kenar bandı ve oran seçimi ile parça fiyatlandırması*

![MDF Studio - Tanımlar ve Parametre Yönetimi](2.png)
*Tanımlar ekranı: Plaka, kenar bandı ve oran parametrelerinin yönetimi*

---

## 🎯 Program Nedir?

**MDF Studio**, ofis mobilyası üreticileri için MDF parçaların:
- Maliyetini (MDF + kenar bandı)
- İşçilik giderini
- Kâr marjını
- **Nihai satış fiyatını**

...hızlı ve doğru bir şekilde hesaplayan **PyQt6 masaüstü uygulamasıdır**.

Üretim maliyetleri, işçilik oranları ve kâr marjınız değişken olabilir. MDF Studio bunu kolaylaştırır: parametreleri girin, hesaplama anında çıksın.

---

## 🚀 Temel Özellikleri

✅ **Çoklu Plaka Desteği** – 8mm, 18mm, 30mm kalınlığında, farklı ölçülerde plakaları tutun  
✅ **Kenar Bandı Yönetimi** – Birim fiyat ve fire oranını belirleyin  
✅ **Dinamik Oranlar** – İşçilik % ve kâr % değişkenleri hızlıca güncelleyin  
✅ **Anında Hesaplama** – Parça ölçülerini girin, sonuç hemen görsün  
✅ **Geçmiş Kayıtları** – Yapılan hesaplamalar listelensin, tekrar açılabilsin  
✅ **Dışa Aktarım** – Sonuçları CSV/Excel formatında indirin  
✅ **PIN Koruması** – Yazılım başladığında şifre ile kilitleme (varsayılan: 1234)  

---

## 💻 Sistem Gereklilikleri

| Bileşen | Minimum |
|---------|---------|
| **İşletim Sistemi** | Windows 10+, macOS 10.14+, Linux (Ubuntu 18.04+) |
| **Python** | 3.8 veya üzeri |
| **Ram** | 512 MB |
| **Disk** | 200 MB (kurulumla birlikte) |

---

## 📦 Kurulum

### Windows (Exe Yöntemi - Önerilen)

> Python yüklemeye gerek yoktur; `app.exe` doğrudan çalışır.

1. **Proje klasörüne gidin:**
   ```bash
   cd C:\mdf_studio
   ```

2. **Kurulum scriptini çalıştırın:**
   ```bash
   build_windows.bat
   ```

3. **Tamamlandıktan sonra:**
   ```
   dist\app.exe
   ```
   bulunacak ve çalıştırılabilecektir.

4. **Başka bilgisayara taşıma:**
   - `dist\app.exe` dosyasını kopyalamanız yeterlidir.

---

### macOS / Linux (Python Sanal Ortam Yöntemi - Önerilen)

1. **Python 3.8+ yüklü olduğundan emin olun:**
   ```bash
   python3 --version
   ```

2. **Proje klasörüne gidin:**
   ```bash
   cd /Users/burak/mdf_studio
   ```

3. **Sanal ortam oluşturun:**
   ```bash
   python3 -m venv .venv
   ```

4. **Sanal ortamı aktive edin:**
   
   **macOS/Linux:**
   ```bash
   source .venv/bin/activate
   ```
   
   **Windows (PowerShell):**
   ```powershell
   .venv\Scripts\Activate.ps1
   ```
   
   **Windows (CMD):**
   ```cmd
   .venv\Scripts\activate.bat
   ```

5. **Gerekli paketleri requirements.txt'den kurun:**
   ```bash
   pip install -r requirements.txt
   ```

6. **Uygulamayı başlatın:**
   ```bash
   python app.py
   ```

7. **İşiniz bitince sanal ortamdan çıkın:**
   ```bash
   deactivate
   ```

---

### Alternatif: Global Kurulum (Önerilmez)

Sanal ortam kullanmadan direkt sisteme kurmak için:
```bash
pip3 install PyQt6 pandas openpyxl
python3 app.py
```

> ⚠️ **Not:** Global kurulum sistem paketleriyle çakışabilir. Sanal ortam kullanımı önerilir.

---

## 🎮 Kullanım Kılavuzu

### 1️⃣ Ana Ekran - Hesaplama

Uygulamayı açtığınızda **PIN giriş ekranı** çıkar.  
**Varsayılan PIN: `1234`**

#### Adımlar:

| Adım | İşlem |
|------|-------|
| **1.** | Plaka seçin (kalınlık, ölçü, fiyat) |
| **2.** | Kenar bandı seçin (birim fiyat, fire %) |
| **3.** | Oranları seçin (işçilik %, kâr %) |
| **4.** | Parça genişlik ve yüksekliğini (mm) girin |
| **5.** | Bantlanacak kenar sayılarını belirleyin (uzun/kısa) |
| **6.** | **Hesapla** butonunu tıklayın |
| **7.** | Sonuçlar otomatik listeye eklenir |

**Örnek:**
- Plaka: 2800×2100 mm, 18 mm kalınlık, 1885 TL
- Parça: 1600×800 mm
- Bant: 5,70 TL/m, %5 fire
- Oranlar: %20 işçilik, %30 kâr
- **Sonuç: ≈ 677 TL**

---

### 2️⃣ Tanımlar Ekranı (Parametreler)

**Sol panel:**

- **Plakalar** – Yeni plaka ekle/sil, ölçüleri ve fiyatını düzenle
- **Kenar Bandı** – Bant türlerini yönet (birim fiyat, fire %)
- **Oranlar** – İşçilik ve kâr yüzdelerini sakla; "Aktif Yap" ile seç

**Sağ panel:**
- Seçili öğenin detaylarını göster/değiştir.

---

### 3️⃣ Kayıtlar Ekranı (Geçmiş)

Yapılan tüm hesaplamalar tarih ve parametrelerle listelenir.

- **Filtrele:** Tarih aralığı, kalınlık, bant türüne göre
- **Detay Aç:** Kaydı tıklayın, hesaplama adımları ve sonuç görünsün
- **Yeniden Hesapla:** Parametreleri değiştirip yeni sonuç al

---

### 4️⃣ Dışa Aktarım

Hesap sonuçlarını **CSV/Excel** dosyasına kaydedin:

```
Tarih           | Parça En | Parça Boy | MDF Maliyeti | Bant | İşçilik | Kâr | Toplam Satış
2024-12-15      | 1600     | 800       | 409.60       | 24.07| 86.73   | 130.20 | 650.60
```

---

## 📐 Hesaplama Formülleri

### 1. MDF Maliyeti

| Formül | Açıklama |
|--------|----------|
| **Plaka m² fiyatı** | `plaka_fiyat ÷ (plaka_en × plaka_boy ÷ 1.000.000)` |
| **Parça alanı (m²)** | `parça_en × parça_boy ÷ 1.000.000` |
| **MDF maliyeti** | `parça_alan × m²_fiyat` |

**Örnek:**
- Plaka: 2800×2100 mm @ 1885 TL
  - Alan = 5,88 m² → m² fiyat = 1885 ÷ 5,88 = **320,6 TL**
- Parça: 1600×800 mm
  - Alan = 1,28 m² → MDF = 1,28 × 320,6 = **410 TL**

---

### 2. Kenar Bandı Maliyeti

| Formül | Açıklama |
|--------|----------|
| **Bant metrajı (m)** | `(uzun_adet × parça_boy + kısa_adet × parça_en) ÷ 1000` |
| **Fire ile metraj** | `bant_metrajı × (1 + fire_oranı)` |
| **Bant maliyeti** | `fire_metrajı × birim_fiyat` |

**Örnek:**
- 2 uzun kenar (800 mm) + 1 kısa kenar (1600 mm)
  - Metraj = (2×800 + 1×1600) ÷ 1000 = **3,2 m**
  - Fire (%5) = 3,2 × 1,05 = **3,36 m**
  - Maliyeti = 3,36 × 5,70 TL = **19,15 TL** (fire ile ≈ **24 TL**)

---

### 3. Nihai Fiyat

| Adım | Formül |
|------|--------|
| **Temel Maliyet** | MDF + Bant |
| **İşçilik Tutar** | Temel × %20 |
| **Ara Toplam** | Temel + İşçilik |
| **Kâr Tutar** | Ara Toplam × %30 |
| **Satış Fiyatı** | Ara Toplam + Kâr |

**Örnek Tamamı:**
```
MDF Maliyeti:      410,00 TL
Bant Maliyeti:      24,00 TL
─────────────────────────
Temel Maliyet:     434,00 TL

İşçilik (%20):      86,80 TL
─────────────────────────
Ara Toplam:        520,80 TL

Kâr (%30):        156,20 TL
─────────────────────────
SATIŞ FİYATI:      677,00 TL ✓
```

---

## 📊 Veri Yapısı (JSON)

Tüm parametreler JSON dosyalarında saklanır:

### `database/plakalar.json`
```json
[
  {
    "id": 1,
    "kalinlik_mm": 18,
    "en_mm": 2800,
    "boy_mm": 2100,
    "fiyat_tl": 1885
  }
]
```

### `database/kenar_bandi.json`
```json
[
  { "id": 1, "ad": "Standart", "birim_fiyat_tl_m": 5.7, "fire_orani": 0.05 }
]
```

### `database/oran.json`
```json
[
  {
    "id": 1,
    "ad": "Varsayılan",
    "iscilik_orani": 0.2,
    "kar_orani": 0.3
  }
]
```

### `database/auth.json` (PIN koruması)
```json
{
  "pin": "1234"
}
```

PIN'i değiştirmek için dosyayı düzenleyip kaydedin.

---

## 🔐 PIN Değiştirme

Windows (Exe):
1. `dist\app.exe` tek başına çalışma dizininde `app.exe-data\auth.json` görünür (opsiyonel yüksek sürümler için).

**Doğrudan:**
```bash
# ~/.mdf_studio/auth.json dosyasını açın
{"pin": "yeni_sifre"}
```

macOS / Linux:
```bash
echo '{"pin": "yeni_sifre"}' > ~/.mdf_studio/auth.json
```

---

## 🛠️ Teknik Bilgiler

### Mimarı

| Katman | Teknoloji | Açıklama |
|--------|-----------|----------|
| **UI** | PyQt6 | Modern grafik arayüzü (tab/ikonlar) |
| **Hesap Motor** | Python (stateless) | İşlem ve validasyon |
| **Veri** | JSON (lokal) | Plaka/bant/oran parametreleri |
| **Sayısallaştırma** | `math.ceil` | Yuvarlamalar (fire metrajı) |

### Dosya Yapısı

```
mdf_studio/
├── app.py               ← Ana uygulama
├── requirements.txt     ← Python bağımlılıkları
├── 1.png                ← Ekran görüntüsü (Hesaplama)
├── 2.png                ← Ekran görüntüsü (Tanımlar)
├── .venv/               ← Sanal ortam (kurulumdan sonra)
├── database/
│   ├── plakalar.json    ← Plaka listesi
│   ├── kenar_bandi.json ← Bant parametreleri
│   ├── oran.json        ← İşçilik/kâr oranları
│   ├── auth.json        ← PIN dosyası
│   ├── parca_hesap.json ← Hesaplama geçmişi
│   └── ...
├── README.md            ← Bu dosya
└── build_windows.bat    ← Windows exe üreticisi
```

---

## 📝 Örnek Senaryolar

### Senaryo 1: Standart Parça (Varsayılan)
- **Plaka:** 2800×2100 mm, 18 mm, 1885 TL
- **Parça:** 1600×800 mm
- **Bant:** 5,70 TL/m, %5 fire (2 uzun + 1 kısa kenar)
- **Oranlar:** %20 işçilik, %30 kâr
- **Sonuç:** **677 TL**

### Senaryo 2: Kısmi Bantlama
- Aynı plaka/parça
- **Bant:** Sadece 1 uzun kenar = 0,6 m → **4 TL**
- **Sonuç:** Daha ucuz ✓

### Senaryo 3: Düşük Kâr (Promosyon)
- Aynı parametreler
- **Oranlar:** %15 işçilik, %15 kâr
- **Sonuç:** Daha düşük fiyat ✓

---

## ⚠️ Dikkat Edilecek Noktalar

1. **Ölçü Birimleri:** Tüm ölçüler **milimetre (mm)** cinsinden.
2. **Yüzde Oranları:** `0.20` (20%), `0.05` (5%) şeklinde **ondalık** saklanır.
3. **Geçmiş:** Hesaplamalar otomatik kaydedilir; veri kaybından korumak için dosyaları yedekleyin.
4. **PIN:** İlk açılışta PIN hatası varsa `~/.mdf_studio/auth.json` kontrol edin.

---

## 🤝 Katkı ve Geliştirme

Opsiyonel eklenebilecek özellikler:
- 📈 KDV hesaplaması ve döviz desteği
- 📌 Plaka yerleşim optimizasyonu
- 👥 Çoklu kullanıcı yönetimi
- 📱 Web sürümü (Flask/React)
- 🎨 Tema desteği (koyu/açık mod)

---

## 📞 Destek

Sorun yaşarsa:
1. **PIN hatası:** `~/.mdf_studio/auth.json` kontrol edin.
2. **Kütüphane hatası:** `pip3 install PyQt6 pandas openpyxl` çalıştırın.
3. **Veriler silindi:** JSON dosyaları dosya sisteminden geri yüklenebilir.

---

## 📄 Lisans

Bu uygulama ofis mobilyası üreticileri için özel olarak tasarlanmıştır.

---

**Version:** 1.0  
**Son Güncelleme:** 3 Mart 2026  
**Geliştirici:** MDF Studio Ekibi
