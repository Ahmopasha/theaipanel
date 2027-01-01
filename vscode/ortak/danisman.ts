// Danışmanın notları: TheAIWorkers'ın onay ekranlarında gösterdiği metin, salt okunur bir belge olarak.

export interface Danisman {
  hata?: string;
  riskler?: Array<{ciddiyet: string; dosya?: string; tur: string; aciklama: string}>;
}

/** `theaiworkers show --json` yanıtından Markdown belgesi; gösterilecek not yoksa "". Metin olduğu gibi, çit içinde
 *  verilir: model çıktısındaki Markdown işlenmez. danisman_metni 0.1.6 ile geldi; eskisinde yalnızca riskler vardır. */
export function danismanBelgesi(gorev: string, v: {danisman?: Danisman | null; danisman_metni?: string}): string {
  const d = v.danisman;
  if (!d) return "";
  const riskler = d.hata ? [] : d.riskler || [];
  const metin = v.danisman_metni || riskler.map((r) => `[${r.ciddiyet}] ${r.dosya || "-"} · ${r.tur}: ${r.aciklama}`).join("\n");
  if (!metin.trim()) return "";
  const enUzun = Math.max(2, ...(metin.match(/`+/g) || []).map((s) => s.length));
  const cit = "`".repeat(enUzun + 1);
  return `# Danışmanın notları · ${gorev}\n\n${cit}text\n${metin.trimEnd()}\n${cit}\n`;
}
