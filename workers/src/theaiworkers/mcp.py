"""TheAIWorkers MCP sunucusu (stdio). Panelin sunucusundan türer: aynı iletim, aynı soru penceresi, aynı "pencere
gösterilemedi" yolu. Araç adları `workers_` ile başlar; panelin araçları bu sunucudan çağrılamaz.

Planlama soruları masaüstü programının kendi soru kartlarıyla sorulur (ajan kullanıcıyla konuşur). Kullanıcıya bir
şey gönderten ya da depoya yazdıran adımların onayı (ekip planı, uygulama, bölümleme, plan incelemesi, düzeltme)
bu sunucunun kendi penceresinden gelir; ajanın verdiği "onaylandı" bilgisi sayılmaz. Pencere gösteremeyen
istemcide (Kimi) onay sayfası açılır.
"""
from __future__ import annotations

import os
import pathlib
import sys
import threading

from . import __version__, ayarlar, depo, gorev, hizmet, onay_sayfasi
from .taban import _, c

MAX_YAMA = 60_000            # workers_result'ın sohbete döndürdüğü yamanın en çok uzunluğu (karakter)

_GOREV = {"task": {"type": "string", "description": "Task name as returned by workers_new, e.g. 2026-12-15_fix-login"}}
_ROL = {"type": "object", "properties": {
    # Panelde kayıtlı adaptör adları (ör. Antigravity'nin adı "agy"): şema bunları sayar, ajan uydurmasın.
    "arac": {"type": "string", "enum": sorted(c.ADAPTERS),
             "description": "adapter name: " + ", ".join(sorted(c.ADAPTERS))},
    "model": {"type": "string"}, "gorev": {"type": "string", "description": "the role's task text"},
    "effort": {"type": "string"}, "reasoning_effort": {"type": "string"}}, "required": ["arac"]}


def kabuk_ortamini_ekle() -> None:
    """Masaüstü uygulamasından (Dock, VS Code, Claude Desktop) açılınca PATH kısa olur: kabuğun PATH'i eklenir ki
    claude, codex, agy ve kimi bulunsun. Panelin işlevi çekirdekten kullanılır."""
    ekle = getattr(c, "kabuk_ortamini_ekle", None)
    if ekle is not None:
        try:
            ekle()
        except Exception:      # PATH okunamazsa sunucu yine açılır; plan denetimi eksik aracı söyler
            pass


def _komut() -> str:
    calisan = pathlib.Path(sys.argv[0])
    if calisan.name.startswith("theaiworkers") and calisan.is_file():
        return str(calisan.resolve())
    return "theaiworkers"


