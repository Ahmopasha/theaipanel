import os
import pathlib

TEST_CONFIG = pathlib.Path(__file__).resolve().parent / "config-test.yaml"

# Testlerdeki beklenen metinler Turkce; cagiranin ortami ne olursa olsun Turkce calis.
os.environ["THEAIPANEL_LANG"] = "tr"
# Sağlayıcı adresi değişkenleri veri notunu değiştirir (Y1); testler çağıranın ortamından etkilenmesin.
for _degisken in ("ANTHROPIC_BASE_URL", "OPENAI_BASE_URL"):
    os.environ.pop(_degisken, None)
from theaipanel import dil  # noqa: E402

dil.set_language("tr")
