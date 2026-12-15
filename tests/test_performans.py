"""Kim ne yaptı: rol ve model başına performans raporu (performans.py), komut satırı, web API ve MCP aracı."""
import io
import json
import pathlib
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from unittest import mock

from theaipanel import uygulama
from theaipanel import cli, dil, performans
from theaipanel.ui import api


def yaz(p: pathlib.Path, veri) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(veri if isinstance(veri, str) else json.dumps(veri, ensure_ascii=False), encoding="utf-8")


def bulgu(fid, derece="major", alinti="metin", dogru=True):
    return {"id": fid, "severity": derece, "category": "doğruluk", "location": "1", "quote": alinti,
            "quote_verified": dogru, "problem": "p", "suggestion": "s"}


def kayit(lid, durum, gecmis):
    return {"id": lid, "first_round": 1, "title": lid, "severity": "major", "category": "doğruluk",
            "status": durum, "history": gecmis}


def calisma_kur(kok: pathlib.Path, ad="2026-12-13_deneme") -> pathlib.Path:
    """İki tur, üç hakem (biri yazım denetçisi), editör ve düzeltici. Sayılar elle hesaplanabilir."""
    d = kok / ad
    d.mkdir(parents=True, exist_ok=True)
    from theaipanel.sahiplik import isaretle
    isaretle(d)                                     # panelin çalışması (arşivleme yalnızca bunlara)
    yaz(d / "run.json", {"created": "2026-12-13T10:00:00", "finished": "2026-12-13T11:30:00", "rubric": "genel",
                         "max_rounds": 3, "gate": "manual", "draft_suffix": ".md"})
    yaz(d / "ayarlar.yaml", "reviewers:\n- id: r-claude\n  adapter: claude\n- id: r-codex\n  adapter: codex\n"
                            "- id: imla-1\n  adapter: ollama\n  gorev: imla\neditor:\n  adapter: claude\n"
                            "reviser:\n  adapter: claude\n")
    m1 = {"A": {"reviewer": "r-codex", "adapter": "codex", "model": "gpt-x", "ok": True, "attempts": 1,
                "duration_s": 100},
          "B": {"reviewer": "r-claude", "adapter": "claude", "model": "opus-x", "ok": True, "attempts": 1,
                "duration_s": 50},
          "C": {"reviewer": "imla-1", "adapter": "ollama", "model": "yerel", "ok": True, "attempts": 1,
                "duration_s": 10}}
    # 2. turda etiketler karıldı: B artık codex, A claude.
    m2 = {"A": dict(m1["B"], duration_s=40), "B": dict(m1["A"], duration_s=90, ok=False, attempts=2),
          "C": m1["C"]}
    yaz(d / "tur-01" / "mapping.json", m1)
    yaz(d / "tur-02" / "mapping.json", m2)
    yaz(d / "tur-01" / "reviews" / "A.json", {"verdict": "x", "findings": [
        bulgu("A-1", "kritik"), bulgu("A-2"), bulgu("A-3", "minor", dogru=False)]})
    yaz(d / "tur-01" / "reviews" / "B.json", {"verdict": "x", "findings": [bulgu("B-1"), bulgu("B-2", "minor")]})
    yaz(d / "tur-01" / "reviews" / "C.json", {"verdict": "x", "findings": [bulgu("C-1", "minor", alinti="")]})
    yaz(d / "tur-02" / "reviews" / "A.json", {"verdict": "x", "findings": [bulgu("A-1", "minor")]})
    # B (codex) 2. turda rapor veremedi: dosya olsa bile sayılmaz.
    yaz(d / "tur-02" / "reviews" / "B.json", {"verdict": "x", "findings": [bulgu("B-9")]})
    yaz(d / "tur-01" / "editor.json", {"items": [], "resolved": []})
    yaz(d / "tur-02" / "editor.json", {"items": [], "resolved": []})
    yaz(d / "tur-01" / "editor_call.json", {"model": "fable-x", "ok": True, "attempts": 1, "duration_s": 30})
    yaz(d / "ledger.json", [
        # Ortak kayıt (codex + claude), kabul.
        kayit("I-001", "cozuldu", [{"round": 1, "raised_by": ["A-1", "B-1"], "editor_decision": "kabul",
                                    "user_decision": "kabul"}, {"round": 2, "editor_decision": "cozuldu"}]),
        # Yalnız codex, siz reddettiniz.
        kayit("I-002", "reddedildi", [{"round": 1, "raised_by": ["A-2"], "editor_decision": "kullaniciya_sor",
                                       "user_decision": "ret"}]),
        # Yalnız codex, editör eledi.
        kayit("I-003", "reddedildi", [{"round": 1, "raised_by": ["A-3"], "editor_decision": "ret"}]),
        # Yalnız claude, kabul (1. tur B-2) ve 2. turda yine claude (A-1), açık kaldı → son karar kabul.
        kayit("I-004", "acik", [{"round": 1, "raised_by": ["B-2"], "editor_decision": "kabul", "user_decision": "kabul"},
                                {"round": 2, "raised_by": ["A-1"], "editor_decision": "kabul"}]),
        # Yazım denetçisi, karar yok → açık.
        kayit("I-005", "beklemede", [{"round": 1, "raised_by": ["C-1"], "editor_decision": "kullaniciya_sor"}]),
        # Kullanıcının kendi maddesi ve orkestratör kaydı sayılmaz.
        {"id": "I-006", "first_round": 1, "title": "k", "severity": "minor", "category": "kullanici",
         "status": "acik", "source": "kullanici", "history": [{"round": 1, "raised_by": ["kullanici"]}]},
    ])
    kayitlar = [
        {"tur": 1, "etiket": "A.try1", "adaptor": "codex", "model": "gpt-x", "ok": True, "sure_s": 100,
         "girdi": 10, "cikti": 5},
        {"tur": 1, "etiket": "B.try1", "adaptor": "claude", "model": "opus-x", "ok": True, "sure_s": 50,
         "girdi": None, "cikti": None},
        {"tur": 1, "etiket": "C.try1", "adaptor": "ollama", "model": "yerel", "ok": True, "sure_s": 10},
        {"tur": 1, "etiket": "editor.try1", "adaptor": "claude", "model": "fable-x", "ok": True, "sure_s": 30},
        {"tur": 1, "etiket": "reviser.try1", "adaptor": "claude", "model": "opus-x", "ok": True, "sure_s": 20},
        {"tur": 2, "etiket": "A.try1", "adaptor": "claude", "model": "opus-x", "ok": True, "sure_s": 40},
        {"tur": 2, "etiket": "B.try1", "adaptor": "codex", "model": "gpt-x", "ok": False, "sure_s": 45},
        {"tur": 2, "etiket": "B.try2", "adaptor": "codex", "model": "gpt-x", "ok": False, "sure_s": 45},
        {"tur": 2, "etiket": "C.try1", "adaptor": "ollama", "model": "yerel", "ok": True, "sure_s": 10},
        {"tur": 2, "etiket": "editor.try1", "adaptor": "claude", "model": "fable-x", "ok": True, "sure_s": 25},
        {"tur": None, "etiket": "H-20261213-111111.try1", "adaptor": "codex", "model": "gpt-x", "ok": True,
         "sure_s": 60},
    ]
    yaz(d / "kullanim.jsonl", "".join(json.dumps(k) + "\n" for k in kayitlar))
    return d


