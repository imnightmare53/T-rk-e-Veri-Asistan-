from nlu.normalizer import tr_kucuk_harf


def test_turkce_kucuk_harf():
    assert tr_kucuk_harf("IĞDIR") == "ığdır"
    assert tr_kucuk_harf("İSTANBUL") == "istanbul"
    assert tr_kucuk_harf("Satış Tutarı") == "satış tutarı"
