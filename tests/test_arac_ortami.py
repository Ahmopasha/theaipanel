"""Her araca yalnızca kendi ortam değişkenleri verilir; API anahtarı ancak kullanıcı izin verirse kullanılır (madde 19)."""
import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

from theaipanel import cekirdek, cli, conditions, config
from theaipanel.adapters import ADAPTERS, make_adapter
from theaipanel.adapters.base import Adapter, Invocation, arac_env
from theaipanel.hizmet import ayarlar, calismalar

ANAHTARLAR = {"ANTHROPIC_API_KEY": "sk-ant-GIZLI-1", "CODEX_API_KEY": "sk-GIZLI-2", "OPENAI_API_KEY": "sk-GIZLI-3",
              "KIMI_MODEL_API_KEY": "sk-GIZLI-4", "GEMINI_API_KEY": "GIZLI-5", "AWS_SECRET_ACCESS_KEY": "GIZLI-6",
              "GITHUB_TOKEN": "GIZLI-7", "BENIM_DEGISKENIM": "GIZLI-8"}
ORTAM = {"PATH": "/usr/bin", "HOME": "/ev", "LC_ALL": "tr_TR.UTF-8", "https_proxy": "http://vekil:3128",
         "CLAUDECODE": "1", "CLAUDE_CODE_MESSAGING_SOCKET": "/tmp/s", "CLAUDE_CONFIG_DIR": "/ayar",
         "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", **ANAHTARLAR}


class TestAracEnv(unittest.TestCase):
    def test_each_tool_sees_only_its_own_variables(self):
        ortak = {"PATH", "HOME", "LC_ALL", "https_proxy"}
        beklenen = {"claude": {"CLAUDE_CONFIG_DIR", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"}, "codex": set(),
                    "kimi": set(), "agy": {"GEMINI_API_KEY"}, "ollama": set(), "sahte": set()}
        for ad, kendi in beklenen.items():
            with self.subTest(arac=ad):
                self.assertEqual(set(arac_env(ADAPTERS[ad].info, env=ORTAM)), ortak | kendi)

    def test_pass_env_adds_named_variables(self):
        info = ADAPTERS["claude"].info
        self.assertIn("ANTHROPIC_API_KEY", arac_env(info, ("ANTHROPIC_API_KEY",), ORTAM))
        self.assertIn("BENIM_DEGISKENIM", arac_env(info, ("BENIM_*",), ORTAM))
        self.assertIn("KIMI_MODEL_API_KEY", arac_env(ADAPTERS["kimi"].info, ("KIMI_MODEL_*",), ORTAM))

    def test_session_variables_pass_only_by_full_name(self):
        info = ADAPTERS["claude"].info
        self.assertNotIn("CLAUDE_CODE_MESSAGING_SOCKET", arac_env(info, ("CLAUDE_*",), ORTAM))
        self.assertIn("CLAUDE_CODE_OAUTH_TOKEN", arac_env(info, ("CLAUDE_CODE_OAUTH_TOKEN",),
                                                          {**ORTAM, "CLAUDE_CODE_OAUTH_TOKEN": "t"}))

    def test_own_gateway_keeps_its_key(self):
        """Adres değiştirilmişken anahtar düşürülseydi CLI aboneliğin belirtecini o adrese gönderirdi."""
        env = {**ORTAM, "ANTHROPIC_BASE_URL": "https://gecit.example/v1"}
        self.assertIn("ANTHROPIC_API_KEY", arac_env(ADAPTERS["claude"].info, env=env))
        self.assertEqual(ADAPTERS["claude"].info.anahtarlar(env=env), ([], []))
        varsayilan = {**ORTAM, "ANTHROPIC_BASE_URL": "https://api.anthropic.com"}
        self.assertNotIn("ANTHROPIC_API_KEY", arac_env(ADAPTERS["claude"].info, env=varsayilan))

    def test_real_child_process_gets_the_filtered_environment(self):
        class Dokum(Adapter):
            info = ADAPTERS["claude"].info

            def build(self, prompt_text, timeout, call_dir, out_dir, label):
                return Invocation([sys.executable, "-c", "import os, json; print(json.dumps(sorted(os.environ)))"], None)

            def parse(self, stdout, stderr, exit_code, out_dir, label):
                return stdout, None, None, None

        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, ANAHTARLAR):
            kok = pathlib.Path(tmp).resolve()
            for ek, var in (((), False), (("ANTHROPIC_API_KEY",), True)):
                r = Dokum(sys.executable, isolation_root=str(kok / "calls"), pass_env=ek).run("x", 30, raw_dir=kok / "raw")
                adlar = set(json.loads(r.text))
                self.assertEqual("ANTHROPIC_API_KEY" in adlar, var)
                self.assertFalse(adlar & (set(ANAHTARLAR) - {"ANTHROPIC_API_KEY"}))


