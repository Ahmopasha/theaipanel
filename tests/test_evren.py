"""EVREN adaptörü: panel EVREN API'sine doğrudan istek atar (arada CLI yok). Anahtar yalnızca ortam değişkeninden
okunur; yapılandırmaya, kayıtlara, ham çıktıya ve API yanıtlarına yazılmaz."""
import contextlib
import http.server
import io
import json
import os
import pathlib
import tempfile
import threading
import unittest
from unittest import mock

import yaml

from theaipanel import cli, conditions, config, setup
from theaipanel.adapters import ADAPTERS, call_with_retry, make_adapter
from theaipanel.adapters.base import child_env
from theaipanel.jsonx import load_schema

GIZLI = "evren_llm_gizli-anahtar-0123456789"


class SahteEvren(http.server.BaseHTTPRequestHandler):
    """EVREN'in OpenAI uyumlu API'sini taklit eder; gelen istekleri sunucuya kaydeder."""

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
        self.server.istekler.append(("GET", self.path, dict(self.headers), None))
        if self.path == "/v1/models" and self.server.davranis == "yonlendir":
            self._json(302, {}, {"Location": f"http://127.0.0.1:{self.server.server_port}/baska"})
        elif self.path == "/v1/models":
            self._json(200, {"object": "list", "data": [{"id": "glm-5.3"}, {"id": "deepseek-v4.1-flash"},
                                                         {"id": "kotu model; rm"}]})
        else:
            self._json(404, {"error": "yok"})

    def do_POST(self):
        govde = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.istekler.append(("POST", self.path, dict(self.headers), govde))
        davranis = self.server.davranis
        if davranis == "dolu" and self.server.dolu > 0:     # geçici olarak dolu: Retry-After ile 503
            self.server.dolu -= 1
            self._json(503, {"error": {"message": "Model su anda dolu"}}, {"Retry-After": "1"})
            return
        if davranis == "401":
            self._json(401, {"error": {"message": "gecersiz anahtar: " + self.headers.get("Authorization", "")}})
        elif davranis == "sartlar":
            self._json(403, {"error": {"message": "accept the terms: GET /v1/terms/text, POST /v1/terms/accept"}})
        elif davranis == "yonlendir":
            self._json(302, {}, {"Location": f"http://127.0.0.1:{self.server.server_port}/baska"})
        elif davranis == "yansit_ham":            # JSON olmayan 200 yanıt anahtarı geri yansıtır
            govde = ("<html>" + self.headers.get("Authorization", "") + "</html>").encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(govde)))
            self.end_headers()
            self.wfile.write(govde)
        elif davranis == "yansit_json":           # model adı ve içerik anahtarı yansıtır
            anahtar = self.headers.get("Authorization", "")[7:]
            self._json(200, {"model": anahtar, "choices": [{"message": {"content": "ANAHTAR " + anahtar},
                                                            "finish_reason": "stop"}],
                             "usage": {"prompt_tokens": anahtar, "completion_tokens": -4}})
        elif davranis == "ayrac":                  # U+2028 içeren geçerli yanıt
            self._json(200, {"model": govde["model"], "choices": [{"message": {"content": "a\u2028b"}}]})
        elif davranis == "yanki":                  # istemi aynen geri döndürür (UTF-8 gidiş-dönüş)
            self._json(200, {"model": govde["model"], "choices": [{"message": {
                "content": govde["messages"][0]["content"]}, "finish_reason": "stop"}]})
        elif davranis == "revize":                 # metin revizörü: işaret bloklarını 3000→1200 ile geri verir
            import re
            bloklar = re.findall(r"^(=====THEAIPANEL-DOSYA-BASI .+=====)\n(.*?)\n(=====THEAIPANEL-DOSYA-SONU .+=====)$",
                                 govde["messages"][0]["content"], re.S | re.M)
            icerik = "P-01: uygulandi\n" + "".join(f"{b}\n{i.replace('3000', '1200')}\n{e}\n" for b, i, e in bloklar)
            self._json(200, {"model": govde["model"], "choices": [{"message": {"content": icerik},
                                                                   "finish_reason": "stop"}]})
        elif davranis == "nesne":
            self._json(200, {"model": govde["model"], "choices": [{"message": {"content": {"a": 1}}}],
                             "usage": {"prompt_tokens": 1e400}})
        elif davranis == "parcali":
            self._json(200, {"model": govde["model"], "choices": [{"message": {"content": [
                {"type": "text", "text": "TA"}, {"type": "text", "text": "MAM"}, {"type": "x", "text": 5}]}}]})
        elif davranis == "yavas":
            import time
            time.sleep(5)
            self._json(200, {"choices": [{"message": {"content": "gec"}}]})
        elif davranis == "kesik":
            self._json(200, {"model": govde["model"], "choices": [{"message": {"content": "{\"yarim"},
                                                                   "finish_reason": "length"}]})
        else:
            icerik = self.server.yanit or "TAMAM"
            self._json(200, {"id": "x", "model": govde["model"],
                             "choices": [{"index": 0, "message": {"role": "assistant", "content": icerik},
                                          "finish_reason": "stop"}],
                             "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15}})


class EvrenTabani(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="panel-evren-")
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.sunucu = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SahteEvren)
        self.sunucu.istekler, self.sunucu.davranis, self.sunucu.yanit, self.sunucu.dolu = [], None, None, 0
        threading.Thread(target=self.sunucu.serve_forever, daemon=True).start()
        self.addCleanup(self.sunucu.server_close)
        self.addCleanup(self.sunucu.shutdown)
        self.adres = f"http://127.0.0.1:{self.sunucu.server_port}/v1"
        env = {k: v for k, v in os.environ.items() if not k.startswith("EVREN")}
        env["EVREN_API_KEY"] = GIZLI
        patch = mock.patch.dict(os.environ, env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.cfg = {"bins": {}, "isolation_root": str(self.tmp / "calls"),
                    "evren": {"base_url": self.adres, "api_key_env": "EVREN_API_KEY"},
                    "reviewers": [{"id": "hakem-evren", "adapter": "evren", "model": "glm-5.3", "enabled": True}]}

    def adaptor(self, **ek):
        return make_adapter({**self.cfg["reviewers"][0], **ek}, self.cfg)

    def calistir(self, adaptor=None, etiket="deneme"):
        return (adaptor or self.adaptor()).run("Merhaba EVREN", 30, raw_dir=self.tmp / "raw", label=etiket)

    def ham_dosyalar(self):
        return "".join(p.read_text(encoding="utf-8", errors="replace") for p in (self.tmp / "raw").glob("*"))


class TestEvrenIstegi(EvrenTabani):
    def test_request_carries_prompt_model_and_bearer_key_only(self):
        res = self.calistir()
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.text, "TAMAM")
        self.assertEqual(res.model, "glm-5.3")
        self.assertEqual((res.usage["prompt_tokens"], res.usage["completion_tokens"]), (12, 3))
        yontem, yol, basliklar, govde = self.sunucu.istekler[-1]
        self.assertEqual((yontem, yol), ("POST", "/v1/chat/completions"))
        self.assertEqual(basliklar["Authorization"], "Bearer " + GIZLI)
        self.assertEqual(govde, {"model": "glm-5.3", "messages": [{"role": "user", "content": "Merhaba EVREN"}],
                                 "stream": False})
        self.assertNotIn(GIZLI, self.ham_dosyalar(), "anahtar ham dosyalara yazilmaz")

    def test_review_schema_round_trip_with_code_fence(self):
        self.sunucu.yanit = '```json\n{"verdict": "kabul", "summary": "sorun yok", "strengths": [], "findings": []}\n```'
        res = call_with_retry(self.adaptor(), "istem", 30, schema=load_schema("review"), retries=0,
                              raw_dir=self.tmp / "raw", label="A")
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.data["findings"], [])

    def test_busy_model_is_retried_with_backoff(self):
        self.sunucu.davranis, self.sunucu.dolu = "dolu", 2
        res = self.calistir()
        self.assertTrue(res.ok, res.error)
        self.assertEqual(len([i for i in self.sunucu.istekler if i[0] == "POST"]), 3)
        self.assertIn("yeniden deneniyor", self.ham_dosyalar())

    def test_busy_model_gives_up_within_the_timeout(self):
        self.sunucu.davranis, self.sunucu.dolu = "dolu", 99
        res = self.calistir()
        self.assertFalse(res.ok)
        self.assertIn("HTTP 503", res.error)
        self.assertLessEqual(len([i for i in self.sunucu.istekler if i[0] == "POST"]), 5)

    def test_http_error_text_is_masked(self):
        self.sunucu.davranis = "401"
        res = self.calistir()
        self.assertFalse(res.ok)
        self.assertIn("HTTP 401", res.error)
        self.assertNotIn(GIZLI, res.error)
        self.assertNotIn(GIZLI, self.ham_dosyalar())

    def test_terms_403_is_explained_and_never_accepted(self):
        self.sunucu.davranis = "sartlar"
        res = self.calistir()
        self.assertFalse(res.ok)
        self.assertIn("HTTP 403", res.error)
        self.assertIn("kendiniz", res.error)
        self.assertNotIn("/v1/terms/accept", [i[1] for i in self.sunucu.istekler if i[0] == "POST"])

    def test_custom_key_variable_is_masked_too(self):
        self.cfg["evren"]["api_key_env"] = "EVREN_BENIM"
        self.sunucu.davranis = "401"
        with mock.patch.dict(os.environ, {"EVREN_BENIM": GIZLI}):
            res = self.calistir()
        self.assertFalse(res.ok)
        self.assertNotIn(GIZLI, res.error)

    def test_redirect_is_not_followed(self):
        self.sunucu.davranis = "yonlendir"
        res = self.calistir()
        self.assertFalse(res.ok)
        self.assertNotIn("/baska", [i[1] for i in self.sunucu.istekler])

    def test_truncated_answer_is_an_error(self):
        self.sunucu.davranis = "kesik"
        self.assertIn("uzunluk", self.calistir().error)

    def test_missing_settings_fail_without_request(self):
        durumlar = [({}, {"model": None}, None), ({"base_url": None}, {}, None),
                    ({"base_url": "http://evren.example/v1"}, {}, None),           # localhost disinda http yok
                    ({"base_url": "http://localhost.evil.example/v1"}, {}, None),
                    ({}, {}, "EVREN_API_KEY"), ({"api_key_env": "1-gecersiz"}, {}, None),
                    ({}, {"model": "kotu model; rm"}, None)]
        for evren, rol, sil in durumlar:
            with self.subTest(evren=evren, rol=rol, sil=sil):
                cfg = dict(self.cfg, evren={**self.cfg["evren"], **evren})
                env = {k: v for k, v in os.environ.items() if k != sil}
                with mock.patch.dict(os.environ, env, clear=True):
                    res = make_adapter({**cfg["reviewers"][0], **rol}, cfg).run("x", 30, raw_dir=self.tmp / "r2",
                                                                                label="x")
                self.assertFalse(res.ok)
                self.assertTrue(res.error.startswith("evren:"), res.error)
        self.assertEqual(self.sunucu.istekler, [], "hicbir istek gitmemeli")

    def test_model_list_from_api(self):
        self.assertEqual(ADAPTERS["evren"].list_models_cfg(self.cfg),
                         [("deepseek-v4.1-flash", "deepseek-v4.1-flash"), ("glm-5.3", "glm-5.3")])
        with mock.patch.dict(os.environ, {"EVREN_API_KEY": ""}):
            self.assertIsNone(ADAPTERS["evren"].list_models_cfg(self.cfg))

    def test_is_a_text_reviser(self):
        info = ADAPTERS["evren"].info
        self.assertTrue(info.can_edit and info.text_edit)
        durum = ADAPTERS["evren"].config_status(dict(self.cfg, reviser={"adapter": "evren", "model": "glm-5.3"}))
        self.assertTrue(durum["ready"], durum)
        self.sunucu.davranis = "revize"
        res = self.adaptor(edit=True).run("Plan: 3000'i 1200 yap.", 30, raw_dir=self.tmp / "raw", label="rev",
                                          files={"taslak.md": "Hat 3000.\n"}, keep_workdir=True)
        self.assertTrue(res.ok, res.error)
        self.assertEqual((pathlib.Path(res.workdir_copy) / "taslak.md").read_text(encoding="utf-8"), "Hat 1200.\n")
        self.assertEqual(res.text.strip(), "P-01: uygulandi")
        istem = self.sunucu.istekler[-1][3]["messages"][0]["content"]
        self.assertIn("Hat 3000.", istem, "taslak istemle gider")

    def test_cut_off_reviser_answer_writes_nothing(self):
        self.sunucu.davranis = "kesik"
        res = self.adaptor(edit=True).run("Plan", 30, raw_dir=self.tmp / "raw", label="rev",
                                          files={"taslak.md": "Hat 3000.\n"}, keep_workdir=True)
        self.assertFalse(res.ok)
        self.assertIn("kesildi", res.error)
        self.assertFalse((pathlib.Path(res.workdir_copy) / "taslak.md").exists())

    def test_non_json_200_echoing_key_is_masked(self):
        self.sunucu.davranis = "yansit_ham"
        res = self.calistir()
        self.assertFalse(res.ok)
        self.assertIn("JSON", res.error)
        self.assertNotIn(GIZLI, res.error)
        self.assertNotIn(GIZLI, self.ham_dosyalar())

    def test_key_echoed_in_success_is_masked_and_fields_validated(self):
        self.sunucu.davranis = "yansit_json"
        res = self.calistir()
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.text, "ANAHTAR ***")
        self.assertEqual(res.model, "glm-5.3", "dogrulanamayan model adi yerine yapilandirmadaki model")
        self.assertIsNone(res.usage, "sayac olmayan ya da negatif kullanim yok sayilir")
        self.assertNotIn(GIZLI, self.ham_dosyalar())

    def test_key_needing_json_escape_is_masked(self):
        tuhaf = 'evren_llm_"tirnak\\ters-0123456789'
        self.sunucu.davranis = "yansit_json"
        with mock.patch.dict(os.environ, {"EVREN_API_KEY": tuhaf}):
            res = self.calistir()
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.text, "ANAHTAR ***")
        ham = self.ham_dosyalar()
        self.assertNotIn(tuhaf, ham)
        self.assertNotIn(json.dumps(tuhaf)[1:-1], ham)

    def test_line_separator_in_answer_is_kept(self):
        self.sunucu.davranis = "ayrac"
        res = self.calistir()
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.text, "a\u2028b")

    def test_other_secrets_cannot_be_chosen_as_key_variable(self):
        cfg = dict(self.cfg, evren={**self.cfg["evren"], "api_key_env": "OPENAI_API_KEY"})
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": GIZLI}):
            self.assertIsNone(ADAPTERS["evren"].list_models_cfg(cfg))
            self.assertFalse(ADAPTERS["evren"].config_status(cfg)["ready"])
        self.assertEqual(self.sunucu.istekler, [])

    def test_turkish_text_round_trips_as_utf8(self):
        self.sunucu.davranis = "yanki"
        metin = "Çağrı: ığüşöç İĞÜŞÖÇ — “tırnak” ✓"
        res = self.adaptor().run(metin, 30, raw_dir=self.tmp / "raw", label="tr")
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.text, metin)
        self.assertEqual(self.sunucu.istekler[-1][3]["messages"][0]["content"], metin)

    def test_bad_content_types(self):
        self.sunucu.davranis = "nesne"
        res = self.calistir()
        self.assertFalse(res.ok)
        self.assertIn("beklenmeyen", res.error)
        self.sunucu.davranis = "parcali"
        res = self.calistir()
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.text, "TAMAM")

    def test_timeout_kills_request_process(self):
        self.sunucu.davranis = "yavas"
        res = self.adaptor().run("x", 2, raw_dir=self.tmp / "raw", label="yavas")
        self.assertFalse(res.ok)
        self.assertLess(res.duration_s, 4.5, "yavas sunucu cagriyi surenin otesinde tutmaz")

    def test_model_list_does_not_follow_redirect(self):
        self.sunucu.davranis = "yonlendir"
        self.assertIsNone(ADAPTERS["evren"].list_models_cfg(self.cfg))
        self.assertNotIn("/baska", [i[1] for i in self.sunucu.istekler])

    def test_invalid_key_variable_is_not_echoed(self):
        cfg = dict(self.cfg, evren={**self.cfg["evren"], "api_key_env": GIZLI})
        durum = ADAPTERS["evren"].config_status(cfg)
        self.assertFalse(durum["ready"])
        self.assertNotIn(GIZLI, json.dumps(durum))
        for kotu in ("https://u:p@evren.example.com/v1", "https://evren.example/v1?x=1", "https://evren.example/v1#a", "https://evren.example/v1?",
                     "https://evren.example:99999/v1", "https:///v1", "https://evren.example/v\x01"):
            with self.subTest(adres=kotu):
                durum = ADAPTERS["evren"].config_status(dict(self.cfg, evren={**self.cfg["evren"], "base_url": kotu}))
                self.assertFalse(durum["ready"])


