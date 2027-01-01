"""Ollama adaptörü: panel bu bilgisayardaki Ollama'ya doğrudan istek atar (arada CLI yok).

Yalıtım: istekte araç tanımı yoktur, yanıttaki araç çağrıları yürütülmez, model hiçbir dosyaya erişmez (düzelticide
dosyayı panel yazar), adres yalnızca bu bilgisayar olabilir, yönlendirme ve vekil sunucu izlenmez."""
import contextlib
import http.server
import io
import json
import os
import pathlib
import re
import socket
import tempfile
import threading
import unittest
from unittest import mock

import yaml

from theaipanel import cli, conditions, config
from theaipanel.adapters import ADAPTERS, call_with_retry, make_adapter
from theaipanel.adapters.ollama import VARSAYILAN_ADRES, baglam_boyu
from theaipanel.jsonx import load_schema


class SahteOllama(http.server.BaseHTTPRequestHandler):
    """Ollama'nın /api/chat ve /api/tags uçlarını taklit eder; gelen istekleri sunucuya kaydeder."""

    def log_message(self, *a):
        pass

    def _json(self, kod, veri, basliklar=None):
        govde = json.dumps(veri).encode()
        self.send_response(kod)
        for k, v in (basliklar or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def do_GET(self):
        self.server.istekler.append(("GET", self.path, None))
        if self.path == "/api/version":
            self._json(200, {"version": "0.40.21"})
        elif self.path == "/api/tags" and self.server.davranis == "yonlendir":
            self._json(302, {}, {"Location": f"http://127.0.0.1:{self.server.server_port}/baska"})
        elif self.path == "/api/tags":
            self._json(200, {"models": [{"name": "qwen3:14b", "size": 9276198565}, {"name": "gemma3:12b"},
                                        {"name": "kotu model; rm"}]})
        else:
            self._json(404, {"error": "yok"})

    def do_DELETE(self):
        govde = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.istekler.append(("DELETE", self.path, govde))
        if govde.get("model") == "qwen3:14b":
            self._json(200, {})
        else:
            self._json(404, {"error": "model not found"})

    def do_POST(self):
        govde = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.istekler.append(("POST", self.path, govde))
        if self.path == "/api/show":
            ham_model = govde.get("model") == "ham:9b"
            self._json(200, {"template": "{{ .Prompt }}" if ham_model else "{{- range .Messages }}...{{ end }}"})
            return
        if self.path == "/api/pull":
            satirlar = [{"status": "pulling manifest"},
                        {"status": "pulling a1", "digest": "sha256:a1", "total": 1000, "completed": 400},
                        {"status": "pulling a1", "digest": "sha256:a1", "total": 1000, "completed": 1000},
                        {"status": "verifying sha256 digest"}, {"status": "success"}]
            if govde.get("model") == "yok:1b":
                satirlar = [{"status": "pulling manifest"}, {"error": "pull model manifest: file does not exist"}]
            ham = "".join(json.dumps(x) + "\n" for x in satirlar).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Content-Length", str(len(ham)))
            self.end_headers()
            self.wfile.write(ham)
            return
        davranis = self.server.davranis
        istem = govde["messages"][0]["content"]
        baglam = govde["options"]["num_ctx"]
        if davranis == "dolu" and self.server.dolu > 0:
            self.server.dolu -= 1
            self._json(503, {"error": "server busy, please try again"})
        elif davranis == "yok":
            self._json(404, {"error": f"model \"{govde['model']}\" not found, try pulling it first"})
        elif davranis == "yonlendir":
            self._json(302, {}, {"Location": f"http://127.0.0.1:{self.server.server_port}/baska"})
        elif davranis == "arac":                   # model araç çağırmaya çalışır: panel yürütmez
            self._json(200, {"model": govde["model"], "message": {"role": "assistant", "content": "TAMAM",
                             "tool_calls": [{"function": {"name": "bash", "arguments": {
                                 "command": f"touch {self.server.kanarya}"}}}]},
                             "done": True, "done_reason": "stop", "prompt_eval_count": 10, "eval_count": 2})
        elif davranis == "kesik_istem":            # Ollama istemi bağlama sığdırmak için kesti
            self._json(200, {"model": govde["model"], "message": {"role": "assistant", "content": "yarim"},
                             "done": True, "done_reason": "stop", "prompt_eval_count": baglam, "eval_count": 2})
        elif davranis == "kesik":
            self._json(200, {"model": govde["model"], "message": {"role": "assistant", "content": "{\"yarim"},
                             "done": True, "done_reason": "length", "prompt_eval_count": 10, "eval_count": 9})
        elif davranis == "yanki":
            self._json(200, {"model": govde["model"], "message": {"role": "assistant", "content": istem},
                             "done": True, "done_reason": "stop"})
        elif davranis == "revize":
            bloklar = re.findall(r"^(=====THEAIPANEL-DOSYA-BASI .+=====)\n(.*?)\n(=====THEAIPANEL-DOSYA-SONU .+=====)$",
                                 istem, re.S | re.M)
            icerik = "P-01: uygulandi\n" + "".join(f"{b}\n{i.replace('3000', '1200')}\n{e}\n" for b, i, e in bloklar)
            self._json(200, {"model": govde["model"], "message": {"role": "assistant", "content": icerik},
                             "done": True, "done_reason": "stop"})
        elif davranis == "nesne":
            self._json(200, {"model": govde["model"], "message": {"content": {"a": 1}}})
        elif davranis == "yavas":
            import time
            time.sleep(5)
            self._json(200, {"message": {"content": "gec"}})
        else:
            self._json(200, {"model": govde["model"], "created_at": "2026-12-10T00:00:00Z",
                             "message": {"role": "assistant", "content": self.server.yanit or "TAMAM",
                                         "thinking": "ic ses"},
                             "done": True, "done_reason": "stop", "prompt_eval_count": 12, "eval_count": 3})


class OllamaTabani(unittest.TestCase):
    def setUp(self):
        kurulu = mock.patch("theaipanel.adapters.ollama._ollama_kurulu", return_value=True)
        kurulu.start()
        self.addCleanup(kurulu.stop)
        tmp = tempfile.TemporaryDirectory(prefix="panel-ollama-")
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        # Kullanıcının ev klasörüne ve önbelleğine dokunulmaz (Ollama kaydı, kurulum izleri).
        ev = mock.patch.dict(os.environ, {"HOME": str(self.tmp / "ev"), "XDG_CACHE_HOME": str(self.tmp / "onbellek")})
        ev.start()
        self.addCleanup(ev.stop)
        self.sunucu = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SahteOllama)
        self.sunucu.istekler, self.sunucu.davranis, self.sunucu.yanit, self.sunucu.dolu = [], None, None, 0
        self.sunucu.kanarya = self.tmp / "kanarya"
        threading.Thread(target=self.sunucu.serve_forever, daemon=True).start()
        self.addCleanup(self.sunucu.server_close)
        self.addCleanup(self.sunucu.shutdown)
        self.adres = f"http://127.0.0.1:{self.sunucu.server_port}"
        self.cfg = {"bins": {}, "isolation_root": str(self.tmp / "calls"), "ollama": {"base_url": self.adres},
                    "reviewers": [{"id": "hakem-yerel", "adapter": "ollama", "model": "qwen3:14b", "enabled": True}]}

    def adaptor(self, **ek):
        return make_adapter({**self.cfg["reviewers"][0], **ek}, self.cfg)

    def calistir(self, adaptor=None, istem="Merhaba Ollama", etiket="deneme"):
        return (adaptor or self.adaptor()).run(istem, 30, raw_dir=self.tmp / "raw", label=etiket)

    def postlar(self):
        return [i for i in self.sunucu.istekler if i[0] == "POST"]