ARACLAR = [
    c.mcp_araci("workers_status", "Tasks, or one task's state: stage, what comes next, the plan check, section "
                "progress, the running job's last lines and who did what. Uses no quota. Poll this while a job runs.",
                {"task": _GOREV["task"]}, salt_okunur=True),
    c.mcp_araci("workers_new", "Open a task in a git repository inside the current project folder. Does not call any "
                "model. Ask the user for the goal first; do not invent it.",
                {"name": {"type": "string", "description": "short name: lowercase letters, digits, hyphens"},
                 "title": {"type": "string"}, "description": {"type": "string", "description": "the job, in the user's words"},
                 "repo": {"type": "string", "description": "repository folder relative to the project (default .)"},
                 "files": {"type": "array", "items": {"type": "string"},
                           "description": "files the job is about (repository-relative); needed for workers_split"}},
                ["name", "title"]),
    c.mcp_araci("workers_split", "Optional step I: the manager model splits the job into sections and lists risks. "
                "The server asks the user to confirm sending the task text and files. Runs in the background.",
                {**_GOREV, "manager": _ROL}, ["task", "manager"]),
    c.mcp_araci("workers_plan", "Step II: save the team plan (sections and team) and get the rule-based check: errors "
                "(must be fixed), warnings (risky, unnecessary or costly points) and the estimated number of calls. "
                "Show the user the returned screen and talk the warnings through before asking for approval. Plan "
                "format: {yol: a|b|c, bolumler: [{id, baslik, aciklama, olcut, dosyalar, riskler}], ekip: {yonetici?, "
                "isciler: [{arac, model, gorev, bolumler}], danisman?}, riskler, test_onerisi}. olcut is a short "
                "completion criterion per section (\"done when ...\"): propose one, let the user change it. Uses no quota.",
                {**_GOREV, "plan": {"type": "object"}}, ["task", "plan"]),
    c.mcp_araci("workers_review", "Path a: the manager model reviews the user's own plan for risks, pitfalls, "
                "unnecessary or costly choices. The server asks the user to confirm. Runs in the background.",
                _GOREV, ["task"]),
    c.mcp_araci("workers_approve", "Gate 1: the server shows the team plan to the user and asks for approval. Nothing "
                "is sent to a model before this. Do not call it before the user has seen and discussed the plan.",
                _GOREV, ["task"]),
    c.mcp_araci("workers_run", "Run the approved plan in the background: one isolated worker per section, then the "
                "advisor reads the patch. No code or tests are run. Resumes where it stopped.", _GOREV, ["task"]),
    c.mcp_araci("workers_result", "The patch (unified diff), the advisor's notes and the workers' reports. "
                "danisman_metni is what the user sees at gate 2: the risks, each risk type accounted for (found / "
                "looked, not found / could not check) and whether each section appears to meet its criterion. It is "
                "the advisor's own statement, not proof: say so. "
                "A long patch is cut: then kesildi is true, kesilen_dosyalar lists the files not fully shown and the "
                "full patch is in yama_dosyasi on the user's disk; tell the user. Tell the user that no tests were "
                "run. Uses no quota.", _GOREV, ["task"], salt_okunur=True),
    c.mcp_araci("workers_revise", "Gate 2, revise: redo one section with the user's note, then the advisor reads the "
                "new patch. The server asks the user to confirm. Runs in the background.",
                {**_GOREV, "section": {"type": "string"}, "note": {"type": "string", "description": "the user's words"}},
                ["task", "section", "note"]),
    c.mcp_araci("workers_apply", "Gate 2, apply: the server shows the changed files and risk notes and asks the user. "
                "On approval the files are written to the working tree. No commit, no push, no tests. When done it "
                "returns ilk_izlenim: show that line to the user as plain text; never open the link yourself.",
                _GOREV, ["task"]),
    c.mcp_araci("workers_rollback", "After an apply stopped half way: restore the files it wrote to their state at "
                "plan approval (files the user changed by hand since are left alone). The server shows the list and "
                "asks the user.", _GOREV, ["task"]),
    c.mcp_araci("workers_reject", "Close the task without touching the repository. The server asks the user. Not "
                "possible while an apply is half done (finish it with workers_apply or undo it with workers_rollback).",
                _GOREV, ["task"]),
]


