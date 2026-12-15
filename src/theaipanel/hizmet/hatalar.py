"""Hizmet katmanının hataları: arayüzden bağımsız. Türün sayısal değeri HTTP anlamını izler; web katmanı onu
doğrudan durum kodu olarak kullanır, MCP ve komut satırı yalnızca iletiyi ve ek alanları gösterir."""
from __future__ import annotations

import enum


class HataTuru(enum.IntEnum):
    GECERSIZ_ISTEK = 400      # eksik ya da biçimsiz istek
    YASAK = 403
    BULUNAMADI = 404
    CAKISMA = 409             # çalışma meşgul, durum uygun değil, sayfa/form eski
    COK_BUYUK = 413
    DESTEKLENMEYEN = 415
    ISLENEMEZ = 422           # içerik geçersiz ya da kullanıcı onayı gerekli (ek alan "kod" söyler)


class HizmetHatasi(Exception):
    """tur: HataTuru; mesaj: kullanıcıya gösterilecek metin; ek: yapılandırılmış ayrıntı (ör. kod="degisti")."""

    def __init__(self, tur: HataTuru | int, mesaj: str, **ek):
        super().__init__(mesaj)
        self.tur, self.mesaj, self.ek = HataTuru(tur), mesaj, ek

    @property
    def kod(self) -> int:
        return int(self.tur)

    def sozluk(self) -> dict:
        return {"hata": self.mesaj, **self.ek}
