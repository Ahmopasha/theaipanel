"""Kendi maddesinin yerini metinde seçerek göstermek: seçilen parça metnin kaynağında birebir bulunmalı.

Ekran ve kaynak ayrı biçimdedir (ekranda vurgu işareti, liste numarası yok). Burada tarayıcı betiğinin ürettiği
alıntılar, hakem alıntılarını da denetleyen gerçek `quote_verified` ile sınanır."""
import json
import re
import subprocess
import unittest

from tests.test_ui_istemci import NODE, SAHTE_TARAYICI, birlesik_betik
from theaipanel.config import EXAMPLES_DIR
from theaipanel.quotes import normalize, quote_verified

ZOR_METIN = """# Yedekleme **planı** #

Sunucu günde *yaklaşık* **40 GB** yeni veri üretir; `rm -rf /mnt/yedek/*` komutunu `cron` çalıştırır.
Satır ortasında _alt çizgili_ ve kaçışlı \\*yıldız\\* var, a*b*c çarpımı da. Bkz. [kılavuz](https://ornek.test/a_b).

> Uyarı: *diski* silmeden önce
> yedeği **mutlaka** deneyin (bkz. Ek 1).

1. Önce diski bağlayın.
2. Sonra **yedeği** başlatın.
   Devam satırı.
* yıldızlı madde
* ikinci *eğik* madde
  - iç madde 3. adım

```bash
# 1. yorum satırı
for d in /srv/*; do echo "$d" > /tmp/x; done
1. bu bir kod satırı
```

| Ad | Boy *cm* |
|---|---:|
| Çınar | **120** |
| Meşe | 80 |

[YAZAR: kaç *gün* saklanacak?] gün saklanır. Sunucu günde *yaklaşık* **40 GB** yeni veri üretir; bu ikinci geçişi.

~~~
sondaki kod a ** b değişmez
~~~
"""

BETIK = """
const duzYazi = (dugum) => typeof dugum === "string" ? dugum
  : dugum.children.length ? dugum.children.map(duzYazi).join("") : dugum.textContent;
const sonuclar = [];
for (const kaynak of KAYNAKLAR) {
  const ekran = duzYazi(markdown(kaynak));
  const kayit = {ekran: yalnizHarfler(ekran), harfler: harfler(kaynak).dizi, secimler: []};
  let tohum = 7;
  const rasgele = (n) => { tohum = (tohum * 48271) % 2147483647; return tohum % n; };
  for (let n = 0; n < 400; n++) {
    const bas = rasgele(ekran.length);
    const son = Math.min(ekran.length, bas + 1 + rasgele(n % 4 ? 60 : 700));
    const secilen = ekran.slice(bas, son);
    const yer = secimAraligi(kaynak, secilen, ekran.slice(0, bas));
    const ilk = yer ? harfler(kaynak).yerler.findIndex((y) => y >= yer[0]) : -1;
    kayit.secimler.push({secilen, yer: yer && yerMetni(kaynak, ...yer), ilk,
      beklenen: yalnizHarfler(ekran.slice(0, bas)).length});
  }
  sonuclar.push(kayit);
}
console.log(JSON.stringify(sonuclar));
"""


@unittest.skipUnless(NODE, "JavaScript davranış denetimi için Node.js gerekli")
class MetindenSecme(unittest.TestCase):
    def node(self, betik):
        kaynak = '"use strict";\n' + SAHTE_TARAYICI + birlesik_betik() + "\n" + betik
        sonuc = subprocess.run([NODE, "-"], input=kaynak, text=True, capture_output=True, timeout=60)
        self.assertEqual(sonuc.returncode, 0, sonuc.stderr)
        return sonuc.stdout

    def test_every_selection_on_screen_becomes_a_verifiable_quote(self):
        metinler = [ZOR_METIN, *(p.read_text(encoding="utf-8") for p in sorted(EXAMPLES_DIR.rglob("*.md"))[:4])]
        cikti = self.node(f"const KAYNAKLAR = {json.dumps(metinler)};\n" + BETIK)
        for metin, kayit in zip(metinler, json.loads(cikti), strict=True):
            self.assertEqual(kayit["ekran"], kayit["harfler"], "ekrandaki harfler kaynaktakilerle aynı sırada")
            bulunan = 0
            for s in kayit["secimler"]:
                with self.subTest(secilen=s["secilen"], yer=s["yer"]):
                    if not re.search(r"[^\W_]", s["secilen"]):
                        self.assertIsNone(s["yer"])
                        continue
                    bulunan += 1
                    self.assertEqual(s["ilk"], s["beklenen"], "aynı parçanın doğru geçişi bulunur")
                    parcalar = re.fullmatch(r"«(.*?)»(?: … «(.*)»)?", s["yer"]).groups()
                    for parca in filter(None, parcalar):
                        # Yalnızca [YAZAR] notu seçildiyse denetlenecek metin kalmaz (None).
                        self.assertIs(quote_verified(parca, metin), True if normalize(parca) else None, parca)
                    self.assertLess(len(s["yer"]), 320)
            self.assertGreater(bulunan, 300)

    def test_partly_selected_marks_are_cleaned_and_code_is_kept_whole(self):
        cikti = self.node(f"const K = {json.dumps(ZOR_METIN)};\n" + """
const sec = (parca_) => { const i = K.indexOf(parca_); return yerMetni(K, i, i + parca_.length); };
console.log(JSON.stringify([sec("yaklaşık* **40"), sec("/mnt/yedek"), sec("önce\\n> yedeği"), sec("gün* saklan"), sec("\\n\\n")]));
""")
        self.assertEqual(json.loads(cikti), [
            "«yaklaşık 40»", "«`rm -rf /mnt/yedek/*`»", "«önce yedeği»", "«[YAZAR: kaç *gün* saklanacak?]»", ""])
        self.assertIn("yaklaşık 40", normalize(ZOR_METIN))


if __name__ == "__main__":
    unittest.main()
