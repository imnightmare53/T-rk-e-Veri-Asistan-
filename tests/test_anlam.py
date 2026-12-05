"""eval/anlam testleri. KeNet git dışıdır (harici/); indirilmemişse testler atlanır."""
import numpy as np
import pytest
from scipy import sparse

from eval.anlam.kenet import XML

kenet_yok = pytest.mark.skipif(not XML.exists(), reason="KeNet indirilmemiş (eval/datasets/KAYNAKLAR.md)")


@kenet_yok
@pytest.mark.parametrize("kelime, beklenen", [
    ("maas", "maaş"), ("sehir", "şehir"), ("devamsizlik", "devamsızlık"), ("sinif", "sınıf"),
    ("sekl", "şekil"),                 # düşen ünlü geri konur (şekil -> şekl-i)
    ("yas", "yaş"), ("sayi", "sayı"),  # ascii hâli de kelime (yas: matem) ama yaygın olan seçilir
    ("tip", "tip"),                    # tıp değil: tip daha yaygın
    ("ogr", "ogr"),                    # kısaltma: tahmin yapılmaz
    ("saat", "saat"),                  # şapkalı "sâat" seçilmez
])
def test_turkcelestir_ascii_kaynak(kelime, beklenen):
    from eval.anlam.kenet import turkcelestir
    assert turkcelestir(kelime, ascii_kaynak=True) == beklenen


@kenet_yok
@pytest.mark.parametrize("kelime, beklenen", [
    ("maas", "maaş"),                  # sözlükte ascii hâli yok: çevrilir
    ("yas", "yas"),                    # gerçek kelime: dokunulmaz
    ("şekl", "şekil"),
    ("taburcu", "taburcu"),
])
def test_turkcelestir_normal(kelime, beklenen):
    from eval.anlam.kenet import turkcelestir
    assert turkcelestir(kelime) == beklenen


@kenet_yok
def test_kenet_iliskileri():
    from eval.anlam.kenet import kenet
    kn = kenet()
    assert "departman" in kn.esanlamlar("bölüm")
    assert "aylık" in kn.esanlamlar("maaş")
    assert "aylık" in kn.kardesler("ücret")          # ortak üst kavram: düzenli ödeme
    assert kn.anlam_sayisi("adet") > 3                # çok anlamlı: "güvenli" ablasyonunda dışarıda


def test_retrofitting_formulu():
    """İki eş anlamlı kelime birbirine yaklaşır, ilişkisiz kelime yerinde kalır."""
    q_hat = np.array([[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0]])
    a = sparse.csr_matrix(([1.0, 1.0], ([0, 1], [1, 0])), shape=(3, 3))   # 0 ~ 1 eş anlam
    derece = np.asarray(a.sum(axis=1)).ravel()[:, None]
    q = q_hat.copy()
    for _ in range(10):
        q = (q_hat + a @ q) / (1.0 + derece)
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    assert q[0] @ q[1] > 0.7                          # önce 0 idi; α=1 özgün yere bağlı tutar (~0,8)
    assert np.allclose(q[2], q_hat[2])                # komşusuz kelime değişmez