class Sunucu(c.McpSunucu):
    ONEK = "workers_"
    AD = "theaiworkers"

    def __init__(self, cfg, giris, cikis, kok):
        super().__init__(cfg, giris, cikis, kok)
        self.bekleyen = onay_sayfasi.Bekleyenler()  # görev → onay sayfasında bekleyen istek (kilitli)
        self._sayfa = None

    def komut_adi(self) -> str:
        return _komut()

    def iz_yolu(self):
        return gorev.kok(self.cfg) / ".mcp-gunluk.log"

    def kapi_klasoru(self, ad):
        try:
            d = gorev.klasor(self.cfg, ad)
        except (ValueError, TypeError, c.HizmetHatasi):
            return None
        return d if d.is_dir() and not d.is_symlink() else None

    def araclar(self) -> list[dict]:
        return ARACLAR

    def sunucu_bilgisi(self) -> dict:
        return {"name": "theaiworkers", "version": __version__}

    def yonergeler(self) -> str:
        return _(
            "TheAIWorkers: bir kod görevini bölümlere ayırıp yalıtılmış işçi modellere yaptırır, yamayı ve risk "
            "notlarını sunar. Kod ya da test çalıştırmaz. Planlama sorularını kullanıcıya kendiniz sorun; onaylar "
            "sunucunun kendi penceresinden gelir, kullanıcının yerine onay vermeyin.",
            "TheAIWorkers splits a code task into sections for isolated worker models and returns a patch with risk "
            "notes. It runs no code or tests. Ask the user the planning questions yourself (your own question "
            "cards); approvals come from this server's own dialog: never approve on the user's behalf. Tell the "
            "user that tests were not run and that they (or you, in your own sandbox) should run them.")

    # --- onay -----------------------------------------------------------------------------------
    def _onayli(self, ad: str, tur: str, islem):
        """islem(iz). Onay gerekiyorsa sunucunun penceresinde sorar; pencere yoksa onay sayfasına bırakır."""
        try:
            return islem(None)
        except c.HizmetHatasi as e:
            if e.ek.get("kod") != hizmet.ONAY_KODU:
                raise
            ekran, iz = e.ek["ekran"], e.ek["iz"]
        if not self.elicitation and self.tarayici_yedegi():
            # Onay sayfası yalnız tarayıcı yedeği açıkken kurulur; VS Code'da adım durur, kuyruğa bir şey girmez.
            self.bekleyen.koy(ad, {"tur": tur, "islem": islem, "iz": iz, "ekran": ekran})
        etiket = {"plan": "Ekip planını onayla", "uygula": "Dosyaları çalışma ağacına yaz",
                  "geri_al": "Yazılanları geri al",
                  "bol": "Gönder ve böldür", "incele": "Gönder ve incelet",
                  "duzelt": "Gönder ve yeniden yaptır"}.get(tur, "Onayla")
        with self.kapi(ad):
            self.onayla(ekran, etiket)
        self.bekleyen.sil(ad, tur)
        return islem(iz)

    def _karar_sayfasi(self) -> str:
        try:
            with self._ui_kilidi:
                if self._sayfa is None:
                    sunucu, uyg = onay_sayfasi.kur(self.cfg, self.isler, self.bekleyen)
                    threading.Thread(target=sunucu.serve_forever, name="theaiworkers-onay", daemon=True).start()
                    self._sayfa = uyg
                uyg = self._sayfa
            acildi = onay_sayfasi.tarayici_ac(uyg)
        except OSError:
            acildi, uyg = False, None
        self.iz("onay_sayfasi", acildi=acildi)
        if not acildi:
            return _(f"Kullanıcı `{_komut()} ui` komutunu kendi terminalinde çalıştırıp onayı tarayıcıda versin "
                     f"(ya da ilgili `theaiworkers` komutunu kullansın). Komutu kendiniz çalıştırmayın.",
                     f"Ask the user to run `{_komut()} ui` in their own terminal and approve in the browser (or use "
                     f"the matching `theaiworkers` command). Do not run the command yourself.")
        return _(f"Onay sayfası kullanıcının tarayıcısında açıldı (http://127.0.0.1:{uyg.port}/, yalnız bu "
                 f"bilgisayardan). Kullanıcıya bunu söyleyin: onayı orada kendisi verecek. Sonra durumu "
                 f"workers_status ile okuyun.",
                 f"The approval page opened in the user's browser (http://127.0.0.1:{uyg.port}/, this computer "
                 f"only). Tell the user to approve there themselves. Then read the state with workers_status.")

    # --- yardımcılar -----------------------------------------------------------------------------
    def _ad(self, a: dict) -> str:
        ad = a.get("task")
        if not isinstance(ad, str):
            raise ValueError(_("task gerekli", "task is required"))
        self._yerel.is_adi = ad
        return ad

    def _is_baslat(self, d: pathlib.Path, tur: str, is_) -> dict:
        try:
            yeni = self.isler.baslat(d, tur, is_)
        except c.Kilitli as e:
            raise c.HizmetHatasi(c.HataTuru.CAKISMA, _("görev başka bir işte", "the task is busy"), kod="mesgul") from e
        return {"is": yeni.sozluk(), "mesaj": _("Arka planda başladı; workers_status ile izleyin.",
                                                "Started in the background; follow it with workers_status.")}

    # --- araçlar ---------------------------------------------------------------------------------
    def _a_workers_status(self, a: dict) -> dict:
        ad = a.get("task")
        if not ad:
            return {**hizmet.gorevler(self.cfg), "kullaniciya_sorabilir": self.elicitation,
                    "tarayici_yedegi": self.tarayici_yedegi(), "komut": _komut()}
        v = hizmet.durum(self.cfg, self._ad(a))
        is_ = self.isler.calisma_isi(ad)
        if is_ is not None:
            s = is_.sozluk()
            v["is"] = {**s, "satirlar": s["satirlar"][-30:]}
        bekleyen = self.bekleyen.al(ad)
        if bekleyen:
            v["onay_bekliyor"] = bekleyen["tur"]
        return v

    def _a_workers_new(self, a: dict) -> dict:
        repo = a.get("repo") or "."
        if not isinstance(repo, str):
            raise ValueError("repo")
        yol = (self.kok / repo).resolve()
        if yol != self.kok and self.kok not in yol.parents:
            raise ValueError(_(f"depo proje klasörünün ({self.kok}) dışında", f"the repository is outside the project ({self.kok})"))
        try:
            kok = depo.kok_bul(yol)
        except depo.DepoHatasi as e:
            raise ValueError(str(e)) from e
        if kok != self.kok and self.kok not in kok.parents:
            raise ValueError(_("git deposunun kökü proje klasörünün dışında", "the git root is outside the project folder"))
        dosyalar = a.get("files") or []
        if not isinstance(dosyalar, list) or not all(isinstance(x, str) for x in dosyalar):
            raise ValueError("files")
        return hizmet.yeni(self.cfg, a.get("name"), a.get("title"), a.get("description") or "", str(kok), dosyalar)

    def _a_workers_split(self, a: dict) -> dict:
        ad = self._ad(a)
        d, is_ = self._onayli(ad, "bol", lambda iz: hizmet.bol_hazirla(self.cfg, ad, a.get("manager"), iz))
        return self._is_baslat(d, "bol", is_)

    def _a_workers_plan(self, a: dict) -> dict:
        ad = self._ad(a)
        return hizmet.plan_kaydet(self.cfg, ad, a.get("plan"))

    def _a_workers_review(self, a: dict) -> dict:
        ad = self._ad(a)
        d, is_ = self._onayli(ad, "incele", lambda iz: hizmet.plan_incele_hazirla(self.cfg, ad, iz))
        return self._is_baslat(d, "incele", is_)

    def _a_workers_approve(self, a: dict) -> dict:
        ad = self._ad(a)
        return self._onayli(ad, "plan", lambda iz: hizmet.plan_onayla(self.cfg, ad, iz))

    def _a_workers_run(self, a: dict) -> dict:
        ad = self._ad(a)
        d, is_ = hizmet.calistir_hazirla(self.cfg, ad)
        return self._is_baslat(d, "calistir", is_)

    def _a_workers_result(self, a: dict) -> dict:
        s = hizmet.sonuc(self.cfg, self._ad(a))
        s["kesildi"] = len(s["yama"]) > MAX_YAMA
        if s["kesildi"]:
            # Kesilen yama sessizce eksik dosya göstermesin: tam boy, özet, eksik dosyalar ve yerel dosya söylenir.
            kisa = s["yama"][:MAX_YAMA].rsplit("\n", 1)[0] + "\n"
            s["kesilen_dosyalar"] = hizmet.yama_kesik_dosyalar(s["yama"], len(kisa))
            s["yama"] = kisa
            s["not"] = _(f"Yama {s['yama_boyu']} karakter; ilk {len(kisa)} karakter döndü. Tam yama kullanıcının "
                         f"diskinde: {s['yama_dosyasi']}. Eksik dosyalar: {', '.join(s['kesilen_dosyalar'])}.",
                         f"The patch is {s['yama_boyu']} characters; the first {len(kisa)} are returned. The full "
                         f"patch is on the user's disk: {s['yama_dosyasi']}. Files not fully shown: "
                         f"{', '.join(s['kesilen_dosyalar'])}.")
        return s

    def _a_workers_revise(self, a: dict) -> dict:
        ad = self._ad(a)
        d, is_ = self._onayli(ad, "duzelt",
                              lambda iz: hizmet.duzelt_hazirla(self.cfg, ad, a.get("section"), a.get("note"), iz))
        return self._is_baslat(d, "duzelt", is_)

    def _a_workers_apply(self, a: dict) -> dict:
        ad = self._ad(a)
        return self._onayli(ad, "uygula", lambda iz: hizmet.uygula(self.cfg, ad, iz))

    def _a_workers_rollback(self, a: dict) -> dict:
        ad = self._ad(a)
        if self.isler.calisiyor_mu(ad):
            raise c.HizmetHatasi(c.HataTuru.CAKISMA, _("görev başka bir işte", "the task is busy"), kod="mesgul")
        return self._onayli(ad, "geri_al", lambda iz: hizmet.geri_al(self.cfg, ad, iz))

    def _a_workers_reject(self, a: dict) -> dict:
        ad = self._ad(a)
        if self.isler.calisiyor_mu(ad):
            raise c.HizmetHatasi(c.HataTuru.CAKISMA, _("görev başka bir işte", "the task is busy"), kod="mesgul")
        hizmet.ret_denetle(self.cfg, ad)
        with self.kapi(ad):
            self.onayla(c.kisi(f"{ad} görevi kapatılsın mı? Depoya dokunulmaz."), "Görevi kapat")
        return hizmet.reddet(self.cfg, ad)


def calistir(cfg: dict) -> int:
    kabuk_ortamini_ekle()
    cikis = sys.stdout.buffer
    sys.stdout = sys.stderr
    giris = (satir.decode("utf-8", errors="replace") for satir in sys.stdin.buffer)
    ayarlar.gorev_klasoru(cfg).mkdir(parents=True, exist_ok=True)
    try:
        return Sunucu(cfg, giris, cikis, pathlib.Path(os.getcwd())).calistir()
    except (KeyboardInterrupt, BrokenPipeError):
        return 0

