"""
Man hinh KIEM TRA 2 cap cam bien quang - dung luc lap dat va can chinh.

    python kiem_tra_quang.py
    python kiem_tra_quang.py --port COM7

Dung de tra loi 4 cau hoi khi lap dat:
  1. Jumper da dung chieu NC chua?       -> khong ai di qua ma bao CAT = sai
  2. Tia nao vao chan nao?               -> chan rieng tung tia, xem o nao doi mau
  3. Cat tia co nhan duoc khong?         -> so lan cat phai tang dung 1 moi lan
  4. Co nhieu cheo giua 2 cap khong?     -> chan 1 tia, tia kia phai van THONG

Phim: q thoat - r xoa bo dem.
"""
import argparse
import sys
import threading
import time
from collections import deque

import cv2
import numpy as np
import serial
from serial.tools import list_ports

W, H = 1340, 700
XANH = (90, 220, 90)
DO = (70, 70, 240)
VANG = (60, 220, 240)
CAM = (80, 170, 255)
XAM = (150, 150, 150)
TRANG = (240, 240, 240)
NEN = (26, 26, 26)

MOC = [70, 100, 120]    # thu tu nhu ESP32 gui, theo do cao tang dan
GPIO = [13, 25, 26]     # chi de hien thi cho de doi chieu

# Hai tia phai THONG lien tuc bao lau thi moi coi la nguoi da di qua han.
# Can co: luc di, khe ho giua canh tay va than nguoi lam tia thong lai trong
# chop mat - neu dong luot ngay thi mot nguoi bi dem thanh hai.
DONG_LUOT_SAU = 0.40

# Luot ngan hon muc nay la nhieu (con trung bay, la roi), khong phai nguoi.
LUOT_TOI_THIEU_MS = 60

GIA = {"mien_phi": 0, "90k": 90000, "130k": 130000}
SO_TIA = len(MOC)


def tim_cong():
    for p in list_ports.comports():
        t = "%s %s" % (p.description or "", p.manufacturer or "")
        if any(k in t for k in ("CP210", "Silicon Labs", "CH340", "USB-SERIAL",
                                "Arduino", "wch")):
            return p.device
    return None


class Doc(threading.Thread):
    daemon = True

    def __init__(self, cong, baud=115200):
        super().__init__()
        self.s = serial.Serial(cong, baud, timeout=1)
        self.cong = cong
        self.khoa = threading.Lock()
        self.dung = False
        self.trang_thai = [None] * SO_TIA  # None = chua biet, True = dang bi cat
        self.so_lan_cat = [0] * SO_TIA
        self.su_co = [False] * SO_TIA
        self.nhat_ky = deque(maxlen=14)    # (thoi_gian_pc, chu)
        self.nhip_cuoi = 0.0
        self.ms_esp = 0
        # --- dem luot nguoi di qua ---
        self.trong_luot = False
        self.luot_bat_dau_ms = 0
        self.tung_cat = [False] * SO_TIA    # trong luot nay, tia nao TUNG bi cat
        self.luc_thong_het = None           # thoi diem (pc) ca hai tia cung thong
        self.luot_hong = False              # luot nay dinh su co -> khong tinh
        self.dem_bac = {"mien_phi": 0, "90k": 0, "130k": 0}
        self.tong_luot = 0
        self.luot_bo = 0                    # bi bo vi su co hoac qua ngan
        self.doanh_thu = 0

    def run(self):
        time.sleep(0.5)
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
            try:
                if ph[0] == "N" and len(ph) >= 2 + SO_TIA:
                    with self.khoa:
                        self.ms_esp = int(ph[1])
                        self.trang_thai = [ph[3 + i] == "1" for i in range(SO_TIA)]
                        self.nhip_cuoi = time.time()
                elif ph[0] == "Q" and len(ph) >= 4:
                    ms, moc, cat = int(ph[1]), int(ph[2]), ph[3] == "1"
                    i = MOC.index(moc) if moc in MOC else 0
                    with self.khoa:
                        self.ms_esp = ms
                        self.trang_thai[i] = cat
                        if cat:
                            self.so_lan_cat[i] += 1
                            self.su_co[i] = False
                            if not self.trong_luot:
                                self.trong_luot = True
                                self.luot_bat_dau_ms = ms
                                self.tung_cat = [False] * SO_TIA
                                self.luot_hong = False
                            self.tung_cat[i] = True
                            self.luc_thong_het = None
                        else:
                            if self.trong_luot and not any(
                                    t for t in self.trang_thai if t):
                                self.luc_thong_het = time.time()
                        self.nhat_ky.append(
                            (time.time(), "%7d ms   tia %3d cm   %s"
                             % (ms, moc, "CAT" if cat else "thong lai")))
                elif ph[0] == "L" and len(ph) >= 3:
                    moc = int(ph[2])
                    i = MOC.index(moc) if moc in MOC else 0
                    with self.khoa:
                        self.su_co[i] = True
                        if self.trong_luot:
                            self.luot_hong = True
                        self.nhat_ky.append(
                            (time.time(), "%7s      tia %3d cm   SU CO - bi cat qua lau"
                             % (ph[1], moc)))
            except (ValueError, IndexError):
                continue

    def chot_luot(self):
        """Dong luot khi ca hai tia da thong du lau. Goi deu tu vong ve."""
        with self.khoa:
            if not self.trong_luot or self.luc_thong_het is None:
                return
            if time.time() - self.luc_thong_het < DONG_LUOT_SAU:
                return
            dai_ms = self.ms_esp - self.luot_bat_dau_ms
            self.trong_luot = False
            self.luc_thong_het = None

            if self.luot_hong or dai_ms < LUOT_TOI_THIEU_MS:
                self.luot_bo += 1
                self.nhat_ky.append((time.time(),
                                     "            BO LUOT (%s)"
                                     % ("su co" if self.luot_hong else "qua ngan")))
                return

            # Luat: xet tia nao TUNG bi cat trong ca luot, khong phai trang
            # thai tai mot khoanh khac - luc di qua hai tia khong bao gio bi
            # cat dung cung mot thoi diem.
            # Lay tia CAO NHAT tung bi cat trong luot nay.
            if self.tung_cat[2]:
                bac = "130k"
            elif self.tung_cat[1]:
                bac = "90k"
            else:
                bac = "mien_phi"
            self.dem_bac[bac] += 1
            self.tong_luot += 1
            self.doanh_thu += GIA[bac]
            self.nhat_ky.append((time.time(),
                                 "            -> HET LUOT: %s, %d ms"
                                 % ({"130k": "tu 120cm = 130.000d",
                                     "90k": "100-120cm = 90.000d",
                                     "mien_phi": "duoi 100cm = mien phi"}[bac],
                                    dai_ms)))

    def chup(self):
        with self.khoa:
            return (list(self.trang_thai), list(self.so_lan_cat), list(self.su_co),
                    list(self.nhat_ky), self.nhip_cuoi, self.ms_esp,
                    dict(self.dem_bac), self.tong_luot, self.luot_bo,
                    self.doanh_thu, self.trong_luot)

    def dong(self):
        self.dung = True
        time.sleep(0.2)
        try:
            self.s.close()
        except Exception:
            pass


