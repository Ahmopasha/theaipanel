"""Panel çalışırken uyku engeli: ilk model çağrısında konur, adım bitince kalkar; pil eşiğinde bırakılır."""
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

from theaipanel import kullanim, uyanik


class SahteEngel:
    kurulan = []

    def __init__(self):
        self.acik = False
        SahteEngel.kurulan.append(self)

    def baslat(self):
        self.acik = True
        return True

    def durdur(self):
        self.acik = False


class TestUyanik(unittest.TestCase):
    def setUp(self):
        SahteEngel.kurulan = []
        self.pil = (None, False)
        yamalar = [mock.patch.dict("os.environ", {"THEAIPANEL_UYANIK": "1"}),
                   mock.patch.object(uyanik, "_engelleyici", lambda: (SahteEngel(), None)),
                   mock.patch.object(uyanik, "pil_durumu", lambda: self.pil),
                   mock.patch.object(uyanik, "_yonetici", uyanik._Yonetici())]
        for y in yamalar:
            y.start()
            self.addCleanup(y.stop)
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="panel-uyanik-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def acik_engeller(self):
        return [e for e in SahteEngel.kurulan if e.acik]

    def test_blocked_on_first_call_and_released_after_the_step(self):
        with kullanim.calisma(self.tmp, {}):
            self.assertEqual(self.acik_engeller(), [], "model cagrisi olmadan engel konmaz")
            self.assertIsNone(kullanim.ayir())
            self.assertIsNone(kullanim.ayir())
            self.assertEqual(len(self.acik_engeller()), 1)
            self.assertEqual(uyanik.durum()["durum"], "tutuluyor")
        self.assertEqual(self.acik_engeller(), [])
        self.assertEqual(uyanik.durum()["durum"], "kapali")

    def test_two_jobs_share_one_block(self):
        a, b = uyanik.Tutucu({}), uyanik.Tutucu({})
        a.al()
        b.al()
        self.assertEqual(len(SahteEngel.kurulan), 1)
        a.birak()
        self.assertEqual(len(self.acik_engeller()), 1, "ikinci is surerken engel kalir")
        b.birak()
        self.assertEqual(self.acik_engeller(), [])

    def test_can_be_turned_off(self):
        with kullanim.calisma(self.tmp, {"keep_awake": False}):
            kullanim.ayir()
        self.assertEqual(SahteEngel.kurulan, [])

    def test_low_battery_releases_and_charger_restores(self):
        t = uyanik.Tutucu({"keep_awake_min_battery": 5})
        self.pil = (40, True)
        t.al()
        self.assertEqual(len(self.acik_engeller()), 1)
        self.pil = (5, True)
        with mock.patch("builtins.print"):
            uyanik._yonetici._ayarla()
        self.assertEqual(self.acik_engeller(), [])
        self.assertEqual(uyanik.durum()["durum"], "pil_dusuk")
        self.pil = (5, False)                   # şarj aleti takıldı
        uyanik._yonetici._ayarla()
        self.assertEqual(len(self.acik_engeller()), 1)
        t.birak()
        self.assertEqual(self.acik_engeller(), [])

    def test_starting_on_low_battery_does_not_block(self):
        self.pil = (3, True)
        t = uyanik.Tutucu({})
        t.al()
        self.assertEqual(SahteEngel.kurulan, [])
        self.assertEqual(uyanik.durum()["durum"], "pil_dusuk")
        t.birak()

    def test_bad_threshold_falls_back_to_default(self):
        self.assertEqual(uyanik.ayar({"keep_awake_min_battery": "x"}), (True, 5))
        self.assertEqual(uyanik.ayar({"keep_awake": False, "keep_awake_min_battery": 10}), (False, 10))


class TestPil(unittest.TestCase):
    def test_linux_battery_and_charger(self):
        kok = pathlib.Path(tempfile.mkdtemp(prefix="panel-pil-"))
        self.addCleanup(shutil.rmtree, kok, True)

        def yaz(ad, **alan):
            (kok / ad).mkdir()
            for k, v in alan.items():
                (kok / ad / k).write_text(v + "\n")
        yaz("BAT0", type="Battery", capacity="4", status="Discharging")
        yaz("hidpp_battery_0", type="Battery", scope="Device", capacity="1", status="Discharging")
        yaz("AC", type="Mains", online="0")
        self.assertEqual(uyanik._pil_linux(kok), (4, True))
        (kok / "AC" / "online").write_text("1\n")
        self.assertEqual(uyanik._pil_linux(kok), (4, False))

    def test_no_battery(self):
        bos = pathlib.Path(tempfile.mkdtemp(prefix="panel-pil-"))
        self.addCleanup(shutil.rmtree, bos, True)
        self.assertEqual(uyanik._pil_linux(bos), (None, False))

    def test_mac_pmset_output(self):
        cikti = ("Now drawing from 'Battery Power'\n"
                 " -InternalBattery-0 (id=1234)\t4%; discharging; 0:10 remaining present: true\n")
        with mock.patch.object(uyanik.subprocess, "run", return_value=mock.Mock(stdout=cikti)):
            self.assertEqual(uyanik._pil_mac(), (4, True))
        with mock.patch.object(uyanik.subprocess, "run",
                               return_value=mock.Mock(stdout="Now drawing from 'AC Power'\n -Int\t80%; charged;\n")):
            self.assertEqual(uyanik._pil_mac(), (80, False))


if __name__ == "__main__":
    unittest.main()