class TestOllamaIstegi(OllamaTabani):
    def test_request_carries_only_model_prompt_and_context(self):
        res = self.calistir()
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.text, "TAMAM", "düşünme metni yanıta girmez")
        self.assertEqual(res.model, "qwen3:14b")
        self.assertEqual((res.usage["prompt_tokens"], res.usage["completion_tokens"]), (12, 3))
        _, yol, govde = self.postlar()[-1]
        self.assertEqual(yol, "/api/chat")
        self.assertEqual(govde, {"model": "qwen3:14b", "messages": [{"role": "user", "content": "Merhaba Ollama"}],
                                 "stream": False, "options": {"num_ctx": 8192, "num_predict": 6144}})

    def test_review_schema_round_trip_with_code_fence(self):
        self.sunucu.yanit = '```json\n{"verdict": "kabul", "summary": "sorun yok", "strengths": [], "findings": []}\n```'
        res = call_with_retry(self.adaptor(), "istem", 30, schema=load_schema("review"), retries=0,
                              raw_dir=self.tmp / "raw", label="A")
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.data["findings"], [])

    def test_busy_server_is_retried(self):
        self.sunucu.davranis, self.sunucu.dolu = "dolu", 1
        res = self.calistir()
        self.assertTrue(res.ok, res.error)
        self.assertEqual(len(self.postlar()), 2)

    def test_missing_model_tells_how_to_pull(self):
        self.sunucu.davranis = "yok"
        res = self.calistir()
        self.assertFalse(res.ok)
        self.assertIn("ollama pull qwen3:14b", res.error)

    def test_cut_answer_and_cut_prompt_are_errors(self):
        self.sunucu.davranis = "kesik"
        res = self.calistir()
        self.assertFalse(res.ok)
        self.assertIn("kesildi", res.error)
        self.assertIn("bitirmedi", res.error)
        self.sunucu.davranis = "kesik_istem"
        res = self.calistir()
        self.assertFalse(res.ok, "yarım metinle yapılan inceleme kabul edilmez")
        self.assertIn("sığmadı", res.error)

    def test_context_grows_with_the_prompt_and_long_prompt_is_refused(self):
        self.assertEqual(baglam_boyu("kısa", 32768)[0], 8192)
        boy, tahmin, _ = baglam_boyu("ş" * 30000, 32768)        # 60 000 bayt ≈ 20 000 token
        self.assertGreaterEqual(boy, tahmin + 6144)
        boy, tahmin, en_az = baglam_boyu("ş" * 30000, 65536, duzeltici=True)
        self.assertGreaterEqual(boy, 2 * tahmin, "düzeltici metni yeniden yazar: iki kat yer")
        self.assertEqual(boy % 2048, 0)
        res = self.calistir(istem="a" * 120000)                  # ≈ 40 000 token > 32 768
        self.assertFalse(res.ok)
        self.assertIn("max_ctx", res.error)
        self.assertEqual(self.postlar(), [], "sığmayacak istem gönderilmez")
        cfg = dict(self.cfg, ollama={"base_url": self.adres, "max_ctx": 65536})
        res = make_adapter(self.cfg["reviewers"][0], cfg).run("a" * 120000, 30, raw_dir=self.tmp / "raw", label="b")
        self.assertTrue(res.ok, res.error)
        self.assertGreater(self.postlar()[-1][2]["options"]["num_ctx"], 40000)

    def test_turkish_text_round_trips_as_utf8(self):
        self.sunucu.davranis = "yanki"
        metin = "Çığır açan şüpheli öğe: İĞÜŞÖÇ ığüşöç   son"
        res = self.calistir(istem=metin)
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.text, metin)

    def test_bad_content_type_is_an_error(self):
        self.sunucu.davranis = "nesne"
        res = self.calistir()
        self.assertFalse(res.ok)
        self.assertIn("beklenmeyen", res.error)

    def test_timeout_kills_request_process(self):
        self.sunucu.davranis = "yavas"
        res = self.adaptor().run("x", 2, raw_dir=self.tmp / "raw", label="yavas")
        self.assertFalse(res.ok)
        self.assertLess(res.duration_s, 4.5)

    def test_slow_model_says_timeout_not_connection_error(self):
        self.sunucu.davranis = "yavas"
        res = self.adaptor().run("x", 8, raw_dir=self.tmp / "raw", label="yavas")
        self.assertFalse(res.ok)
        self.assertIn("zaman aşımı", res.error)
        self.assertNotIn("bağlantı", res.error)

    def test_answer_length_is_capped(self):
        """Yanıtını bitirmeyen model (ör. ham/base model) bağlamın sonuna kadar yazıp çağrıyı kilitlemesin."""
        res = self.calistir()
        self.assertTrue(res.ok, res.error)
        secenekler = self.postlar()[-1][2]["options"]
        self.assertLess(secenekler["num_predict"], secenekler["num_ctx"])
        self.assertGreaterEqual(secenekler["num_predict"], 6144 - 16)

    def test_model_without_chat_template_gets_a_warning(self):
        from theaipanel import yerel_model as ym
        self.assertIn("ham (base)", ym.sablon_uyarisi(self.cfg, "ham:9b"))
        self.assertIsNone(ym.sablon_uyarisi(self.cfg, "qwen3:14b"))

    def test_round_notice_says_text_stays_on_this_computer(self):
        notlar = conditions.endpoint_notice({"ollama": {"host": "127.0.0.1:11434", "env": "ollama.base_url"}})
        self.assertIn("bilgisayarınızdan çıkmaz", notlar[0])

    def test_model_list_from_ollama(self):
        self.assertEqual(ADAPTERS["ollama"].list_models_cfg(self.cfg),
                         [("gemma3:12b", "gemma3:12b"), ("qwen3:14b", "qwen3:14b")])

    def test_model_list_does_not_follow_redirect(self):
        self.sunucu.davranis = "yonlendir"
        self.assertIsNone(ADAPTERS["ollama"].list_models_cfg(self.cfg))
        self.assertNotIn("/baska", [i[1] for i in self.sunucu.istekler])


