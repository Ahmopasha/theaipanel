"""Arka plan işleri: review / devam / bitir. Her iş çalışma kilidini alır; çıktı satırları bellekte tutulur."""
from __future__ import annotations

import datetime
import secrets
import threading
import traceback

from ..kilit import Kilitli, calisma_kilidi

_MAX_SATIR = 2000
_MAX_IS = 100            # bellekte tutulan bitmiş iş sayısı


class Is:
    def __init__(self, ad: str, tur: str):
        self.id = secrets.token_hex(8)
        self.ad, self.tur = ad, tur
        self.durum = "calisiyor"
        self.cikis_kodu: int | None = None
        self.satirlar: list[str] = []
        self.baslangic = datetime.datetime.now().isoformat(timespec="seconds")
        self.bitis: str | None = None
        self._kilit = threading.Lock()

    def yaz(self, *parcalar) -> None:
        metin = " ".join(str(p) for p in parcalar)
        with self._kilit:
            for satir in metin.splitlines() or [""]:
                self.satirlar.append(satir)
            del self.satirlar[:-_MAX_SATIR]

    def sonuclandir(self, durum: str, kod: int) -> None:
        with self._kilit:
            self.durum, self.cikis_kodu = durum, kod
            self.bitis = datetime.datetime.now().isoformat(timespec="seconds")

    def sozluk(self) -> dict:
        with self._kilit:
            return {"id": self.id, "ad": self.ad, "tur": self.tur, "durum": self.durum, "cikis_kodu": self.cikis_kodu,
                    "satirlar": list(self.satirlar), "baslangic": self.baslangic, "bitis": self.bitis}


class IsYoneticisi:
    def __init__(self):
        self._isler: dict[str, Is] = {}
        self._son: dict[str, str] = {}          # çalışma adı → son işin kimliği
        # Okumalar da kilit altında: sunucu iş parçacıkları ile iş başlatan istek aynı sözlüklere bakar. RLock:
        # baslat kilit altındayken calisiyor_mu'yu çağırır.
        self._kilit = threading.RLock()

    def al(self, is_id: str) -> Is | None:
        with self._kilit:
            return self._isler.get(is_id)

    def calisma_isi(self, ad: str) -> Is | None:
        with self._kilit:
            is_id = self._son.get(ad)
            return self._isler.get(is_id) if is_id else None

    def calisiyor_mu(self, ad: str) -> bool:
        i = self.calisma_isi(ad)
        return bool(i and i.sozluk()["durum"] == "calisiyor")

    def suren(self) -> list[str]:
        with self._kilit:
            isler = list(self._isler.values())
        return sorted({i.ad for i in isler if i.sozluk()["durum"] == "calisiyor"})

    def _buda(self) -> None:
        bitmis = [k for k, i in self._isler.items() if i.sozluk()["durum"] != "calisiyor"]
        for k in bitmis[:max(0, len(self._isler) - _MAX_IS)]:
            self._isler.pop(k, None)

    def baslat(self, run_dir, tur: str, fonksiyon) -> Is:
        """fonksiyon(out) -> çıkış kodu. Çalışma kilitliyse (komut satırı ya da başka iş) Kilitli yükseltir."""
        with self._kilit:
            if self.calisiyor_mu(run_dir.name):
                raise Kilitli(run_dir.name)
            yeni = Is(run_dir.name, tur)
            hazir = threading.Event()
            hata: list[BaseException] = []

            def calistir():
                sonuc = ("hata", 1)
                try:
                    with calisma_kilidi(run_dir):
                        hazir.set()
                        try:
                            kod = int(fonksiyon(yeni.yaz) or 0)
                            sonuc = ("bitti" if kod == 0 else "hata", kod)
                        except Exception as e:   # iş hatası arayüze satır olarak döner, sunucu çökmez
                            yeni.yaz(f"HATA: {type(e).__name__}: {e}")
                            yeni.yaz(*traceback.format_exc().splitlines()[-3:])
                            sonuc = ("hata", 1)
                except (Kilitli, OSError) as e:      # kilit alınamadı ya da kilit dosyası açılamadı
                    hata.append(e if isinstance(e, Kilitli) else Kilitli(str(e)))
                    sonuc = ("hata", 2)
                finally:
                    # Sonuç, kilit bırakıldıktan SONRA yayımlanır: "bitti" gören istemci hemen yeni iş başlatabilir.
                    yeni.sonuclandir(*sonuc)
                    hazir.set()

            t = threading.Thread(target=calistir, name=f"is-{yeni.id}", daemon=True)
            t.start()
            hazir.wait(10)
            if hata:
                raise hata[0]
            self._isler[yeni.id] = yeni
            self._son[run_dir.name] = yeni.id
            self._buda()
            return yeni
