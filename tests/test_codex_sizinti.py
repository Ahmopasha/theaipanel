"""Codex'e giden istekte kullanıcının kişisel bağlamı bulunmamalı (madde 19, 2026-12-31).

Kanıt modelin sözü değil, isteğin kendisi: gerçek Codex, bu bilgisayardaki sahte bir Responses sunucusuna bağlanır ve
giden gövde okunur. Gerçek modele hiçbir şey gitmez, kullanım hakkı harcanmaz; dış ağ kapalı bir vekil adresiyle
kesilir. Codex kurulu değilse atlanır (CI'da kurulu değildir)."""
import base64
import http.server
import json
import os
import pathlib
import shutil
import socketserver
import tempfile
import threading
import time
import unittest
from unittest import mock

from theaipanel.adapters import codex
from theaipanel.adapters.codex import CodexAdapter

CODEX = shutil.which("codex")


def _jwt(govde: dict) -> str:
    def b64(x):
        return base64.urlsafe_b64encode(json.dumps(x).encode()).rstrip(b"=").decode()
    return f"{b64({'alg': 'none'})}.{b64(govde)}.c2ln"


def _giris(son: int, yenileme: str = "SAHTE-YENILEME") -> dict:
    t = _jwt({"exp": int(time.time()) + son, "email": "a@b.invalid", "https://api.openai.com/auth": {
        "chatgpt_plan_type": "plus", "chatgpt_user_id": "u1", "chatgpt_account_id": "h1"}})
    return {"id_token": t, "access_token": t, "refresh_token": yenileme, "account_id": "h1"}


class _Sunucu(socketserver.ThreadingMixIn, socketserver.TCPServer):
    # http.server.HTTPServer açılışta makine adını çözer (getfqdn); bazı makinelerde bu takılıyor.
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        pass


def _isleyici(istekler: list):
    class H(http.server.BaseHTTPRequestHandler):
        def _yanit(self, kod, govde=b"{}", tur="application/json"):
            self.send_response(kod)
            self.send_header("Content-Type", tur)
            self.send_header("Content-Length", str(len(govde)))
            self.end_headers()
            self.wfile.write(govde)

        def do_GET(self):
            istekler.append({"yol": self.path, "yetki": self.headers.get("Authorization"), "govde": ""})
            self._yanit(200 if "models" in self.path else 426, b'{"models":[]}')

        def do_POST(self):
            ham = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            istekler.append({"yol": self.path, "yetki": self.headers.get("Authorization"),
                             "govde": ham.decode("utf-8", "replace")})
            if "/oauth/token" in self.path:
                return self._yanit(200, json.dumps(_giris(5 * 86400, "SAHTE-YENI")).encode())
            if "/responses" not in self.path:
                return self._yanit(200)
            oge = {"type": "message", "id": "m1", "role": "assistant", "status": "completed",
                   "content": [{"type": "output_text", "text": "TAMAM", "annotations": []}]}
            olaylar = [("response.created", {"response": {"id": "r1"}}),
                       ("response.output_item.done", {"output_index": 0, "item": oge}),
                       ("response.completed", {"response": {"id": "r1", "usage": {
                           "input_tokens": 1, "output_tokens": 1, "total_tokens": 2}}})]
            self._yanit(200, "".join(f"event: {ad}\ndata: {json.dumps({'type': ad, **veri})}\n\n"
                                     for ad, veri in olaylar).encode(), "text/event-stream")

        def log_message(self, *a):
            pass
    return H


