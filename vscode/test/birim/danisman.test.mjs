// Danışman notlarının belgesi (VS Code gerekmez): node --test test/birim/
import {test} from "node:test";
import assert from "node:assert/strict";
import {createRequire} from "node:module";

const require = createRequire(import.meta.url);
const {danismanBelgesi} = require("../../build/test/danisman.cjs");

const risk = {ciddiyet: "yuksek", dosya: "a.py", tur: "ag", aciklama: "dışarı bağlanıyor"};

test("sunucunun onay ekranındaki metin olduğu gibi gösterilir", () => {
  const metin = "Danışmanın risk notları:\n  [yuksek] a.py · ag: x\n\nDanışman neye baktı:\n  ağ: buldu · x";
  assert.equal(danismanBelgesi("g1", {danisman: {riskler: [risk]}, danisman_metni: metin}),
    "# Danışmanın notları · g1\n\n```text\n" + metin + "\n```\n");
});

test("risk yazılmasa da hesap gösterilir; danışman yoksa belge yok", () => {
  assert.match(danismanBelgesi("g", {danisman: {riskler: []}, danisman_metni: "Danışman neye baktı:"}), /neye baktı/);
  assert.equal(danismanBelgesi("g", {danisman: null, danisman_metni: "Danışman yok: risk notu yok."}), "");
});

test("eski theaiworkers: metin yoksa risk notları listelenir", () => {
  assert.match(danismanBelgesi("g", {danisman: {riskler: [risk]}}), /\[yuksek\] a\.py · ag: dışarı bağlanıyor/);
  assert.equal(danismanBelgesi("g", {danisman: {riskler: []}}), "");
  assert.equal(danismanBelgesi("g", {danisman: {hata: "yanıt yok"}}), "");
});

test("model çıktısı çitten çıkıp Markdown olamaz", () => {
  const belge = danismanBelgesi("g", {danisman: {riskler: []}, danisman_metni: "```\n# başlık\n````"});
  assert.ok(belge.includes("\n`````text\n"));
  assert.ok(belge.endsWith("\n`````\n"));
});