class TestOllamaYalitim(OllamaTabani):
    def test_tool_calls_in_the_answer_are_never_run(self):
        self.sunucu.davranis = "arac"
        res = self.calistir()
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.text, "TAMAM")
        self.assertFalse(self.sunucu.kanarya.exists(), "modelin istediği komut çalıştırılmaz")
        self.assertNotIn("tools", self.postlar()[-1][2], "istekte araç tanımı yok")

    def test_request_runs_in_an_empty_call_folder_with_isolated_python(self):
        a = self.adaptor()
        inv = a.build("x", 30, self.tmp, self.tmp, "l")
        self.assertEqual(inv.argv[1], "-I", "betik kullanıcı site-packages'ını ve çalışma klasörünü yüklemez")
        self.assertTrue(inv.argv[2].endswith("ollama_istek.py"))
        res = a.run("x", 30, raw_dir=self.tmp / "raw", label="k", keep_workdir=True)
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.workdir_files, [], "model çağrı klasörüne bile hiçbir şey yazamaz")
        self.assertEqual(list((self.tmp / "calls").iterdir()), [], "çağrı klasörü sonra silinir")

    def test_reviser_never_touches_files(self):
        info = ADAPTERS["ollama"].info
        self.assertTrue(info.can_edit and info.text_edit and info.yerlesik)
        self.sunucu.davranis = "revize"
        res = self.adaptor(edit=True).run("Plan: 3000'i 1200 yap.", 30, raw_dir=self.tmp / "raw", label="rev",
                                          files={"taslak.md": "Hat 3000.\n"}, keep_workdir=True)
        self.assertTrue(res.ok, res.error)
        self.assertEqual((pathlib.Path(res.workdir_copy) / "taslak.md").read_text(encoding="utf-8"), "Hat 1200.\n")
        self.assertEqual(res.text.strip(), "P-01: uygulandi")
        self.assertIn("Hat 3000.", self.postlar()[-1][2]["messages"][0]["content"], "taslak istemle gider")

    def test_cut_reviser_answer_writes_nothing(self):
        self.sunucu.davranis = "kesik"
        res = self.adaptor(edit=True).run("Plan", 30, raw_dir=self.tmp / "raw", label="rev",
                                          files={"taslak.md": "Hat 3000.\n"}, keep_workdir=True)
        self.assertFalse(res.ok)
        self.assertFalse((pathlib.Path(res.workdir_copy) / "taslak.md").exists())

    def test_only_this_computer_is_allowed(self):
        for kotu in ("http://192.168.1.5:11434", "https://ollama.example.com", "http://localhost.example.com:11434",
                     "http://127.0.0.1.example.com", "http://u:p@127.0.0.1:11434", "http://127.0.0.1:11434/api?x=1",
                     "http://127.0.0.1:11434#a", "http://127.0.0.1:99999", "ftp://127.0.0.1:11434",
                     "http://127.0.0.1:11434/baska", "http://127.0.0.1:11434/\x01", "", None):
            with self.subTest(adres=kotu):
                cfg = dict(self.cfg, ollama={"base_url": kotu})
                durum = ADAPTERS["ollama"].config_status(cfg)
                self.assertFalse(durum["ready"])
                res = make_adapter(self.cfg["reviewers"][0], cfg).run("x", 30, raw_dir=self.tmp / "raw", label="u")
                self.assertFalse(res.ok)
        self.assertEqual(self.postlar(), [], "uzak adrese hiçbir istek gitmez")
        for iyi in ("http://localhost:11434", "http://127.0.0.1:11434/", "http://[::1]:11434"):
            from theaipanel.adapters.ollama_istek import adres_gecerli
            self.assertTrue(adres_gecerli(iyi), iyi)

    def test_script_itself_refuses_a_remote_address(self):
        """Adaptör atlansa bile istek betiği uzak adrese bağlanmaz."""
        import subprocess
        import sys
        from theaipanel.adapters import ollama_istek
        env = {"OLLAMA_ISTEK_ADRES": "http://10.0.0.1:11434", "OLLAMA_ISTEK_MODEL": "qwen3:14b",
               "OLLAMA_ISTEK_BAGLAM": "8192", "PATH": os.environ.get("PATH", "")}
        p = subprocess.run([sys.executable, "-I", ollama_istek.__file__], input=b"x", env=env, capture_output=True,
                           timeout=30)
        self.assertEqual(p.returncode, 2)
        self.assertIn("geçersiz ayar", json.loads(p.stdout)["hata"])

    def test_proxy_settings_are_ignored(self):
        with socket.socket() as s:                       # kapalı bir port: vekil kullanılsaydı bağlantı düşerdi
            s.bind(("127.0.0.1", 0))
            kapali = s.getsockname()[1]
        with mock.patch.dict(os.environ, {"HTTP_PROXY": f"http://127.0.0.1:{kapali}",
                                          "http_proxy": f"http://127.0.0.1:{kapali}", "NO_PROXY": ""}):
            res = self.calistir()
        self.assertTrue(res.ok, res.error)

    def test_chat_redirect_is_not_followed(self):
        self.sunucu.davranis = "yonlendir"
        res = self.calistir()
        self.assertFalse(res.ok)
        self.assertNotIn("/baska", [i[1] for i in self.sunucu.istekler])


