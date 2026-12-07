import os
import pathlib

TEST_CONFIG = pathlib.Path(__file__).resolve().parent / "config-test.yaml"

# Testlerdeki beklenen metinler Turkce; cagiranin ortami ne olursa olsun Turkce calis.
os.environ["THEAIPANEL_LANG"] = "tr"
# EVREN anahtarı kullanıcının Anahtar Zinciri'nden ya da anahtar dosyasından okunmasın (test_anahtar açar).
os.environ["THEAIPANEL_ANAHTAR_DEPOSU"] = "0"
# Testler gerçek uyku engeli (caffeinate, systemd-inhibit) koymasın (test_uyanik açar, sahte engelleyiciyle).
os.environ["THEAIPANEL_UYANIK"] = "0"
# Sağlayıcı adresi değişkenleri veri notunu değiştirir (Y1); testler çağıranın ortamından etkilenmesin.
for _degisken in ("ANTHROPIC_BASE_URL", "OPENAI_BASE_URL", "EVREN_API_KEY"):   # EVREN: gercek API cagrisi olmasin
    os.environ.pop(_degisken, None)
# Kullanıcının gerçek yapılandırması (~/.config/theaipanel, ör. ui_language: en) testlere sızmasın.
import atexit  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402

_EV = tempfile.mkdtemp(prefix="theaipanel-test-home-")
atexit.register(shutil.rmtree, _EV, True)
os.environ["THEAIPANEL_HOME"] = _EV
from theaipanel import dil  # noqa: E402

dil.set_language("tr")
