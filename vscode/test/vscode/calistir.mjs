// Gerçek VS Code içinde iki eklentiyi birlikte sınar (@vscode/test-electron).
//
// Kurulu VS Code kullanılır (VSCODE_YOLU ya da macOS'ta /Applications/Visual Studio Code.app); bulunamazsa
// @vscode/test-electron kararlı sürümü indirir (birkaç yüz MB). Kullanıcının VS Code ayarlarına ve eklentilerine
// dokunulmaz: ayrı kullanıcı ve eklenti klasörü, sahte yapılandırma, geçici çalışma ve görev klasörleri.
//
// Python tarafı: geliştirme deposunun .venv'i (THEAIPANEL_PYTHON ile değiştirilebilir). Hiçbir model çağrılmaz.

import {runTests} from "@vscode/test-electron";
import {execFileSync} from "node:child_process";
import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import {fileURLToPath} from "node:url";

const kok = path.dirname(path.dirname(path.dirname(fileURLToPath(import.meta.url))));   // vscode/
const depo = path.dirname(kok);
const python = process.env.THEAIPANEL_PYTHON || path.join(depo, ".venv", "bin", "python");
if (!fs.existsSync(python)) {
  console.error(`Python bulunamadı: ${python} (THEAIPANEL_PYTHON ile verin)`);
  process.exit(2);
}

const gecici = fs.mkdtempSync(path.join(os.tmpdir(), "eklenti-vscode-"));
const bin = path.join(gecici, "bin");
fs.mkdirSync(bin);
for (const [ad, modul] of [["theaipanel", "theaipanel"], ["theaiworkers", "theaiworkers"]]) {
  const dosya = path.join(bin, ad);
  fs.writeFileSync(dosya, `#!/bin/sh\nPYTHONPATH="${depo}/src:${depo}/workers/src" exec "${python}" -m ${modul} "$@"\n`, {mode: 0o755});
}
const ayar = path.join(gecici, "ayar");
fs.mkdirSync(ayar);
fs.writeFileSync(path.join(ayar, "config.yaml"), `works_dir: ${path.join(gecici, "calismalar")}\ngit_commit: false\n`);
const calismaAlani = path.join(gecici, "depo");
fs.mkdirSync(calismaAlani);
fs.writeFileSync(path.join(calismaAlani, "taslak.md"), "# Deneme taslağı\n\nBir paragraf.\n");
fs.writeFileSync(path.join(calismaAlani, "kod.py"), "def topla(a, b):\n    return a + b\n");
execFileSync("git", ["init", "-q", "-b", "main"], {cwd: calismaAlani});
execFileSync("git", ["-c", "user.name=deneme", "-c", "user.email=deneme@example.invalid", "add", "."], {cwd: calismaAlani});
execFileSync("git", ["-c", "user.name=deneme", "-c", "user.email=deneme@example.invalid", "commit", "-q", "-m", "ilk"],
  {cwd: calismaAlani});
const kullanici = path.join(gecici, "kullanici");
fs.mkdirSync(path.join(kullanici, "User"), {recursive: true});
fs.writeFileSync(path.join(kullanici, "User", "settings.json"), JSON.stringify({
  "theaipanel.komutYolu": path.join(bin, "theaipanel"),
  "theaiworkers.komutYolu": path.join(bin, "theaiworkers"),
  "theaipanel.mcpSunucusunuTanit": false,
  "theaiworkers.mcpSunucusunuTanit": false,
  "security.workspace.trust.enabled": false,
  "telemetry.telemetryLevel": "off",
  "update.mode": "none",
  "extensions.autoUpdate": false,
}, null, 2));

let vscodeExecutablePath = process.env.VSCODE_YOLU;
const macYolu = "/Applications/Visual Studio Code.app/Contents/MacOS/Electron";
const macYolu2 = "/Applications/Visual Studio Code.app/Contents/MacOS/Code";
if (!vscodeExecutablePath && process.platform === "darwin") {
  vscodeExecutablePath = [macYolu2, macYolu].find((y) => fs.existsSync(y));
}

try {
  await runTests({
    vscodeExecutablePath,
    extensionDevelopmentPath: [path.join(kok, "theaipanel"), path.join(kok, "theaiworkers")],
    extensionTestsPath: path.join(kok, "test", "vscode", "suite.cjs"),
    launchArgs: [calismaAlani, "--user-data-dir", kullanici, "--extensions-dir", path.join(gecici, "eklentiler"),
      "--disable-workspace-trust", "--skip-welcome", "--skip-release-notes", "--disable-gpu"],
    extensionTestsEnv: {
      THEAIPANEL_HOME: ayar,
      THEAIWORKERS_DIR: path.join(gecici, "gorevler"),
      THEAIPANEL_TARAYICI_YOK: "1",
      SINAMA_GECICI: gecici,
      SINAMA_BIN: bin,
    },
  });
  console.log("VS Code sınamaları geçti.");
} catch (e) {
  console.error("VS Code sınamaları başarısız:", e);
  process.exitCode = 1;
} finally {
  if (!process.env.SINAMA_KLASORU_KALSIN) fs.rmSync(gecici, {recursive: true, force: true});
}
