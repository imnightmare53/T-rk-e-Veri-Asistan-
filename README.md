# Türkçe Veri Asistanı

Türkçe doğal dil komutlarıyla veri analizi ve görselleştirme platformu.
KTÜ Bilgisayar Mühendisliği · Mühendislik Tasarımı · 2026-2027 Güz

Yol haritası: [ROADMAP.md](ROADMAP.md)

## Kurulum

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Kullanım

```powershell
# Komut satırı: görselleştirme olmadan komut -> plan dönüşümünü test etme
python -m nlu eval\datasets\satis.csv "Bölgelere göre toplam satışları göster"

# Testler
pytest

# Arayüz (Faz 3)
streamlit run app\streamlit_app.py
```

## Klasörler

| Klasör | İçerik |
|---|---|
| `data/` | Dosya okuma, profilleme, planı pandas ile çalıştırma |
| `nlu/` | Türkçe komut anlama hattı; `schema.py` analiz planı sözleşmesi |
| `viz/` | Grafik türü seçimi ve Plotly grafikleri |
| `app/` | Streamlit arayüzü |
| `eval/` | Veri kümeleri, etiketli komutlar, karşılaştırma yöntemleri, deneyler |
| `resources/` | Eşanlam sözlüğü, ek listeleri vb. kural verileri |
| `tests/` | pytest testleri |
