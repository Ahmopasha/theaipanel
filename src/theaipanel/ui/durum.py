"""Eski içe aktarma yolu: modül hizmet katmanına taşındı (theaipanel.hizmet.durum); aynı modül nesnesidir."""
import sys

from ..hizmet import durum as _modul

sys.modules[__name__] = _modul
