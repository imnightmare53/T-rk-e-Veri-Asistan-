# Bilge bellek ölçümü (2026-12-13 21:02)

Yalnız ölçüm; sunucu ve yükleme yolu değişmedi. Model sunucudaki BilgeKodlayici ile yüklendi.

## Ortam
UYARI: kapatılması gereken uygulamalar açık (DONDURMA.md, ölçüm günü prosedürü, adım 2):
- Edge WebView: msedgewebview2.exe ×14
  (Edge WebView'u başka uygulamalar açar: Teams, Copilot, MSI Center, Widgets; onlar kapanınca çoğu kapanır.)
sistem başlangıçta: {'fiziksel_toplam': 16085, 'fiziksel_bos': 8930, 'sanal_sinir': 28417, 'sanal_bos': 21119}

## Aşamalar (MB)
| Aşama | süre (sn) | özel | tepe özel | çalışma kümesi | tepe çalışma kümesi | boş fiziksel | boş sanal |
|---|---|---|---|---|---|---|---|
| başlangıç |  | 16 | 16 | 25 | 25 | 8930 | 21119 |
| torch içe aktarıldı | 2.4 | 1221 | 1221 | 488 | 488 | 8413 | 19911 |
| sentence-transformers içe aktarıldı | 30.7 | 1857 | 1857 | 759 | 759 | 8725 | 19908 |
| model yüklendi | 4.3 | 8726 | 8810 | 5663 | 5738 | 4154 | 13268 |
| gc sonrası |  | 8726 | 8810 | 5663 | 5738 | 4172 | 13266 |
| tensör sayımından sonra |  | 8726 | 8810 | 5666 | 5738 | 4233 | 13278 |
| kart çifti kodlandı |  | 8717 | 8810 | 5692 | 5738 | 4283 | 13284 |
| 346 metin kodlandı | 49.99 | 8903 | 8941 | 5814 | 5835 | 4190 | 13110 |

## Tensörler (MB)
- modelin parametre ve tamponları: {'torch.float32': 4837.3} (147 depo)
- modele ait olmayan, Python'dan erişilebilen CPU tensörleri: {'torch.int64': 0.0} (2 depo)
  - torch.int64 0.0 MB, şekil []
  - torch.int64 0.0 MB, şekil []

## Bellek bölgeleri: yükleme sonu (MB)
- tür/koruma: {'ozel RW': 8038, 'dll R': 3045, 'dll RX': 784, 'dll WRITECOPY': 501, 'dll RW': 158, 'eslenmis R': 5, 'ozel NOACCESS': 2}
- eşlenmiş dosyalar (≥ 10 MB): yok
- 64 MB'tan büyük özel bölgeler: [2016, 1824, 1132, 960, 224, 96, 72, 72, 72, 72, 72, 72, 72]

## Bellek bölgeleri: 346 metinden sonra (MB)
- tür/koruma: {'ozel RW': 8213, 'dll R': 3060, 'dll RX': 832, 'dll WRITECOPY': 501, 'dll RW': 159, 'eslenmis R': 5, 'ozel NOACCESS': 2}
- eşlenmiş dosyalar (≥ 10 MB): yok
- 64 MB'tan büyük özel bölgeler: [2016, 1824, 1132, 607, 288, 192, 131, 96, 72, 72, 72, 72, 72, 72, 72]

## Özet
- yükleme sonrası özel bellek 8726 MB = kütüphaneler (sentence-transformers'tan sonra) 1857 + model tensörleri 4837 + açıklanamayan 2032
- yüklemede tepe özel − yükleme sonu özel: 84 MB (geçici kopya izi)
- modele ait olmayan bf16 tensörler: 0.0 MB → Python'dan erişilebilen bf16 kopya YOK (fark varsa tensör dışında ya da C++ tarafında)
- model.safetensors yükleme sonunda eşli mi: False
- 346 metin (HTTP'siz): 49.99 sn (deneyde 48,39 sn); npz'ye en büyük fark 0.00e+00
