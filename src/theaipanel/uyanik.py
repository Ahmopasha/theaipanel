"""Panel çalışırken bilgisayarın uyku moduna geçmesini engeller (varsayılan açık).

Bir model çağrısı başladığında engel konur, çalışma adımı bitince kaldırılır. Ekranın kapanmasına karışılmaz;
yalnızca sistemin uykuya geçmesi engellenir. Dizüstü bilgisayar pille çalışırken pil `keep_awake_min_battery`
yüzdesine (varsayılan 5) inerse engel kaldırılır, bilgisayar kendi ayarlarına göre uyuyabilir; fiş takılınca ya da
pil bu değerin üstüne çıkınca engel yeniden konur.

- macOS: `/usr/bin/caffeinate -i -w <panel süreci>` (panel kapanırsa caffeinate de kendiliğinden biter);
  pil `pmset -g batt` ile okunur.
- Windows: `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)`; pil `GetSystemPowerStatus` ile.
- Linux: `systemd-inhibit --what=sleep:idle` (yoksa engel konamaz, bildirilir); pil /sys/class/power_supply'dan.

Kapatmak için: yapılandırmada `keep_awake: false`, komut satırında `--allow-sleep` (testler THEAIPANEL_UYANIK=0).
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess
import sys
import threading

from .dil import _

KONTROL_ARALIGI = 60.0         # pil kaç saniyede bir okunur
VARSAYILAN_ESIK = 5


# --- pil -----------------------------------------------------------------------------------------
def pil_durumu() -> tuple[int | None, bool]:
    """(pil yüzdesi ya da None, pille mi çalışıyor). Pil yoksa ya da okunamazsa (None, False)."""
    try:
        if sys.platform == "darwin":
            return _pil_mac()
        if os.name == "nt":
            return _pil_windows()
        return _pil_linux()
    except Exception:
        return None, False


def _pil_mac() -> tuple[int | None, bool]:
    p = subprocess.run(["/usr/bin/pmset", "-g", "batt"], capture_output=True, text=True, timeout=10,
                       stdin=subprocess.DEVNULL)
    yuzde = re.search(r"(\d{1,3})%", p.stdout)
    if not yuzde:
        return None, False
    return int(yuzde.group(1)), "Battery Power" in p.stdout


def _pil_windows() -> tuple[int | None, bool]:
    import ctypes

    class _Guc(ctypes.Structure):
        _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                    ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                    ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]

    durum = _Guc()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(durum)):
        return None, False
    if durum.BatteryFlag == 128 or durum.BatteryLifePercent == 255:      # pil yok ya da bilinmiyor
        return None, False
    return int(durum.BatteryLifePercent), durum.ACLineStatus == 0


def _pil_linux(kok: pathlib.Path = pathlib.Path("/sys/class/power_supply")) -> tuple[int | None, bool]:
    yuzdeler, sarjda, pilde = [], False, False
    for d in sorted(kok.glob("*")) if kok.is_dir() else []:
        tur = _oku(d / "type")
        if tur == "Mains" and _oku(d / "online") == "1":
            sarjda = True
        elif tur == "Battery" and _oku(d / "scope") != "Device":       # fare, klavye gibi cihaz pilleri sayılmaz
            kapasite = _oku(d / "capacity")
            if kapasite and kapasite.isdigit():
                yuzdeler.append(int(kapasite))
            pilde = pilde or _oku(d / "status") == "Discharging"
    if not yuzdeler:
        return None, False
    return min(yuzdeler), pilde and not sarjda


def _oku(p: pathlib.Path) -> str | None:
    try:
        return p.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return None


# --- engelleyiciler -------------------------------------------------------------------------------
class _Surecli:
    """Ayrı bir süreç uyku engelini tutar; süreç öldürülünce engel kalkar."""

    def __init__(self, argv: list[str]):
        self.argv, self.p = argv, None

    def baslat(self) -> bool:
        try:
            self.p = subprocess.Popen(self.argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            self.p = None
            return False
        try:
            self.p.wait(timeout=0.3)                 # hemen biten süreç engel tutamaz (ör. yetki yok)
        except subprocess.TimeoutExpired:
            return True
        self.p = None
        return False

    def durdur(self) -> None:
        if self.p is not None:
            self.p.terminate()
            try:
                self.p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.p.kill()
            self.p = None


class _Windows:
    """SetThreadExecutionState iş parçacığına bağlıdır: engel kendi iş parçacığında tutulur."""
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001

    def __init__(self):
        self.dur, self.t = threading.Event(), None

    def baslat(self) -> bool:
        import ctypes
        hazir, sonuc = threading.Event(), []

        def tut():
            f = ctypes.windll.kernel32.SetThreadExecutionState
            sonuc.append(bool(f(self.ES_CONTINUOUS | self.ES_SYSTEM_REQUIRED)))
            hazir.set()
            self.dur.wait()
            f(self.ES_CONTINUOUS)

        self.dur.clear()
        self.t = threading.Thread(target=tut, name="theaipanel-uyanik", daemon=True)
        self.t.start()
        hazir.wait(5)
        return bool(sonuc and sonuc[0])

    def durdur(self) -> None:
        self.dur.set()
        if self.t is not None:
            self.t.join(5)
            self.t = None


def _engelleyici():
    """Platformun engelleyicisi; konamıyorsa (None, neden)."""
    pid = str(os.getpid())
    if sys.platform == "darwin":
        if os.path.exists("/usr/bin/caffeinate"):
            return _Surecli(["/usr/bin/caffeinate", "-i", "-w", pid]), None
        return None, _("caffeinate bulunamadı", "caffeinate was not found")
    if os.name == "nt":
        return _Windows(), None
    si = shutil.which("systemd-inhibit")
    if si:
        # Panel süreci yaşadıkça bekler; panel öldürülse bile engel kendiliğinden kalkar.
        bekle = f"while kill -0 {pid} 2>/dev/null; do sleep 15; done"
        return _Surecli([si, "--what=sleep:idle", "--who=The AI Panel", "--why=panel çalışması sürüyor",
                         "--mode=block", "/bin/sh", "-c", bekle]), None
    return None, _("systemd-inhibit bulunamadı; uyku engellenemiyor",
                   "systemd-inhibit was not found; sleep cannot be blocked")


# --- yönetici -------------------------------------------------------------------------------------
class _Yonetici:
    def __init__(self):
        self.kilit = threading.RLock()
        self.sayac = 0
        self.esik = VARSAYILAN_ESIK
        self.engel = None
        self.durum_kodu = "kapali"        # kapali | tutuluyor | pil_dusuk | desteklenmiyor
        self.neden = None
        self.pil = None
        self.izleyici = None
        self.uyandir = threading.Event()

    def al(self, esik: int) -> None:
        with self.kilit:
            self.sayac += 1
            self.esik = esik
            if self.sayac == 1:
                self._ayarla()
                self.uyandir.clear()
                self.izleyici = threading.Thread(target=self._izle, name="theaipanel-pil", daemon=True)
                self.izleyici.start()

    def birak(self) -> None:
        with self.kilit:
            self.sayac = max(0, self.sayac - 1)
            if self.sayac:
                return
            self._kaldir()
            self.durum_kodu, self.neden = "kapali", None
            self.uyandir.set()

    def _ayarla(self) -> None:
        """Pile göre engeli koyar ya da kaldırır (kilit altında çağrılır)."""
        yuzde, pilde = pil_durumu()
        self.pil = yuzde
        if pilde and yuzde is not None and yuzde <= self.esik:
            if self.engel is not None:
                self._kaldir()
                print(_(f"Pil %{yuzde}: uyku engeli kaldırıldı, bilgisayar uyuyabilir.",
                        f"Battery at {yuzde}%: the computer may sleep now."), file=sys.stderr, flush=True)
            self.durum_kodu = "pil_dusuk"
            return
        if self.engel is None:
            engel, neden = _engelleyici()
            if engel is not None and engel.baslat():
                self.engel, self.durum_kodu, self.neden = engel, "tutuluyor", None
            else:
                self.durum_kodu = "desteklenmiyor"
                self.neden = neden or _("uyku engeli konamadı", "sleep could not be blocked")

    def _kaldir(self) -> None:
        if self.engel is not None:
            try:
                self.engel.durdur()
            finally:
                self.engel = None

    def _izle(self) -> None:
        while not self.uyandir.wait(KONTROL_ARALIGI):
            with self.kilit:
                if not self.sayac:
                    return
                if self.durum_kodu != "desteklenmiyor":
                    self._ayarla()

    def durum(self) -> dict:
        with self.kilit:
            return {"durum": self.durum_kodu, "pil": self.pil, "esik": self.esik, "neden": self.neden}


_yonetici = _Yonetici()


def ayar(cfg: dict | None) -> tuple[bool, int]:
    """(açık mı, pil eşiği). Varsayılan: açık, %5."""
    cfg = cfg or {}
    acik = cfg.get("keep_awake", True) is not False and os.environ.get("THEAIPANEL_UYANIK") != "0"
    esik = cfg.get("keep_awake_min_battery", VARSAYILAN_ESIK)
    if isinstance(esik, bool) or not isinstance(esik, int) or not 0 <= esik <= 100:
        esik = VARSAYILAN_ESIK
    return acik, esik


class Tutucu:
    """Bir çalışma adımı için tembel engel: ilk model çağrısında konur, `birak` ile kaldırılır."""

    def __init__(self, cfg: dict | None):
        self.acik, self.esik = ayar(cfg)
        self.alindi = False
        self.kilit = threading.Lock()

    def al(self) -> None:
        if not self.acik:
            return
        with self.kilit:
            if not self.alindi:
                self.alindi = True
                _yonetici.al(self.esik)

    def birak(self) -> None:
        with self.kilit:
            if self.alindi:
                self.alindi = False
                _yonetici.birak()


def durum() -> dict:
    """Arayüz ve tanı için: {"durum": kapali|tutuluyor|pil_dusuk|desteklenmiyor, "pil", "esik", "neden"}."""
    return _yonetici.durum()
