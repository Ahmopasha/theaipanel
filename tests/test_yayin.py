"""Yayın hazırlama betiği (scripts/yayin_hazirla.py): yalnızca geçici git depolarıyla sınanır."""
import importlib.util
import io
import pathlib
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout

# Sahte kişisel izler parçalanarak yazılır: bu dosyanın kendisi yayın taramasında bulgu üretmesin.
EV = "/Us" + "ers/"
AT = "@"

_YOL = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "yayin_hazirla.py"
_spec = importlib.util.spec_from_file_location("yayin_hazirla", _YOL)
yh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(yh)


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, timeout=60)


@unittest.skipUnless(hasattr(tarfile, "data_filter"), "betik Python 3.10.12+ ister (GitHub'ın macOS 3.10'u 3.10.11)")
class TestYayinHazirla(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-yayin-"))
        self.src = self.tmp / "gelistirme"
        self.src.mkdir()
        git(self.src, "init", "-q", "-b", "main")
        git(self.src, "config", "user.name", "Test")
        git(self.src, "config", "user.email", "test@example.invalid")
        self.write("README.md", "# Proje\nIletisim: destek@example.com\n")
        self.write("src/paket/__init__.py", "x = 1\n")
        self.write("ekip/gorev.md", "yerel yol " + EV + "birisi/proje\n")
        self.write(".demo/cikti.txt", "demo\n")
        self.commit()
        self.hedef = self.tmp / "yayin"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, text):
        p = self.src / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def commit(self):
        git(self.src, "add", "-A")
        git(self.src, "commit", "-q", "-m", "c")

    def run_script(self, *extra):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = yh.main(["--kaynak", str(self.src), "--hedef", str(self.hedef), "--wheel-yok", *extra])
        return code, buf.getvalue()

    def test_clean_export_excludes_dev_folders_and_does_not_commit(self):
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        self.assertTrue((self.hedef / "README.md").is_file())
        self.assertTrue((self.hedef / "src/paket/__init__.py").is_file())
        self.assertFalse((self.hedef / "ekip").exists())
        self.assertFalse((self.hedef / ".demo").exists())
        self.assertTrue((self.hedef / ".git").is_dir())
        log = subprocess.run(["git", "-C", str(self.hedef), "log"], capture_output=True, text=True)
        self.assertNotEqual(log.returncode, 0, "hedefte commit olmamali")

    def test_uncommitted_changes_stop(self):
        self.write("README.md", "degisti\n")
        code, out = self.run_script()
        self.assertEqual(code, 2)
        self.assertIn("commit", out)
        self.assertFalse(self.hedef.exists())

    def test_findings_hide_matched_text(self):
        self.write("docs/a.md", "yol: " + EV + "gizliad/belge\neposta: gizli.kisi" + AT + "posta.test\n"
                                "anahtar: " + "ghp_" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345\nozel: GizliSoyad burada\n")
        self.commit()
        desen = self.tmp / "desenler.txt"
        desen.write_text("# yorum\ngizlisoyad\n", encoding="utf-8")
        code, out = self.run_script("--desenler", str(desen))
        self.assertEqual(code, 1)
        for sinif in ("ev-dizini-yolu", "e-posta", "anahtar-bicimi", "kullanici-deseni-1"):
            self.assertIn(sinif, out)
        for gizli in ("gizliad", "gizli.kisi", "posta.test", "ghp_ABC", "GizliSoyad"):
            self.assertNotIn(gizli, out)
        self.assertIn("docs/a.md:1", out)

    def test_allowed_addresses_and_placeholders_are_not_findings(self):
        self.write("docs/b.md", "noreply@anthropic.com, yedek@hedef.example ve test@example.invalid; C:\\Users\\<ad>\\ ve /home/$USER/\n")
        self.commit()
        code, out = self.run_script()
        self.assertEqual(code, 0, out)

    def test_existing_repo_target_keeps_git_and_removes_deleted_files(self):
        self.assertEqual(self.run_script()[0], 0)
        (self.hedef / ".git" / "isaret").write_text("x")
        (self.src / "src/paket/__init__.py").unlink()
        self.write("src/paket/yeni.py", "y = 2\n")
        self.commit()
        self.assertEqual(self.run_script()[0], 0)
        self.assertTrue((self.hedef / ".git" / "isaret").exists())
        self.assertFalse((self.hedef / "src/paket/__init__.py").exists())
        self.assertTrue((self.hedef / "src/paket/yeni.py").exists())

    def test_non_repo_non_empty_target_needs_force(self):
        self.hedef.mkdir()
        (self.hedef / "baska.txt").write_text("x")
        code, _ = self.run_script()
        self.assertEqual(code, 2)
        self.assertTrue((self.hedef / "baska.txt").exists())
        code, _ = self.run_script("--zorla")
        self.assertEqual(code, 0)
        self.assertFalse((self.hedef / "baska.txt").exists())

    def test_exclusion_list(self):
        for yol in ("ekip/x.md", "ekip", ".demo/a", "yayin/README.md", ".venv/bin/python"):
            self.assertTrue(yh.dislanan_mi(yol), yol)
        for yol in ("src/ekip.py", "docs/yayin.md", "README.md"):
            self.assertFalse(yh.dislanan_mi(yol), yol)

    def test_unsafe_targets_rejected_before_touching_anything(self):
        for hedef in (self.src, self.src.parent):
            with self.subTest(hedef=hedef):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    code = yh.main(["--kaynak", str(self.src), "--hedef", str(hedef), "--wheel-yok"])
                self.assertEqual(code, 2)
                self.assertIn("Geçersiz hedef", buf.getvalue())
        self.assertTrue((self.src / "ekip" / "gorev.md").is_file(), "kaynak silinmemeli")

    def test_missing_pattern_file_is_clean_error(self):
        code, out = self.run_script("--desenler", str(self.tmp / "yok.txt"))
        self.assertEqual(code, 2)
        self.assertIn("Desen dosyası yok", out)
        self.assertNotIn("Traceback", out)

    def test_more_key_formats_binary_and_high_risk_files(self):
        anahtarlar = ["gho_" + "A" * 30, "AIza" + "B" * 35, "glpat-" + "C" * 22,
                      "-----BEGIN OPENSSH " + "PRIVATE KEY-----"]
        self.write("docs/k.md", "\n".join(anahtarlar) + "\n")
        (self.src / "docs" / "veri.bin").write_bytes(b"\x00\x01" + (EV + "gizliad/").encode())
        self.write("anahtar.pem", "icerik onemsiz\n")
        self.commit()
        code, out = self.run_script()
        self.assertEqual(code, 1)
        for no in range(1, 5):
            self.assertIn(f"docs/k.md:{no}  [anahtar-bicimi]", out)
        self.assertIn("anahtar.pem:0  [yuksek-riskli-dosya]", out)
        self.assertIn("taranmadi: docs/veri.bin", out)
        for parca in ("gho_A", "AIza", "glpat", "OPENSSH"):
            self.assertNotIn(parca, out)

    def test_file_names_and_path_variants(self):
        self.write("notlar/gizlisoyad-ozel.md", "temiz\n")
        self.write("docs/w.md", "C:/Us" + "ers/birisi\n'" + EV + "birisi'\nx.noreply" + AT + "anthropic.com\n")
        self.commit()
        desen = self.tmp / "d.txt"
        desen.write_text("GizliSoyad\n", encoding="utf-8")
        code, out = self.run_script("--desenler", str(desen))
        self.assertEqual(code, 1)
        self.assertIn("[kullanici-deseni-1]", out)
        self.assertIn("docs/w.md:1  [ev-dizini-yolu]", out)
        self.assertIn("docs/w.md:2  [ev-dizini-yolu]", out)
        self.assertIn("docs/w.md:3  [e-posta]", out, "izinli tam adresin alt dizgesi izinli sayilmaz")

    def test_egg_info_excluded(self):
        self.assertTrue(yh.dislanan_mi("src/theaipanel.egg-info/PKG-INFO"))
        self.assertFalse(yh.dislanan_mi("src/theaipanel/veri/x.md"))


if __name__ == "__main__":
    unittest.main()
