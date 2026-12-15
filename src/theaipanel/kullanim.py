"""Kullanım özeti ve isteğe bağlı sınırlar (Y3).

Her model çağrısı denemesi, çalışmanın `kullanim.jsonl` dosyasına eklenir: rol etiketi, tur, adaptör, model,
süre ve CLI'ın bildirdiği token sayıları (bildirmiyorsa boş). Özet `status`, `summary.md` ve arayüzde görünür.

Abonelikle çalışan CLI'lar gerçek maliyeti bildirmez; bu yüzden ölçü çağrı ve token sayısıdır. Claude Code'un
bildirdiği `total_cost_usd` yalnızca "CLI'ın tahmini" olarak gösterilir, faturanız değildir.

Sınırlar (yapılandırmada `limits`, varsayılan kapalı):
    limits:
      calls_per_work: 60        # çalışma başına en fazla model çağrısı (denemeler dahil)
      tokens_per_work: 2000000  # çalışma başına en fazla girdi + çıktı token'ı (bildirilenler)
Sınır %80'e gelince turun başında uyarı basılır; aşılınca panel sonraki çağrıyı yapmaz, çağrı "başarısız"
sayılır ve iş durur. Sürdürmek için sınırı yükseltin ya da `theaipanel continue <çalışma> --over-limit`
ile bu seferlik onay verin.
"""
from __future__ import annotations

import contextlib
import dataclasses
import datetime
import pathlib
import re
import threading
from contextvars import ContextVar

DOSYA = "kullanim.jsonl"
UYARI_ORANI = 0.8

_GIRDI = ("input_tokens", "inputTokens", "prompt_tokens", "promptTokenCount", "input")
_CIKTI = ("output_tokens", "outputTokens", "completion_tokens", "candidatesTokenCount", "output")
_ONBELLEK = ("cache_read_input_tokens", "cached_input_tokens", "cacheReadInputTokens", "cachedContentTokenCount")
_DUSUNME = ("reasoning_output_tokens", "thoughtsTokenCount", "thinking_tokens")


@dataclasses.dataclass
class _Baglam:
    run_dir: pathlib.Path
    limits: dict
    asim_onayli: bool = False
    kilit: threading.Lock = dataclasses.field(default_factory=threading.Lock)
    ucusta: int = 0                 # ayrılmış ama henüz kaydedilmemiş çağrılar (paralel hakemler)
    bildirildi: bool = False        # kota_asildi bu çalıştırmada günlüğe yazıldı mı
    guvenilmez: bool = False        # bir kullanım kaydı yazılamadı: sayaç eksik olabilir
    uyanik: object = None           # uyanik.Tutucu: ilk model çağrısında bilgisayarın uyumasını engeller


_baglam: ContextVar[_Baglam | None] = ContextVar("kullanim_baglami", default=None)


@contextlib.contextmanager
def calisma(run_dir: pathlib.Path, cfg: dict, *, asim_onayli: bool = False):
    """Bu blokta yapılan model çağrıları run_dir'e yazılır ve sınırlarla denetlenir."""
    from .uyanik import Tutucu
    b = _Baglam(pathlib.Path(run_dir), limitler(cfg), asim_onayli, uyanik=Tutucu(cfg))
    if asim_onayli and b.limits:
        from . import gunluk
        gunluk.ekle(b.run_dir, "sinir_asimi_onaylandi",
                    sinirlar={d["ad"]: [d["kullanilan"], d["sinir"]] for d in durum(b.run_dir, b.limits)})
    jeton = _baglam.set(b)
    try:
        yield b
    finally:
        _baglam.reset(jeton)
        b.uyanik.birak()


def limitler(cfg: dict) -> dict:
    ham = (cfg or {}).get("limits") or {}
    if not isinstance(ham, dict):
        return {}
    out = {}
    for anahtar in ("calls_per_work", "tokens_per_work"):
        if isinstance(ham.get(anahtar), bool):
            continue
        try:
            deger = int(ham.get(anahtar)) if ham.get(anahtar) is not None else None
        except (TypeError, ValueError):
            deger = None
        if deger and deger > 0:
            out[anahtar] = deger
    return out


def _sayi(usage: dict, anahtarlar) -> int | None:
    for a in anahtarlar:
        v = usage.get(a)
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            return int(v)
    return None


def normallestir(usage) -> dict:
    """CLI'ların farklı kullanım biçimlerini {girdi, cikti, onbellek, dusunme, maliyet_usd} yapar (bilinmeyen: None)."""
    if not isinstance(usage, dict):
        return {"girdi": None, "cikti": None, "onbellek": None, "dusunme": None, "maliyet_usd": None}
    maliyet = usage.get("total_cost_usd")
    return {"girdi": _sayi(usage, _GIRDI), "cikti": _sayi(usage, _CIKTI), "onbellek": _sayi(usage, _ONBELLEK),
            "dusunme": _sayi(usage, _DUSUNME),
            "maliyet_usd": float(maliyet) if isinstance(maliyet, (int, float)) and not isinstance(maliyet, bool)
            else None}


