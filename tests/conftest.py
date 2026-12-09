"""Testler taze_testler klasörünü (taze tur ve kilitli küme) OKUMAZ (karar 2026-12-09): pytest'in iddia mesajları
komut metnini yazdırabilir. Klasör yolu, test modülleri içe aktarılmadan önce var olmayan bir yere çevrilir; taze
dosyaların geçerliliği yalnız içerik yazdırmayan `python -m eval.taze_gecerlilik` ile denetlenir."""
import os
import tempfile
from pathlib import Path

os.environ["TAZE_KLASORU"] = str(Path(tempfile.gettempdir()) / "tva_testlerde_taze_yok")
