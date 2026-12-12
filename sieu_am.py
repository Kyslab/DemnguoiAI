"""
Doc cam bien sieu am (Arduino) tren luong rieng, giu lai lich su theo thoi gian.

Dung trong count_height.py: luc nguoi cat vach, lay cac so do sieu am quanh
dung thoi diem do roi tinh trung vi -> chieu cao chinh thuc.
"""
import threading
import time
from collections import deque

import serial
from serial.tools import list_ports


def tim_cong():
    """Doan cong Arduino theo ten chip. None neu khong thay."""
    for p in list_ports.comports():
        t = "%s %s" % (p.description or "", p.manufacturer or "")
        if any(k in t for k in ("CH340", "Arduino", "USB-SERIAL", "wch")):
            return p.device
    return None


class CamBienSieuAm(threading.Thread):
    """Doc lien tuc, luu (thoi_gian, chieu_cao_cm) trong 30 giay gan nhat.

    chieu_cao_cm = tran_cm - khoang_cach. Cac so do vo ly bi loai ngay:
      - duoi CAO_TOI_THIEU: cam bien ban hut xuong san (nguoi di lech ra ngoai
        chum song) -> KHONG phai nguoi lun, phai coi la khong do duoc
      - tren tran_cm: vo nghia
    """

    daemon = True

    # Duoi nguong nay coi nhu cam bien ban truot xuong san, khong phai nguoi that.
    CAO_TOI_THIEU = 60.0

    def __init__(self, tran_cm, cong=None, baud=115200):
        super().__init__()
        self.tran_cm = float(tran_cm)
        self.cong = cong or tim_cong()
        if not self.cong:
            raise RuntimeError(
                "Khong tim thay cong Arduino. Cac cong dang co: %s"
                % ", ".join("%s (%s)" % (p.device, p.description)
                            for p in list_ports.comports()) or "khong co cong nao")
        self.s = serial.Serial(self.cong, baud, timeout=1)
        self.lich_su = deque(maxlen=600)      # (thoi_gian, chieu_cao_cm) - da loc
        # So do THO gan nhat, GIU NGUYEN ke ca khi bi loai - de chan doan:
        # (thoi_gian, mm, chieu_cao_tho_cm, ly_do_loai hoac None)
        self.tho = None
        self.khoa = threading.Lock()
        self.dung = False
        self.tong = 0
        self.hong = 0                          # so lan khong do duoc

    def run(self):
        time.sleep(2.2)                        # Uno tu reset khi mo cong
        try:
            self.s.reset_input_buffer()
        except serial.SerialException:
            return
        while not self.dung:
            try:
                ln = self.s.readline().decode("ascii", "replace").strip()
            except (serial.SerialException, OSError):
                break
            if not ln or ln.startswith("#"):
                continue
            ph = ln.split()
            if len(ph) < 3 or ph[0] != "D":
                continue
            try:
                mm = int(ph[1])
            except ValueError:
                continue
            gio = time.time()
            with self.khoa:
                self.tong += 1
                if mm <= 0:
                    self.hong += 1
                    self.tho = (gio, -1, None, "khong co tieng vong")
                    continue
                cao = self.tran_cm - mm / 10.0
                if cao < self.CAO_TOI_THIEU:
                    self.hong += 1
                    self.tho = (gio, mm, cao, "duoi %.0fcm - coi nhu ban xuong san"
                                % self.CAO_TOI_THIEU)
                    continue
                if cao > self.tran_cm:
                    self.hong += 1
                    self.tho = (gio, mm, cao, "cao hon tran - vo ly")
                    continue
                self.tho = (gio, mm, cao, None)
                self.lich_su.append((gio, cao))

    def do_quanh(self, moc_thoi_gian, cua_so_giay=1.5):
        """Cac so do trong khoang +-cua_so_giay quanh moc_thoi_gian."""
        with self.khoa:
            return [c for t, c in self.lich_su
                    if abs(t - moc_thoi_gian) <= cua_so_giay]

    def moi_nhat(self, toi_da_tuoi=1.0):
        """So do gan nhat neu con moi, khong thi None."""
        with self.khoa:
            if not self.lich_su:
                return None
            t, c = self.lich_su[-1]
        return c if time.time() - t <= toi_da_tuoi else None

    def so_do_tho(self, toi_da_tuoi=2.0):
        """(mm, cao_cm, ly_do_loai) gan nhat ke ca khi bi loai. None neu qua cu."""
        with self.khoa:
            t = self.tho
        if t is None or time.time() - t[0] > toi_da_tuoi:
            return None
        return t[1], t[2], t[3]

    def thong_ke(self):
        with self.khoa:
            return self.tong, self.hong

    def dong(self):
        self.dung = True
        time.sleep(0.2)
        try:
            self.s.close()
        except Exception:
            pass