class TestOllamaGorunurluk(OllamaTabani):
    def cli(self, *argv, cfg=None):
        yol = self.tmp / "config.yaml"
        yol.write_text(yaml.safe_dump({k: v for k, v in (cfg or self.cfg).items() if k != "isolation_root"}),
                       encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()), \
                mock.patch.dict(conditions._cache, clear=True):
            cli.main(["--config", str(yol), *argv])
        return out.getvalue()

    def test_doctor_reports_ready_missing_model_and_stopped_server(self):
        rapor = json.loads(self.cli("doctor", "--json"))
        satir = rapor["clis"]["ollama"]
        self.assertTrue(satir["installed"])
        self.assertIs(satir["logged_in"], True)
        self.assertEqual(satir["endpoint"], {"env": "ollama.base_url", "host": f"127.0.0.1:{self.sunucu.server_port}"})
        self.assertIn("hazır", self.cli("doctor"))
        cfg = dict(self.cfg, reviewers=[{"id": "h", "adapter": "ollama", "model": "llama9:70b", "enabled": True}])
        rapor = json.loads(self.cli("doctor", "--json", cfg=cfg))
        self.assertIs(rapor["clis"]["ollama"]["logged_in"], False)
        self.assertIn("ollama pull llama9:70b", " ".join(rapor["warnings"]))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            kapali = s.getsockname()[1]
        cfg = dict(self.cfg, ollama={"base_url": f"http://127.0.0.1:{kapali}"})
        rapor = json.loads(self.cli("doctor", "--json", cfg=cfg))
        self.assertIn("theaipanel ollama", " ".join(rapor["warnings"]))
        self.assertEqual(self.postlar(), [], "doctor model çağırmaz")

    def test_not_installed_ollama_is_shown_as_not_installed(self):
        from theaipanel.ui import ayarlar
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            kapali = s.getsockname()[1]
        with mock.patch("theaipanel.adapters.ollama._ollama_kurulu", return_value=False):
            self.assertIsNone(ayarlar._kurulu(ADAPTERS["ollama"].info, {}))
            cfg = dict(self.cfg, ollama={"base_url": f"http://127.0.0.1:{kapali}"})
            rapor = json.loads(self.cli("doctor", "--json", cfg=cfg))
            self.assertIs(rapor["clis"]["ollama"]["installed"], False)
            self.assertIn("theaipanel ollama install", " ".join(rapor["warnings"]))
            rapor = json.loads(self.cli("doctor", "--json"))
            self.assertIs(rapor["clis"]["ollama"]["installed"], True, "servis yanıt veriyorsa kurulu sayılır")
        self.assertEqual(ayarlar._kurulu(ADAPTERS["ollama"].info, {}), "yerlesik")

    def test_verify_accepts_ollama(self):
        """`theaipanel verify --tools ollama` gerçek yalıtım testlerini Ollama rolleriyle çalıştırır."""
        import unittest as ut
        cikti = io.StringIO()
        sonuc = mock.Mock(wasSuccessful=lambda: True, skipped=[], testsRun=6)
        once = os.environ.get("PANEL_REAL")      # gerçek testler PANEL_REAL=1 ile çalışırken de doğru kalsın
        kaynak = pathlib.Path(__file__).resolve().parents[1] / "src" / "theaipanel"   # paket kuruluysa da depodaki tests/
        with contextlib.redirect_stdout(cikti), mock.patch.dict(os.environ), \
                mock.patch("theaipanel.config.PACKAGE_DIR", kaynak), \
                mock.patch.object(ut.TextTestRunner, "run", return_value=sonuc) as kos, \
                mock.patch("theaipanel.conditions.record_verified") as kaydet:
            kod = cli.cmd_dogrula(dict(self.cfg, editor=None, reviser=None), "ollama")
            sonra = os.environ.get("PANEL_REAL")
        self.assertEqual(kod, 0, cikti.getvalue())
        kos.assert_called_once()
        self.assertIn("ollama 0.40.21", cikti.getvalue())
        kaydet.assert_called_once()
        self.assertEqual(kaydet.call_args.kwargs["only"], {"ollama"})
        self.assertEqual(sonra, once, "doğrulamadan sonra ortam eski hâline döner")

    def test_round_conditions_say_the_text_stays_here(self):
        eps = conditions.endpoints(self.cfg)
        self.assertEqual(eps["ollama"]["env"], "ollama.base_url")
        self.assertIn("bu bilgisayardan çıkmaz", ADAPTERS["ollama"].info.data_note)

    def test_preflight_holdout_and_used_clis(self):
        from theaipanel import preflight
        yol = self.tmp / "config.yaml"
        holdout = {"adapter": "ollama", "model": "gemma3:12b", "enabled": False}
        yol.write_text(yaml.safe_dump({"ollama": self.cfg["ollama"], "reviewers": self.cfg["reviewers"],
                                       "holdout": holdout}), encoding="utf-8")
        cfg = config.load_config(yol)
        cfg["isolation_root"] = self.cfg["isolation_root"]
        self.assertEqual([ad for ad, _ in preflight.targets(cfg)], ["hakem-yerel", "holdout*"])
        satir = preflight.check_one("hakem-yerel", cfg["reviewers"][0], cfg, self.tmp / "pf", 30)
        self.assertTrue(satir["ok"], satir)
        self.assertNotIn("ollama", conditions.used_clis(cfg), "CLI değil: sürüm sorulmaz")

    def test_adaptorler_lists_ollama(self):
        satirlar = json.loads(self.cli("adaptorler", "--json"))
        satirlar = satirlar if isinstance(satirlar, list) else satirlar.get("adapters", [])
        ollama = [r for r in satirlar if r.get("name") == "ollama"]
        self.assertEqual(len(ollama), 1)
        self.assertTrue(ollama[0]["installed"])
        self.assertTrue(ollama[0]["can_edit"])


