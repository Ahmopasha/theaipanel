"""İş bitince gösterilen tek satır: ilk izlenim formunun adresi. Hiçbir veri gönderilmez, tarayıcı açılmaz;
formu açıp açmamak kullanıcının elindedir. Yalnızca iş bitince gösterilir (kardeş ürün TheAIWorkers da kullanır)."""
from __future__ import annotations

from .dil import _

ADRES = "https://github.com/Ahmopasha/theaipanel/issues/new?template=ilk-izlenim.yml"


def satir() -> str:
    return _(f"İlk izleniminizi yazmak isterseniz (GitHub hesabı gerekir; kendi metninizi yapıştırmayın): {ADRES}",
             f"If you would like to share your first impression (needs a GitHub account; do not paste your own text): "
             f"{ADRES}")
