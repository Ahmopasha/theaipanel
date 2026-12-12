"""Y3: kullanım özeti (kullanim.jsonl) ve isteğe bağlı çalışma başına sınırlar."""
import io
import json
import os
import pathlib
import shutil
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from unittest import mock

from theaipanel import cli, dil, gitops, gunluk, kullanim, loop
from theaipanel import round as rnd


def sonuc(usage, ok=True):
    return types.SimpleNamespace(model="m", ok=ok, duration_s=1.5, usage=usage)


class TestNormallestir(unittest.TestCase):
    def test_known_shapes(self):
        claude = {"input_tokens": 10, "output_tokens": 20, "cache_read_input_tokens": 300, "total_cost_usd": 0.12}
        self.assertEqual(kullanim.normallestir(claude),
                         {"girdi": 10, "cikti": 20, "onbellek": 300, "dusunme": None, "maliyet_usd": 0.12})
        codex = {"input_tokens": 100, "cached_input_tokens": 40, "output_tokens": 5, "reasoning_output_tokens": 3}
        self.assertEqual(kullanim.normallestir(codex)["dusunme"], 3)
        gemini = {"promptTokenCount": 7, "candidatesTokenCount": 8}
        self.assertEqual((kullanim.normallestir(gemini)["girdi"], kullanim.normallestir(gemini)["cikti"]), (7, 8))
        for bos in (None, [], {"output_chars": 12}, {"input_tokens": True}):
            self.assertIsNone(kullanim.normallestir(bos)["girdi"])

    def test_limits_parsing(self):
        self.assertEqual(kullanim.limitler({"limits": {"calls_per_work": "5", "tokens_per_work": None}}),
                         {"calls_per_work": 5})
        self.assertEqual(kullanim.limitler({"limits": {"calls_per_work": 0, "tokens_per_work": "x"}}), {})
        self.assertEqual(kullanim.limitler({}), {})