def bac_ve(tt):
    """tt = [cat_70, cat_100, cat_120] -> (chu, mau)"""
    if tt[0] is None:
        return "chua co du lieu", XAM
    if tt[2]:
        return "tu 120 cm  ->  130.000d", CAM
    if tt[1]:
        return "100 - 120 cm  ->  90.000d", VANG
    if tt[0]:
        return "duoi 100 cm  ->  mien phi", XANH
    return "khong co ai trong vung tia", XAM


def ve(d, moc_tg):
    (tt, dem, su_co, nk, nhip, ms, bac, tong, bo, tien,
     dang_trong_luot) = d.chup()
    k = np.full((H, W, 3), NEN, np.uint8)
    gio = time.time()

    # ---- 2 o trang thai ----
    for i in range(SO_TIA):
        x0 = 30 + i * 320
        x1 = x0 + 290
        if su_co[i]:
            mau, chu = DO, "SU CO"
        elif tt[i] is None:
            mau, chu = XAM, "?"
        elif tt[i]:
            mau, chu = DO, "CAT"
        else:
            mau, chu = XANH, "THONG"
        cv2.rectangle(k, (x0, 30), (x1, 210), mau, 2)
        cv2.putText(k, "TIA %d cm" % MOC[i], (x0 + 20, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, TRANG, 2)
        cv2.putText(k, "GPIO %d" % GPIO[i], (x1 - 90, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, XAM, 1)
        cv2.putText(k, chu, (x0 + 20, 150), cv2.FONT_HERSHEY_SIMPLEX, 1.5, mau, 3)
        cv2.putText(k, "da cat %d lan" % dem[i], (x0 + 20, 190),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, XAM, 1)

    # ---- bac ve suy ra ----
    chu, mau = bac_ve(tt)
    cv2.putText(k, "Neu nguoi nay di qua luc nay:", (30, 255),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, XAM, 1)
    cv2.putText(k, chu, (30, 300), cv2.FONT_HERSHEY_SIMPLEX, 1.0, mau, 2)

    # ---- suc khoe duong truyen ----
    tre = gio - nhip if nhip else 999
    if nhip == 0:
        ch_n, m_n = "CHUA NHAN DUOC NHIP TIM", DO
    elif tre > 2.0:
        ch_n, m_n = "MAT KET NOI %.0f giay" % tre, DO
    else:
        ch_n, m_n = "ket noi tot (nhip tim %.1fs truoc)" % tre, XANH
    cv2.putText(k, ch_n, (30, 345), cv2.FONT_HERSHEY_SIMPLEX, 0.6, m_n, 2)
    cv2.putText(k, "%s  |  ESP32 chay duoc %.0f giay  |  %.0f giay theo doi"
                % (d.cong, ms / 1000.0, gio - moc_tg),
                (30, 375), cv2.FONT_HERSHEY_SIMPLEX, 0.5, XAM, 1)

    # ---- nhat ky su kien ----
    cv2.putText(k, "--- NHAT KY (moc thoi gian do chinh ESP32 dong dau) ---", (30, 415),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, TRANG, 1)
    y = 445
    if not nk:
        cv2.putText(k, "chua co su kien nao - hay lay tay chan thu mot tia",
                    (45, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, XAM, 1)
    for t, chu_nk in list(nk)[-12:]:
        tuoi = gio - t
        mau_nk = TRANG if tuoi < 1.5 else XAM
        if "SU CO" in chu_nk:
            mau_nk = DO
        cv2.putText(k, chu_nk, (45, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, mau_nk, 1)
        y += 18

    # ---- bang thong ke goc phai ----
    bx = 1010
    cv2.rectangle(k, (bx, 30), (W - 20, H - 40), (60, 60, 60), 1)
    cv2.putText(k, "THONG KE", (bx + 18, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.7, TRANG, 2)

    cv2.putText(k, "Tong luot di qua", (bx + 18, 100),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, XAM, 1)
    cv2.putText(k, "%d" % tong, (bx + 18, 150),
                cv2.FONT_HERSHEY_SIMPLEX, 1.6, TRANG, 3)

    hang = [("tu 120 cm", "130.000d", bac["130k"], CAM),
            ("100 - 120 cm", "90.000d", bac["90k"], VANG),
            ("duoi 100 cm", "mien phi", bac["mien_phi"], XANH)]
    y = 200
    for ten, gia_chu, n, mau in hang:
        cv2.rectangle(k, (bx + 18, y - 22), (bx + 30, y - 10), mau, -1)
        cv2.putText(k, ten, (bx + 40, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, TRANG, 1)
        cv2.putText(k, gia_chu, (bx + 40, y + 20), cv2.FONT_HERSHEY_SIMPLEX,
                    0.42, XAM, 1)
        cv2.putText(k, "%d" % n, (W - 80, y + 8), cv2.FONT_HERSHEY_SIMPLEX,
                    0.9, mau, 2)
        y += 58

    cv2.line(k, (bx + 18, y - 20), (W - 40, y - 20), (60, 60, 60), 1)
    cv2.putText(k, "Doanh thu", (bx + 18, y + 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, XAM, 1)
    cv2.putText(k, "{:,}d".format(tien).replace(",", "."), (bx + 18, y + 48),
                cv2.FONT_HERSHEY_SIMPLEX, 0.85, XANH, 2)

    y += 90
    cv2.putText(k, "Bo qua (su co / qua ngan): %d" % bo, (bx + 18, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (120, 120, 120), 1)
    y += 26
    if dang_trong_luot:
        cv2.putText(k, "DANG CO NGUOI TRONG VUNG TIA", (bx + 18, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, VANG, 1)
    y += 40
    for dong_chu in ["Luat: xet tia CAO NHAT tung bi", "cat trong CA LUOT di qua,",
                     "khong phai trang thai tai mot", "khoanh khac.", "",
                     "Tia 70cm mo dau moi luot, nho", "no ma tre nho duoi 1 m cung",
                     "duoc dem va xep bac mien phi."]:
        cv2.putText(k, dong_chu, (bx + 18, y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.4, (110, 110, 110), 1)
        y += 17

    cv2.putText(k, "q thoat  |  r xoa bo dem", (30, H - 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, XAM, 1)
    return k


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None)
    ap.add_argument("--baud", type=int, default=115200)
    a = ap.parse_args()

    cong = a.port or tim_cong()
    if not cong:
        print("Khong tim thay cong ESP32. Cac cong dang co:")
        for p in list_ports.comports():
            print("   %s  -  %s" % (p.device, p.description))
        sys.exit(1)
    try:
        d = Doc(cong, a.baud)
    except serial.SerialException as e:
        sys.exit("Khong mo duoc %s: %s" % (cong, e))
    d.start()
    print("Dang doc %s" % cong)

    win = "Kiem tra cam bien quang (q thoat, r xoa bo dem)"
    cv2.namedWindow(win)
    moc = time.time()
    while True:
        d.chot_luot()
        cv2.imshow(win, ve(d, moc))
        kk = cv2.waitKey(50) & 0xFF
        if kk == ord("q"):
            break
        if kk == ord("r"):
            with d.khoa:
                d.so_lan_cat = [0] * SO_TIA
                d.nhat_ky.clear()
                d.dem_bac = {"mien_phi": 0, "90k": 0, "130k": 0}
                d.tong_luot = 0
                d.luot_bo = 0
                d.doanh_thu = 0
                d.trong_luot = False
                d.luc_thong_het = None
            moc = time.time()
    d.dong()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
