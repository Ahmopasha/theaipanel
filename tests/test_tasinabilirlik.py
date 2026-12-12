"""Platform dalları gerçek CLI veya Windows gerektirmeden sınanır."""
import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from theaipanel import config, preflight, surec
from theaipanel import setup as panel_setup
from theaipanel.adapters import FakeAdapter, SahteAdapter, make_adapter
from theaipanel.adapters import agy, base, claude, fake, kimi, sahte


class TestSurec(unittest.TestCase):
    def test_popen_kwargs(self):
        with mock.patch.object(surec, "is_windows", return_value=False):
            self.assertEqual(surec.popen_kwargs(), {"start_new_session": True})
        with mock.patch.object(surec, "is_windows", return_value=True), \
                mock.patch.object(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200, create=True):
            self.assertEqual(surec.popen_kwargs(), {"creationflags": 0x200})

    def test_posix_kills_group_even_if_leader_exits(self):
        events = mock.Mock()
        proc = events.proc
        proc.pid = 123
        proc.wait.return_value = 0
        with mock.patch.object(surec, "is_windows", return_value=False), \
                mock.patch.object(os, "killpg", events.killpg, create=True), \
                mock.patch.object(signal, "SIGKILL", 9, create=True):
            surec.kill_tree(proc)
        self.assertEqual(events.mock_calls, [mock.call.killpg(123, signal.SIGTERM), mock.call.proc.wait(timeout=5),
                                             mock.call.killpg(123, 9), mock.call.proc.wait(timeout=5)])

    def test_posix_returns_if_group_exited_before_sigterm(self):
        proc = mock.Mock(pid=456)
        with mock.patch.object(surec, "is_windows", return_value=False), \
                mock.patch.object(os, "killpg", side_effect=ProcessLookupError, create=True) as killpg:
            surec.kill_tree(proc)
        killpg.assert_called_once_with(456, signal.SIGTERM)
        proc.wait.assert_not_called()

    def test_posix_handles_group_exit_before_sigkill(self):
        events = mock.Mock()
        proc = events.proc
        proc.pid = 789
        events.killpg.side_effect = [None, ProcessLookupError]
        with mock.patch.object(surec, "is_windows", return_value=False), \
                mock.patch.object(os, "killpg", events.killpg, create=True), \
                mock.patch.object(signal, "SIGKILL", 9, create=True):
            surec.kill_tree(proc)
        self.assertEqual(events.mock_calls, [mock.call.killpg(789, signal.SIGTERM), mock.call.proc.wait(timeout=5),
                                             mock.call.killpg(789, 9), mock.call.proc.wait(timeout=5)])

    def test_windows_skips_taskkill_if_leader_exits_after_ctrl_break(self):
        proc = mock.Mock(pid=321)
        proc.wait.return_value = 0
        proc.poll.return_value = 0
        with mock.patch.object(surec, "is_windows", return_value=True), \
                mock.patch.object(signal, "CTRL_BREAK_EVENT", 1, create=True), \
                mock.patch.object(subprocess, "run") as run:
            surec.kill_tree(proc)
        self.assertEqual(proc.mock_calls, [mock.call.send_signal(1), mock.call.wait(timeout=5), mock.call.poll()])
        run.assert_not_called()

    def test_windows_runs_taskkill_if_leader_survives_ctrl_break(self):
        events = mock.Mock()
        proc = events.proc
        proc.pid = 123
        proc.wait.side_effect = [subprocess.TimeoutExpired(["sahte"], 5), 0]
        proc.poll.return_value = None
        with mock.patch.object(surec, "is_windows", return_value=True), \
                mock.patch.object(signal, "CTRL_BREAK_EVENT", 1, create=True), \
                mock.patch.object(subprocess, "run", events.taskkill):
            surec.kill_tree(proc)
        self.assertEqual(events.mock_calls, [
            mock.call.proc.send_signal(1), mock.call.proc.wait(timeout=5), mock.call.proc.poll(),
            mock.call.taskkill(["taskkill", "/T", "/F", "/PID", "123"], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               shell=False, timeout=5, check=True),
            mock.call.proc.wait(timeout=5),
        ])

    def test_windows_taskkill_timeout_falls_back_to_killing_leader(self):
        proc = mock.Mock(pid=123)
        proc.send_signal.side_effect = OSError
        proc.poll.return_value = None
        with mock.patch.object(surec, "is_windows", return_value=True), \
                mock.patch.object(signal, "CTRL_BREAK_EVENT", 1, create=True), \
                mock.patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("taskkill", 5)) as run:
            surec.kill_tree(proc)
        run.assert_called_once()
        proc.kill.assert_called_once_with()
        self.assertEqual(proc.wait.call_args_list, [mock.call(timeout=5), mock.call(timeout=5)])

    def test_windows_taskkill_failure_does_not_kill_a_leader_that_has_exited(self):
        proc = mock.Mock(pid=123)
        proc.wait.side_effect = [subprocess.TimeoutExpired(["sahte"], 5), 0]
        proc.poll.side_effect = [None, 0]
        with mock.patch.object(surec, "is_windows", return_value=True), \
                mock.patch.object(signal, "CTRL_BREAK_EVENT", 1, create=True), \
                mock.patch.object(subprocess, "run", side_effect=subprocess.CalledProcessError(128, "taskkill")) as run:
            surec.kill_tree(proc)
        run.assert_called_once()
        proc.kill.assert_not_called()
        self.assertEqual(proc.wait.call_args_list, [mock.call(timeout=5), mock.call(timeout=5)])

    def test_spawn_uses_windows_process_group_and_cleans_up_on_timeout(self):
        argv = ["panel-cli"]
        proc = mock.Mock(returncode=1)
        proc.wait.side_effect = subprocess.TimeoutExpired(argv, 1)
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(surec, "is_windows", return_value=True), \
                mock.patch.object(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200, create=True), \
                mock.patch.object(subprocess, "Popen", return_value=proc) as popen, \
                mock.patch.object(base, "kill_tree") as kill:
            root = pathlib.Path(directory)
            code, timed_out, _, error = base._spawn(argv, root, None, root / "out", root / "err", 1)
        self.assertEqual((code, timed_out, error), (1, True, None))
        self.assertEqual(popen.call_args.kwargs["creationflags"], 0x200)
        self.assertNotIn("start_new_session", popen.call_args.kwargs)
        kill.assert_called_once_with(proc)