class TestAyar(unittest.TestCase):
    def test_ek_env_accepts_list_or_single_name_and_ignores_bad_shapes(self):
        self.assertEqual(config.ek_env({"pass_env": {"claude": ["A", " B "]}}, "claude"), ("A", "B"))
        self.assertEqual(config.ek_env({"pass_env": {"claude": "A"}}, "claude"), ("A",))
        for bozuk in (None, [], "A", {"claude": 3}, {"claude": [1, None, ""]}, {"codex": ["A"]}):
            self.assertEqual(config.ek_env({"pass_env": bozuk}, "claude"), ())
        self.assertEqual(config.ek_env(None, "claude"), ())

    def test_make_adapter_carries_pass_env(self):
        cfg = {"bins": {"claude": "/bin/claude"}, "isolation_root": "/tmp/x", "pass_env": {"claude": ["A"]}}
        self.assertEqual(make_adapter({"adapter": "claude"}, cfg).options["pass_env"], ("A",))
        self.assertIs(cekirdek.ek_env, config.ek_env)


class TestAnahtarBildirimi(unittest.TestCase):
    """Anahtarla ücretlendirme, metin gönderilmeden önce görünen her yerde söylenir; değeri hiçbir yerde görünmez."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="panel-anahtar-")
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.config_path = self.tmp / "config.yaml"
        (self.tmp / "claude").write_text(
            '#!/bin/sh\ncase "$*" in --version) echo 1.0.0 ;; "auth status") echo \'{"loggedIn":true}\' ;; esac\n',
            encoding="utf-8")
        (self.tmp / "claude").chmod(0o755)
        for yama in (mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant-GIZLI-DEGER"}),
                     mock.patch.dict(conditions._cache, clear=True),
                     mock.patch.object(config, "DEFAULT_CONFIG", self.config_path)):
            yama.start()
            self.addCleanup(yama.stop)

    def yaz(self, **ek):
        self.config_path.write_text(json.dumps({
            "bins": {"claude": str(self.tmp / "claude")},
            "reviewers": [{"id": "a", "adapter": "claude", "enabled": True}],
            "editor": {"adapter": "claude"}, "reviser": {"adapter": "claude"}, **ek}), encoding="utf-8")
        return config.load_config(self.config_path)

    def doctor(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            cli.main(["doctor", "--json"])
        self.assertNotIn("GIZLI-DEGER", out.getvalue())
        return json.loads(out.getvalue())

    def test_unused_key_is_only_mentioned_by_doctor(self):
        cfg = self.yaz()
        rapor = self.doctor()
        self.assertEqual(rapor["clis"]["claude"]["api_keys"], {"used": [], "unused": ["ANTHROPIC_API_KEY"]})
        self.assertTrue(any("kullanılmaz" in u and "pass_env" in u for u in rapor["uyarilar"]))
        self.assertEqual(conditions.api_key_notice(cfg), [])
        self.assertNotIn("anahtar", calismalar.saglayicilar(cfg)[0])

    def test_used_key_is_announced_before_sending(self):
        temiz = calismalar.alici_izi(calismalar.saglayicilar(self.yaz()))
        cfg = self.yaz(pass_env={"claude": ["ANTHROPIC_API_KEY"]})
        alicilar = calismalar.saglayicilar(cfg)
        for metin in (alicilar[0]["veri"], conditions.api_key_notice(cfg)[0],
                      {a["ad"]: a for a in ayarlar.ayarlar_bilgisi(cfg)["adaptorler"]}["claude"]["veri_notu"]):
            self.assertIn("aboneliğinizle değil ANTHROPIC_API_KEY anahtarıyla", metin)
            self.assertNotIn("GIZLI-DEGER", metin)
        self.assertNotEqual(calismalar.alici_izi(alicilar), temiz, "eski onay anahtarlı çağrıya geçmemeli")
        self.assertEqual(conditions.snapshot(cfg)["api_keys"], {"claude": ["ANTHROPIC_API_KEY"]})
        rapor = self.doctor()
        self.assertEqual(rapor["clis"]["claude"]["login_status"], "anahtarla (ANTHROPIC_API_KEY)")
        self.assertTrue(any("ücretlendirilir" in u for u in rapor["uyarilar"]))


if __name__ == "__main__":
    unittest.main()
