"""
Hien khoang cach HC-SR04 THOI GIAN THUC tren mot cua so - de kiem tra day noi.

    python hien_sieu_am.py
    python hien_sieu_am.py --tran-cm 250     # hien luon chieu cao nguoi

Vua chay vua lac/an tung soi day: day tiep xuc kem se thay ngay do thi gay khuc
hoac o "MAT TIN HIEU" nhay len. Day tot thi duong do thi phang va ty le mat = 0%.

Phim: q thoat - r xoa thong ke.
"""
import argparse
import statistics as st
import sys
import threading
import time
from collections import deque

import cv2
import numpy as np
import serial
from serial.tools import list_ports

W, H = 900, 520
XANH = (90, 220, 90)
VANG = (60, 220, 240)
DO = (70, 70, 240)
XAM = (150, 150, 150)
TRANG = (240, 240, 240)


def tim_cong():
    for p in list_ports.comports():
        t = "%s %s" % (p.description or "", p.manufacturer or "")
        if any(k in t for k in ("CH340", "Arduino", "USB-SERIAL", "wch")):
            return p.device
    return None


class DocCamBien(threading.Thread):
    """Doc serial tren luong rieng - cua so khong bi khung lai khi cho du lieu."""

    daemon = True

    def __init__(self, cong, baud=115200):
        super().__init__()
        self.s = serial.Serial(cong, baud, timeout=1)
        self.lich_su = deque(maxlen=400)     # (thoi_gian, mm hoac None)
        self.rieng = []                      # so do moi nhat cua tung cam bien
        self.dat = 0                         # so cam bien thay duoc o vong quet cuoi
        self.khoa = threading.Lock()
        self.dung = False
        self.tong = 0
        self.hong = 0

    def run(self):
        time.sleep(2.2)                      # Uno tu reset khi mo cong
        self.s.reset_input_buffer()
        while not self.dung:
            try:
                ln = self.s.readline().decode("ascii", "replace").strip()
            except serial.SerialException:
                break
            if not ln or ln.startswith("#"):
                continue
            ph = ln.split()
            if len(ph) < 3 or ph[0] != "D":
                continue
            mm = int(ph[1])
            with self.khoa:
                self.tong += 1
                if mm < 0:
                    self.hong += 1
                self.dat = int(ph[2])
                self.rieng = [int(x) for x in ph[3:]]
                self.lich_su.append((time.time(), mm if mm > 0 else None))

    def anh_chup(self):
        with self.khoa:
            return list(self.lich_su), self.tong, self.hong, list(self.rieng), self.dat

    def dong(self):
        self.dung = True
        time.sleep(0.2)
        self.s.close()