class TestYollar(unittest.TestCase):
    def test_pathext_order_and_existing_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "panel-cli"
            cmd = path.with_suffix(".CMD")
            exe = path.with_suffix(".eXe")
            com = path.with_suffix(".cOm")
            for candidate in (cmd, exe, com, path.with_suffix(".BAT"), path.with_suffix(".PS1")):
                candidate.touch()
            with mock.patch.object(surec, "is_windows", return_value=False):
                self.assertEqual(config.resolve_bin_path(str(path)), str(path))
            with mock.patch.object(surec, "is_windows", return_value=True), \
                    mock.patch.dict(os.environ, {"PATHEXT": ";.BAT;.CMD;.PS1;.eXe;.cOm"}, clear=True):
                self.assertEqual(config.resolve_bin_path(str(path)), str(exe))
                self.assertEqual(config.resolve_bin_path(str(cmd)), str(cmd))
                missing_cmd = path.with_name("yok.cMd")
                pathlib.Path(f"{missing_cmd}.eXe").touch()
                self.assertEqual(config.resolve_bin_path(str(missing_cmd)), str(missing_cmd))
                self.assertIsNone(config.resolve_bin_path(None))
                path.touch()
                self.assertEqual(config.resolve_bin_path(str(path)), str(path))
                path.unlink()
                exe.unlink()
                self.assertEqual(config.resolve_bin_path(str(path)), str(com))
                com.unlink()
                self.assertEqual(config.resolve_bin_path(str(path)), str(path))

    def test_resolve_bin_path_default_pathext_tilde_and_dotted_name(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            exe = root / "agy.EXE"
            exe.touch()
            (root / "agy.CMD").touch()
            dotted_base = root / "cli-1.2"
            dotted_exe = pathlib.Path(f"{dotted_base}.EXE")
            dotted_exe.touch()
            with mock.patch.object(surec, "is_windows", return_value=True), \
                    mock.patch.dict(os.environ, {"HOME": str(root), "USERPROFILE": str(root)}, clear=True):
                self.assertEqual(pathlib.Path(config.resolve_bin_path("~/agy")), exe)
                self.assertEqual(config.resolve_bin_path(str(dotted_base)), str(dotted_exe))

    def test_load_config_resolves_bins_and_uses_windows_isolation_default(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            configured_bin = root / "panel-cli"
            exe = configured_bin.with_suffix(".EXE")
            exe.touch()
            config_path = root / "config.yaml"
            custom_root = root / "ozel"
            for isolation_setting, local, expected in (
                ("", root / "local", root / "local" / "theaipanel" / "calls"),
                ("isolation_root: null\n", root / "diger-local", root / "diger-local" / "theaipanel" / "calls"),
                (f"isolation_root: '{custom_root}'\n", root / "local", custom_root),
            ):
                with self.subTest(isolation_setting=isolation_setting), \
                        mock.patch.object(surec, "is_windows", return_value=True), \
                        mock.patch.dict(os.environ, {"LOCALAPPDATA": str(local)}, clear=True), \
                        mock.patch.object(config.shutil, "which", return_value=str(root / "kimi.CMD")) as which:
                    config_path.write_text(f"bins:\n  agy: '{configured_bin}'\neditor: {{adapter: kimi}}\n"
                                           f"{isolation_setting}", encoding="utf-8")
                    cfg = config.load_config(config_path)
                which.assert_called_once_with("kimi")
                self.assertEqual(cfg["bins"], {"agy": str(exe), "kimi": str(root / "kimi.CMD")})
                self.assertEqual(cfg["isolation_root"], str(expected))

    def test_setup_detect_resolves_extensionless_windows_bin_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            path = root / "claude-custom"
            exe = path.with_suffix(".EXE")
            cmd = path.with_suffix(".CMD")
            exe.touch()
            cmd.touch()
            with mock.patch.object(surec, "is_windows", return_value=True), \
                    mock.patch.dict(os.environ, {"PATHEXT": ".CMD;.EXE"}, clear=True), \
                    mock.patch.object(panel_setup.shutil, "which",
                                      side_effect=lambda p: str(cmd) if p == str(path) else None) as which, \
                    mock.patch.object(claude.ClaudeAdapter, "login_status", return_value=True) as login, \
                    mock.patch("theaipanel.adapters.ollama.OllamaAdapter.kurulu_mu", return_value=False):
                installed = panel_setup._detect({"claude": str(path)}, mock.Mock())
                self.assertEqual([(item.info.name, item.path) for item in installed], [("claude", str(exe))])
                login.assert_called_once_with(str(exe))

                exe.unlink()
                self.assertEqual(panel_setup._detect({"claude": str(path)}, mock.Mock()), [])
                self.assertNotIn(mock.call(str(path)), which.call_args_list)
                login.assert_called_once_with(str(exe))

                installed = panel_setup._detect({"claude": str(cmd)}, mock.Mock())
                self.assertEqual([(item.info.name, item.path) for item in installed], [("claude", str(cmd))])
                login.assert_called_with(str(cmd))

    def test_windows_and_posix_config_dirs(self):
        root = pathlib.Path.cwd()
        home = root / "home"
        home_env = {"HOME": str(home), "USERPROFILE": str(home)}
        with mock.patch.object(surec, "is_windows", return_value=True), \
                mock.patch.dict(os.environ, {"APPDATA": str(root / "roaming"), "LOCALAPPDATA": str(root / "local")},
                                clear=True):
            self.assertEqual(config.user_config_dir(), root / "roaming" / "theaipanel")
            self.assertEqual(config.default_isolation_root(), str(root / "local" / "theaipanel" / "calls"))
            with mock.patch.dict(os.environ, home_env, clear=True):
                self.assertEqual(config.user_config_dir(), home / "AppData" / "Roaming" / "theaipanel")
                self.assertEqual(config.default_isolation_root(),
                                 str(home / "AppData" / "Local" / "theaipanel" / "calls"))
        with mock.patch.object(surec, "is_windows", return_value=False), \
                mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root / "xdg")}, clear=True):
            self.assertEqual(config.user_config_dir(), root / "xdg" / "theaipanel")
            self.assertEqual(config.default_isolation_root(), "~/.cache/theaipanel/calls")
            with mock.patch.dict(os.environ, home_env, clear=True):
                self.assertEqual(config.user_config_dir(), home / ".config" / "theaipanel")
        with mock.patch.dict(os.environ, {"THEAIPANEL_HOME": str(root / "ozel")}, clear=True):
            for windows in (True, False):
                with self.subTest(windows=windows), mock.patch.object(surec, "is_windows", return_value=windows):
                    self.assertEqual(config.user_config_dir(), root / "ozel")

    def test_windows_preflight_checks_file_without_execute_permission(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            executable = root / "panel-cli.cmd"
            executable.touch()
            with mock.patch.object(os, "access", return_value=False) as access:
                with mock.patch.object(surec, "is_windows", return_value=True):
                    self.assertTrue(preflight._bin_available(str(executable)))
                    self.assertFalse(preflight._bin_available(str(root)))
                    self.assertFalse(preflight._bin_available(str(root / "yok.cmd")))
                    access.assert_not_called()
                with mock.patch.object(surec, "is_windows", return_value=False):
                    self.assertFalse(preflight._bin_available(str(executable)))
                    access.assert_called_once_with(str(executable), os.X_OK)


class TestIstem(unittest.TestCase):
    def test_platform_argument_limits_apply_when_building(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, {}, clear=True):
            root = pathlib.Path(directory)
            gemini = agy.AgyAdapter("panel-cli.EXE", isolation_root=str(root))
            moonshot = kimi.KimiAdapter("panel-cli.EXE", isolation_root=str(root))
            for windows, platform, limit in ((True, "win32", 30_000), (False, "darwin", 700_000),
                                             (False, "linux", 120_000)):
                with self.subTest(platform=platform), mock.patch.object(surec, "is_windows", return_value=windows), \
                        mock.patch.object(sys, "platform", platform):
                    self.assertEqual(surec.default_max_arg_bytes(), limit)
                    at_limit = "ş" * (limit // 2)
                    oversized = at_limit + "x"
                    self.assertEqual(gemini.build(at_limit, 30, root, root, "g").argv[2], at_limit)
                    invocation = gemini.build(oversized, 30, root, root, "g")
                    self.assertEqual(invocation.argv[2], agy.POINTER_PROMPT)
                    self.assertEqual((root / "prompt.md").read_text(encoding="utf-8"), oversized)
                    self.assertEqual(moonshot.build(at_limit, 30, root, root, "k").argv[-1], at_limit)
                    with self.assertRaisesRegex(ValueError, f"{limit} baytı aşıyor"):
                        moonshot.build(oversized, 30, root, root, "k")

    def test_explicit_argument_limit_overrides_platform_default(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch.object(surec, "default_max_arg_bytes") as default_limit:
            root = pathlib.Path(directory)
            gemini = agy.AgyAdapter("panel-cli.EXE", isolation_root=str(root), max_arg_bytes=10)
            moonshot = kimi.KimiAdapter("panel-cli.EXE", isolation_root=str(root), max_arg_bytes=10)
            self.assertEqual(gemini.build("x" * 11, 30, root, root, "g").argv[2], agy.POINTER_PROMPT)
            with self.assertRaisesRegex(ValueError, "10 baytı aşıyor"):
                moonshot.build("x" * 11, 30, root, root, "k")
        default_limit.assert_not_called()

    def test_windows_batch_prompt_channels_for_configured_and_discovered_bins(self):
        names = ("agy", "kimi", "claude", "codex")
        entries = [{"adapter": name} for name in names]
        prompt = "İstemdeki karakterler: & | % ^ < >"
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(surec, "is_windows", return_value=True):
            root = pathlib.Path(directory)
            config_path = root / "config.yaml"
            for suffix in (".cMd", ".BaT"):
                bins = {name: str(root / f"{name}{suffix}") for name in names}
                for discovered in (False, True):
                    with self.subTest(suffix=suffix, discovered=discovered), \
                            mock.patch.dict(os.environ, {"LOCALAPPDATA": str(root)}, clear=True), \
                            mock.patch.object(config.shutil, "which", side_effect=bins.get) as which:
                        data = {"reviewers": entries, "bins": {} if discovered else bins}
                        config_path.write_text(json.dumps(data), encoding="utf-8")
                        cfg = config.load_config(config_path)
                        if discovered:
                            which.assert_has_calls([mock.call(name) for name in names], any_order=True)
                        else:
                            which.assert_not_called()
                        adapters = {entry["adapter"]: make_adapter(entry, cfg) for entry in entries}
                        inv = adapters["agy"].build(prompt, 30, root, root, "g")
                        self.assertEqual(inv.argv[:3], [bins["agy"], "-p", agy.POINTER_PROMPT])
                        self.assertIsNone(inv.stdin_text)
                        self.assertEqual((root / "prompt.md").read_text(encoding="utf-8"), prompt)
                        with self.assertRaisesRegex(ValueError, r"cmd\.exe enjeksiyonu.*\.exe kullanın"):
                            adapters["kimi"].build(prompt, 30, root, root, "k")
                        self.assertFalse((root / "k.agent.md").exists())
                        for name in ("claude", "codex"):
                            inv = adapters[name].build(prompt, 30, root, root, name)
                            self.assertEqual(inv.argv[0], bins[name])
                            self.assertNotIn(prompt, inv.argv)
                            self.assertEqual(inv.stdin_text, prompt)

    def test_windows_preflight_reports_kimi_batch_error_without_spawning(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(surec, "is_windows", return_value=True), \
                mock.patch.object(base, "_spawn") as spawn:
            root = pathlib.Path(directory)
            binary = root / "kimi.cmd"
            binary.touch()
            cfg = {"bins": {"kimi": str(binary)}, "isolation_root": str(root / "calls")}
            row = preflight.check_one("holdout", {"adapter": "kimi"}, cfg, root / "raw", 10)
            self.assertFalse(row["ok"])
            self.assertIn(".exe kullanın", row["detail"])
        spawn.assert_not_called()

    def test_fake_and_sahte_use_utf8_for_all_streams_under_cp1252(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, PYTHONIOENCODING="cp1252"):
            root = pathlib.Path(directory)
            message = "İnceleme hatası: ş, ı, Ğ, Ü, Ö, Ç."
            # Sahte'nin -I bayrağı PYTHONIOENCODING'i yok saydığı için alt süreçte de cp1252 kur.
            probe = ("import atexit, sys\n"
                     "for stream in (sys.stdin, sys.stdout, sys.stderr):\n"
                     "    stream.reconfigure(encoding='cp1252')\n"
                     f"atexit.register(lambda: print({message!r}, file=sys.stderr))\n")
            isolation_root = str(root / "calls")
            fake_adapter = FakeAdapter(responses=["<echo>"], exit_code=1, isolation_root=isolation_root)
            with mock.patch.object(fake, "_SCRIPT", probe + fake._SCRIPT):
                result = fake_adapter.run(message, 10, raw_dir=root / "raw-fake")
            self.assertEqual(result.exit_code, 1)
            self.assertEqual(result.text, message)
            self.assertEqual(pathlib.Path(result.stderr_path).read_text(encoding="utf-8"), message + "\n")

            sahte_adapter = SahteAdapter(isolation_root=isolation_root)
            prompt = f"<!-- rol: hakem -->\n<metin>\n{message}\n</metin>\n"
            with mock.patch.object(sahte, "_SCRIPT", probe + sahte._SCRIPT):
                result = sahte_adapter.run(prompt, 10, raw_dir=root / "raw-sahte")
            self.assertTrue(result.ok, result.error)
            self.assertEqual(json.loads(result.text)["findings"][0]["quote"], message)
            self.assertEqual(pathlib.Path(result.stderr_path).read_text(encoding="utf-8"), message + "\n")
