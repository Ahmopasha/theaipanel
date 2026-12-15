"""Web arayüzünün kullandığı işlevler. Kullanım durumları hizmet katmanındadır (theaipanel.hizmet.calismalar);
bu modül web tarafının eski adlarını korur ve geri kalan her adı oraya yönlendirir. Hata türünün sayısal değeri
HTTP durum koduna birebir karşılık gelir."""
from ..hizmet import calismalar as _modul
from ..hizmet.hatalar import HataTuru, HizmetHatasi

ApiHatasi = HizmetHatasi           # web katmanındaki eski ad

__all__ = ["ApiHatasi", "HataTuru", "HizmetHatasi"]


def __getattr__(ad: str):
    return getattr(_modul, ad)
