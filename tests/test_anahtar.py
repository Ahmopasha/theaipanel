"""EVREN anahtarı: ortam > Anahtar Zinciri > yalnızca kullanıcının okuyabildiği dosya; değer hiçbir yerde basılmaz."""
import io
import os
import pathlib
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from theaipanel import anahtar, config

AD = "EVREN_API_KEY"


@unittest.skipIf(os.name == "nt", "POSIX izinleri")
class TestAnahtar(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-anahtar-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        temiz = {k: v for k, v in os.environ.items() if not k.startswith("EVREN")}
        temiz["THEAIPANEL_ANAHTAR_DEPOSU"] = "1"
        for y in (mock.patch.dict(os.environ, temiz, clear=True),
                  mock.patch.object(config, "USER_CONFIG_DIR", self.tmp),
                  mock.patch.object(anahtar, "_zincirden_oku", return_value=None)):
            y.start()
            self.addCleanup(y.stop)
        self.dosya = self.tmp / "anahtarlar" / AD

    def yaz(self, deger="dosyadaki-anahtar\n", izin=0o600):
        self.dosya.parent.mkdir(parents=True, exist_ok=True)
        self.dosya.write_text(deger)
        self.dosya.chmod(izin)

    def test_environment_wins(self):
        os.environ[AD] = "ortamdaki"
        self.yaz()
        self.assertEqual(anahtar.ortama_yukle(AD), "ortam")
        self.assertEqual(os.environ[AD], "ortamdaki")

    def test_keychain_then_file(self):
        self.yaz()
        with mock.patch.object(anahtar, "_zincirden_oku", return_value="zincirdeki"):
            self.assertEqual(anahtar.ortama_yukle(AD), "anahtar-zinciri")
        self.assertEqual(os.environ.pop(AD), "zincirdeki")
        self.assertEqual(anahtar.ortama_yukle(AD), "dosya")
        self.assertEqual(os.environ[AD], "dosyadaki-anahtar")

    def test_unsafe_files_are_refused(self):
        self.yaz(izin=0o644)
        self.assertIsNone(anahtar.ortama_yukle(AD))
        self.assertNotIn(AD, os.environ)
        self.dosya.unlink()
        gercek = self.tmp / "baska"
        gercek.write_text("bagli\n")
        gercek.chmod(0o600)
        self.dosya.symlink_to(gercek)
        self.assertIsNone(anahtar.ortama_yukle(AD))
        self.assertNotIn(AD, os.environ)

    def test_only_evren_names_and_disabled_store(self):
        self.assertIsNone(anahtar.ortama_yukle("OPENAI_API_KEY"))
        self.yaz()
        os.environ["THEAIPANEL_ANAHTAR_DEPOSU"] = "0"
        self.assertIsNone(anahtar.ortama_yukle(AD))

    def test_status_never_prints_the_value(self):
        self.yaz("cok-gizli-deger\n")
        out = io.StringIO()
        with redirect_stdout(out):
            anahtar.durum(AD)
        self.assertNotIn("cok-gizli-deger", out.getvalue())
        self.assertIn(str(self.dosya), out.getvalue())

    def test_invalid_names_are_refused_without_echo(self):
        for islev in (anahtar.durum, anahtar.sil):
            cikti = []
            self.assertEqual(islev("yanlislikla yapistirilan deger", out=cikti.append), 2)
            self.assertNotIn("yanlislikla", " ".join(cikti))
        self.assertEqual(anahtar.sil("EVREN/../../x", out=lambda *_a: None), 2)

    def test_other_evren_variables_never_reach_child_processes(self):
        from theaipanel.adapters import base
        os.environ.update({AD: "a", "EVREN_IKINCI_ANAHTAR": "b"})
        self.assertFalse([k for k in base.sirsiz_env() if k.startswith("EVREN")])
        self.assertFalse([k for k in base.child_env(self.tmp) if k.startswith("EVREN")])

    def test_file_save_is_private(self):
        with mock.patch.object(anahtar.sys, "platform", "linux"), \
                mock.patch.object(anahtar.sys.stdin, "isatty", return_value=True), \
                mock.patch.object(anahtar.getpass, "getpass", side_effect=["yeni", "yeni"]):
            self.assertEqual(anahtar.kaydet(AD, out=lambda *_a: None), 0)
        self.assertEqual(self.dosya.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.dosya.read_text(), "yeni\n")

    def test_config_loads_key_only_when_evren_is_used(self):
        self.yaz()
        cfg_yol = self.tmp / "c.yaml"
        cfg_yol.write_text("reviewers:\n  - {id: r1, adapter: sahte}\n")
        config.load_config(cfg_yol)
        self.assertNotIn(AD, os.environ)
        cfg_yol.write_text("reviewers:\n  - {id: r1, adapter: evren, model: m}\n")
        config.load_config(cfg_yol)
        self.assertEqual(os.environ[AD], "dosyadaki-anahtar")


if __name__ == "__main__":
    unittest.main()
