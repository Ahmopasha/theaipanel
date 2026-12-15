import os
import pathlib

TEST_CONFIG = pathlib.Path(__file__).resolve().parent / "config-test.yaml"

# TheAIWorkers aynı depoda (workers/src); kurulu olmasa da testleri bulunsun.
import sys  # noqa: E402

_WORKERS = pathlib.Path(__file__).resolve().parent.parent / "workers" / "src"
if _WORKERS.is_dir() and str(_WORKERS) not in sys.path:
    sys.path.insert(0, str(_WORKERS))

# Testlerdeki beklenen metinler Turkce; cagiranin ortami ne olursa olsun Turkce calis.
os.environ["THEAIPANEL_LANG"] = "tr"
# Testler gerçek uyku engeli (caffeinate, systemd-inhibit) koymasın (test_uyanik açar, sahte engelleyiciyle).
os.environ["THEAIPANEL_UYANIK"] = "0"
# Sağlayıcı adresi değişkenleri veri notunu değiştirir (Y1); testler çağıranın ortamından etkilenmesin.
for _degisken in ("ANTHROPIC_BASE_URL", "OPENAI_BASE_URL"):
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