def _tur(raw_dir) -> int | None:
    for parca in reversed(pathlib.Path(raw_dir).parts if raw_dir else ()):
        m = re.fullmatch(r"tur-(\d+)", parca)
        if m:
            return int(m.group(1))
    return None


def kaydet(adaptor: str, etiket: str, raw_dir, sonuc, *, ok: bool | None = None) -> None:
    """call_with_retry her denemeden sonra (sonuç doğrulandıktan sonra) çağırır; ayir() ile ayrılan yeri bırakır.
    Çalışma bağlamı yoksa bir şey yapmaz. sonuc None ise (adaptör istisna verdi) token'sız başarısız deneme yazılır."""
    b = _baglam.get()
    if b is None:
        return
    from . import gunluk
    from .adapters import ADAPTERS
    cls = ADAPTERS.get(adaptor)
    adres = cls.info.endpoint() if cls is not None else None
    kayit = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "tur": _tur(raw_dir),
             "etiket": etiket, "adaptor": adaptor, "model": getattr(sonuc, "model", None),
             "ok": bool(sonuc is not None and (sonuc.ok if ok is None else ok)),
             "sure_s": getattr(sonuc, "duration_s", None), **normallestir(getattr(sonuc, "usage", None)),
             **({"adres": adres["host"]} if adres else {}),
             # Bağımsız hakemin çağrıları holdout/ altında: rol ayrıca yazılır (etiketi bir hakem kimliğiyle çakışabilir).
             **({"rol": "bagimsiz"} if raw_dir and "holdout" in pathlib.Path(raw_dir).parts else {})}
    with b.kilit:   # yazma ve ayrılan yeri bırakma birlikte: paralel bir ayir() çağrıyı iki kez saymasın
        yazildi = gunluk.guvenli_ekle(b.run_dir / DOSYA, lambda _onceki: kayit)
        b.ucusta = max(0, b.ucusta - 1)
        if yazildi is None:
            b.guvenilmez = True


def oku(run_dir: pathlib.Path) -> list[dict]:
    from . import gunluk
    return gunluk.oku(run_dir, dosya=DOSYA)


def _bos() -> dict:
    return {"cagri": 0, "girdi": 0, "cikti": 0, "onbellek": 0, "maliyet_usd": 0.0, "token_bilinmeyen": 0}


def _ekle(t: dict, k: dict) -> None:
    t["cagri"] += 1
    if k.get("girdi") is None and k.get("cikti") is None:
        t["token_bilinmeyen"] += 1
    for a in ("girdi", "cikti", "onbellek"):
        t[a] += k.get(a) or 0
    t["maliyet_usd"] += k.get("maliyet_usd") or 0.0


def ozet(run_dir: pathlib.Path) -> dict:
    """{"toplam": {...}, "turlar": {tur: {...}}, "roller": {rol: {...}}}; token = girdi + cikti."""
    toplam, turlar, roller = _bos(), {}, {}
    for k in oku(run_dir):
        _ekle(toplam, k)
        _ekle(turlar.setdefault(str(k.get("tur") or "-"), _bos()), k)
        rol = re.sub(r"\.try\d+$", "", str(k.get("etiket") or "?"))
        rol = re.sub(r"-\d{8}-\d{6}$", "", rol)                        # son sınav etiketindeki zaman damgası
        _ekle(roller.setdefault(rol, _bos()), k)
    for t in (toplam, *turlar.values(), *roller.values()):
        t["token"] = t["girdi"] + t["cikti"]
        t["maliyet_usd"] = round(t["maliyet_usd"], 4)
    return {"toplam": toplam, "turlar": turlar, "roller": roller}


def durum(run_dir: pathlib.Path, limits: dict) -> list[dict]:
    """Her tanımlı sınır için {"ad", "kullanilan", "sinir", "oran"}."""
    t = ozet(run_dir)["toplam"]
    kullanilan = {"calls_per_work": t["cagri"], "tokens_per_work": t["token"]}
    return [{"ad": ad, "kullanilan": kullanilan[ad], "sinir": s, "oran": kullanilan[ad] / s}
            for ad, s in limits.items()]


def sinir_adi(ad: str) -> str:
    from .dil import _
    return {"calls_per_work": _("çağrı", "calls"), "tokens_per_work": _("token", "tokens"),
            "kayit": _("kullanım kaydı yazılamadı", "usage record could not be written")}.get(ad, ad)


def ayir() -> str | None:
    """Bir model çağrısı için yer ayırır. Sınır aşıldıysa (ve bu sefer onaylanmadıysa) çağrıyı durduran hata metni
    döner, yer ayrılmaz. Paralel hakemler aynı anda sorsa da çağrı sınırı aşılmaz (ayrılan yerler sayılır)."""
    b = _baglam.get()
    if b is None:
        return None
    with b.kilit:
        if b.limits and not b.asim_onayli:
            asilan = []
            if b.guvenilmez:
                asilan.append({"ad": "kayit", "kullanilan": "?", "sinir": "?"})
            for d in durum(b.run_dir, b.limits):
                kullanilan = d["kullanilan"] + (b.ucusta if d["ad"] == "calls_per_work" else 0)
                if kullanilan >= d["sinir"]:
                    asilan.append({**d, "kullanilan": kullanilan})
            if asilan:
                ilk = not b.bildirildi
                b.bildirildi = True
                return _engel_metni(b, asilan, ilk)
        b.ucusta += 1
    if b.uyanik is not None:
        try:
            b.uyanik.al()
        except Exception:               # uyku engeli konamazsa çağrı yine yapılır
            pass
    return None


