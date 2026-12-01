# Adding a CLI

(Türkçe: [../yeni-cli.md](../yeni-cli.md))

Adding a CLI is **one file**: `src/theaipanel/adapters/<name>.py`. The package discovers `Adapter` subclasses that carry
an `info` attribute; you touch no other file. Keep the module free of top-level side effects (only imports, constants,
classes and functions).

## 1. Class and catalog entry

```python
import subprocess

from .base import Adapter, AdapterInfo, Invocation


class ExampleAdapter(Adapter):
    info = AdapterInfo(
        name="example", brand="Example CLI", bin_name="example", install_url="https://example.example",
        data_note="Metin Example Inc.'e gonderilir.", data_note_en="Text is sent to Example Inc.",
        efforts=("low", "high"), effort_key="effort", forbidden_efforts={},
        prompt_channel="stdin", can_edit=False,
        isolation=("Tools disabled.", "User config not loaded."),
        auth_args=("auth", "status"), models_args=None,
    )
    name = info.name

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        argv = [self.bin, "--print", "--no-tools"]
        if self.model:
            argv += ["--model", self.model]
        return Invocation(argv, stdin_text=prompt_text)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        error = None if exit_code == 0 else f"example exit {exit_code}"
        return stdout, self.model, None, error   # (text, model, usage, error)

    @classmethod
    def login_status(cls, bin_path):
        """Only True/False/None. Never store details such as the e-mail address."""
        res = cls._run_auth_status(bin_path, stderr=subprocess.DEVNULL)   # base helper: uses auth_args, with a timeout, stdin closed
        if res is None:
            return None
        out = res.stdout.lower()
        if b"not logged in" in out:
            return False
        return True if res.returncode == 0 and b"logged in" in out else None
```

## 2. Isolation: the important part

A CLI acting as a reviewer must be able to use **no tools**: file read/write, shell, network, browser, sub-agents, the
user's context files (CLAUDE.md, AGENTS.md …) and memory must all be off. Find the flags that disable them in the CLI's
documentation and pass them in `build`. Set `can_edit=True` only if the CLI can restrict editing to **the files in the
call folder only**.

- Prefer passing the prompt on stdin. If it must be an argument, check the limit with `surec.default_max_arg_bytes()`;
  on Windows never pass a prompt as an argument to a `.cmd/.bat` binary (`surec.is_windows_batch`).
- If the CLI has a login status command, implement the `login_status` class method (as in the example) returning only `True`, `False` or `None`.
  **Never read credential files**, and never store details such as the e-mail address from the command's output.

## 3. Tests

- Offline: under `tests/`, test the `build` arguments and the `parse` logic with fake scripts.
- Real: give the CLI a reviewer role in your config and run `theaipanel verify`. Do not call the adapter "supported"
  until the write, outside-read, network/`file://` and context-leak tests pass.

## 4. Submitting

In the pull request, state the CLI version, the `verify` result and where the isolation flags you use are documented.