def ve(doc, tran_cm, moc_thoi_gian, lam_muot=1):
    ls, tong, hong, rieng, dat = doc.anh_chup()
    khung = np.full((H, W, 3), 28, np.uint8)

    gan = [v for _, v in ls[-15:] if v is not None]
    ngay_bay_gio = ls[-1][1] if ls else None
    if lam_muot > 1 and ngay_bay_gio is not None:
        # trung vi vai so gan nhat: mot so nhay lung tung khong keo lech ket qua
        muot = [v for _, v in ls[-lam_muot:] if v is not None]
        if muot:
            ngay_bay_gio = st.median(muot)

    # --- so lieu lon ---
    if ngay_bay_gio is not None:
        cv2.putText(khung, "%d cm" % round(ngay_bay_gio / 10.0), (30, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 2.6, XANH, 5)
        if tran_cm is not None:
            cao = tran_cm - ngay_bay_gio / 10.0
            cv2.putText(khung, "nguoi cao %d cm" % round(cao), (32, 160),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, VANG, 2)
    else:
        cv2.putText(khung, "MAT TIN HIEU", (30, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 2.2, DO, 5)

    # --- do on dinh + ty le mat trong 5 giay gan nhat ---
    t_gio = time.time()
    ls5 = [v for t, v in ls if t_gio - t <= 5.0]
    mat5 = sum(1 for v in ls5 if v is None)
    ty_le5 = (mat5 / len(ls5) * 100) if ls5 else 0.0
    sd = st.pstdev(gan) / 10.0 if len(gan) > 2 else 0.0

    mau_tl = XANH if ty_le5 == 0 else (VANG if ty_le5 < 20 else DO)
    cv2.putText(khung, "dao dong +-%.1f cm" % sd, (30, 205),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, TRANG, 2)
    cv2.putText(khung, "mat tin hieu 5 giay qua: %.0f%% (%d/%d)" % (ty_le5, mat5, len(ls5)),
                (30, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.75, mau_tl, 2)
    if rieng:
        x = 30
        for i, v in enumerate(rieng):
            co = v > 0
            # cam bien dang cho so NHO NHAT chinh la cai dang nhin thay dinh dau
            gan_nhat = co and v == min(u for u in rieng if u > 0)
            mau = XANH if gan_nhat else (VANG if co else DO)
            chu = "CB%d: %s%s" % (i + 1,
                                  ("%d cm" % round(v / 10.0)) if co else "khong thay",
                                  "  <= dang do" if gan_nhat else "")
            cv2.putText(khung, chu, (x, 305), cv2.FONT_HERSHEY_SIMPLEX, 0.62, mau, 2)
            x += 300
    cv2.putText(khung, "tong: %d lan do, %d lan mat (%.1f%%)  |  %.0f giay"
                % (tong, hong, (hong / tong * 100) if tong else 0.0,
                   t_gio - moc_thoi_gian),
                (30, 275), cv2.FONT_HERSHEY_SIMPLEX, 0.65, XAM, 2)

    # --- do thi ---
    y0, y1 = 325, 480
    cv2.rectangle(khung, (30, y0), (W - 30, y1), (60, 60, 60), 1)
    gt = [v for _, v in ls if v is not None]
    if len(gt) > 1:
        lo, hi = min(gt), max(gt)
        if hi - lo < 100:                    # luon giu it nhat 10 cm be ngang
            giua = (hi + lo) / 2
            lo, hi = giua - 50, giua + 50
        n = len(ls)
        buoc = (W - 60) / max(n - 1, 1)
        truoc = None
        for i, (_, v) in enumerate(ls):
            x = int(30 + i * buoc)
            if v is None:
                cv2.line(khung, (x, y0), (x, y1), (0, 0, 90), 1)
                truoc = None
                continue
            y = int(y1 - (v - lo) / (hi - lo) * (y1 - y0))
            if truoc is not None:
                cv2.line(khung, truoc, (x, y), XANH, 2)
            truoc = (x, y)
        cv2.putText(khung, "%.0f cm" % (hi / 10.0), (W - 120, y0 + 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, XAM, 1)
        cv2.putText(khung, "%.0f cm" % (lo / 10.0), (W - 120, y1 - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, XAM, 1)

    cv2.putText(khung, "vach do dung = lan mat tin hieu   |   q thoat, r xoa thong ke",
                (30, H - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.55, XAM, 1)
    return khung


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--tran-cm", type=float, default=None,
                    help="Do cao tran (cm) - co thi hien luon chieu cao nguoi")
    ap.add_argument("--lam-muot", type=int, default=1,
                    help="Lay trung vi N so do gan nhat cho so hien thi."
                         " 1 = tat (mac dinh). Dat 5 neu so van nhay do nhieu.")
    a = ap.parse_args()

    cong = a.port or tim_cong()
    if not cong:
        print("Khong tim thay cong Arduino. Cac cong dang co:")
        for p in list_ports.comports():
            print("   %s  -  %s" % (p.device, p.description))
        sys.exit(1)

    try:
        doc = DocCamBien(cong, a.baud)
    except serial.SerialException as e:
        sys.exit("Khong mo duoc %s: %s" % (cong, e))
    doc.start()
    print("Dang doc %s - lac tung soi day va nhin do thi" % cong)

    win = "HC-SR04 thoi gian thuc (q thoat, r xoa thong ke)"
    cv2.namedWindow(win)
    moc = time.time()
    while True:
        cv2.imshow(win, ve(doc, a.tran_cm, moc, a.lam_muot))
        k = cv2.waitKey(50) & 0xFF
        if k == ord("q"):
            break
        if k == ord("r"):
            with doc.khoa:
                doc.tong = doc.hong = 0
                doc.lich_su.clear()
            moc = time.time()

    doc.dong()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
