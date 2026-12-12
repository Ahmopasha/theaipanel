"""Sahte (demo) adaptörü: abonelik olmadan paneli uçtan uca denemek için.

Gerçek bir model çağırmaz; istemdeki rol işaretini (`<!-- rol: hakem|editor|revizor -->`) okuyup şemaya
uygun, gerçekçi görünen bir yanıt üretir. Gerçek bir alt süreç (Python) çalıştırır; yalıtılmış klasör,
zaman aşımı ve yeniden deneme akışı gerçek adaptörlerle aynıdır.

Senaryo (her metinle çalışır; hakemin davranışı model adındaki sayıya göre değişir: sahte-1, sahte-2, sahte-3):
- Hakem 1: metnin işaretlemesiz ilk cümlesini birebir alıntılayıp "major" bir bulgu yazar; ayrıca içinde virgül
  olan en uzun cümle için "minor" bir bulgu (uzun cümle).
- Hakem 2: aynı ilk cümle için aynı bulguyu "minor" önemle yazar (hakemler önemde ayrışır) ve taslakta geçmeyen,
  uydurma bir alıntıyla "major" bir bulgu ekler (alıntı doğrulaması bunu yakalar).
- Hakem 3: yalnızca uzun cümle bulgusunu yazar.
- Editör: alıntısı taslakta bulunan bulguları alıntıya göre birleştirir, en yüksek önemi seçip kabul eder ve plan
  maddesi yazar; alıntısı taslakta olmayan bulguyu reddeder. Bulgu yoksa defterdeki açık maddeleri çözüldü sayar.
- Revizör: yalnızca kullanıcının onayladığı plan maddelerini uygular: «uzun cümle»yi virgülden ikiye böler, diğer
  «alıntı»ların sonuna kısa bir açıklama ekler.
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

def sentences(doc):
    """Düz metin cümleleri (liste maddelerinin içi dahil; başlık, tablo, kod ve işaretli satırlar hariç)."""
    out, in_fence = [], False
    for line in doc.splitlines():
        s = line.strip()
        if s.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence or not s or s.startswith(("#", ">", "|", "<", "[")):
            continue
        s = re.sub(r"^(?:[-+]\s+|\d+[.)]\s+)", "", s)
        if any(ch in s for ch in "*`_[]"):
            continue
        out += [m.group(1) for m in re.finditer(r"(\S.*?[.!?])(?=\s|$)", s)]
    return out

def long_sentence(doc, skip):
    """İçinde virgül olan en uzun cümle (ilk cümle hariç): demoda 'uzun cümle' bulgusunun hedefi."""
    best = None
    for s in sentences(doc):
        if s != skip and ", " in s and len(s.split()) >= 6 and (best is None or len(s) > len(best)):
            best = s
    return best

def upper_first(s):
    if not s:
        return s
    c = s[0]
    return ("İ" if c == "i" and not EN else c.upper()) + s[1:]

# İngilizce şablon ya da İngilizce rapor dili istenmişse yanıt İngilizce (demo için).
EN = bool(re.match(r"<!--\s*rol:\s*[a-z]+\s*-->\n# Task", prompt)) or "Rapor dili: English" in prompt

def T(tr, en):
    return en if EN else tr

role = re.search(r"<!--\s*rol:\s*([a-z]+)\s*-->", prompt)
role = role.group(1) if role else None

def finding(sev, cat, loc, quote, problem, suggestion):
    return {"severity": sev, "category": cat, "location": loc, "quote": quote, "problem": problem,
            "suggestion": suggestion, "confidence": cfg["confidence"]}

if role == "hakem":
    doc = tag("metin") or ""
    sent = first_sentence(doc)
    if digest(doc) in state()["fixed"] or sent is None:
        out = {"verdict": "kabul", "summary": T("Sahte hakem: metin amaca uygun, engelleyici sorun yok.",
                                                "Fake reviewer: the text fits its purpose; no blocking issue."),
               "strengths": [T("Yapı açık.", "The structure is clear.")], "findings": []}
    else:
        # Üç hakemin her biri farklı bakar (model adındaki sayıya göre): ikisi açılış cümlesinde birleşir ama
        # önemde ayrışır, biri taslakta olmayan bir alıntı uydurur, ikisi aynı uzun cümleyi bulur.
        num = re.search(r"(\d+)", cfg.get("model") or "")
        kind = (int(num.group(1)) - 1) % 3 if num else 0
        long_s = long_sentence(doc, sent)
        opening = lambda sev: finding(
            sev, T("aciklik", "clarity"), T("ilk paragraf", "first paragraph"), sent,
            T("Açılış cümlesi, okurun neden önemsemesi gerektiğini söylemiyor (sahte bulgu).",
              "The opening sentence does not tell the reader why it matters (fake finding)."),
            T("Cümlenin sonuna amacı belirten kısa bir ek yapın.",
              "Add a short note on the purpose at the end of the sentence."))
        longf = finding(
            "minor", T("akicilik", "readability"), T("uzun cümle", "long sentence"), long_s,
            T("Cümle iki ayrı işi bir arada anlatıyor; okur ikinci adımı kaçırabilir (sahte bulgu).",
              "The sentence packs two steps together; the reader may miss the second one (fake finding)."),
            T("Cümleyi virgülden ikiye bölün.", "Split the sentence in two at the comma.")) if long_s else None
        made_up = finding(
            "major", T("dogruluk", "accuracy"), T("ilk paragraf", "first paragraph"),
            sent.rstrip(".!?") + T(" ve bütün ayrıntıları verir.", " and gives every detail."),
            T("Metin bütün ayrıntıları verdiğini söylüyor ama vermiyor (sahte bulgu).",
              "The text claims to give every detail but does not (fake finding)."),
            T("İddiayı kaldırın.", "Remove the claim."))
        found = [[opening("major"), longf], [opening("minor"), made_up], [longf]][kind]
        found = [f for f in found if f]
        out = {"verdict": "kucuk_revizyon" if found else "kabul",
               "summary": T("Sahte hakem: açılış cümlesi okura yeterli bağlam vermiyor.",
                            "Fake reviewer: the opening sentence gives the reader too little context.") if kind < 2 else
                          T("Sahte hakem: metin akıcı ama bir cümle fazla yüklü.",
                            "Fake reviewer: the text reads well but one sentence carries too much."),
               "strengths": [T("Konu açıkça belirtilmiş.", "The topic is stated clearly.")], "findings": found}
    print(json.dumps(out, ensure_ascii=False))
elif role == "editor":
    reviews = json.loads(tag("hakem_raporlari") or "{}")
    try:
        ledger = json.loads(tag("defter") or "[]")
    except ValueError:
        ledger = []
    findings = [f for r in reviews.values() for f in r.get("findings", [])]
    nums = [int(e["id"].split("-")[1]) for e in ledger if str(e.get("id", "")).startswith("I-")]
    nxt = max(nums, default=0)
    rank = {"kritik": 0, "major": 1, "minor": 2}
    groups = {}   # alıntısı taslakta bulunan bulgular alıntıya göre birleşir; bulunmayanlar ayrı kalır
    for f in findings:
        key = ("yok", f["id"]) if f.get("quote_verified") is False else ("var", f.get("quote"))
        groups.setdefault(key, []).append(f)
    items, resolved = [], []
    for (kind, quote), fs in groups.items():
        nxt += 1
        sevs = sorted({f["severity"] for f in fs}, key=rank.get)
        base = {"ledger_id": "I-%03d" % nxt, "is_new": True, "category": fs[0]["category"],
                "merged_from": [f["id"] for f in fs], "oscillation": False}
        if kind == "yok":
            items.append({**base, "title": T("Doğrulanamayan iddia bulgusu", "Unverifiable claim finding"),
                          "severity": sevs[0], "decision": "ret", "plan": None,
                          "rationale": T("Hakemin alıntısı taslakta birebir geçmiyor; bulgu metindeki bir şeye "
                                         "dayanmıyor (sahte editör).",
                                         "The reviewer's quote does not appear in the draft, so the finding has no basis "
                                         "in the text (fake editor).")})
            continue
        longf = fs[0]["category"] in ("akicilik", "readability")
        why = T("%d hakem aynı cümleyi buldu" % len(fs), "%d reviewers flagged the same sentence" % len(fs))
        if len(sevs) > 1:
            ad = {"kritik": "kritik", "major": "önemli", "minor": "küçük"}
            why += T("; önemde ayrıştılar (%s), editör %s seçti" % (" / ".join(ad[x] for x in sevs), ad[sevs[0]]),
                     "; they disagreed on severity (%s), the editor chose %s" % (" / ".join(sevs), sevs[0]))
        items.append({**base, "severity": sevs[0], "decision": "kabul",
                      "title": T("Uzun cümle ikiye bölünmeli", "Split the long sentence") if longf else
                               T("Açılış cümlesi bağlam vermiyor", "Opening sentence lacks context"),
                      "rationale": why + T(" (sahte editör).", " (fake editor)."),
                      "plan": {"action": (T("«%s» cümlesini virgülden ikiye böl.", "Split «%s» in two at the comma.")
                                          if longf else
                                          T("«%s» cümlesinin sonuna amacı belirten kısa bir ek yap.",
                                            "Add a short note on the purpose at the end of «%s».")) % quote,
                               "location": fs[0]["location"], "author_input_needed": None}})
    if not findings:
        resolved = [e["id"] for e in ledger if e.get("status") in ("acik", "beklemede")
                    and e.get("source") != "orkestrator"]
    accepted = [i for i in items if i["decision"] == "kabul"]
    out = {"round_verdict": ("buyuk_revizyon" if any(i["severity"] != "minor" for i in accepted) else
                             "kucuk_revizyon") if accepted else "kabul",
           "items": items, "resolved": resolved,
           "notes_for_user": T("Sahte editör: bu bir demo çalışmasıdır; gerçek bir model çağrılmadı. Bir maddeyi "
                               "reddedip devam ederseniz düzeltici yalnızca kabul ettiklerinizi uygular.",
                               "Fake editor: this is a demo run; no real model was called. Reject an item and continue "
                               "to see the reviser apply only what you accepted.") if items else
                             T("Sahte editör: bu bir demo çalışmasıdır; gerçek bir model çağrılmadı.",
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
            old = quote.group(1)
            if re.search(r"ikiye böl|\bsplit\b", todo.group(1), re.I) and ", " in old:
                head, tail = old.split(", ", 1)
                new = head + ". " + upper_first(tail)
            else:
                new = old + " " + (cfg["addition_en"] if EN else cfg["addition"])
            text = text.replace(old, new, 1)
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
               "confidence": "yuksek", "model": self.model}
        return Invocation([self.bin, "-I", "-c", _SCRIPT, json.dumps(cfg)], stdin_text=prompt_text)

    def parse(self, stdout, stderr, exit_code, out_dir, label):
        error = None if exit_code == 0 else f"sahte araç çıkış {exit_code}: {stderr.strip()[-200:]}"
        return stdout.strip(), self.model, {"output_chars": len(stdout)}, error
