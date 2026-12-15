"""Eski içe aktarma yolu: modül hizmet katmanına taşındı (theaipanel.hizmet.isler); aynı modül nesnesidir."""
import sys

from ..hizmet import isler as _modul

sys.modules[__name__] = _modul