class Taban(unittest.TestCase):
    def setUp(self):
        self.saved_lang = dil.current()
        dil.set_language("tr")
        self.kok = pathlib.Path(tempfile.mkdtemp(prefix="panel-performans-"))
        self.addCleanup(shutil.rmtree, self.kok, ignore_errors=True)
        self.addCleanup(dil.set_language, self.saved_lang)

    def satir(self, r, rol, kimlik=None):
        return next(s for s in r["satirlar"] if s["rol"] == rol and (kimlik is None or s["id"] == kimlik))


class TestHesapla(Taban):
    def test_counts_per_reviewer(self):
        r = performans.hesapla(calisma_kur(self.kok))
        self.assertEqual((r["turlar"], r["kayit"]), (2, 5))
        self.assertEqual(r["sonuclar"], {"kabul": 2, "ret": 1, "elendi": 1, "acik": 1})
        self.assertEqual(r["gecen_sure_s"], 5400)

        codex = self.satir(r, "hakem", "r-codex")
        self.assertEqual((codex["marka"], codex["model"], codex["turlar"], codex["rapor"]), ("Codex", "gpt-x", 2, 1))
        self.assertEqual((codex["bulgu"], codex["kritik"], codex["major"], codex["minor"]), (3, 1, 1, 1))
        self.assertEqual((codex["alinti_var"], codex["alinti_dogru"]), (3, 2))
        self.assertEqual((codex["kayit"], codex["kabul"], codex["ret"], codex["elendi"], codex["acik"]), (3, 1, 1, 1, 0))
        self.assertEqual((codex["tek_basina"], codex["tek_kabul"]), (2, 0))
        self.assertEqual((codex["sure_s"], codex["cagri"], codex["basarisiz"], codex["yeniden_deneme"]),
                         (190.0, 3, 2, 1))
        self.assertEqual((codex["token"], codex["token_bilinmeyen"]), (15, 2))

        claude = self.satir(r, "hakem", "r-claude")
        self.assertEqual((claude["bulgu"], claude["kayit"], claude["kabul"], claude["tek_kabul"]), (3, 2, 2, 1))
        self.assertEqual((claude["sure_s"], claude["cagri"], claude["yeniden_deneme"]), (90.0, 2, 0))

        imla = self.satir(r, "imla")
        self.assertEqual((imla["bulgu"], imla["kayit"], imla["acik"], imla["alinti_var"]), (1, 1, 1, 0))

    def test_editor_reviser_holdout(self):
        r = performans.hesapla(calisma_kur(self.kok))
        ed = self.satir(r, "editor")
        self.assertEqual((ed["marka"], ed["model"], ed["turlar"], ed["sure_s"], ed["cagri"]),
                         ("Claude", "fable-x", 2, 55.0, 2))
        self.assertEqual((ed["oneri"], ed["oneri_kabul"], ed["oneri_ret"], ed["sorulan"], ed["eledigi"]),
                         (3, 2, 0, 2, 1))
        rev = self.satir(r, "duzeltici")
        self.assertEqual((rev["turlar"], rev["sure_s"], rev["model"]), (1, 20.0, "opus-x"))
        h = self.satir(r, "bagimsiz")
        self.assertEqual((h["cagri"], h["sure_s"], h["marka"]), (1, 60.0, "Codex"))
        sira = [s["rol"] for s in r["satirlar"]]
        self.assertEqual(sira, ["hakem", "hakem", "imla", "editor", "duzeltici", "bagimsiz"])
        self.assertEqual(r["satirlar"][0]["id"], "r-claude", "en çok kabul edilen hakem önce")

    def test_without_usage_log_falls_back_to_mapping(self):
        d = calisma_kur(self.kok)
        (d / "kullanim.jsonl").unlink()
        r = performans.hesapla(d)
        codex = self.satir(r, "hakem", "r-codex")
        self.assertEqual((codex["sure_s"], codex["cagri"], codex["yeniden_deneme"]), (190.0, 3, 1))
        self.assertEqual(self.satir(r, "editor")["sure_s"], 30.0)

    def test_broken_or_empty_work(self):
        d = self.kok / "bos"
        d.mkdir()
        r = performans.hesapla(d)
        self.assertEqual((r["turlar"], r["kayit"], r["satirlar"]), (0, 0, []))
        yaz(d / "tur-01" / "mapping.json", "{bozuk")
        yaz(d / "ledger.json", "[bozuk")
        self.assertEqual(performans.hesapla(d)["satirlar"], [])
        self.assertIn("Kim ne yaptı", "\n".join(performans.markdown(performans.hesapla(d))))

    def test_outcome_rules(self):
        self.assertEqual(performans.kayit_sonucu({"status": "cozuldu", "history": []}), "kabul")
        self.assertEqual(performans.kayit_sonucu({"status": "reddedildi", "history": [{"editor_decision": "ret"}]}),
                         "elendi")
        # Salınımın reddi: durum çözüldü ama son kararınız ret.
        self.assertEqual(performans.kayit_sonucu({"status": "cozuldu", "history": [{"user_decision": "ret"}]}), "ret")
        self.assertEqual(performans.kayit_sonucu({"status": "beklemede", "history": []}), "acik")


