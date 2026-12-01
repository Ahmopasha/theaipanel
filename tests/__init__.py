import os
import pathlib

TEST_CONFIG = pathlib.Path(__file__).resolve().parent / "config-test.yaml"

# Testlerdeki beklenen metinler Turkce; cagiranin ortami ne olursa olsun Turkce calis.
os.environ["THEAIPANEL_LANG"] = "tr"
from theaipanel import dil  # noqa: E402

dil.set_language("tr")