class TestKayitVeSinir(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix="panel-kullanim-"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def test_no_context_writes_nothing(self):
        kullanim.kaydet("claude", "editor.try1", self.dir / "tur-01" / "raw", sonuc({"input_tokens": 1}))
        self.assertFalse((self.dir / kullanim.DOSYA).exists())
        self.assertIsNone(kullanim.ayir())

    def test_summary_by_round_and_role(self):
        with kullanim.calisma(self.dir, {}):
            kullanim.kaydet("claude", "A.try1", self.dir / "tur-01" / "raw", sonuc({"input_tokens": 100, "output_tokens": 50}))
            kullanim.kaydet("claude", "A.try2", self.dir / "tur-01" / "raw", sonuc({"input_tokens": 10, "output_tokens": 5}))
            kullanim.kaydet("kimi", "editor.try1", self.dir / "tur-02" / "raw", sonuc(None))
            kullanim.kaydet("codex", "son-sinav-20261202-101010.try1", self.dir / "son-sinav" / "raw",
                            sonuc({"input_tokens": 1, "output_tokens": 1}))
        o = kullanim.ozet(self.dir)
        self.assertEqual(o["toplam"]["cagri"], 4)
        self.assertEqual(o["toplam"]["token"], 167)
        self.assertEqual(o["toplam"]["token_bilinmeyen"], 1)
        self.assertEqual(o["turlar"]["1"]["token"], 165)
        self.assertEqual(o["roller"]["A"]["cagri"], 2)
        self.assertIn("son-sinav", o["roller"])
        metin = "\n".join(kullanim.satirlar(self.dir, {"limits": {"calls_per_work": 5}}))
        self.assertIn("Model çağrısı: 4", metin)
        self.assertIn("1 çağrıda CLI token sayısı bildirmedi", metin)
        self.assertIn("Sınır: çağrı 4/5 (%80)", metin)
        # Markdown'da notlar kendi paragrafında; tablo satırına ya da bir önceki satıra yapışmaz.
        self.assertIn("\n\n1 çağrıda CLI token sayısı bildirmedi", metin)
        self.assertRegex(metin, r"\|\n\n- Sınır: çağrı 4/5")
        self.assertEqual(len(kullanim.uyarilar(self.dir, {"limits": {"calls_per_work": 5}})), 1)
        self.assertEqual(kullanim.uyarilar(self.dir, {"limits": {"calls_per_work": 100}}), [])

    def test_limit_blocks_and_is_logged_override_allows(self):
        cfg = {"limits": {"tokens_per_work": 100}}
        with kullanim.calisma(self.dir, cfg):
            kullanim.kaydet("claude", "A.try1", self.dir / "tur-01" / "raw", sonuc({"input_tokens": 90, "output_tokens": 20}))
            engel = kullanim.ayir()
            self.assertIsNotNone(kullanim.ayir())
        self.assertIn("token 110/100", engel)
        self.assertIn("--over-limit", engel.splitlines()[1])
        self.assertNotIn("theaipanel", engel.splitlines()[0], "ilk satir web arayuzunde de gorunur")
        olaylar = [k["olay"] for k in gunluk.oku(self.dir)]
        self.assertEqual(olaylar.count("kota_asildi"), 1, "bir calistirmada bir kez")
        with kullanim.calisma(self.dir, cfg, asim_onayli=True):
            self.assertIsNone(kullanim.ayir())
        self.assertEqual(gunluk.oku(self.dir)[-1]["olay"], "sinir_asimi_onaylandi")

    def test_parallel_reservations_respect_call_limit(self):
        import concurrent.futures, contextvars
        with kullanim.calisma(self.dir, {"limits": {"calls_per_work": 3}}):
            with concurrent.futures.ThreadPoolExecutor(8) as pool:
                isler = [pool.submit(contextvars.copy_context().run, kullanim.ayir) for _i in range(8)]
                sonuclar = [f.result() for f in isler]
        self.assertEqual(sum(r is None for r in sonuclar), 3)

    def test_retry_stops_when_limit_reached_mid_attempts(self):
        from theaipanel.adapters import FakeAdapter, call_with_retry
        sahte = FakeAdapter(responses=("json degil",), isolation_root=str(self.dir.parent / (self.dir.name + "-calls")))
        self.addCleanup(shutil.rmtree, self.dir.parent / (self.dir.name + "-calls"), ignore_errors=True)
        with kullanim.calisma(self.dir, {"limits": {"calls_per_work": 1}}):
            res = call_with_retry(sahte, "istem", 5, schema={"type": "object"}, retries=3,
                                  raw_dir=self.dir / "tur-01" / "raw", label="A")
        self.assertEqual(sahte.calls, 1)
        self.assertFalse(res.ok)
        self.assertIn("kullanım sınırı aşıldı", res.error)
        kayit = kullanim.oku(self.dir)
        self.assertEqual(len(kayit), 1)
        self.assertFalse(kayit[0]["ok"], "sema hatasiyla reddedilen deneme ok=False yazilir")

    def test_limit_message_survives_ui_filter(self):
        from theaipanel.ui import api
        cfg = {"limits": {"calls_per_work": 1}}
        with kullanim.calisma(self.dir, cfg):
            kullanim.kaydet("claude", "A.try1", self.dir / "tur-01" / "raw", sonuc(None))
            engel = kullanim.ayir()
        gorunen = []
        api._arayuz_cikisi(self.dir, lambda out: out(engel) or 1, {})(gorunen.append)
        self.assertTrue(any("kullanım sınırı aşıldı" in x for x in gorunen), gorunen)
        self.assertFalse(any("--over-limit" in x for x in gorunen))

    def test_limits_bool_and_non_dict(self):
        self.assertEqual(kullanim.limitler({"limits": {"calls_per_work": True}}), {})
        self.assertEqual(kullanim.limitler({"limits": 50}), {})


class TestUctanUca(unittest.TestCase):
    def setUp(self):
        self.saved = dil.current()
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-kullanim-e2e-"))
        self.works = self.tmp / "works"
        self.cfg = self.tmp / "config.yaml"
        self.patches = [mock.patch.object(rnd, "RUNS_DIR", self.works), mock.patch.object(loop, "RUNS_DIR", self.works),
                        mock.patch.object(gitops, "ENABLED", False)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)
        dil.set_language(self.saved)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"THEAIPANEL_LANG": "tr"}), redirect_stdout(buf):
            code = cli.main(["--config", str(self.cfg), *argv])
        return code, buf.getvalue()

    def test_fake_run_records_usage_and_limit_stops_next_call(self):
        self.assertEqual(self.run_cli("init", "--fake")[0], 0)
        self.cfg.write_text(self.cfg.read_text(encoding="utf-8") + f"\nworks_dir: {self.works}\n"
                            f"isolation_root: {self.tmp / 'calls'}\nlimits:\n  calls_per_work: 4\n", encoding="utf-8")
        self.assertEqual(self.run_cli("new", "yedek", "--showcase")[0], 0)
        work = next(self.works.iterdir())
        code, out = self.run_cli("review", work.name, "--rubric", "genel")
        self.assertEqual(code, 0, out)
        kayitlar = kullanim.oku(work)
        self.assertEqual(len(kayitlar), 4, "3 hakem + editor")
        self.assertEqual({k["tur"] for k in kayitlar}, {1})
        self.assertIn("## Kullanım", (work / "summary.md").read_text(encoding="utf-8"))

        code, out = self.run_cli("continue", work.name, "--accept-all")  # revizör çağrısı sınır yüzünden yapılmaz
        self.assertNotEqual(code, 0)
        self.assertIn("kullanım sınırı aşıldı", out)
        self.assertEqual(len(kullanim.oku(work)), 4)
        self.assertIn("kota_asildi", [k["olay"] for k in gunluk.oku(work)])

        code, out = self.run_cli("continue", work.name, "--over-limit", "--accept-all")
        self.assertNotIn("kullanım sınırı aşıldı", out)
        self.assertGreater(len(kullanim.oku(work)), 4)
        code, out = self.run_cli("status", work.name)
        self.assertIn("Kullanım sınırı: çağrı", out)


if __name__ == "__main__":
    unittest.main()
