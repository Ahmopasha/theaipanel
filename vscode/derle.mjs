// İki eklentiyi tek dosyaya derler (esbuild) ve köprü betiğini her eklentinin media/ klasörüne kopyalar.
//   node derle.mjs          → theaipanel/dist/extension.js, theaiworkers/dist/extension.js
//   node derle.mjs --test   → build/test/*.cjs (birim testleri için VS Code'a bağlı olmayan modüller)
//   node derle.mjs --paketle → derler ve dist/<eklenti>-<sürüm>.vsix üretir (vsce; bağımlılık paketlenmez)
import * as esbuild from "esbuild";
import {execFileSync} from "node:child_process";
import {copyFileSync, mkdirSync, readFileSync} from "node:fs";
import {dirname, join} from "node:path";
import {fileURLToPath} from "node:url";

const kok = dirname(fileURLToPath(import.meta.url));
const ortak = {bundle: true, platform: "node", format: "cjs", target: "node20", sourcemap: false, logLevel: "warning"};

if (process.argv.includes("--test")) {
  for (const ad of ["komut", "kopru", "sunucu", "danisman"]) {
    await esbuild.build({...ortak, entryPoints: [join(kok, "ortak", ad + ".ts")], outfile: join(kok, "build", "test", ad + ".cjs")});
  }
} else {
  for (const eklenti of ["theaipanel", "theaiworkers"]) {
    await esbuild.build({
      ...ortak,
      entryPoints: [join(kok, eklenti, "src", "extension.ts")],
      outfile: join(kok, eklenti, "dist", "extension.js"),
      external: ["vscode"],
      minify: false,
    });
    mkdirSync(join(kok, eklenti, "media"), {recursive: true});
    copyFileSync(join(kok, "ortak", "kopru-istemci.js"), join(kok, eklenti, "media", "kopru-istemci.js"));
  }
}

if (process.argv.includes("--paketle")) {
  mkdirSync(join(kok, "dist"), {recursive: true});
  const vsce = join(kok, "node_modules", ".bin", process.platform === "win32" ? "vsce.cmd" : "vsce");
  for (const eklenti of ["theaipanel", "theaiworkers"]) {
    const {version} = JSON.parse(readFileSync(join(kok, eklenti, "package.json"), "utf8"));
    execFileSync(vsce, ["package", "--no-dependencies", "-o", join(kok, "dist", `${eklenti}-${version}.vsix`)],
      {cwd: join(kok, eklenti), stdio: "inherit", shell: process.platform === "win32"});
  }
}
