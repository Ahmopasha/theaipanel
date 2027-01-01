"""Yerel sunucular, tarayıcının aynı anda açtığı bağlantıların hepsini sıraya alır (sayfa yarım açılmasın)."""
import contextlib
import pathlib
import socket
import tempfile
import unittest

from theaipanel.ui import sunucu as panel
from theaiworkers import onay_sayfasi


class BaglantiSirasi(unittest.TestCase):
    def _hepsi_baglanir(self, srv):
        # Sunucu henüz istek kabul etmiyor: bağlantılar yalnızca sırada bekler. Varsayılan sıra (5) burada taşardı.
        with contextlib.ExitStack() as kapat:
            kapat.callback(srv.server_close)
            baglantilar = []
            for _ in range(24):
                b = socket.create_connection(srv.server_address, timeout=3)
                kapat.callback(b.close)
                b.sendall(b"GET / HTTP/1.1\r\n")
                baglantilar.append(b)
            for b in baglantilar:
                b.setblocking(False)
                with self.assertRaises(BlockingIOError):      # sıfırlanmış bağlantı ConnectionResetError verirdi
                    b.recv(1)

    def test_panel(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._hepsi_baglanir(panel.kur({"works_dir": tmp, "roles": {}}, 0)[0])

    def test_workers(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._hepsi_baglanir(onay_sayfasi.kur({"workers": {"dir": str(pathlib.Path(tmp) / "g")}})[0])


if __name__ == "__main__":
    unittest.main()
