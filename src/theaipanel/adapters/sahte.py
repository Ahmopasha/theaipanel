"""Sahte (demo) adaptörü: abonelik olmadan paneli uçtan uca denemek için.

Gerçek bir model çağırmaz; istemdeki rol işaretini (`<!-- rol: hakem|editor|revizor -->`) okuyup şemaya
uygun, gerçekçi görünen bir yanıt üretir. Gerçek bir alt süreç (Python) çalıştırır; yalıtılmış klasör,
zaman aşımı ve yeniden deneme akışı gerçek adaptörlerle aynıdır.

Senaryo (her metinle çalışır):
- Hakem: metnin işaretlemesiz ilk cümlesini birebir alıntılayıp "major" bir bulgu yazar.
- Editör: bütün bulguları tek kayıtta birleştirip kabul eder ve bir plan maddesi yazar; bulgu yoksa
  defterdeki açık maddeleri çözüldü sayar.
- Revizör: plan maddesindeki «alıntı»yı metinde bulup sonuna kısa bir açıklama ekler.
- Revize edilmiş metni (sha256) bir durum dosyasına yazar; sonraki turda hakemler o metni görünce kabul verir.
  Böylece iki turda son kabule ulaşılır.

İstem şablonları değiştirilirse (rol işareti ya da <metin>, <hakem_raporlari>, <defter>, <plan> etiketleri
silinirse) sahte adaptör yanıt üretemez; bu yalnızca demo ve test içindir.
"""
from __future__ import annotations

import json
import sys

from .base import Adapter, AdapterInfo, Invocation

