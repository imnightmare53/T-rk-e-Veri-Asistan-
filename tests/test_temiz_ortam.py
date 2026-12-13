"""Temiz ortam denetimi: kapatılması gereken uygulamaların süreç adlarıyla eşleşmesi."""
from eval.temiz_ortam import (BILGI, KAPATILACAKLAR, bilgi, bilgi_satirlari, eslestir, tasklist_ayristir,
                               uyari_satirlari)


def test_bu_makinede_gorulen_adlar_eslesir():
    adlar = ["System", "steamwebhelper.exe", "steamwebhelper.exe", "EpicGamesLauncher.exe", "RiotClientServices.exe",
             "ms-teams.exe", "OneDrive.exe", "ollama app.exe", "msedge.exe", "msedgewebview2.exe", "copilotapp.exe",
             "chrome.exe", "mysqld.exe", "DCv2.exe", "explorer.exe", "python.exe", "llama-server.exe"]
    acik = eslestir(adlar)
    assert set(acik) == set(KAPATILACAKLAR) and "Edge WebView" not in acik
    assert acik["Steam"] == {"steamwebhelper.exe": 2} and acik["Riot Client"] == {"riotclientservices.exe": 1}


def test_ilgisiz_surecler_eslesmez():
    assert eslestir(["explorer.exe", "python.exe", "llama-server.exe", "claude.exe", "msedge_proxy.exe"]) == {}


def test_uyari_satirlari():
    assert "açık olan yok" in uyari_satirlari({})[0]
    assert "okunamadı" in uyari_satirlari(None)[0]
    satirlar = uyari_satirlari(eslestir(["chrome.exe", "chrome.exe", "msedgewebview2.exe"]))
    assert satirlar[0].startswith("UYARI") and "- Chrome: chrome.exe ×2" in satirlar
    assert not any("WebView" in x for x in satirlar)          # WebView uyarı değil, bilgi satırı


def test_tasklist_bellek_sutunu():
    cikti = ('"msedgewebview2.exe","5012","Console","1","102.400 K"\r\n'
             '"msedgewebview2.exe","5020","Console","1","10,240 K"\r\n"explorer.exe","100","Console","1","2.048 K"\r\n')
    assert tasklist_ayristir(cikti) == [("msedgewebview2.exe", 102400), ("msedgewebview2.exe", 10240),
                                        ("explorer.exe", 2048)]


def test_webview_bilgi_satiri():
    b = bilgi([("msedgewebview2.exe", 102400), ("MSEdgeWebView2.exe", 10240), ("explorer.exe", 2048)])
    assert set(b) == set(BILGI)
    assert b["Edge WebView"] == {"surecler": {"msedgewebview2.exe": 2}, "calisma_kumesi_mb": 110}
    satir = bilgi_satirlari(b)[0]
    assert satir.startswith("Bilgi: Edge WebView") and "kaçınılmaz sistem bileşeni" in satir and "110 MB" in satir
    assert bilgi([("explorer.exe", 1)]) == {} and bilgi_satirlari({}) == [] and bilgi(None) is None