class TestBirlestirVeBicim(Taban):
    def test_merge_two_works(self):
        a = performans.hesapla(calisma_kur(self.kok, "2026-12-12_bir"))
        b = performans.hesapla(calisma_kur(self.kok, "2026-12-13_iki"))
        r = performans.birlestir([a, b])
        self.assertEqual((r["calisma_sayisi"], r["turlar"], r["kayit"]), (2, 4, 10))
        codex = self.satir(r, "hakem")
        self.assertEqual((codex["marka"], codex["kabul"], codex["calisma"]), ("Claude", 4, 2))
        self.assertEqual(self.satir(r, "editor")["oneri"], 6)
        self.assertEqual(len([s for s in r["satirlar"] if s["rol"] == "hakem"]), 2)

    def test_markdown_and_svg(self):
        r = performans.hesapla(calisma_kur(self.kok))
        md = "\n".join(performans.markdown(r))
        self.assertIn("| Codex · gpt-x | 3 (1/1/1) | 3 | 1 (%33) | 1 | 1 | 0 | 2 · 0 | %67 | 3 dk 10 sn | 3 (1) |", md)
        self.assertIn("| Ollama · yerel (yazım) |", md)
        self.assertIn("| Editör | Claude · fable-x | 2 turda 3 düzeltme önerdi, 2 tanesini kabul ettiniz", md)
        self.assertIn("baştan sona 1 sa 30 dk", md)
        svg = performans.svg(r, tarih="2026-12-13")
        kok = ET.fromstring(svg)                          # geçerli XML
        self.assertEqual(kok.get("width"), "1200")
        metin = "".join(kok.itertext())
        for parca in ("Kim ne yaptı?", "Codex", "Claude", "yazım", "The AI Panel", performans.DEPO, "2026-12-13"):
            self.assertIn(parca, metin)
        # Model adı ve çalışma adı kaçışlanır.
        r["satirlar"][0]["model"] = "<script>&"
        self.assertNotIn("<script>", performans.svg(r))

    def test_svg_paleti_ve_koyu_tema(self):
        # Paylaşılabilir kart DESIGN.md paletini kullanır; koyu temanın zemini koyu, çubuk renkleri ayrı seçilmiştir.
        r = performans.hesapla(calisma_kur(self.kok))
        acik, koyu = performans.svg(r, tarih="2026-12-13"), performans.svg(r, tarih="2026-12-13", tema="koyu")
        for metin, tema in ((acik, "acik"), (koyu, "koyu")):
            with self.subTest(tema=tema):
                ET.fromstring(metin)
                t = performans.TEMALAR[tema]
                self.assertIn('<rect width="1200" height=', metin)
                self.assertIn(f'fill="{t["yuzey"]}"', metin)
                self.assertIn(performans.SIMGE_ZEMIN, metin)          # marka simgesi
                for eski in ("#0aac23", "#dc3c3d", "#fbb315", "#191919"):
                    self.assertNotIn(eski, metin)
        self.assertEqual(performans.TEMALAR["acik"]["renk"]["kabul"], "#106662")
        self.assertIn('fill="#1b292f"', koyu)
        self.assertNotIn('fill="#ffffff"/>', koyu.split("\n")[1])
        self.assertEqual(performans.svg(r, tarih="2026-12-13", tema="bilinmiyor"), acik)

    def test_model_degisince_ayri_satir_ve_kendi_suresi(self):
        # Dış inceleme 0.9.0: aynı hakem kimliği 1. turda A modeli (10 sn), 2. turda B modeli (40 sn).
        d = self.kok / "2026-12-13_iki-model"
        yaz(d / "run.json", {"created": "2026-12-13T10:00:00", "rubric": "genel", "max_rounds": 3})
        for n, model in ((1, "model-a"), (2, "model-b")):
            yaz(d / f"tur-0{n}" / "mapping.json", {"A": {"reviewer": "r1", "adapter": "claude", "model": model,
                                                       "ok": True, "attempts": 1}})
            yaz(d / f"tur-0{n}" / "reviews" / "A.json", {"verdict": "x", "findings": []})
        yaz(d / "kullanim.jsonl", "".join(json.dumps(k) + "\n" for k in [
            {"tur": 1, "etiket": "A.try1", "adaptor": "claude", "model": "model-a", "ok": True, "sure_s": 10},
            {"tur": 2, "etiket": "A.try1", "adaptor": "claude", "model": "model-b", "ok": True, "sure_s": 40}]))
        for r in (performans.hesapla(d), performans.birlestir([performans.hesapla(d)])):
            satirlar = {s["model"]: s for s in r["satirlar"] if s["rol"] == "hakem"}
            self.assertEqual({m: (s["rapor"], s["sure_s"]) for m, s in satirlar.items()},
                             {"model-a": (1, 10.0), "model-b": (1, 40.0)})

    def test_bulgusuz_rapor_ve_rapor_alinamadi_ayrilir(self):
        r = performans.hesapla(calisma_kur(self.kok))
        bos = {"rol": "hakem", "id": "x", "kayit": 0, "rapor": 1, "bulgu": 0}
        self.assertEqual(performans.rapor_durumu(bos), "inceleme tamamlandı, bulgu yok")
        self.assertEqual(performans.rapor_durumu({**bos, "rapor": 0}), "rapor alınamadı")
        self.assertEqual(performans.rapor_durumu({**bos, "bulgu": 3}), "bulgular bir maddeye bağlanmadı")
        s = dict(self.satir(r, "imla"), kayit=0, rapor=1, bulgu=0, **{k: 0 for k in performans.SONUCLAR})
        r["satirlar"] = [s]
        metin = "".join(ET.fromstring(performans.svg(r)).itertext())
        self.assertIn("inceleme tamamlandı, bulgu yok", metin)
        self.assertNotIn("rapor yok", metin)

    def test_kararlar_acikken_karar_bekleniyor_ve_ek_bilgi_ozeti(self):
        d = calisma_kur(self.kok)
        defter = json.loads((d / "ledger.json").read_text(encoding="utf-8"))
        defter.append(kayit("I-007", "acik", [{"round": 2, "raised_by": ["A-1"], "editor_decision": "kabul",
                                               "plan": {"action": "x", "author_input_needed": "Kaç metre?"}}]))
        yaz(d / "ledger.json", defter)
        r = performans.hesapla(d)
        imla = self.satir(r, "imla")
        self.assertEqual(performans.kabul_yaz(imla), "Karar bekleniyor")
        editor = self.satir(r, "editor")
        self.assertEqual((editor["karar_bekleyen"], editor["ek_bilgi"]), (2, 1))
        self.assertIn("2 öneri kararınızı bekliyor. 1 öneri için ek bilgi gerekiyor", performans.is_ozeti(editor))
        claude = self.satir(r, "hakem", "r-claude")
        self.assertEqual((claude["tek_basina"], claude["tek_kabul"]), (2, 1))

    def test_durations(self):
        self.assertEqual(performans.sure_yaz(42), "42 sn")
        self.assertEqual(performans.sure_yaz(190), "3 dk 10 sn")
        self.assertEqual(performans.sure_yaz(1500), "25 dk")
        self.assertEqual(performans.sure_yaz(7260), "2 sa 01 dk")
        self.assertEqual(performans.sure_yaz(None), "—")


