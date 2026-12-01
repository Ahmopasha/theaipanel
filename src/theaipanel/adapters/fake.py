"""Testler için sahte adaptör: gerçek bir alt süreç (python) çalıştırır.

responses: her denemede sırayla verilecek yanıtlar (sonuncusu tekrarlanır).
delay_s: yanıttan önce bekleme (zaman aşımı testi).
exit_code: sürecin çıkış kodu.
Özel yanıtlar: "<echo>" istemi geri döndürür; "<introspect>" çalışma klasörünü,
içindeki dosyaları ve CLAUDE* ortam değişkenlerini JSON olarak döndürür;
'<replace>{"file", "old", "new", "report"}' çalışma klasöründeki dosyayı düzenler (revizör taklidi).
"""
from __future__ import annotations

import json
import sys

from .base import Adapter, Invocation

_SCRIPT = r"""
import json, os, sys, time
sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
cfg = json.loads(sys.argv[1])
prompt = sys.stdin.read()
time.sleep(cfg["delay_s"])
out = cfg["response"]
if out == "<echo>":
    out = prompt
elif out.startswith("<replace>"):
    spec = json.loads(out[len("<replace>"):])
    path = spec["file"]
    text = open(path, encoding="utf-8").read().replace(spec["old"], spec["new"])
    open(path, "w", encoding="utf-8").write(text)
    out = spec.get("report", "P-01: uygulandi")
elif out == "<introspect>":
    out = json.dumps({"cwd": os.getcwd(), "files": sorted(os.listdir(".")),
                      "claude_env": sorted(k for k in os.environ if k.startswith("CLAUDE"))})
sys.stdout.write(out)
sys.exit(cfg["exit_code"])
"""


class FakeAdapter(Adapter):
    name = "fake"

    def __init__(self, responses=("TAMAM",), delay_s: float = 0.0, exit_code: int = 0, **kw):
        super().__init__(bin_path=sys.executable, model=kw.pop("model", "fake-model"), **kw)
        self.responses = list(responses)
        self.delay_s = delay_s
        self.exit_code = exit_code
        self.calls = 0

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        response = self.responses[min(self.calls, len(self.responses) - 1)]
        self.calls += 1
        cfg = {"response": response, "delay_s": self.delay_s, "exit_code": self.exit_code}
        return Invocation([self.bin, "-c", _SCRIPT, json.dumps(cfg)], stdin_text=prompt_text)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        return stdout, None, {"output_chars": len(stdout)}, None
