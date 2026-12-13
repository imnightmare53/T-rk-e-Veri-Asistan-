"""Temiz ortam denetimi: kapatılması gereken uygulamaların süreç adlarıyla eşleşmesi."""
from eval.temiz_ortam import KAPATILACAKLAR, eslestir, uyari_satirlari


def test_bu_makinede_gorulen_adlar_eslesir():
    adlar = ["System", "steamwebhelper.exe", "steamwebhelper.exe", "EpicGamesLauncher.exe", "RiotClientServices.exe",
             "ms-teams.exe", "OneDrive.exe", "ollama app.exe", "msedge.exe", "msedgewebview2.exe", "copilotapp.exe",
             "chrome.exe", "mysqld.exe", "DCv2.exe", "explorer.exe", "python.exe", "llama-server.exe"]
    acik = eslestir(adlar)
    assert set(acik) == set(KAPATILACAKLAR)
    assert acik["Steam"] == {"steamwebhelper.exe": 2} and acik["Riot Client"] == {"riotclientservices.exe": 1}


def test_ilgisiz_surecler_eslesmez():
    assert eslestir(["explorer.exe", "python.exe", "llama-server.exe", "claude.exe", "msedge_proxy.exe"]) == {}


def test_uyari_satirlari():
    assert "açık olan yok" in uyari_satirlari({})[0]
    assert "okunamadı" in uyari_satirlari(None)[0]
    satirlar = uyari_satirlari(eslestir(["chrome.exe", "chrome.exe", "msedgewebview2.exe"]))
    assert satirlar[0].startswith("UYARI") and "- Chrome: chrome.exe ×2" in satirlar
    assert any("Edge WebView'u başka uygulamalar açar" in x for x in satirlar)
