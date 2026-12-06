# Using EVREN as a reviewer

(Türkçe: [../evren.md](../evren.md))

[EVREN](https://evren.ssyz.org.tr) is the AI platform of Türkiye's Secretariat of Defence Industries. Sign-in is
through e-Devlet; with a personal API key the platform offers an LLM API compatible with the OpenAI format. In the
panel EVREN appears as a separate adapter called `evren` and can be assigned as a reviewer, editor, reviser or holdout reviewer.

## How it works

There is no CLI in between. The panel sends only the prompt to the `/chat/completions` endpoint of the EVREN API and
reads the answer. The model cannot see your files, use tools or run commands; every call stands alone and no session
is kept. This is the strictest reviewer isolation in the panel (see [isolation.md](isolation.md)).

- **Key:** read, in this order, from an environment variable (default `EVREN_API_KEY`), the macOS Keychain or a key
  file only you can read; it is never written to the configuration file. The configuration holds only the
  variable's **name**, which must start with `EVREN` (e.g. `EVREN_API_KEY`,
  `EVREN_WORK`) so that no other secret can be sent to the EVREN address. The panel never writes the key anywhere outside the request and masks it if it comes back in
  an answer or error text. The key variable is not passed to the other CLIs (Claude Code, Codex, Antigravity, Kimi).
- **Address:** default `https://evren-llmapi.ssyz.org.tr/v1`. Only `https://` is accepted (except `http://localhost`
  for a gateway on this machine); the address may not hold user info, a query or `#`. Redirects are not followed,
  so the key is never carried to another address.
- **Can be the reviser (text mode):** EVREN never touches files; the panel puts the draft in the prompt, EVREN returns
  the full revised text and the panel writes the file. Long drafts take longer; if the model's output limit is too
  short for the whole draft the panel reports a cut-off answer and leaves the file alone; then pick another reviser.
- **The models are not Claude.** EVREN serves open models (e.g. GLM, DeepSeek). This adds a different model family
  next to the Claude and Codex reviewers; check the round results to see whether its view really differs.

## Setup

1. Sign in to EVREN with e-Devlet and create your API key.
2. Save the key (do **not** put it in the configuration file):

   ```bash
   theaipanel key evren
   ```

   On macOS the key goes into the Keychain, encrypted; on other systems it is written to `anahtarlar/EVREN_API_KEY`
   in the configuration folder with permissions only you can read (0600). You type the key in the terminal; it is not
   shown. Agent apps opened from the desktop (Kimi, Codex, Antigravity) then see the key too, and it survives a
   restart. `theaipanel key evren --status` says where the key is read from (never its value); `--delete` removes it.
   The environment variable (`export EVREN_API_KEY='...'`) still works and wins when set; remove an old `export` line
   if your key changed. The panel ignores a key file that others can read or that is a symbolic link.
3. Enable the reviewer. The example configuration written by `theaipanel init` has `reviewer-evren` ready and disabled:

   ```yaml
   reviewers:
     - id: reviewer-evren
       adapter: evren
       model: glm-5.3          # example; see below for valid names
       enabled: true

   evren:
     base_url: https://evren-llmapi.ssyz.org.tr/v1
     api_key_env: EVREN_API_KEY   # the NAME of the variable holding the key
   ```

   In the web interface, pick the `EVREN` adapter for a reviewer on the **Settings** screen. While the key is set,
   the model list comes straight from EVREN. The address and variable name are under **Settings → EVREN**.
4. Before you can use the API, EVREN asks you to accept the current version of its terms. Until then requests fail
   with `HTTP 403 ... terms/accept`. Reading and accepting the terms is your decision; the panel does not do it for
   you. To read them (in the shell where the key is set):

   ```bash
   curl -s -H "Authorization: Bearer $EVREN_API_KEY" https://evren-llmapi.ssyz.org.tr/v1/terms/text
   ```

   If you accept, with the version number from the error (e.g. 1):

   ```bash
   curl -s -X POST -H "Authorization: Bearer $EVREN_API_KEY" -H "Content-Type: application/json" \
     -d '{"version": 1}' https://evren-llmapi.ssyz.org.tr/v1/terms/accept
   ```

5. Check:

   ```bash
   theaipanel doctor      # is the evren row "ready" (sends no request)
   theaipanel preflight   # a short trial request for each role
   ```

If the address, key or model is missing, the panel sends no chat request to EVREN for that role; `doctor` and the
round output say what is missing. (When the address and key are set, the Settings screen asks `/models` for the model
list.)

## Good to know

- **Data:** your text goes to EVREN. Check EVREN's written terms for where data is processed; the panel does not
  verify this. See [data-warning.md](data-warning.md).
- **Sources:** the address and model names come from community guides, not from EVREN's (non-public) guide. If EVREN
  changes them, update `evren.base_url` and the role's `model`; the list on the Settings screen comes from EVREN's
  `/models` answer (cached for 10 minutes).
- **Quota:** EVREN's daily token limit and free period can change; check the platform. The panel's own per-work
  limits (`limits`) count EVREN calls too.