class TestKomutVeArayuz(Taban):
    def setUp(self):
        super().setUp()
        self.patches = [mock.patch.object(uygulama, "_aktif", uygulama.AppContext(self.kok))]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        self.cfg = self.kok / "config.yaml"
        self.cfg.write_text(f"works_dir: {self.kok}\n", encoding="utf-8")

    def cli(self, *arg):
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(cli, "apply_config"):
            kod = cli.main(["--config", str(self.cfg), "report", *arg])
        return kod, out.getvalue()

    def test_cli_report(self):
        calisma_kur(self.kok)
        kod, out = self.cli("deneme")                      # kısa ad
        self.assertEqual(kod, 0)
        self.assertIn("| Claude · opus-x |", out)
        hedef = self.kok / "gorsel.svg"
        kod, out = self.cli("--all", "--svg", str(hedef))
        self.assertEqual(kod, 0)
        self.assertIn("1 çalışma", out)
        self.assertIn("Görsel yazıldı", out)
        ET.fromstring(hedef.read_text(encoding="utf-8"))
        kod, out = self.cli("2026-12-13_deneme", "--json")
        self.assertEqual(json.loads(out)["kayit"], 5)
        self.assertEqual(self.cli()[0], 2)
        self.assertEqual(self.cli("deneme", "--all")[0], 2)
        self.assertEqual(self.cli("yok")[0], 2)

    def test_cli_all_without_works(self):
        kod, out = self.cli("--all")
        self.assertEqual(kod, 1)
        self.assertIn("En az bir turu", out)

    def test_api_and_archive(self):
        calisma_kur(self.kok, "2026-12-12_bir")
        calisma_kur(self.kok, "2026-12-13_iki")
        (self.kok / "2026-12-13_hazirlik").mkdir()       # turu olmayan çalışma toplanmaz
        yaz(self.kok / "2026-12-13_hazirlik" / "run.json", {})
        v = api.performans("2026-12-12_bir")
        self.assertEqual(v["rapor"]["kayit"], 5)
        self.assertTrue(v["svg"].startswith("<svg"))
        self.assertTrue(v["svg_koyu"].startswith("<svg"))
        self.assertIn("## Kim ne yaptı", v["markdown"])
        self.assertEqual(api.performans_hepsi()["rapor"]["calisma_sayisi"], 2)
        from theaipanel import arsiv
        arsiv.arsivle(self.kok / "2026-12-12_bir")
        self.assertEqual(api.performans_hepsi()["rapor"]["calismalar"], ["2026-12-13_iki"])
        with self.assertRaises(api.ApiHatasi):
            api.performans("../disari")


if __name__ == "__main__":
    unittest.main()
