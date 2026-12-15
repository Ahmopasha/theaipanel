"""Eski içe aktarma yolu: modül hizmet katmanına taşındı (theaipanel.hizmet.ayarlar); aynı modül nesnesidir."""
import sys

from ..hizmet import ayarlar as _modul

sys.modules[__name__] = _modul