_SCRIPT = r'''
import hashlib, json, os, re, sys
sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
cfg = json.loads(sys.argv[1])
prompt = sys.stdin.read()

def tag(name):
    # Etiketler satır başında durur (istem metnindeki `<metin>` gibi anmalar eşleşmez).
    m = re.search(r"^<%s>\n(.*?)\n?^</%s>$" % (name, name), prompt, re.S | re.M)
    return m.group(1) if m else None

def digest(text):
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()

def state():
    try:
        return json.load(open(cfg["state"], encoding="utf-8"))
    except (OSError, ValueError):
        return {"fixed": []}

def first_sentence(doc):
    in_fence = False
    for line in doc.splitlines():
        s = line.strip()
        if s.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence or not s or s.startswith(("#", ">", "|", "-", "<", "[")) or re.match(r"\d+[.)] ", s):
            continue
        if any(ch in s for ch in "*`_[]"):
            continue
        m = re.match(r"(.+?[.!?])(\s|$)", s)
        sent = (m.group(1) if m else s)
        if len(sent.split()) >= 3:
            return sent
    return None

# İngilizce şablon ya da İngilizce rapor dili istenmişse yanıt İngilizce (demo için).
EN = bool(re.match(r"<!--\s*rol:\s*[a-z]+\s*-->\n# Task", prompt)) or "Rapor dili: English" in prompt

def T(tr, en):
    return en if EN else tr

role = re.search(r"<!--\s*rol:\s*([a-z]+)\s*-->", prompt)
role = role.group(1) if role else None

if role == "hakem":
    doc = tag("metin") or ""
    sent = first_sentence(doc)
    if digest(doc) in state()["fixed"] or sent is None:
        out = {"verdict": "kabul", "summary": T("Sahte hakem: metin amaca uygun, engelleyici sorun yok.",
                                                "Fake reviewer: the text fits its purpose; no blocking issue."),
               "strengths": [T("Yapı açık.", "The structure is clear.")], "findings": []}
    else:
        out = {"verdict": "kucuk_revizyon",
               "summary": T("Sahte hakem: açılış cümlesi okura yeterli bağlam vermiyor.",
                            "Fake reviewer: the opening sentence gives the reader too little context."),
               "strengths": [T("Konu açıkça belirtilmiş.", "The topic is stated clearly.")],
               "findings": [{"severity": "major", "category": T("aciklik", "clarity"),
                             "location": T("ilk paragraf", "first paragraph"),
                             "quote": sent,
                             "problem": T("Açılış cümlesi, okurun neden önemsemesi gerektiğini söylemiyor (sahte bulgu).",
                                          "The opening sentence does not tell the reader why it matters (fake finding)."),
                             "suggestion": T("Cümlenin sonuna amacı belirten kısa bir ek yapın.",
                                             "Add a short note on the purpose at the end of the sentence."),
                             "confidence": cfg["confidence"]}]}
    print(json.dumps(out, ensure_ascii=False))
elif role == "editor":
    reviews = json.loads(tag("hakem_raporlari") or "{}")
    try:
        ledger = json.loads(tag("defter") or "[]")
    except ValueError:
        ledger = []
    findings = [f for r in reviews.values() for f in r.get("findings", [])]
    nums = [int(e["id"].split("-")[1]) for e in ledger if str(e.get("id", "")).startswith("I-")]
    items, resolved = [], []
    if findings:
        quote = findings[0]["quote"]
        items.append({"ledger_id": "I-%03d" % (max(nums, default=0) + 1), "is_new": True,
                      "title": T("Açılış cümlesi bağlam vermiyor", "Opening sentence lacks context"),
                      "severity": "major", "category": T("aciklik", "clarity"),
                      "merged_from": [f["id"] for f in findings], "decision": "kabul",
                      "rationale": T("Hakemler aynı cümlede birleşiyor (sahte editör).",
                                     "The reviewers agree on the same sentence (fake editor)."), "oscillation": False,
                      "plan": {"action": T("«%s» cümlesinin sonuna amacı belirten kısa bir ek yap.",
                                           "Add a short note on the purpose at the end of «%s».") % quote,
                               "location": T("ilk paragraf", "first paragraph"), "author_input_needed": None}})
    else:
        resolved = [e["id"] for e in ledger if e.get("status") in ("acik", "beklemede")
                    and e.get("source") != "orkestrator"]
    out = {"round_verdict": "buyuk_revizyon" if items else "kabul", "items": items, "resolved": resolved,
           "notes_for_user": T("Sahte editör: bu bir demo çalışmasıdır; gerçek bir model çağrılmadı.",
                               "Fake editor: this is a demo run; no real model was called.")}
    print(json.dumps(out, ensure_ascii=False))
elif role == "revizor":
    plan = tag("plan") or ""
    files = [f for f in sorted(os.listdir(".")) if os.path.isfile(f)]
    if not files:
        print(T("Sahte revizör: düzenlenecek dosya yok.", "Fake reviser: no file to edit."))
        sys.exit(0)
    path = files[0]
    text = open(path, encoding="utf-8").read()
    lines = []
    for block in re.split(r"\n\s*\n", plan.strip()):
        pid = re.match(r"(P-\d+)", block.strip())
        todo = re.search(r"(?:Yapılacak|Yapilacak|Action):\s*(.*)", block)
        quote = re.search(r"«(.+?)»", todo.group(1)) if todo else None
        if not pid:
            continue
        if quote and quote.group(1) in text:
            new = quote.group(1) + " " + (cfg["addition_en"] if EN else cfg["addition"])
            text = text.replace(quote.group(1), new, 1)
            lines += ["%s: uygulandi" % pid.group(1), "%s cümle: «%s»" % (pid.group(1), new)]
        else:
            lines.append("%s: uygulanamadi " % pid.group(1) + T("(sahte revizör alıntıyı bulamadı)",
                                                                   "(the fake reviser could not find the quote)"))
    open(path, "w", encoding="utf-8").write(text)
    st = state()
    st["fixed"] = (st["fixed"] + [digest(text)])[-200:]
    os.makedirs(os.path.dirname(cfg["state"]), exist_ok=True)
    json.dump(st, open(cfg["state"], "w", encoding="utf-8"))
    print("\n".join(lines) or T("Sahte revizör: plan maddesi yok.", "Fake reviser: no plan items."))
else:
    print("TAMAM")
'''

ADDITION = "(Sahte revizör ekledi: bu cümle okura metnin amacını da söyler.)"
ADDITION_EN = "(Added by the fake reviser: this sentence now also tells the reader the purpose.)"


class SahteAdapter(Adapter):
    """config: adapter: sahte. Model adı yalnızca kayıt içindir."""
    info = AdapterInfo(
        name="sahte", brand="Sahte (demo)", bin_name=None, install_url=None,
        data_note="Metin makineden çıkmaz.",
        data_note_en="Text never leaves your machine.",
        efforts=(), effort_key="effort", forbidden_efforts={}, prompt_channel="stdin", can_edit=True,
        isolation=("Yerel Python alt süreci yalıtılmış çağrı klasöründe çalışır.",),
        auth_args=None, models_args=None,
    )
    name = info.name

    def __init__(self, bin_path=None, model=None, **kw):
        super().__init__(bin_path=bin_path or sys.executable, model=model or "sahte-model", **kw)

    def build(self, prompt_text, timeout, call_dir, out_dir, label):
        cfg = {"state": str(self.isolation_root.parent / "sahte-durum.json"), "addition": ADDITION, "addition_en": ADDITION_EN,
               "confidence": "yuksek"}
        return Invocation([self.bin, "-I", "-c", _SCRIPT, json.dumps(cfg)], stdin_text=prompt_text)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        error = None if exit_code == 0 else f"sahte araç çıkış {exit_code}: {stderr.strip()[-200:]}"
        return stdout.strip(), self.model, {"output_chars": len(stdout)}, error