class TestEvrenGorunurluk(EvrenTabani):
    def cli(self, *argv, cfg=None):
        yol = self.tmp / "config.yaml"
        yol.write_text(yaml.safe_dump({k: v for k, v in (cfg or self.cfg).items() if k != "isolation_root"}),
                       encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()), \
                mock.patch.dict(conditions._cache, clear=True):
            cli.main(["--config", str(yol), *argv])
        return out.getvalue()

    def test_doctor_reports_ready_and_problems_without_key(self):
        rapor = json.loads(self.cli("doctor", "--json"))
        satir = rapor["clis"]["evren"]
        self.assertTrue(satir["installed"])
        self.assertIs(satir["logged_in"], True)
        self.assertEqual(satir["endpoint"], {"env": "evren.base_url", "host": f"127.0.0.1:{self.sunucu.server_port}"})
        cfg = dict(self.cfg, reviewers=[{"id": "hakem-evren", "adapter": "evren", "enabled": True}])
        with mock.patch.dict(os.environ, {"EVREN_API_KEY": ""}):
            rapor = json.loads(self.cli("doctor", "--json", cfg=cfg))
        self.assertIs(rapor["clis"]["evren"]["logged_in"], False)
        uyarilar = " ".join(rapor["warnings"])
        self.assertIn("EVREN_API_KEY", uyarilar)
        self.assertIn("model", uyarilar)
        for cikti in (json.dumps(rapor), self.cli("doctor"), self.cli("adaptorler", "--json")):
            self.assertNotIn(GIZLI, cikti)
        self.assertEqual(self.sunucu.istekler, [], "doctor istek atmaz")

    def test_round_conditions_name_evren_host(self):
        eps = conditions.endpoints(self.cfg)
        self.assertEqual(eps["evren"]["env"], "evren.base_url")
        notu = conditions.endpoint_notice({"evren": eps["evren"]})[0]
        self.assertIn("127.0.0.1", notu)
        self.assertNotIn("varsayilan", notu)

    def test_preflight_and_holdout_accept_evren(self):
        from theaipanel import preflight
        yol = self.tmp / "config.yaml"
        holdout = {"adapter": "evren", "model": "glm-5.3", "enabled": False}
        yol.write_text(yaml.safe_dump({"evren": self.cfg["evren"], "reviewers": self.cfg["reviewers"],
                                       "holdout": holdout}), encoding="utf-8")
        cfg = config.load_config(yol)
        cfg["isolation_root"] = self.cfg["isolation_root"]
        self.assertEqual([ad for ad, _ in preflight.targets(cfg)], ["hakem-evren", "holdout*"])
        satir = preflight.check_one("hakem-evren", cfg["reviewers"][0], cfg, self.tmp / "pf", 30)
        self.assertTrue(satir["ok"], satir)
        self.assertIn("holdout", conditions.roles(cfg))
        self.assertNotIn("evren", conditions.used_clis(cfg), "CLI degil: surum sorulmaz")

    def test_key_variables_are_dropped_from_other_cli_processes(self):
        from theaipanel.adapters.base import gizli_degisken_ekle
        gizli_degisken_ekle("EVREN_BENIM")
        with mock.patch.dict(os.environ, {"EVREN_BENIM": GIZLI, "EVREN_ISTEK_ANAHTAR": GIZLI}):
            env = child_env(self.tmp)
        self.assertNotIn("EVREN_API_KEY", env)
        self.assertNotIn("EVREN_BENIM", env)
        self.assertNotIn("EVREN_ISTEK_ANAHTAR", env)

    def test_adaptorler_lists_evren_as_installed(self):
        satirlar = json.loads(self.cli("adaptorler", "--json"))
        evren = [r for r in (satirlar if isinstance(satirlar, list) else satirlar.get("adapters", []))
                 if r.get("name") == "evren"]
        self.assertEqual(len(evren), 1)
        self.assertTrue(evren[0]["installed"])
        self.assertTrue(evren[0]["can_edit"])

    def test_child_env_keeps_user_traffic_opt_out(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CODE_ENTRYPOINT": "x"}):
            env = child_env(self.tmp)
        self.assertEqual(env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"], "1")
        self.assertNotIn("CLAUDE_CODE_ENTRYPOINT", env)


class TestEvrenYapilandirma(unittest.TestCase):
    def test_default_address_and_example_configs(self):
        from theaipanel.adapters.evren import VARSAYILAN_ADRES
        with tempfile.TemporaryDirectory() as d:
            cfg = config.load_config(pathlib.Path(d) / "yok.yaml", allow_missing=True)
        self.assertEqual(cfg["evren"], {"base_url": VARSAYILAN_ADRES, "api_key_env": "EVREN_API_KEY"})
        for yol in (config.EXAMPLES_DIR / "config-ornek.yaml", config.EXAMPLES_DIR / "en" / "config-ornek.yaml"):
            veri = yaml.safe_load(yol.read_text(encoding="utf-8"))
            evren = [r for r in veri["reviewers"] if r["adapter"] == "evren"]
            self.assertEqual(len(evren), 1, yol)
            self.assertIs(evren[0]["enabled"], False)
            self.assertTrue(evren[0]["model"])
            self.assertEqual(veri["evren"], {"base_url": VARSAYILAN_ADRES, "api_key_env": "EVREN_API_KEY"})

    def test_setup_keeps_existing_evren_reviewer_and_section(self):
        sonuc = {"reviewers": [{"id": "hakem-claude", "adapter": "claude", "enabled": True}]}
        eski = {"reviewers": [{"id": "hakem-evren", "adapter": "evren", "model": "m", "enabled": True}],
                "evren": {"base_url": "https://evren.example/v1", "api_key_env": "EVREN_API_KEY"}}
        setup._evren_ekle(sonuc, eski)
        self.assertEqual([r["id"] for r in sonuc["reviewers"]], ["hakem-claude", "hakem-evren"])
        self.assertEqual(sonuc["evren"]["base_url"], "https://evren.example/v1")
        sonuc = {"reviewers": []}
        setup._evren_ekle(sonuc, {"holdout": {"adapter": "evren", "model": "m", "enabled": False}})
        self.assertEqual(sonuc["holdout"]["adapter"], "evren")


if __name__ == "__main__":
    unittest.main()