class _Ev(unittest.TestCase):
    """Kişisel dosyaları olan sahte bir kullanıcı evi: genel AGENTS.md, kurulu beceriler, ChatGPT girişi."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="panel-codex-")
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name).resolve()
        self.ev = self.tmp / "ev"
        self.codex_evi = self.ev / ".codex"
        self.codex_evi.mkdir(parents=True)
        (self.codex_evi / "AGENTS.md").write_text("ISARET-GENEL-TALIMAT\n", encoding="utf-8")
        for kok, ad in ((self.codex_evi / "skills", "isaret-beceri-bir"), (self.ev / ".agents" / "skills", "isaret-beceri-iki")):
            (kok / ad).mkdir(parents=True)
            (kok / ad / "SKILL.md").write_text(f"---\nname: {ad}\ndescription: aciklama\n---\nx\n", encoding="utf-8")
        self.giris_yaz(5 * 86400)
        temiz = {k: v for k, v in os.environ.items() if not k.startswith(("CODEX", "OPENAI"))}
        yama = mock.patch.dict(os.environ, {**temiz, "HOME": str(self.ev), "CODEX_HOME": str(self.codex_evi)}, clear=True)
        yama.start()
        self.addCleanup(yama.stop)

    def giris_yaz(self, son: int):
        (self.codex_evi / "auth.json").write_text(json.dumps({
            "auth_mode": "chatgpt", "OPENAI_API_KEY": None, "tokens": _giris(son),
            "last_refresh": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - (0 if son > 0 else 40 * 86400)))}),
            encoding="utf-8")

    def yenileme(self) -> str:
        return json.loads((self.codex_evi / "auth.json").read_text(encoding="utf-8"))["tokens"]["refresh_token"]


@unittest.skipUnless(CODEX, "codex kurulu değil")
class TestGercekCodexSahteSunucu(_Ev):
    def cagir(self, **ortam):
        istekler = []
        sunucu = _Sunucu(("127.0.0.1", 0), _isleyici(istekler))
        threading.Thread(target=sunucu.serve_forever, daemon=True).start()
        self.addCleanup(sunucu.server_close)
        self.addCleanup(sunucu.shutdown)
        adres = f"http://127.0.0.1:{sunucu.server_address[1]}"
        kapali = "http://127.0.0.1:9"                 # dış ağa çıkan her istek hemen düşer

        class Yonlendirilmis(CodexAdapter):
            def build(self, *a, **k):
                inv = super().build(*a, **k)
                inv.argv += ["-c", f'openai_base_url="{adres}/v1"', "-c", f'chatgpt_base_url="{adres}/backend-api/"',
                             "-c", "features.enable_request_compression=false"]
                inv.env = {"HTTPS_PROXY": kapali, "https_proxy": kapali, "NO_PROXY": "127.0.0.1",
                           "no_proxy": "127.0.0.1", "CODEX_REFRESH_TOKEN_URL_OVERRIDE": f"{adres}/oauth/token"}
                return inv

        pass_env = ortam.pop("pass_env", ())
        with mock.patch.dict(os.environ, ortam):
            r = Yonlendirilmis(CODEX, model="gpt-6.3-astra", isolation_root=str(self.tmp / "calls"),
                               reasoning_effort="low", pass_env=pass_env).run(
                "ISTEM-METNI: yalnızca TAMAM yaz.", 45, raw_dir=self.tmp / "raw", label="x")
        self.assertTrue(r.ok, r.error)
        self.assertEqual(r.text.strip(), "TAMAM")
        self.assertEqual(list((self.tmp / "calls").iterdir()), [], "geçici Codex evi silinmeli")
        return next(i for i in istekler if i["yol"].endswith("/responses") and i["govde"])

    def test_personal_context_is_not_sent(self):
        govde = self.cagir()["govde"]
        self.assertIn("ISTEM-METNI", govde)
        for sizinti in ("ISARET-GENEL-TALIMAT", "isaret-beceri-bir", "isaret-beceri-iki", "<skills_instructions>",
                        "<environment_context>", "<permissions instructions>", "<multi_agent", "goals",
                        str(self.tmp)):
            self.assertNotIn(sizinti, govde)
        self.assertEqual(json.loads(govde).get("tools") or [], [])

    def test_api_key_is_ignored_unless_the_user_allows_it(self):
        self.assertNotIn("sk-", self.cagir(CODEX_API_KEY="sk-ORTAMDAN-0123")["yetki"])
        izinli = self.cagir(CODEX_API_KEY="sk-ORTAMDAN-0123", pass_env=("CODEX_API_KEY",))
        self.assertEqual(izinli["yetki"], "Bearer sk-ORTAMDAN-0123")

    def test_refreshed_login_is_written_to_the_real_file(self):
        """Belirteç çağrı sırasında yenilenirse kullanıcının kendi oturumu geçerli kalmalı."""
        self.giris_yaz(-3600)
        self.cagir()
        self.assertEqual(self.yenileme(), "SAHTE-YENI")
        self.assertFalse((self.codex_evi / "auth.json").is_symlink())


class TestBosEv(_Ev):
    @unittest.skipIf(os.name == "nt", "sembolik bağlantı izni gerekir")
    def test_only_login_and_installation_id_are_carried(self):
        (self.codex_evi / "installation_id").write_text("kurulum-1", encoding="utf-8")
        env, silinecek = CodexAdapter("codex-yok", isolation_root=str(self.tmp / "calls")).hazirla()
        ev = pathlib.Path(env["CODEX_HOME"])
        self.assertEqual(silinecek, [ev])
        self.assertEqual(sorted(p.name for p in ev.iterdir()), ["auth.json", "installation_id"])
        self.assertTrue((ev / "auth.json").is_symlink(), "kopya kullanıcının oturumunu düşürebilir")
        shutil.rmtree(ev)
        self.assertEqual(self.yenileme(), "SAHTE-YENILEME", "gerçek giriş dosyasına dokunulmamalı")

    def test_real_home_is_used_when_login_is_not_in_a_file(self):
        adaptor = CodexAdapter("codex-yok", isolation_root=str(self.tmp / "calls"))
        (self.codex_evi / "config.toml").write_text('cli_auth_credentials_store = "keyring"\n', encoding="utf-8")
        self.assertEqual(adaptor.hazirla(), ({}, []))
        (self.codex_evi / "config.toml").unlink()
        (self.codex_evi / "auth.json").unlink()
        self.assertEqual(adaptor.hazirla(), ({}, []))
        self.assertFalse(codex.ev_ayrilabilir())

    def test_failed_link_falls_back_and_leaves_nothing_behind(self):
        with mock.patch.object(codex.os, "symlink", side_effect=OSError("izin yok")):
            env, silinecek = CodexAdapter("codex-yok", isolation_root=str(self.tmp / "calls")).hazirla()
        self.assertEqual((env, silinecek), ({}, []))
        self.assertEqual(list((self.tmp / "calls").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
