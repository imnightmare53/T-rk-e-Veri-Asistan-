# Bilge gidiş-dönüş doğrulaması (2026-12-13 21:05)

## 0. Ortam
UYARI: kapatılması gereken uygulamalar açık (DONDURMA.md, ölçüm günü prosedürü, adım 2):
- Edge WebView: msedgewebview2.exe ×6
  (Edge WebView'u başka uygulamalar açar: Teams, Copilot, MSI Center, Widgets; onlar kapanınca çoğu kapanır.)

## 1. Kimlik
sürümler {'python': '3.14.0', 'torch': '2.11.0+cu128', 'transformers': '5.27.0', 'sentence_transformers': '6.3.0', 'numpy': '2.5.5'}; iş parçacığı 8/8; 13 dosyanın SHA-256'sı; aygıt cpu, dtype float32

## 2. Açılış ölçümleri (MB)
- Bilge: SHA 2.3 sn, yükleme 12.3 sn; yükleme sonu {'calisma_kumesi': 5659, 'tepe_calisma_kumesi': 5737, 'ozel': 8752, 'tepe_ozel': 8842}; şimdi {'calisma_kumesi': 5660, 'tepe_calisma_kumesi': 5737, 'ozel': 8753, 'tepe_ozel': 8842}
- Gemma (llama-server pid 2376): {'calisma_kumesi': 3517, 'tepe_calisma_kumesi': 3517, 'ozel': 4356, 'tepe_ozel': 4383}
- bu süreç (8 tablo yüklü): {'calisma_kumesi': 232, 'tepe_calisma_kumesi': 360, 'ozel': 570, 'tepe_ozel': 706}
- sistem (iki sunucu yüklü): {'fiziksel_toplam': 16085, 'fiziksel_bos': 550, 'sanal_sinir': 28417, 'sanal_bos': 7990}
- eşik önerisi (ön kayıttaki formül): {'E1_fiziksel_gb': 11.5, 'E1_sanal_gb': 17.5, 'E2_fiziksel_gb': 2.0, 'E3_isinma_ms': 300.0}
- sunucu açılış bekleme sınırı: 120 sn

## 3. Isınma
20 tek ifade (HTTP dahil): ortanca 184.4 ms, en çok 213.9 ms (deneyde HTTP'siz 244,5 ms)

## 4. Kart örneği
- 0.8556 (deneyde 0.8556, kart 0.8548): tamam
- 0.2099 (deneyde 0.2099, kart 0.2082): tamam

## 5. Vektörler (deney gruplaması)
346 metin: en büyük mutlak fark 0.00e+00, bit düzeyinde aynı 346/346
süre (HTTP dahil) 51.2 sn (deneyde HTTP'siz 48.39 sn; sınır 346 sn = max(300, ölçüm formülü))

## 6. Tahminler (116 sınama örneği, τ 0,75, kök)
- a. deney gruplaması: ilk tahmin aynı 116/116, ilk 3 sıralaması aynı 116/116; doğru 83 (deneydeki CPU float32 ile 83)
- b. ölçüm gruplaması: ilk tahmin aynı 116/116, ilk 3 sıralaması aynı 116/116; doğru 83 (deneydeki CPU float32 ile 83)

## 7. Kararlılık
aynı ifade iki kez: bit düzeyinde aynı

## 8. Bitiş denetimi
{'istek_sayisi': 98, 'pid': 4908, 'hata_sayisi': 0, 'gonderilemeyen_sayisi': 0, 'bellek_mb': {'calisma_kumesi': 5792, 'tepe_calisma_kumesi': 5837, 'ozel': 8873, 'tepe_ozel': 8970}}

## Sonuç
- 1 kimlik: GEÇTİ
- 2 Gemma açık: GEÇTİ
- 2 E2 (boş fiziksel ≥ 2 GB): KALDI
- 3 ısınma ≤ 300 ms: GEÇTİ
- 4 kart: GEÇTİ
- 5 vektörler: GEÇTİ
- 6a tahminler: GEÇTİ
- 6b tahminler: GEÇTİ
- 7 kararlılık: GEÇTİ
- 8 bitiş denetimi: GEÇTİ
