# 🌲 AhşapGöz — Yapay Zekâ Destekli Endüstriyel Yüzey Kalite Kontrol Sistemi

[![Canlı Demo](https://img.shields.io/badge/Canl%C4%B1%20Demo-Render%20HTTPS-00C7B7?style=for-the-badge&logo=render&logoColor=white)](https://ahsap-yuzey-kusur-tespiti.onrender.com)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-111F68?style=for-the-badge)](https://github.com/ultralytics/ultralytics)
[![Docker](https://img.shields.io/badge/Docker-Non--Root%20Hardened-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

**AhşapGöz**, ahşap ve panel yüzeylerdeki kusurları (çatlak, budak, renk/doku bozulması, leke vb.) tespit etmek, gerçek fiziksel ölçülere dönüştürmek (`mm` / `cm²`), yapay zekâ destekli mühendislik değerlendirmesi üretmek ve QR kod doğrulamalı profesyonel PDF kalite kontrol raporu oluşturmak için geliştirilmiş uçtan uca bir bilgisayarlı görü web uygulamasıdır.

> **Canlı Demo (HTTPS):** https://ahsap-yuzey-kusur-tespiti.onrender.com  
> *(Not: Ücretsiz barındırma planı nedeniyle uzun süre istek gelmediğinde ilk açılış 30–60 saniye sürebilir.)*

---

## Öne Çıkan Özellikler

- **Hibrit Kusur Tespiti:** `YOLOv8` nesne tespiti ile `CIE LAB` renk uzayı tabanlı anomali ısı haritasını birleştirerek yüzey kusurlarını yüksek görünürlükle analiz eder.
- **Fiziksel Kalibrasyon (`mm` / `cm²`):** Opsiyonel olarak girilen gerçek panel en/boy (cm) ölçüleri üzerinden piksel değerlerini gerçek fiziksel boyutlara ve alanlara dönüştürür.
- **LLM Destekli Mühendislik Analizi:** `Google Gemini API` (`google-genai`) entegrasyonu ile tespit edilen kusurlara yönelik teknik değerlendirme ve aksiyon önerileri üretir.
- **QR Kod Doğrulamalı PDF Raporlama:** `ReportLab` ve `qrcode` ile oluşturulan Türkçe PDF raporlarına benzersiz doğrulama QR kodu ekler; web arayüzü üzerinden rapor bütünlüğü kontrol edilebilir.
- **Güvenli Konteyner Mimarisi:** `Dockerfile`, root olmayan `appuser` kullanıcısı, izole edilmiş çıktı dizini (`/app/outputs`) ve sadece gerekli uygulama dosyalarını içeren yapıyla sertleştirilmiştir.

---

## Veri Seti (Dataset)

Bu projede kullanılan ahşap yüzey kusur veri seti internet üzerinden (Kaggle) temin edilmiştir.

* **Veri Seti Bağlantısı (URL):** https://www.kaggle.com/datasets/nomihsa965/large-scale-image-dataset-of-wood-surface-defects
* **Toplam Görsel Sayısı:** 4.000 görsel
* **Sınıf Sayısı:** 8 sınıf (`Quartzity`, `Live_Knot`, `Marrow`, `resin`, `Dead_Knot`, `knot_with_crack`, `Knot_missing`, `Crack`)
* **Veri Bölünmesi:** %70 Eğitim (2.800), %20 Doğrulama (800), %10 Test (400)
* **Eğitilmiş Model:** Veri seti, Google Colab ortamında Tesla T4 GPU kullanılarak yolov8n.pt temel ağırlıkları üzerinden transfer learning yöntemiyle 50 epoch boyunca eğitilmiş; 
* **Eğitim Sonucu:** Yaklaşık 1,24 saat süren eğitim sonucunda en başarılı ağırlıklar 6,24 MB boyutunda `yolov8n.pt` olarak kaydedilmiştir.
* **Başarı Sonuçları:** mAP@50: %65,3 · Precision: %68,4 · Recall: %63,4

---

## Kullanılan Teknolojiler

| Katman | Teknoloji |
| :--- | :--- |
| **Backend & Web** | Python 3.11, FastAPI, Uvicorn, Jinja2 |
| **Bilgisayarlı Görü & AI** | YOLOv8 (Ultralytics), OpenCV, PyTorch |
| **LLM Analizi** | Google Gemini API (`google-genai`) |
| **Raporlama** | ReportLab, `qrcode[pil]` |
| **Konteyner & Dağıtım** | Docker, Docker Compose, Caddy (opsiyonel SSL), Render (HTTPS) |

---

## Proje Yapısı

```text
ahsap-yuzey-kusur-tespiti/
├── app/
│   ├── main.py              # FastAPI uygulama giriş noktası ve uç noktalar
│   └── templates/           # Arayüz şablonları (index.html, result.html)
├── src/
│   └── ahsapgoz/
│       ├── detector.py      # YOLOv8 kusur tespit modülü
│       ├── ai_report.py     # Gemini API tabanlı mühendislik analizi
│       └── report.py        # QR kod doğrulamalı PDF rapor üretici
├── configs/                 # Yapılandırma dosyaları
├── Dockerfile               # Non-root (appuser) üretim imajı
├── docker-compose.yml       # Yerel orkestrasyon dosyası
├── Caddyfile                # Opsiyonel reverse proxy ve otomatik HTTPS
└── requirements.txt         # Python bağımlılıkları
```

---

## Yerel Kurulum ve Çalıştırma

### 1. Ortam Değişkenleri (`.env`)
Proje ana dizininde `.env` dosyası oluşturup Gemini API anahtarını ekle:

```env
GEMINI_API_KEY=senin_gemini_api_anahtarin
```

### 2. Docker Compose ile Çalıştırma (Önerilen)

```bash
docker compose up --build -d
```

Logları kontrol etmek için:
```bash
docker logs -f ahsapgoz-app
```

Tarayıcıdan **`http://localhost:8000`** adresine giderek uygulamayı kullanabilirsin.

### 3. Yerel Python Ortamı ile Çalıştırma

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux / macOS
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## Canlıya Alma (Deployment)

- **Render (Aktif):** Depodaki `Dockerfile` otomatik algılanır. Render panelinde `Environment Variables` alanına `GEMINI_API_KEY` tanımlanması yeterlidir.
- **AWS EC2 + Caddy (Opsiyonel):** Depoda bulunan `Caddyfile` ve `docker-compose.yml` dosyaları ile Ubuntu sunucu üzerinde otomatik Let's Encrypt HTTPS sertifikasıyla yayına alınabilir.

---

## Geliştirici

**Muhammed Fatih Saltan**  
- GitHub: [@MuhammedFatihSaltan](https://github.com/MuhammedFatihSaltan)  
- LinkedIn: [fatih-saltan](https://www.linkedin.com/in/fatih-saltan/)
