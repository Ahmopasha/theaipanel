"""Claude Code'un yanıt biçimi seçeneği (--json-schema): şema CLI'a da verilir, eski sürümde eskisi gibi çalışır."""
import json
import os
import pathlib
import stat
import sys
import tempfile
import unittest

import jsonschema

from theaipanel.adapters import call_with_retry
from theaipanel.adapters.base import FailureKind
from theaipanel.adapters.claude import SEMAYA_UYMADI, ClaudeAdapter, cli_semasi
from theaipanel.gorevler import GorevliAdaptor
from theaipanel.jsonx import load_schema

SEMA = {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": "deneme", "type": "object",
        "required": ["ad"], "additionalProperties": False, "properties": {"ad": {"type": "string", "minLength": 1}}}

# Sahte CLI: aldığı argümanları kaydeder, sırayla hazır yanıtları verir (model çağrılmaz).
CLI = """#!{python}
import json, pathlib, sys
kok = pathlib.Path({kok!r})
sys.stdin.read()
n = len(list(kok.glob("cagri-*.json"))) + 1
(kok / f"cagri-{{n}}.json").write_text(json.dumps(sys.argv[1:]))
ayar = json.loads((kok / "ayar.json").read_text())
if "--json-schema" in sys.argv and ayar.get("red"):
    sys.stderr.write(ayar["red"])
    sys.exit(1)
yanitlar = ayar["yanitlar"]
print(json.dumps(yanitlar[min(n, len(yanitlar)) - 1]))
sys.exit(ayar.get("cikis", 0))
"""


def zarf(**k):
    return {"type": "result", "subtype": "success", "is_error": False, **k}


@unittest.skipIf(os.name == "nt", "sahte CLI kabuk betiği olarak çalışır")
class JsonSemasi(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.tmp = pathlib.Path(gecici.name).resolve()
        self.cli = self.tmp / "claude"
        self.cli.write_text(CLI.format(python=sys.executable, kok=str(self.tmp)), encoding="utf-8")
        self.cli.chmod(self.cli.stat().st_mode | stat.S_IXUSR)

    def cagir(self, yanitlar, *, sema=SEMA, sar=None, retries=1, edit=False, **ayar):
        (self.tmp / "ayar.json").write_text(json.dumps({"yanitlar": yanitlar, **ayar}), encoding="utf-8")
        a = ClaudeAdapter(str(self.cli), "m", str(self.tmp / "calls"), **({"edit": True} if edit else {}))
        sonuc = call_with_retry(sar(a) if sar else a, "istem", 20, schema=sema, retries=retries,
                                raw_dir=self.tmp / "raw")
        cagrilar = [json.loads(p.read_text()) for p in sorted(self.tmp.glob("cagri-*.json"))]
        return sonuc, cagrilar

    def test_semali_cagri_structured_output_alanini_okur(self):
        sonuc, (argv,) = self.cagir([zarf(result="Yanıt hazır.", structured_output={"ad": "şema"})])
        self.assertEqual((sonuc.ok, sonuc.data, sonuc.attempts), (True, {"ad": "şema"}, 1))
        giden = json.loads(argv[argv.index("--json-schema") + 1])
        self.assertNotIn("$schema", giden)                   # CLI bu satırla hiç başlamıyor
        self.assertEqual(giden["required"], ["ad"])
        # Yalıtım aynı: araçlar kapalı, güvenli kip açık.
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertIn("--safe-mode", argv)
        self.assertEqual(SEMA["$schema"][:5], "https")       # paketin şeması değişmedi

    def test_alan_yoksa_metin_eskisi_gibi_okunur(self):
        sonuc, _ = self.cagir([zarf(result='Buyurun: {"ad": "metin"}')])
        self.assertEqual((sonuc.ok, sonuc.data), (True, {"ad": "metin"}))

    def test_panelin_kendi_denetimi_surer(self):
        # CLI uymayan bir nesne verse bile kabul edilmez; notla bir kez daha denenir.
        sonuc, cagrilar = self.cagir([zarf(structured_output={"ad": ""}), zarf(structured_output={"ad": "tamam"})])
        self.assertEqual((sonuc.ok, sonuc.data, sonuc.attempts), (True, {"ad": "tamam"}, 2))
        self.assertEqual(sonuc.attempt_log[0]["outcome"], FailureKind.FORMAT.value)
        self.assertEqual(len(cagrilar), 2)

    def test_eski_surum_secenegi_tanimiyorsa_ayni_cagri_seceneksiz(self):
        for red in ("error: unknown option '--json-schema'\n",
                    "Error: --json-schema is not a valid JSON Schema: no schema with key or ref\n"):
            with self.subTest(red=red):
                for p in self.tmp.glob("cagri-*.json"):
                    p.unlink()
                sonuc, cagrilar = self.cagir([zarf(result='{"ad": "eski"}')], red=red)
                self.assertEqual((sonuc.ok, sonuc.data, sonuc.attempts), (True, {"ad": "eski"}, 1))
                self.assertIn("--json-schema", cagrilar[0])
                self.assertNotIn("--json-schema", cagrilar[1])

    def test_baska_hatada_cagri_yinelenmez(self):
        sonuc, cagrilar = self.cagir([zarf(subtype="error_during_execution", is_error=True, result="olmadı")],
                                     retries=0, cikis=1)
        self.assertFalse(sonuc.ok)
        self.assertEqual(len(cagrilar), 1)

    def test_cli_uyduramazsa_bicim_hatasi_ve_eski_yoldan_yeniden(self):
        sonuc, cagrilar = self.cagir([zarf(subtype=SEMAYA_UYMADI, is_error=True), zarf(result='{"ad": "ikinci"}')])
        self.assertEqual((sonuc.ok, sonuc.data, sonuc.attempts), (True, {"ad": "ikinci"}, 2))
        self.assertEqual(sonuc.attempt_log[0]["outcome"], FailureKind.FORMAT.value)
        self.assertNotIn("--json-schema", cagrilar[1])
        istem2 = (self.tmp / "raw" / "call.try2.stdin").read_text(encoding="utf-8")
        self.assertIn("ÖNCEKİ DENEME GEÇERSİZDİ", istem2)
        self.assertNotIn("işaret satır", istem2)             # o not yalnızca metin düzelticisi içindir

    def test_semasiz_gorevli_ve_duzelticide_secenek_yok(self):
        _, (argv,) = self.cagir([zarf(result="düz yanıt")], sema=None)
        self.assertNotIn("--json-schema", argv)
        (self.tmp / "cagri-1.json").unlink()
        # Yazım görevindeki hakem JSON değil satır yazar: panel sonradan çevirir.
        sonuc, (argv,) = self.cagir([zarf(result="yanlis -> yanlış")], sema=load_schema("review"),
                                    sar=lambda a: GorevliAdaptor(a, "Bu yanlis bir sözcük."))
        self.assertTrue(sonuc.ok, sonuc.error)
        self.assertNotIn("--json-schema", argv)
        (self.tmp / "cagri-1.json").unlink()
        _, (argv,) = self.cagir([zarf(result='{"ad": "x"}')], edit=True)
        self.assertNotIn("--json-schema", argv)

    def test_paketteki_semalar_draft07_ile_de_gecerli(self):
        from theaiworkers import istemler
        semalar = [load_schema("review"), load_schema("editor")]
        semalar += [v for k, v in vars(istemler).items() if k.endswith("SEMASI") and isinstance(v, dict)]
        self.assertGreater(len(semalar), 4)
        for sema in semalar:
            jsonschema.Draft7Validator.check_schema(json.loads(cli_semasi(sema)))


if __name__ == "__main__":
    unittest.main()
