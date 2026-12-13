# Bilge gidiş-dönüş doğrulaması (2026-12-13 20:13)

## 1. Kimlik
sürümler {'python': '3.14.0', 'torch': '2.11.0+cu128', 'transformers': '5.27.0', 'sentence_transformers': '6.3.0', 'numpy': '2.5.5'}; iş parçacığı 8/8; 13 dosyanın SHA-256'sı; aygıt cpu, dtype float32

## 2. Açılış ölçümleri (MB)
- Bilge: SHA 2.9 sn, yükleme 59.6 sn; yükleme sonu {'calisma_kumesi': 943, 'tepe_calisma_kumesi': 4488, 'ozel': 8726, 'tepe_ozel': 8809}; şimdi {'calisma_kumesi': 949, 'tepe_calisma_kumesi': 4488, 'ozel': 8726, 'tepe_ozel': 8809}
- Gemma (llama-server pid 13024): {'calisma_kumesi': 3319, 'tepe_calisma_kumesi': 3441, 'ozel': 4356, 'tepe_ozel': 4383}
- bu süreç (8 tablo yüklü): {'calisma_kumesi': 236, 'tepe_calisma_kumesi': 360, 'ozel': 574, 'tepe_ozel': 706}
- sistem (iki sunucu yüklü): {'fiziksel_toplam': 16085, 'fiziksel_bos': 2532, 'sanal_sinir': 30566, 'sanal_bos': 1041}
- eşik önerisi (ön kayıttaki formül): {'E1_fiziksel_gb': 10.0, 'E1_sanal_gb': 17.5, 'E2_fiziksel_gb': 2.0, 'E3_isinma_ms': 300.0}
- sunucu açılış bekleme sınırı: 188 sn

## 3. Isınma
20 tek ifade (HTTP dahil): ortanca 208.4 ms, en çok 299.6 ms (deneyde HTTP'siz 244,5 ms)

## 4. Kart örneği
- 0.8556 (deneyde 0.8556, kart 0.8548): tamam
- 0.2099 (deneyde 0.2099, kart 0.2082): tamam

DURDU: BilgeHatasi: /kodla: zaman aşımı

## Sonuç
- 1 kimlik: GEÇTİ
- 2 Gemma açık: GEÇTİ
- 2 E2 (boş fiziksel ≥ 2 GB): GEÇTİ
- 3 ısınma ≤ 300 ms: GEÇTİ
- 4 kart: GEÇTİ
- sunucu hatasız: KALDI
