# Bilge gidiş-dönüş doğrulaması (2026-12-13 21:31)

## 0. Ortam
Kapatılması gereken uygulamalardan açık olan yok.
Bilgi: Edge WebView (msedgewebview2.exe ×6): kaçınılmaz sistem bileşeni (Windows SearchHost açar); çalışma kümesi toplam 359 MB
E5 kaydı 2026-12-13 21:29:58 (2 dk önce, aynı açılış); o andaki ortam:
  Kapatılması gereken uygulamalardan açık olan yok.
  Bilgi: Edge WebView (msedgewebview2.exe ×6): kaçınılmaz sistem bileşeni (Windows SearchHost açar); çalışma kümesi toplam 406 MB
  sistem: {'fiziksel_toplam': 16085, 'fiziksel_bos': 9476, 'sanal_sinir': 28090, 'sanal_bos': 21590}
E5 (sunucular başlamadan önce): boş sanal 21590 MB (21,1 GB) >= 17,5 GB: GEÇTİ

## 1. Kimlik
sürümler {'python': '3.14.0', 'torch': '2.11.0+cu128', 'transformers': '5.27.0', 'sentence_transformers': '6.3.0', 'numpy': '2.5.5'}; iş parçacığı 8/8; 13 dosyanın SHA-256'sı; aygıt cpu, dtype float32

## 2. Açılış ölçümleri (MB)
- Bilge: SHA 2.6 sn, yükleme 53.0 sn; yükleme sonu {'calisma_kumesi': 5664, 'tepe_calisma_kumesi': 5737, 'ozel': 8730, 'tepe_ozel': 8808}; şimdi {'calisma_kumesi': 5665, 'tepe_calisma_kumesi': 5737, 'ozel': 8730, 'tepe_ozel': 8808}
- Gemma (llama-server pid 2464): {'calisma_kumesi': 3517, 'tepe_calisma_kumesi': 3517, 'ozel': 4355, 'tepe_ozel': 4383}
- bu süreç (8 tablo yüklü): {'calisma_kumesi': 252, 'tepe_calisma_kumesi': 360, 'ozel': 595, 'tepe_ozel': 707}
- sistem (iki sunucu yüklü): {'fiziksel_toplam': 16085, 'fiziksel_bos': 942, 'sanal_sinir': 28090, 'sanal_bos': 7606}
- sunucu açılış bekleme sınırı: 167 sn
- E5 formülü bu sayılarla (bilgi; eşik sabit 17.5 GB): 17.5 GB
- E4 (ilk komuttan önce): Bilge çalışma kümesi 5665 MB >= 5500 MB: GEÇTİ
- E6 (iki sunucu yüklü, ilk komuttan önce): boş sanal 7606 MB (7,4 GB) >= 2,0 GB: GEÇTİ

## 3. Isınma
20 tek ifade (HTTP dahil): ortanca 187.3 ms, en çok 196.9 ms (deneyde HTTP'siz 244,5 ms)
E3 (ilk komuttan önce): 20 tek ifadenin ortancası 187.3 ms <= 300 ms: GEÇTİ

## 4. Kart örneği
- 0.8556 (deneyde 0.8556, kart 0.8548): tamam
- 0.2099 (deneyde 0.2099, kart 0.2082): tamam

## 5. Vektörler (deney gruplaması)
346 metin: en büyük mutlak fark 0.00e+00, bit düzeyinde aynı 346/346
süre (HTTP dahil) 52.2 sn (deneyde HTTP'siz 48.39 sn; sınır 346 sn = max(300, ölçüm formülü))

## 6. Tahminler (116 sınama örneği, τ 0,75, kök)
- a. deney gruplaması: ilk tahmin aynı 116/116, ilk 3 sıralaması aynı 116/116; doğru 83 (deneydeki CPU float32 ile 83)
- b. ölçüm gruplaması: ilk tahmin aynı 116/116, ilk 3 sıralaması aynı 116/116; doğru 83 (deneydeki CPU float32 ile 83)

## 7. Kararlılık
aynı ifade iki kez: bit düzeyinde aynı

## 8. Son kontroller
20 tek ifade (HTTP dahil): ortanca 266.7 ms, en çok 280.1 ms
E3-son (ölçüm sonunda): 20 tek ifadenin ortancası 266.7 ms <= 300 ms: GEÇTİ
bitiş denetimi: {'istek_sayisi': 118, 'pid': 16328, 'hata_sayisi': 0, 'gonderilemeyen_sayisi': 0, 'bellek_mb': {'calisma_kumesi': 5801, 'tepe_calisma_kumesi': 5836, 'ozel': 8876, 'tepe_ozel': 8944}}
E4 (ölçüm sonunda): Bilge çalışma kümesi 5801 MB >= 5500 MB: GEÇTİ

## Sonuç
- 0 E5: GEÇTİ
- 1 kimlik: GEÇTİ
- 2 Gemma açık: GEÇTİ
- 2 E4: GEÇTİ
- 2 E6: GEÇTİ
- 3 E3: GEÇTİ
- 4 kart: GEÇTİ
- 5 vektörler: GEÇTİ
- 6a tahminler: GEÇTİ
- 6b tahminler: GEÇTİ
- 7 kararlılık: GEÇTİ
- 8 E3-son: GEÇTİ
- 8 bitiş denetimi: GEÇTİ
- 8 E4-son: GEÇTİ