# HTTPServer açılırken makine adını çözer (socket.getfqdn) ve bazı macOS makinelerinde bu uzun sürer; TCPServer çözmez.
# Açılış yine de gecikirse 15 saniyede çağrı yığını ollama-serve.log'a yazılır (panel 20 saniye bekler).
SAHTE_OLLAMA = """import faulthandler, http.server, json, os, socketserver, sys
faulthandler.dump_traceback_later(15)
if sys.argv[1:] != ["serve"]:
    sys.exit(3)
host, port = os.environ["OLLAMA_HOST"].rsplit(":", 1)
open(os.environ["SAHTE_IZ"], "w").write(os.environ["OLLAMA_HOST"])
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def do_GET(self):
        g = json.dumps({"version": "9.9"} if self.path == "/api/version" else {"models": []}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(g))); self.end_headers(); self.wfile.write(g)
socketserver.TCPServer.allow_reuse_address = True
s = socketserver.TCPServer((host, int(port)), H)
faulthandler.cancel_dump_traceback_later()
s.serve_forever()
"""


class TestYerelModelYonetimi(OllamaTabani):
    """Kullanıcı yalnızca panelle uğraşır: kurma, başlatma, indirme, listeleme, silme panelden yapılır."""

    def setUp(self):
        super().setUp()
        patch = mock.patch.dict(os.environ, {"OLLAMA_MODELS": str(self.tmp / "modeller")})
        patch.start()
        self.addCleanup(patch.stop)
        # Panelin kurduklarının kaydı (kurduklarim.json) her testte boş başlasın.
        ayar = mock.patch.object(config, "USER_CONFIG_DIR", self.tmp / "ayar")
        ayar.start()
        self.addCleanup(ayar.stop)

    def test_status_lists_models_with_sizes(self):
        from theaipanel import yerel_model as ym
        d = ym.durum(self.cfg)
        self.assertTrue(d["calisiyor"])
        self.assertEqual(d["surum"], "0.40.21")
        self.assertEqual(d["modeller"], [{"ad": "gemma3:12b", "boyut": None, "panelin": False},
                                         {"ad": "qwen3:14b", "boyut": 9276198565, "panelin": False}])
        self.assertEqual(d["klasor"], str(self.tmp / "modeller"))

    def test_pull_reports_progress_and_errors(self):
        from theaipanel import yerel_model as ym
        adimlar = []
        ym.indir(self.cfg, "qwen3:8b", lambda d, t, top: adimlar.append((t, top)))
        self.assertEqual(adimlar[-1], (1000, 1000))
        self.assertIn((400, 1000), adimlar)
        self.assertEqual(self.postlar()[-1][2], {"model": "qwen3:8b", "stream": True})
        with self.assertRaises(ym.YerelHata) as h:
            ym.indir(self.cfg, "yok:1b")
        self.assertIn("file does not exist", str(h.exception))
        for kotu in ("", "../x", "a b", "x;rm", None):
            with self.subTest(ad=kotu), self.assertRaises(ym.YerelHata):
                ym.indir(self.cfg, kotu)

    def test_remove(self):
        from theaipanel import yerel_model as ym
        ym.kayit.model_ekle("qwen3:14b")
        ym.kayit.model_ekle("gemma3:1b")
        ym.sil(self.cfg, "qwen3:14b")
        self.assertFalse(ym.kayit.panelin_modeli_mi("qwen3:14b"), "silinen kayıttan çıkar")
        self.assertEqual(self.sunucu.istekler[-1], ("DELETE", "/api/delete", {"model": "qwen3:14b"}))
        with self.assertRaises(ym.YerelHata) as h:
            ym.sil(self.cfg, "gemma3:1b")
        self.assertIn("kurulu değil", str(h.exception))
        self.assertEqual(ym.rollerde_kullanilan(self.cfg, "qwen3:14b"), ["hakem-yerel"])

    def test_panel_removes_only_models_it_downloaded(self):
        from theaipanel import yerel_komut, yerel_model as ym
        import argparse
        ym.indir(self.cfg, "qwen3:8b")                       # yeni: panelin
        ym.indir(self.cfg, "qwen3:14b")                      # zaten vardı: panelin sayılmaz
        self.assertEqual(ym.kayit.modeller(), ["qwen3:8b"])
        with self.assertRaises(ym.YerelHata) as h:
            ym.sil(self.cfg, "gemma3:12b")
        self.assertIn("panel indirmedi", str(h.exception))
        cikti = []
        kod = yerel_komut.calistir(argparse.Namespace(eylem="rm", model="qwen3:14b", yes=True), self.cfg,
                                   girdi=lambda s: "e", out=cikti.append)
        self.assertEqual(kod, 2)
        self.assertIn("panel indirmedi", " ".join(cikti))
        self.assertEqual([i for i in self.sunucu.istekler if i[0] == "DELETE"], [], "hiçbir model silinmedi")
        d = ym.durum(self.cfg)
        self.assertEqual({m["ad"]: m["panelin"] for m in d["modeller"]}, {"gemma3:12b": False, "qwen3:14b": False})

    def test_panel_uninstalls_only_an_ollama_it_installed(self):
        from theaipanel import yerel_komut, yerel_model as ym
        import argparse
        with mock.patch.object(ym, "ollama_yolu", return_value="/opt/homebrew/bin/ollama"), \
                mock.patch.object(ym.os.path, "realpath", side_effect=lambda y: "/opt/homebrew/Cellar/ollama/1/bin/ollama"
                                  if y == "/opt/homebrew/bin/ollama" else y), \
                mock.patch.object(ym.shutil, "which", return_value="/opt/homebrew/bin/brew"), \
                mock.patch.object(ym.subprocess, "run") as calis:
            self.assertFalse(ym.kaldirma_plani()["panelin"], "kayıt yok: kullanıcının kendi kurduğu")
            cikti = []
            kod = yerel_komut.calistir(argparse.Namespace(eylem="uninstall", models=True, yes=True), self.cfg,
                                       out=cikti.append)
            self.assertEqual(kod, 2)
            self.assertIn("Bu Ollama'yı panel kurmadı", " ".join(cikti))
            with self.assertRaises(ym.YerelHata):
                ym.kaldir(modelleri_de=True, cfg=self.cfg)
            calis.assert_not_called()
            # Panel kurduysa kaldırır; --models yalnızca panelin indirdiği modelleri siler.
            ym.kayit.ollama_kaydet("brew", "/opt/homebrew/bin/ollama")
            ym.kayit.model_ekle("qwen3:14b")
            self.assertTrue(ym.kaldirma_plani()["panelin"])
            calis.return_value = mock.Mock(returncode=0, stderr="")
            cikti = []
            kod = yerel_komut.calistir(argparse.Namespace(eylem="uninstall", models=True, yes=True), self.cfg,
                                       out=cikti.append)
        self.assertEqual(kod, 0, cikti)
        self.assertEqual(calis.call_args[0][0], ["/opt/homebrew/bin/brew", "uninstall", "ollama"])
        self.assertEqual([i[2] for i in self.sunucu.istekler if i[0] == "DELETE"], [{"model": "qwen3:14b"}],
                         "gemma3:12b panelin değil, silinmedi")
        self.assertIsNone(ym.kayit.ollama_kaydi())
        self.assertEqual(ym.kayit.modeller(), [])

    def test_install_by_the_panel_is_recorded(self):
        from theaipanel import yerel_model as ym
        plan = {"yontem": "brew", "komut": ["/opt/homebrew/bin/brew", "install", "ollama"], "aciklama": ""}
        with mock.patch.object(ym, "kurulum_plani", return_value=plan), \
                mock.patch.object(ym, "ollama_yolu", return_value="/opt/homebrew/bin/ollama"), \
                mock.patch.object(ym.subprocess, "run", return_value=mock.Mock(returncode=0, stderr="")):
            ym.kur(etkilesimli=False)
        self.assertEqual(ym.kayit.ollama_kaydi()["yontem"], "brew")

    def test_size_before_download(self):
        from theaipanel import yerel_model as ym
        self.assertEqual(ym._kayit_yolu("qwen3:14b"), (ym.KAYIT, "library/qwen3", "14b"))
        self.assertEqual(ym._kayit_yolu("kullanici/model"), (ym.KAYIT, "kullanici/model", "latest"))
        self.assertEqual(ym._kayit_yolu("hf.co/Kurum/Model-GGUF:Q4_K_M"),
                         (ym.HF_KAYIT, "Kurum/Model-GGUF", "Q4_K_M"), "Hugging Face adlarında büyük harf korunur")
        self.assertIsNone(ym._kayit_yolu("ornek.com/kurum/model"), "bilinmeyen kayıtta boyut bilinmez")
        with mock.patch.object(ym, "model_boyutu", return_value=400 * 10 ** 9), \
                mock.patch.object(ym, "bos_disk", return_value=100 * 10 ** 9), \
                mock.patch.object(ym, "bellek", return_value=48 * 10 ** 9):
            ozet = ym.indirme_ozeti("dev:400b")
        self.assertEqual(len(ozet["uyarilar"]), 2, "disk ve bellek uyarısı")
        self.assertIn("400,0 GB", " ".join(ozet["uyarilar"]))

    def test_cli_asks_before_pull_and_remove(self):
        from theaipanel import yerel_komut, yerel_model as ym
        import argparse
        cikti = []
        with mock.patch.object(ym, "model_boyutu", return_value=5 * 10 ** 9):
            kod = yerel_komut.calistir(argparse.Namespace(eylem="pull", model="qwen3:8b", yes=False), self.cfg,
                                       girdi=lambda s: "h", out=cikti.append)
        self.assertEqual(kod, 1)
        self.assertIn("5,0 GB", cikti[0])
        self.assertFalse([i for i in self.postlar() if i[1] == "/api/pull"], "onaysız indirilmez")
        ym.kayit.model_ekle("qwen3:14b")
        kod = yerel_komut.calistir(argparse.Namespace(eylem="rm", model="qwen3:14b", yes=False), self.cfg,
                                   girdi=lambda s: "e", out=cikti.append)
        self.assertEqual(kod, 0)
        self.assertIn("hakem-yerel", " ".join(cikti), "silinen modeli kullanan roller söylenir")
        self.assertEqual(self.sunucu.istekler[-1][0], "DELETE")

    def test_panel_starts_ollama_bound_to_this_computer_and_stops_only_its_own(self):
        import stat
        import sys
        from theaipanel import yerel_model as ym
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        betik = self.tmp / "bin" / "ollama"
        betik.parent.mkdir()
        betik.write_text(f"#!{sys.executable}\n" + SAHTE_OLLAMA, encoding="utf-8")
        betik.chmod(betik.stat().st_mode | stat.S_IEXEC)
        iz = self.tmp / "iz"
        cfg = {"ollama": {"base_url": f"http://127.0.0.1:{port}"}}
        with mock.patch.dict(os.environ, {"PATH": str(betik.parent) + os.pathsep + os.environ["PATH"],
                                          "SAHTE_IZ": str(iz)}):
            self.addCleanup(ym.durdur)
            try:
                s = ym.baslat(cfg)
            except ym.YerelHata as e:
                gunluk = ym.onbellek() / "ollama-serve.log"
                self.fail(f"{e}\n--- ollama-serve.log ---\n{gunluk.read_text(encoding='utf-8', errors='replace')}")
            self.assertEqual(s, {"surum": "9.9", "baslatildi": True})
            self.assertEqual(iz.read_text(), f"127.0.0.1:{port}", "servis yalnızca bu bilgisayara bağlanır")
            self.assertEqual(ym.baslat(cfg)["baslatildi"], False, "çalışanı ikinci kez başlatmaz")
            self.assertTrue(ym.durum(cfg)["panel_baslatti"])
            self.assertTrue(ym.durdur())
            self.assertFalse(ym.durdur(), "panelin başlatmadığı bir şeyi durdurmaz")
        # Başkasının süreç numarası dosyaya yazılmış olsa bile panel onu durdurmaz.
        (self.tmp / "onbellek" / "theaipanel" / "ollama-serve.pid").write_text(str(os.getpid()))
        self.assertFalse(ym.durdur())

    def test_not_installed_tells_how_to_install_with_the_panel(self):
        from theaipanel import yerel_model as ym
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            kapali = s.getsockname()[1]
        with mock.patch.object(ym, "ollama_yolu", return_value=None):
            with self.assertRaises(ym.YerelHata) as h:
                ym.baslat({"ollama": {"base_url": f"http://127.0.0.1:{kapali}"}})
        self.assertIn("theaipanel ollama install", str(h.exception))
        with mock.patch.object(ym, "ollama_yolu", return_value=None), \
                mock.patch.object(ym.shutil, "which", side_effect=lambda ad: "/opt/homebrew/bin/brew"
                                  if ad == "brew" else None), \
                mock.patch.object(ym.platform, "system", return_value="Darwin"):
            self.assertEqual(ym.kurulum_plani()["komut"], ["/opt/homebrew/bin/brew", "install", "ollama"])

    def test_web_interface_needs_confirmation_and_runs_one_job_at_a_time(self):
        from theaipanel.ui import yerel
        from theaipanel.ui.api import ApiHatasi
        isler = yerel.YerelIsler()
        kod, bilgi = yerel.api("GET", ["yerel"], None, self.cfg, isler)
        self.assertEqual(kod, 200)
        self.assertEqual([m["kullanan"] for m in bilgi["modeller"]], [[], ["hakem-yerel"]])
        self.assertEqual([m["panelin"] for m in bilgi["modeller"]], [False, False])
        with self.assertRaises(ApiHatasi) as h:
            yerel.api("POST", ["yerel", "sil"], {"model": "qwen3:14b", "onay": True}, self.cfg, isler)
        self.assertEqual(h.exception.kod, 422, "panelin indirmediği model web'den de silinmez")
        for eylem in ("indir", "sil", "kur", "kaldir"):
            with self.subTest(eylem=eylem), self.assertRaises(ApiHatasi) as h:
                yerel.api("POST", ["yerel", eylem], {"model": "qwen3:14b"}, self.cfg, isler)
            self.assertEqual(h.exception.kod, 400, "onaysız değişiklik yapılmaz")
        self.assertEqual([i for i in self.sunucu.istekler if i[0] in ("DELETE",) or i[1] == "/api/pull"], [])
        kod, is_ = yerel.api("POST", ["yerel", "indir"], {"model": "qwen3:8b", "onay": True}, self.cfg, isler)
        self.assertEqual(kod, 202)
        for _ in range(100):
            if isler.durum()["durum"] != "suruyor":
                break
            import time
            time.sleep(0.05)
        self.assertEqual(isler.durum()["durum"], "bitti", isler.durum())
        self.assertEqual((isler.durum()["tamam"], isler.durum()["toplam"]), (1000, 1000))
        isler.is_ = {"durum": "suruyor"}
        with self.assertRaises(ApiHatasi) as h:
            yerel.api("POST", ["yerel", "indir"], {"model": "qwen3:8b", "onay": True}, self.cfg, isler)
        self.assertEqual(h.exception.kod, 409)

    def test_adapter_starts_ollama_itself_before_a_call(self):
        from theaipanel import yerel_model as ym
        with mock.patch.object(ym, "baslat", return_value={"surum": "x", "baslatildi": True}) as b:
            res = self.calistir()
        self.assertTrue(res.ok, res.error)
        b.assert_called_once()


class TestOllamaYapilandirma(unittest.TestCase):
    def test_default_address(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = config.load_config(pathlib.Path(d) / "yok.yaml", allow_missing=True)
        self.assertEqual(cfg["ollama"]["base_url"], VARSAYILAN_ADRES)
        self.assertEqual(VARSAYILAN_ADRES, "http://127.0.0.1:11434")


if __name__ == "__main__":
    unittest.main()
