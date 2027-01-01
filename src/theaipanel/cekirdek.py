"""Ortak çekirdek: kardeş ürünlerin (TheAIWorkers) panelden kullandığı tek giriş.

Kardeş ürün panelin başka bir modülünü doğrudan içe aktarmaz; yalnızca buradakileri kullanır. Böylece bir CLI bayrağı
ya da yalıtım kuralı değişince yalnız panel güncellenir, adaptörler hiçbir zaman kopyalanmaz. Buradaki adlardan biri
değişir ya da kalkarsa CEKIRDEK_SURUMU artırılır; kardeş ürün açılışta sürümü denetler. Yeni bir ad eklemek sürümü
artırmaz (eski kardeş ürün onu kullanmaz); yeni adı kullanan kardeş ürün, paket bağımlılığının alt sınırıyla o adı
getiren panel sürümünü ister (theaiworkers 0.1.1: theaipanel>=0.11.2; theaiworkers 0.1.2: theaipanel>=0.12.0;
theaiworkers 0.1.3: theaipanel>=0.12.1, hazir_satiri'nin baslik parametresi için; theaiworkers 0.1.4:
theaipanel>=0.12.2, guncelle için; theaiworkers 0.1.5: theaipanel>=0.14.0, ek_env için; theaiworkers 0.1.6:
theaipanel>=0.15.0, gorunmez ve ilk_izlenim için).

Panelin kendi davranışını değiştirmez: bu modül yalnızca var olanları bir araya toplar.
"""
from __future__ import annotations

from . import __version__ as PANEL_SURUMU
from . import gorunmez, gunluk, ilk_izlenim, kullanim
from .adapters import ADAPTERS, catalog, make_adapter
from .adapters.base import CallResult, FailureKind, call_with_retry
from .config import arac_yollarini_hazirla, ek_env, expand, load_config, user_config_dir
from .dil import _, ajan_icin, install_argparse, istem, kisi, kisi_icin, set_language
from .fs import atomik_yaz, atomik_yaz_json, atomik_yaz_metin
from .guard import maskele, scan
from .hizmet.hatalar import HataTuru, HizmetHatasi
from .hizmet.isler import IsYoneticisi
from .jsonx import parse_and_validate
from .kilit import Kilitli, calisma_kilidi, kilitli_mi
from .mcp_sunucu import Onaysiz, Sunucu as McpSunucu
from .mcp_sunucu import _arac as mcp_araci
from .ortam import kabuk_ortamini_ekle
from . import vscode
from .entegre import TUM_ARACLAR, Urun
from .entegre import calistir as entegre_et
from .entegre import secimi_sor as entegre_secimi_sor
from .kaldir import entegrasyon_durumu, entegrasyonu_kaldir
from .guncelle import calistir as guncelle
from .ui.sunucu import ebeveyni_izle, hazir_satiri

CEKIRDEK_SURUMU = 1

__all__ = [
    "CEKIRDEK_SURUMU", "PANEL_SURUMU",
    "ADAPTERS", "catalog", "make_adapter", "CallResult", "FailureKind", "call_with_retry",
    "arac_yollarini_hazirla", "ek_env", "expand", "load_config", "user_config_dir",
    "_", "ajan_icin", "install_argparse", "istem", "kisi", "kisi_icin", "set_language",
    "kabuk_ortamini_ekle",
    "atomik_yaz", "atomik_yaz_json", "atomik_yaz_metin",
    "maskele", "scan", "veri_taramasi",
    "HataTuru", "HizmetHatasi", "IsYoneticisi",
    "parse_and_validate",
    "Kilitli", "calisma_kilidi", "kilitli_mi",
    "Onaysiz", "McpSunucu", "mcp_araci",
    "gunluk", "kullanim",
    # 0.12.0: kurulum, kaldırma ve tanılama ortak (theaiworkers integrate/uninstall/doctor bunları kullanır)
    "Urun", "TUM_ARACLAR", "entegre_et", "entegre_secimi_sor", "entegrasyonu_kaldir", "entegrasyon_durumu",
    "vscode", "hazir_satiri", "ebeveyni_izle",
    # 0.12.2: pazar yerindeki araçları tek komutla güncelleme (theaiworkers update)
    "guncelle",
    # 0.15.0: görünmez karakter denetimi ve iş bitince gösterilen ilk izlenim satırı
    "gorunmez", "ilk_izlenim",
]


def veri_taramasi(metinler: dict[str, str], cfg: dict) -> list[dict]:
    """Veri koruması: her metin için onay gerektiren bulgular (korunan desen ya da kimlik tablosu).

    Panelin `check_inputs` ile aynı kurallar; ama soru sormaz, bulguyu döndürür: onayı çağıran kendi kapısında
    (pencere, terminal, onay sayfası) ister. Satırlar maskelenmiş olarak döner."""
    koruma = (cfg or {}).get("data_guard") or {}
    if not koruma.get("enabled", True):
        return []
    desenler = koruma.get("patterns") or []
    bulgular = []
    for ad, metin in metinler.items():
        rapor = scan(metin, desenler)
        if not rapor.needs_confirmation:
            continue
        bulgular.append({
            "ad": ad,
            "desen": [(no, maskele(satir, desenler)) for no, satir in rapor.pattern_hits[:10]],
            "tablo": [(no, maskele(satir, desenler, 120)) for no, satir in rapor.table_rows[:5]]
            if rapor.tablo_suphesi else []})
    return bulgular
