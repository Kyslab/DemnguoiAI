"""
Man hinh CHAN DOAN NHIEU cho cam bien sieu am - dung khi da noi dai day tin hieu.

    python kiem_tra_nhieu.py
    python kiem_tra_nhieu.py --tran-cm 194

Cach dung: chia cam bien vao mot mat phang CO DINH (tuong, san) roi de yen tay.
Moi thu dung yen ma so van nhay = nhieu tren duong day, khong phai do vat the.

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

W, H = 980, 640
XANH = (90, 220, 90)
VANG = (60, 220, 240)
CAM = (80, 170, 255)
DO = (70, 70, 240)
XAM = (150, 150, 150)
TRANG = (240, 240, 240)

# So do lech qua nguong nay so voi trung vi thi coi la mot lan NHAY (nhieu).
NGUONG_NHAY_CM = 10.0


def tim_cong():
    for p in list_ports.comports():
        t = "%s %s" % (p.description or "", p.manufacturer or "")
        if any(k in t for k in ("CH340", "Arduino", "USB-SERIAL", "wch")):
            return p.device
    return None


class Doc(threading.Thread):
    daemon = True

    def __init__(self, cong, baud=115200):
        super().__init__()
        self.s = serial.Serial(cong, baud, timeout=1)
        self.cong = cong
        self.ls = deque(maxlen=500)      # (thoi_gian, cm hoac None)
        self.khoa = threading.Lock()
        self.dung = False
        self.tong = 0
        self.mat = 0

    def run(self):
        time.sleep(2.2)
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
            with self.khoa:
                self.tong += 1
                if mm <= 0:
                    self.mat += 1
                    self.ls.append((time.time(), None))
                else:
                    self.ls.append((time.time(), mm / 10.0))

    def chup(self):
        with self.khoa:
            return list(self.ls), self.tong, self.mat

    def dong(self):
        self.dung = True
        time.sleep(0.2)
        try:
            self.s.close()
        except Exception:
            pass


def ve(d, tran_cm, moc):
    ls, tong, mat = d.chup()
    k = np.full((H, W, 3), 26, np.uint8)
    gio = time.time()

    hople = [v for _, v in ls if v is not None]
    gan = hople[-30:]
    hien = ls[-1][1] if ls else None

    # ---- 1. so do hien tai ----
    if hien is not None:
        cv2.putText(k, "%d cm" % round(hien), (28, 92),
                    cv2.FONT_HERSHEY_SIMPLEX, 2.2, XANH, 4)
        if tran_cm is not None:
            cv2.putText(k, "= nguoi cao %d cm" % round(tran_cm - hien), (30, 130),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, VANG, 2)
    else:
        cv2.putText(k, "KHONG CO TIENG VONG", (28, 92),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, DO, 4)

    # ---- 2. cac chi so nhieu ----
    y = 180
    cv2.putText(k, "--- CHAN DOAN NHIEU (de cam bien dung yen roi doc) ---", (28, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, TRANG, 2)

    if len(gan) >= 5:
        tv = st.median(gan)
        sd = st.pstdev(gan)
        bien_do = max(gan) - min(gan)
        nhay = [v for v in gan if abs(v - tv) > NGUONG_NHAY_CM]
        ty_nhay = len(nhay) / len(gan) * 100
        ty_mat = mat / tong * 100 if tong else 0.0

        def dong(i, chu, gt, tot, canh):
            mau = XANH if tot else (VANG if canh else DO)
            cv2.putText(k, chu, (40, y + 32 + i * 30), cv2.FONT_HERSHEY_SIMPLEX,
                        0.6, XAM, 1)
            cv2.putText(k, gt, (560, y + 32 + i * 30), cv2.FONT_HERSHEY_SIMPLEX,
                        0.65, mau, 2)

        dong(0, "Do lech chuan (cang nho cang tot)", "%.1f cm" % sd,
             sd < 2, sd < 5)
        dong(1, "Bien do dao dong (cao nhat - thap nhat)", "%.1f cm" % bien_do,
             bien_do < 5, bien_do < 15)
        dong(2, "Ty le so do NHAY LUNG TUNG (lech >%.0f cm)" % NGUONG_NHAY_CM,
             "%.0f%%  (%d/%d)" % (ty_nhay, len(nhay), len(gan)),
             ty_nhay == 0, ty_nhay < 10)
        dong(3, "Ty le mat tieng vong", "%.0f%%  (%d/%d)" % (ty_mat, mat, tong),
             ty_mat < 2, ty_mat < 10)

        if sd < 2 and ty_nhay == 0 and ty_mat < 2:
            ket, mau_ket = "DAY TOT - nhieu khong dang ke", XANH
        elif sd < 5 and ty_nhay < 10 and ty_mat < 10:
            ket, mau_ket = "CO NHIEU NHE - dung duoc nhung nen boc chong nhieu", VANG
        else:
            ket, mau_ket = "NHIEU NANG - day tin hieu dang lam hong phep do", DO
        cv2.putText(k, ket, (40, y + 32 + 4 * 30 + 10), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, mau_ket, 2)
    else:
        cv2.putText(k, "dang gom du lieu...", (40, y + 32),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, XAM, 1)

    # ---- 3. do thi ----
    y0, y1 = 400, 545
    cv2.rectangle(k, (28, y0), (W - 28, y1), (60, 60, 60), 1)
    if len(hople) > 1:
        lo, hi = min(hople), max(hople)
        if hi - lo < 10:
            g = (hi + lo) / 2
            lo, hi = g - 5, g + 5
        tv = st.median(hople[-30:]) if len(hople) >= 5 else None
        if tv is not None:
            yv = int(y1 - (tv - lo) / (hi - lo) * (y1 - y0))
            cv2.line(k, (28, yv), (W - 28, yv), (70, 70, 70), 1)
        buoc = (W - 56) / max(len(ls) - 1, 1)
        truoc = None
        for i, (_, v) in enumerate(ls):
            x = int(28 + i * buoc)
            if v is None:
                cv2.line(k, (x, y0), (x, y1), (0, 0, 90), 1)
                truoc = None
                continue
            yy = int(y1 - (v - lo) / (hi - lo) * (y1 - y0))
            mau = XANH if (tv is None or abs(v - tv) <= NGUONG_NHAY_CM) else CAM
            if truoc is not None:
                cv2.line(k, truoc, (x, yy), mau, 2)
            else:
                cv2.circle(k, (x, yy), 2, mau, -1)
            truoc = (x, yy)
        cv2.putText(k, "%.0f" % hi, (W - 70, y0 + 16),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, XAM, 1)
        cv2.putText(k, "%.0f" % lo, (W - 70, y1 - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, XAM, 1)

    # ---- 12 so do gan nhat ----
    cuoi = [("--" if v is None else "%d" % round(v)) for _, v in ls[-12:]]
    cv2.putText(k, "12 so gan nhat: " + "  ".join(cuoi), (28, y1 + 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, TRANG, 1)
    cv2.putText(k, "%s  |  %.0f giay  |  cam = so nhay lung tung, vach do = mat tieng vong"
                % (d.cong, gio - moc), (28, H - 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.48, XAM, 1)
    return k


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--tran-cm", type=float, default=None)
    a = ap.parse_args()

    cong = a.port or tim_cong()
    if not cong:
        print("Khong tim thay cong Arduino. Cac cong dang co:")
        for p in list_ports.comports():
            print("   %s  -  %s" % (p.device, p.description))
        sys.exit(1)
    try:
        d = Doc(cong, a.baud)
    except serial.SerialException as e:
        sys.exit("Khong mo duoc %s: %s" % (cong, e))
    d.start()
    print("Chan doan nhieu tren %s - de cam bien dung yen, chia vao mat phang co dinh"
          % cong)

    win = "Chan doan nhieu cam bien sieu am (q thoat, r xoa)"
    cv2.namedWindow(win)
    moc = time.time()
    while True:
        cv2.imshow(win, ve(d, a.tran_cm, moc))
        kk = cv2.waitKey(50) & 0xFF
        if kk == ord("q"):
            break
        if kk == ord("r"):
            with d.khoa:
                d.tong = d.mat = 0
                d.ls.clear()
            moc = time.time()
    d.dong()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