def _engel_metni(b: _Baglam, asilan: list[dict], gunluge: bool) -> str:
    from . import gunluk
    from .dil import _
    if gunluge:
        gunluk.ekle(b.run_dir, "kota_asildi", sinirlar={d["ad"]: [d["kullanilan"], d["sinir"]] for d in asilan})
    ayrinti = ", ".join(f"{sinir_adi(d['ad'])} {d['kullanilan']}/{d['sinir']}" for d in asilan)
    # Bütün arayüzlerde gösterilir; komut satırının "--over-limit" yönergesini cli kendisi ekler (asim_yonergesi).
    return _(f"kullanım sınırı aşıldı ({ayrinti}); çağrı yapılmadı. Sınırları yapılandırmadaki limits ile yükseltin.",
             f"usage limit reached ({ayrinti}); no call was made. Raise limits in the configuration.")


def asim_yonergesi(run_dir: pathlib.Path) -> str:
    from .dil import _
    return _(f"Bu seferlik geçmek için: theaipanel continue {run_dir.name} --over-limit",
             f"To go past it for this run only: theaipanel continue {run_dir.name} --over-limit")


def uyarilar(run_dir: pathlib.Path, cfg: dict) -> list[str]:
    """%80'i geçen sınırlar için turun başında basılan uyarılar."""
    from .dil import _
    out = []
    for d in durum(run_dir, limitler(cfg)):
        if d["oran"] >= UYARI_ORANI:
            yuzde = int(d["oran"] * 100)
            out.append(_(f"UYARI: kullanım sınırının %{yuzde}'i doldu ({sinir_adi(d['ad'])} {d['kullanilan']}/{d['sinir']}).",
                         f"WARNING: {yuzde}% of the usage limit is used ({sinir_adi(d['ad'])} {d['kullanilan']}/{d['sinir']})."))
    return out


def _bin(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def satirlar(run_dir: pathlib.Path, cfg: dict | None = None) -> list[str]:
    """summary.md ve status için okunur özet."""
    from .dil import _
    o = ozet(run_dir)
    t = o["toplam"]
    if not t["cagri"]:
        if (pathlib.Path(run_dir) / "tur-01" / "mapping.json").exists():
            return [_("## Kullanım", "## Usage"), "",
                    _("Bu çalışma için kullanım kaydı yok (kayıt daha sonraki bir sürümle başladı).",
                      "No usage records for this work (recording started in a later version).")]
        return []
    out = [_("## Kullanım", "## Usage"), "",
           _(f"Model çağrısı: {t['cagri']} (denemeler dahil) | token (girdi + çıktı): {_bin(t['token'])} "
             f"| önbellekten okunan girdi: {_bin(t['onbellek'])}",
             f"Model calls: {t['cagri']} (including retries) | tokens (input + output): {_bin(t['token'])} "
             f"| cached input read: {_bin(t['onbellek'])}")]
    if t["token_bilinmeyen"]:
        out += ["", _(f"{t['token_bilinmeyen']} çağrıda CLI token sayısı bildirmedi (toplama girmedi).",
                     f"For {t['token_bilinmeyen']} call(s) the CLI did not report token counts (not in the total).")]
    if t["maliyet_usd"]:
        tutar = f"${t['maliyet_usd']:.2f}" if t["maliyet_usd"] >= 0.01 else "<$0.01"
        out += ["", _(f"CLI'in bildirdiği tahmini maliyet: {tutar} (abonelikte faturanız değildir).",
                     f"Estimated cost reported by the CLI: {tutar} (not your bill on a subscription).")]
    if (pathlib.Path(run_dir) / "tur-01" / "mapping.json").exists() and "1" not in o["turlar"]:
        out += ["", _("Bu çalışmanın ilk çağrıları sayılmadı (kullanım kaydı daha sonra başladı).",
                     "The first calls of this work were not counted (usage recording started later).")]
    out += ["", _("| Tur | Çağrı | Token |", "| Round | Calls | Tokens |"), "|---|---|---|"]
    for tur, d in sorted(o["turlar"].items(), key=lambda x: (not x[0].isdigit(), int(x[0]) if x[0].isdigit() else 0)):
        out.append(f"| {tur} | {d['cagri']} | {_bin(d['token'])} |")
    if cfg is not None:
        sinirlar = durum(run_dir, limitler(cfg))
        if sinirlar:
            out.append("")                              # tablodan ayrı paragraf
        for d in sinirlar:
            out.append(_(f"- Sınır: {sinir_adi(d['ad'])} {d['kullanilan']}/{d['sinir']} (%{int(d['oran'] * 100)})",
                         f"- Limit: {sinir_adi(d['ad'])} {d['kullanilan']}/{d['sinir']} ({int(d['oran'] * 100)}%)"))
    return out
