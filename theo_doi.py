"""
THEO DOI CONG - chuong trinh chay hang ngay, chot ve theo NHOM.

    python theo_doi.py                      # tu tim cong
    python theo_doi.py --port COM8          # cau noi khong day (thuong dung cai nay)
    python theo_doi.py --port COM7          # cam day thang vao ESP32
    python theo_doi.py --tu-chot-sau 20     # tu dong chot sau 20 giay khong ai di qua

CACH LAM VIEC
  May dem tung nguoi di qua va gom vao mot NHOM dang mo. Khi ca nhom da qua
  het, nguoi thu ngan xem tong tien roi bam CHOT - luc do khoan tien moi duoc
  tinh vao doanh thu. Neu dem sai thi bam HUY ca nhom, hoac bam dau - / + de
  sua tung bac.

  Bam tren man hinh may tinh, HOAC tren dien thoai: quet ma QR hien o goc duoi
  man hinh. Dien thoai chi can cung mang Wi-Fi, khong can internet, khong can
  cai app.

  Chot roi van hoan lai duoc trong 120 giay (nut Hoan lai).

DU LIEU
  log_cong/<ngay>.csv   moi ngay mot file, ghi ra dia NGAY luc su kien xay ra.
  Doanh thu tinh tu cac dong 'chot' (tru cac dong 'hoan_chot').
  Cac dong 'luot' giu nguyen moi lan nguoi di qua lam bang chung, ke ca khi
  nhom do bi huy - nen huy khong he lam mat dau vet.

  Nguoi lon dung lam thu tuc o quay thi khong di qua cong nen may khong dem
  duoc: bam dau tich "nguoi lam thu tuc" de cong them (mac dinh 1 nguoi, bam
  dau + de thanh 2, 3...). Muon moi nhom tu tinh san thi chay --thu-tuc 1.

Phim: c chot | h huy | z hoan lai | t nguoi lam thu tuc | q thoat.
"""
import argparse
import json
import csv
import os
import sys
import threading
import time
from collections import deque
from datetime import datetime

import cv2
import numpy as np
import serial
from serial.tools import list_ports

import dien_thoai

W, H = 1340, 860
XANH = (90, 220, 90)
DO = (70, 70, 240)
VANG = (60, 220, 240)
CAM = (80, 170, 255)
XAM = (150, 150, 150)
MO = (110, 110, 110)
TRANG = (240, 240, 240)
NEN = (26, 26, 26)
VIEN = (60, 60, 60)
FONT = cv2.FONT_HERSHEY_SIMPLEX

MOC = [70, 100, 120]        # thu tu nhu ESP32 gui, theo do cao tang dan
GPIO = [13, 25, 26]         # chi de hien thi cho de doi chieu
SO_TIA = len(MOC)

# Ca ba tia phai THONG lien tuc bao lau thi moi coi la nguoi da di qua han.
# Can co: luc di, khe ho giua canh tay va than nguoi lam tia thong lai trong
# chop mat - neu dong luot ngay thi mot nguoi bi dem thanh hai.
DONG_LUOT_SAU = 0.40

# Luot ngan hon muc nay la nhieu (con trung bay, la roi), khong phai nguoi.
LUOT_TOI_THIEU_MS = 60

# Chot roi con doi y duoc trong bao lau.
HOAN_TRONG = 120.0

BAC = ["130k", "90k", "mien_phi"]           # bac MAY DEM duoc, cao xuong thap

# Nguoi lon dung lam thu tuc o quay: khong di qua cong nen may khong thay,
# nhung van phai tinh tien nhu nguoi lon. Dem rieng de con doi chieu duoc
# giua so nguoi may dem va so nguoi cong tay.
THU_TUC = "thu_tuc"
MUC = BAC + [THU_TUC]                       # moi thu duoc tinh tien trong nhom

# Gia ve sua duoc ngay luc dang chay (khung cai dat tren dien thoai) nen day
# chi la gia tri ban dau; gia that nam o file gia_ve.json.
GIA = {"mien_phi": 0, "90k": 90000, "130k": 130000, THU_TUC: 130000}
GIA_GOC = dict(GIA)
SUA_DUOC = ["130k", "90k"]                  # mien_phi luon 0, thu_tuc theo 130k
GIA_TOI_DA = 10000000
TEP_GIA = "gia_ve.json"

TEN_BAC = {"mien_phi": "duoi 100 cm", "90k": "100 - 120 cm", "130k": "tu 120 cm",
           THU_TUC: "nguoi lam thu tuc"}
MAU_BAC = {"mien_phi": XANH, "90k": VANG, "130k": CAM, THU_TUC: (210, 210, 210)}

THU_MUC_LOG = "log_cong"
COT = ["thoi_gian", "loai", "nhom", "bac",
       "so_mien_phi", "so_90k", "so_130k", "so_thu_tuc",
       "tong_nguoi", "tong_tien",
       "dai_ms", "cat_70", "cat_100", "cat_120", "ms_esp", "ghi_chu"]


def tien_chu(n):
    return "{:,}d".format(int(n)).replace(",", ".")


def gia_chu(muc):
    return "mien phi" if GIA[muc] == 0 else tien_chu(GIA[muc])


def _ap_gia(moi):
    """Dat gia moi vao dung doi tuong GIA - moi noi dang tham chieu deu thay."""
    for b in SUA_DUOC:
        if b in moi:
            GIA[b] = int(moi[b])
    GIA["mien_phi"] = 0
    GIA[THU_TUC] = GIA["130k"]          # nguoi lam thu tuc tinh gia nguoi lon


def nap_gia():
    """Doc gia ve da luu. Hong file thi quay ve gia goc chu khong chet may."""
    try:
        with open(TEP_GIA, encoding="utf-8") as f:
            d = json.load(f)
        _ap_gia({b: int(d[b]) for b in SUA_DUOC if b in d})
    except (OSError, ValueError, TypeError, KeyError):
        _ap_gia(GIA_GOC)


def luu_gia():
    with open(TEP_GIA, "w", encoding="utf-8") as f:
        json.dump({b: GIA[b] for b in SUA_DUOC}, f, indent=2)
        f.flush()
        os.fsync(f.fileno())


def rong_cot(muc):
    return {"mien_phi": "so_mien_phi", "90k": "so_90k", "130k": "so_130k",
            THU_TUC: "so_thu_tuc"}[muc]


# ---------------------------------------------------------------- ghi / doc file

def duong_log(ngay=None):
    ngay = ngay or datetime.now().strftime("%Y-%m-%d")
    return os.path.join(THU_MUC_LOG, "%s.csv" % ngay)


class SoGhi:
    """Ghi tung dong ra CSV va xa ra dia ngay - mat dien khong mat du lieu."""

    def __init__(self):
        os.makedirs(THU_MUC_LOG, exist_ok=True)
        self.ngay = None
        self.f = None
        self.w = None
        self.duong = None
        self._mo_dung_ngay()

    def _mo_dung_ngay(self):
        ngay = datetime.now().strftime("%Y-%m-%d")
        if ngay == self.ngay:
            return
        if self.f:
            self.f.close()
        d = duong_log(ngay)
        # File cua ban cu co cot khac -> doi ten de khoi ghi lech cot.
        if os.path.exists(d) and self._dau_cot(d) != COT:
            i = 1
            while os.path.exists("%s.cu-%d.csv" % (d[:-4], i)):
                i += 1
            os.rename(d, "%s.cu-%d.csv" % (d[:-4], i))
        moi = not os.path.exists(d)
        self.f = open(d, "a", newline="", encoding="utf-8-sig")
        self.w = csv.writer(self.f)
        if moi:
            self.w.writerow(COT)
            self.f.flush()
        self.ngay = ngay
        self.duong = d

    @staticmethod
    def _dau_cot(d):
        try:
            with open(d, newline="", encoding="utf-8-sig") as f:
                return next(csv.reader(f), None)
        except OSError:
            return None

    def ghi(self, loai, **kw):
        self._mo_dung_ngay()          # qua nua dem thi tu sang file moi
        h = dict.fromkeys(COT, 0)
        h["thoi_gian"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        h["loai"] = loai
        h["bac"] = ""
        h["ghi_chu"] = ""
        h.update({k: v for k, v in kw.items() if k in h})
        self.w.writerow([h[c] for c in COT])
        self.f.flush()
        os.fsync(self.f.fileno())

    def dong(self):
        if self.f:
            self.f.close()
            self.f = None


def doc_lai_hom_nay():
    """Dung lai tong cua ngay tu file CSV - de khoi dong lai khong mat so lieu."""
    t = {"so_nhom": 0, "tong_nguoi": 0, "tong_tien": 0, "da_huy": 0,
         "dem": {b: 0 for b in MUC}, "id_lon_nhat": 0, "lich_su": []}
    d = duong_log()
    if not os.path.exists(d):
        return t
    try:
        with open(d, newline="", encoding="utf-8-sig") as f:
            dong = csv.DictReader(f)
            if dong.fieldnames != COT:
                return t                      # file ban cu, bo qua
            for h in dong:
                def so(c):
                    try:
                        return int(h.get(c) or 0)
                    except ValueError:
                        return 0
                t["id_lon_nhat"] = max(t["id_lon_nhat"], so("nhom"))
                loai = h.get("loai")
                # 'hoan_chot' ghi so AM nen cong don thang la ra so dung
                if loai in ("chot", "hoan_chot"):
                    t["so_nhom"] += 1 if loai == "chot" else -1
                    t["tong_nguoi"] += so("tong_nguoi")
                    t["tong_tien"] += so("tong_tien")
                    for b in MUC:
                        t["dem"][b] += so(rong_cot(b))
                    if loai == "chot":
                        t["lich_su"].append(
                            {"id": so("nhom"), "gio": (h.get("thoi_gian") or "")[11:16],
                             "tong_nguoi": so("tong_nguoi"),
                             "tong_tien": so("tong_tien"),
                             "dem": {b: so(rong_cot(b)) for b in MUC}})
                    else:
                        # da hoan lai thi khong con nam trong lich su nua
                        for i in range(len(t["lich_su"]) - 1, -1, -1):
                            if t["lich_su"][i]["id"] == so("nhom"):
                                del t["lich_su"][i]
                                break
                elif loai == "huy_nhom":
                    t["da_huy"] += so("tong_nguoi")
    except OSError:
        pass
    t["lich_su"].reverse()              # moi nhat dung dau
    return t


# ---------------------------------------------------------------- doc cam bien

def tim_cong():
    uu_tien = [None, None]
    for p in list_ports.comports():
        t = "%s %s" % (p.description or "", p.manufacturer or "")
        if any(k in t for k in ("CH340", "USB-SERIAL", "wch")):
            uu_tien[0] = uu_tien[0] or p.device        # cau noi khong day
        elif any(k in t for k in ("CP210", "Silicon Labs", "Arduino")):
            uu_tien[1] = uu_tien[1] or p.device        # ESP32 cam day
    return uu_tien[0] or uu_tien[1]


class Doc(threading.Thread):
    daemon = True

    def __init__(self, cong, baud=115200):
        super().__init__()
        self.s = serial.Serial(cong, baud, timeout=1)
        self.cong = cong
        self.khoa = threading.Lock()
        self.dung = False
        self.trang_thai = [None] * SO_TIA
        self.su_co = [False] * SO_TIA
        self.nhat_ky = deque(maxlen=40)
        self.nhip_cuoi = 0.0
        self.ms_esp = 0
        self.trong_luot = False
        self.luot_bat_dau_ms = 0
        self.tung_cat = [False] * SO_TIA
        self.luc_thong_het = None
        self.luot_hong = False

    def ghi_nk(self, chu):
        self.nhat_ky.append((time.time(), chu))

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
                with self.khoa:
                    self.ghi_nk("MAT CONG - kiem tra cap USB")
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
                            self.su_co[i] = False
                            if not self.trong_luot:
                                self.trong_luot = True
                                self.luot_bat_dau_ms = ms
                                self.tung_cat = [False] * SO_TIA
                                self.luot_hong = False
                            self.tung_cat[i] = True
                            self.luc_thong_het = None
                        elif self.trong_luot and not any(
                                t for t in self.trang_thai if t):
                            self.luc_thong_het = time.time()
                        self.ghi_nk("  tia %3d cm   %s"
                                    % (moc, "CAT" if cat else "thong lai"))
                elif ph[0] == "L" and len(ph) >= 3:
                    moc = int(ph[2])
                    i = MOC.index(moc) if moc in MOC else 0
                    with self.khoa:
                        self.su_co[i] = True
                        if self.trong_luot:
                            self.luot_hong = True
                        self.ghi_nk("  tia %3d cm   SU CO - bi cat qua lau" % moc)
            except (ValueError, IndexError):
                continue

    def chot_luot(self):
        """Dong luot khi ca ba tia da thong du lau. Tra ve mo ta luot, hoac None."""
        with self.khoa:
            if not self.trong_luot or self.luc_thong_het is None:
                return None
            if time.time() - self.luc_thong_het < DONG_LUOT_SAU:
                return None
            dai_ms = self.ms_esp - self.luot_bat_dau_ms
            tc = list(self.tung_cat)
            self.trong_luot = False
            self.luc_thong_het = None

            if self.luot_hong or dai_ms < LUOT_TOI_THIEU_MS:
                ly_do = "su co" if self.luot_hong else "qua ngan"
                self.ghi_nk("  BO LUOT (%s)" % ly_do)
                return {"loai": "bo_luot", "bac": None, "dai_ms": dai_ms,
                        "tung_cat": tc, "ms_esp": self.ms_esp, "ghi_chu": ly_do}

            # Luat: xet tia CAO NHAT tung bi cat trong CA LUOT, khong phai
            # trang thai tai mot khoanh khac - luc di qua, cac tia khong bao
            # gio bi cat dung cung mot thoi diem.
            bac = "130k" if tc[2] else ("90k" if tc[1] else "mien_phi")
            self.ghi_nk("  nguoi: %s (%d ms)" % (TEN_BAC[bac], dai_ms))
            return {"loai": "luot", "bac": bac, "dai_ms": dai_ms,
                    "tung_cat": tc, "ms_esp": self.ms_esp, "ghi_chu": ""}

    def chup(self):
        with self.khoa:
            return (list(self.trang_thai), list(self.su_co), list(self.nhat_ky),
                    self.nhip_cuoi, self.ms_esp, self.trong_luot)

    def dong(self):
        self.dung = True
        time.sleep(0.2)
        try:
            self.s.close()
        except Exception:
            pass


# ---------------------------------------------------------------- quan ly nhom

class QuanLyNhom:
    """Gom cac luot thanh nhom, cho phep chot / huy / sua tay.

    Dien thoai va man hinh may tinh dung CHUNG doi tuong nay, nen hai ben luon
    thay cung mot so. Moi thay doi deu ghi ra CSV ngay.
    """

    def __init__(self, so, doc, thu_tuc_moi=0):
        self.so = so
        self.doc = doc
        self.thu_tuc_moi = max(0, int(thu_tuc_moi))
        self.khoa = threading.Lock()
        self.hom_nay = doc_lai_hom_nay()
        self.id_tiep = self.hom_nay["id_lon_nhat"] + 1
        self.nhom = None
        self.chot_cuoi = None
        # Cac nhom da chot, moi nhat dung dau - de nguoi thu ngan nhin lai
        # vai nhom vua roi ma doi chieu.
        self.lich_su = deque(self.hom_nay["lich_su"], maxlen=20)

    # ---- noi bo, goi khi DA giu khoa ----
    def _mo_nhom(self):
        if self.nhom is None:
            dem = {b: 0 for b in MUC}
            dem[THU_TUC] = self.thu_tuc_moi      # 0 = phai tu tich
            self.nhom = {"id": self.id_tiep, "mo_luc": time.time(),
                         "dem": dem, "luot_cuoi": time.time()}
            self.id_tiep += 1
        return self.nhom

    @staticmethod
    def _tong(dem):
        return sum(dem.values()), sum(dem[b] * GIA[b] for b in MUC)

    def _ghi_nhom(self, loai, nhom, dem, dau=1, ghi_chu=""):
        nguoi, tien = self._tong(dem)
        self.so.ghi(loai, nhom=nhom,
                    tong_nguoi=dau * nguoi, tong_tien=dau * tien,
                    ghi_chu=ghi_chu,
                    **{rong_cot(b): dau * dem[b] for b in MUC})
        return nguoi, tien

    # ---- goi tu vong lap chinh khi mot luot vua xong ----
    def them_luot(self, sk):
        with self.khoa:
            n = self._mo_nhom() if sk["loai"] == "luot" else self.nhom
            tc = sk["tung_cat"]
            self.so.ghi(sk["loai"], nhom=n["id"] if n else 0,
                        bac=sk["bac"] or "", dai_ms=sk["dai_ms"],
                        cat_70=int(tc[0]), cat_100=int(tc[1]), cat_120=int(tc[2]),
                        ms_esp=sk["ms_esp"], ghi_chu=sk["ghi_chu"],
                        **({rong_cot(sk["bac"]): 1, "tong_nguoi": 1,
                            "tong_tien": GIA[sk["bac"]]}
                           if sk["loai"] == "luot" else {}))
            if sk["loai"] == "luot":
                n["dem"][sk["bac"]] += 1
                n["luot_cuoi"] = time.time()

    # ---- lenh tu dien thoai / man hinh ----
    def thuc_hien(self, lenh, bac=None, gia=None):
        with self.khoa:
            if lenh == "doi_gia":
                return self._doi_gia(gia)
            if lenh == "chot":
                return self._chot()
            if lenh == "huy":
                return self._huy()
            if lenh == "hoan_chot":
                return self._hoan()
            if lenh == "tich_thu_tuc":
                return self._tich_thu_tuc()
            if lenh in ("them_mot", "bo_mot"):
                if bac not in GIA:
                    return {"ok": False, "ly_do": "khong ro bac ve"}
                return self._sua(bac, 1 if lenh == "them_mot" else -1)
            return {"ok": False, "ly_do": "khong hieu lenh"}

    def _chot(self):
        n = self.nhom
        if n is None or sum(n["dem"].values()) == 0:
            return {"ok": False, "ly_do": "chua co ai trong nhom"}
        dem = dict(n["dem"])
        nguoi, tien = self._ghi_nhom("chot", n["id"], dem)
        self.hom_nay["so_nhom"] += 1
        self.hom_nay["tong_nguoi"] += nguoi
        self.hom_nay["tong_tien"] += tien
        for b in MUC:
            self.hom_nay["dem"][b] += dem[b]
        self.chot_cuoi = {"id": n["id"], "dem": dem, "tong_nguoi": nguoi,
                          "tong_tien": tien, "luc": time.time()}
        self.lich_su.appendleft({"id": n["id"],
                                 "gio": datetime.now().strftime("%H:%M"),
                                 "tong_nguoi": nguoi, "tong_tien": tien,
                                 "dem": dem})
        self.nhom = None
        self.doc.ghi_nk("  CHOT nhom #%d: %d nguoi, %s"
                        % (n["id"], nguoi, tien_chu(tien)))
        return {"ok": True, "ly_do": "da chot %s" % tien_chu(tien)}

    def _huy(self):
        n = self.nhom
        if n is None:
            return {"ok": False, "ly_do": "khong co nhom nao dang mo"}
        dem = dict(n["dem"])
        nguoi, _ = self._ghi_nhom("huy_nhom", n["id"], dem,
                                  ghi_chu="nguoi dung huy")
        self.hom_nay["da_huy"] += nguoi
        self.nhom = None
        self.chot_cuoi = None
        self.doc.ghi_nk("  HUY nhom #%d (%d nguoi)" % (n["id"], nguoi))
        return {"ok": True, "ly_do": "da huy nhom #%d" % n["id"]}

    def _hoan(self):
        c = self.chot_cuoi
        if c is None:
            return {"ok": False, "ly_do": "khong co lan chot nao de hoan"}
        if time.time() - c["luc"] > HOAN_TRONG:
            self.chot_cuoi = None
            return {"ok": False, "ly_do": "da qua han hoan lai"}
        self._ghi_nhom("hoan_chot", c["id"], c["dem"], dau=-1,
                       ghi_chu="hoan lai lan chot")
        self.hom_nay["so_nhom"] -= 1
        self.hom_nay["tong_nguoi"] -= c["tong_nguoi"]
        self.hom_nay["tong_tien"] -= c["tong_tien"]
        for b in MUC:
            self.hom_nay["dem"][b] -= c["dem"][b]
        for i, x in enumerate(self.lich_su):
            if x["id"] == c["id"]:
                del self.lich_su[i]
                break
        # Chua co nhom moi thi mo lai chinh nhom vua chot de sua roi chot lai.
        mo_lai = self.nhom is None
        if mo_lai:
            self.nhom = {"id": c["id"], "mo_luc": time.time(),
                         "dem": dict(c["dem"]), "luot_cuoi": time.time()}
        self.chot_cuoi = None
        self.doc.ghi_nk("  HOAN LAI nhom #%d (%s)"
                        % (c["id"], tien_chu(c["tong_tien"])))
        return {"ok": True,
                "ly_do": "da hoan, nhom #%d mo lai" % c["id"] if mo_lai
                         else "da hoan lai tien"}

    def _sua(self, muc, dau):
        if dau == 0:
            return {"ok": True, "ly_do": ""}
        if dau < 0 and (self.nhom is None or self.nhom["dem"][muc] + dau < 0):
            return {"ok": False, "ly_do": "%s dang la %d"
                    % (TEN_BAC[muc],
                       self.nhom["dem"][muc] if self.nhom else 0)}
        n = self._mo_nhom()
        n["dem"][muc] += dau
        n["luot_cuoi"] = time.time()
        self.so.ghi("them_tay" if dau > 0 else "bo_tay", nhom=n["id"], bac=muc,
                    tong_nguoi=dau, tong_tien=dau * GIA[muc],
                    ghi_chu="sua tay", **{rong_cot(muc): dau})
        self.doc.ghi_nk("  sua tay: %+d %s" % (dau, TEN_BAC[muc]))
        return {"ok": True, "ly_do": ""}

    def _doi_gia(self, gia):
        """Doi gia ve dang ap dung.

        Khong dung toi cac nhom DA CHOT: so tien cua chung da nam trong file
        CSV theo gia luc ban, doi gia bay gio khong lam sai so cu. Nhung nhom
        DANG MO thi tinh lai theo gia moi.
        """
        if not isinstance(gia, dict):
            return {"ok": False, "ly_do": "thieu gia moi"}
        moi = {}
        for b in SUA_DUOC:
            if b not in gia:
                continue
            try:
                v = int(round(float(gia[b])))
            except (TypeError, ValueError):
                return {"ok": False, "ly_do": "gia %s khong phai so" % TEN_BAC[b]}
            if not 0 <= v <= GIA_TOI_DA:
                return {"ok": False, "ly_do": "gia %s ngoai khoang cho phep"
                        % TEN_BAC[b]}
            moi[b] = v
        if not moi:
            return {"ok": False, "ly_do": "khong co gia nao de doi"}

        cu = {b: GIA[b] for b in SUA_DUOC}
        if all(moi.get(b, cu[b]) == cu[b] for b in SUA_DUOC):
            return {"ok": True, "ly_do": "gia khong doi"}
        _ap_gia(moi)
        try:
            luu_gia()
        except OSError as e:
            _ap_gia(cu)
            return {"ok": False, "ly_do": "khong ghi duoc file gia: %s" % e}

        doi = "  ".join("%s %s->%s" % (TEN_BAC[b], tien_chu(cu[b]),
                                       tien_chu(GIA[b]))
                        for b in SUA_DUOC if GIA[b] != cu[b])
        # Cac cot so giu nguyen 0: dong nay khong phai nguoi, chi la ghi chu
        # lai moc doi gia de sau nay con doi chieu doanh thu truoc/sau.
        self.so.ghi("doi_gia", nhom=self.nhom["id"] if self.nhom else 0,
                    ghi_chu=doi)
        self.doc.ghi_nk("  DOI GIA: %s" % doi)
        return {"ok": True, "ly_do": "da doi gia"}

    def _tich_thu_tuc(self):
        """Dau tich: dang 0 thi bat len, dang co thi bo het ve 0."""
        dang_co = self.nhom["dem"][THU_TUC] if self.nhom else 0
        if dang_co > 0:
            return self._sua(THU_TUC, -dang_co)
        return self._sua(THU_TUC, max(1, self.thu_tuc_moi))

    # ---- tu dong chot khi vang nguoi qua lau ----
    def tu_chot(self, sau_giay):
        if sau_giay <= 0:
            return
        with self.khoa:
            n = self.nhom
            if (n is None or sum(n["dem"].values()) == 0
                    or time.time() - n["luot_cuoi"] < sau_giay):
                return
            self._chot()

    # ---- cho dien thoai va man hinh doc ----
    def trang_thai(self):
        tt, su_co, _, nhip, _, dang_luot = self.doc.chup()
        gio = time.time()
        with self.khoa:
            n = self.nhom
            dem = dict(n["dem"]) if n else {b: 0 for b in MUC}
            nguoi, tien = self._tong(dem)
            c = self.chot_cuoi
            con_hoan = max(0.0, HOAN_TRONG - (gio - c["luc"])) if c else 0.0
            # Nhom dang hien o khung "hoan lai" thi khong ke lai o danh sach duoi
            ls = list(self.lich_su)
            gan_day = ls[1:4] if con_hoan > 0 else ls[:3]
            return {
                "ket_noi": {"tre": (gio - nhip) if nhip else 999.0,
                            "tot": bool(nhip) and gio - nhip <= 2.0},
                "tia": [{"moc": MOC[i], "cat": bool(tt[i]),
                         "su_co": su_co[i]} for i in range(SO_TIA)],
                "dang_luot": dang_luot,
                "nhom": {"mo": n is not None, "id": n["id"] if n else 0,
                         "dem": dem, "tong_nguoi": nguoi, "tong_tien": tien,
                         "yen_giay": (gio - n["luot_cuoi"]) if n else 0.0},
                "chot_cuoi": ({"id": c["id"], "tong_nguoi": c["tong_nguoi"],
                               "tong_tien": c["tong_tien"],
                               "con_hoan_duoc": con_hoan}
                              if c else None),
                "gan_day": gan_day,
                "gia": {b: GIA[b] for b in MUC},
                "hom_nay": {"so_nhom": self.hom_nay["so_nhom"],
                            "tong_nguoi": self.hom_nay["tong_nguoi"],
                            "tong_tien": self.hom_nay["tong_tien"],
                            "da_huy": self.hom_nay["da_huy"],
                            "dem": dict(self.hom_nay["dem"])},
            }

    def doi_ngay(self):
        """Qua nua dem: tong cua ngay bat dau lai tu 0."""
        with self.khoa:
            self.hom_nay = {"so_nhom": 0, "tong_nguoi": 0, "tong_tien": 0,
                            "da_huy": 0, "dem": {b: 0 for b in MUC},
                            "id_lon_nhat": 0, "lich_su": []}
            self.lich_su.clear()
            self.chot_cuoi = None
            self.id_tiep = 1


# ---------------------------------------------------------------- nut bam

class Nut:
    def __init__(self, x, y, w, h, chu):
        self.o = (x, y, x + w, y + h)
        self.chu = chu

    def trong(self, x, y):
        a, b, c, d = self.o
        return a <= x <= c and b <= y <= d

    def ve(self, k, mau, chu=None, co=0.55):
        a, b, c, d = self.o
        cv2.rectangle(k, (a, b), (c, d), mau, 2)
        t = chu or self.chu
        (tw, th), _ = cv2.getTextSize(t, FONT, co, 2)
        cv2.putText(k, t, (a + (c - a - tw) // 2, b + (d - b + th) // 2),
                    FONT, co, mau, 2)


NUT_CHOT = Nut(30, H - 78, 280, 50, "CHOT NHOM  (c)")
NUT_HUY = Nut(326, H - 78, 190, 50, "HUY NHOM  (h)")
NUT_HOAN = Nut(532, H - 78, 190, 50, "HOAN LAI  (z)")
NUT_THOAT = Nut(738, H - 78, 120, 50, "THOAT")
NUT_TICH = Nut(964, 300, 356, 56, "")      # dau tich nguoi lam thu tuc
chuot = {"bam": None}


def khi_chuot(su_kien, x, y, co, _):
    if su_kien == cv2.EVENT_LBUTTONDOWN:
        chuot["bam"] = (x, y)


def anh_qr(chu, canh=132):
    """Ve ma QR thanh anh - de dien thoai quet, khong phai go dia chi bang tay."""
    try:
        import qrcode
    except ImportError:
        return None
    q = qrcode.QRCode(box_size=1, border=1,
                      error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(chu)
    m = np.array(q.get_matrix(), dtype=np.uint8)
    a = np.where(m, 0, 255).astype(np.uint8)
    a = cv2.resize(a, (canh, canh), interpolation=cv2.INTER_NEAREST)
    return cv2.cvtColor(a, cv2.COLOR_GRAY2BGR)


# ---------------------------------------------------------------- ve man hinh

def ve(ql, d, moc_tg, dia_chi, qr, nhan, tu_chot_sau):
    tt, su_co, nk, nhip, ms, dang_luot = d.chup()
    s = ql.trang_thai()
    k = np.full((H, W, 3), NEN, np.uint8)
    gio = time.time()

    # ---- ba o trang thai tia ----
    for i in range(SO_TIA):
        x0, x1 = 30 + i * 300, 30 + i * 300 + 270
        if su_co[i]:
            mau, chu = DO, "SU CO"
        elif tt[i] is None:
            mau, chu = XAM, "?"
        elif tt[i]:
            mau, chu = VANG, "CAT"
        else:
            mau, chu = XANH, "THONG"
        cv2.rectangle(k, (x0, 26), (x1, 136), mau, 2)
        cv2.putText(k, "TIA %d cm" % MOC[i], (x0 + 16, 58), FONT, 0.62, TRANG, 2)
        cv2.putText(k, "GPIO %d" % GPIO[i], (x1 - 84, 58), FONT, 0.42, XAM, 1)
        cv2.putText(k, chu, (x0 + 16, 115), FONT, 1.15, mau, 3)

    # ---- trang thai chung ----
    if dang_luot:
        cv2.putText(k, "DANG CO NGUOI DI QUA", (30, 176), FONT, 0.7, VANG, 2)
    elif s["nhom"]["mo"]:
        cv2.putText(k, "nhom #%d yen %.0f giay - co the chot"
                    % (s["nhom"]["id"], s["nhom"]["yen_giay"]),
                    (30, 176), FONT, 0.62, XANH, 2)
    else:
        cv2.putText(k, "cho nguoi di qua de mo nhom moi", (30, 176),
                    FONT, 0.58, MO, 1)

    tre = gio - nhip if nhip else 999
    if nhip == 0:
        ch_n, m_n = "CHUA NHAN DUOC NHIP TIM - ESP32 chua chay?", DO
    elif tre > 2.0:
        ch_n, m_n = "MAT KET NOI %.0f giay" % tre, DO
    else:
        ch_n, m_n = "ket noi tot (nhip tim %.1fs truoc)" % tre, XANH
    cv2.putText(k, ch_n, (30, 212), FONT, 0.58, m_n, 2)
    cv2.putText(k, "%s  |  ESP32 chay %.0f phut  |  %s" % (
        d.cong, ms / 60000.0,
        ("tu dong chot sau %ds khong ai di qua" % tu_chot_sau) if tu_chot_sau
        else "chot bang tay"), (30, 238), FONT, 0.46, XAM, 1)
    cv2.putText(k, "ghi vao %s" % os.path.abspath(ql.so.duong), (30, 262),
                FONT, 0.44, XANH, 1)

    # ---- nhat ky ----
    cv2.putText(k, "--- NHAT KY ---", (30, 300), FONT, 0.5, TRANG, 1)
    y = 324
    if not nk:
        cv2.putText(k, "chua co su kien nao", (42, y), FONT, 0.48, MO, 1)
    for t, chu_nk in list(nk)[-12:]:
        mau_nk = TRANG if gio - t < 1.5 else XAM
        if "SU CO" in chu_nk or "MAT CONG" in chu_nk:
            mau_nk = DO
        elif "CHOT" in chu_nk or "HUY" in chu_nk or "HOAN" in chu_nk:
            mau_nk = XANH if gio - t < 2.5 else XAM
        cv2.putText(k, "%s %s" % (datetime.fromtimestamp(t).strftime("%H:%M:%S"),
                                  chu_nk), (42, y), FONT, 0.44, mau_nk, 1)
        y += 18

    # ---- ma QR cho dien thoai ----
    qy = 566
    if qr is not None:
        k[qy:qy + qr.shape[0], 30:30 + qr.shape[1]] = qr
    tx = 30 + (qr.shape[1] + 18 if qr is not None else 0)
    cv2.putText(k, "DIEN THOAI: quet ma nay", (tx, qy + 24), FONT, 0.52, TRANG, 2)
    cv2.putText(k, dia_chi, (tx, qy + 52), FONT, 0.42, XANH, 1)
    for i, c in enumerate(["Dien thoai phai cung mang Wi-Fi voi may tinh.",
                           "Khong can internet, khong can cai app.",
                           "Luu ky trang web mot lan la dung mai."]):
        cv2.putText(k, c, (tx, qy + 78 + i * 18), FONT, 0.4, MO, 1)

    # ---- bang phai: nhom dang mo ----
    bx = 950
    cv2.rectangle(k, (bx, 26), (W - 20, H - 96), VIEN, 1)
    n = s["nhom"]
    cv2.putText(k, "NHOM DANG DEM %s" % ("#%d" % n["id"] if n["mo"] else ""),
                (bx + 18, 56), FONT, 0.58, TRANG, 2)
    cv2.putText(k, tien_chu(n["tong_tien"]), (bx + 18, 112), FONT, 1.3,
                TRANG if n["tong_nguoi"] else MO, 3)
    cv2.putText(k, "%d nguoi" % n["tong_nguoi"] if n["tong_nguoi"]
                else "chua co ai di qua", (bx + 18, 140), FONT, 0.5, XAM, 1)

    y = 186
    for b in BAC:
        cv2.rectangle(k, (bx + 18, y - 22), (bx + 30, y - 8), MAU_BAC[b], -1)
        cv2.putText(k, TEN_BAC[b], (bx + 40, y - 10), FONT, 0.48, TRANG, 1)
        cv2.putText(k, gia_chu(b), (bx + 40, y + 8), FONT, 0.4, MO, 1)
        cv2.putText(k, "%d" % n["dem"][b], (W - 72, y), FONT, 0.85, MAU_BAC[b], 2)
        y += 44

    # ---- nguoi lam thu tuc: khong qua cong nen phai tich tay ----
    cv2.line(k, (bx + 18, 300), (W - 40, 300), VIEN, 1)
    co_tt = n["dem"][THU_TUC] > 0
    mau_tt = MAU_BAC[THU_TUC] if co_tt else MO
    cv2.rectangle(k, (bx + 18, 316), (bx + 42, 340), mau_tt, 2)
    if co_tt:
        cv2.line(k, (bx + 23, 329), (bx + 28, 335), mau_tt, 2)
        cv2.line(k, (bx + 28, 335), (bx + 37, 321), mau_tt, 2)
    cv2.putText(k, TEN_BAC[THU_TUC], (bx + 54, 328), FONT, 0.48,
                TRANG if co_tt else XAM, 1)
    cv2.putText(k, "nguoi lon, khong qua cong - %s   (t)" % gia_chu(THU_TUC),
                (bx + 54, 346), FONT, 0.38, MO, 1)
    cv2.putText(k, "%d" % n["dem"][THU_TUC], (W - 72, 338), FONT, 0.85,
                mau_tt, 2)

    # ---- lan chot vua xong ----
    c = s["chot_cuoi"]
    y = 396
    if c and c["con_hoan_duoc"] > 0:
        cv2.rectangle(k, (bx + 14, y - 24), (W - 34, y + 54), (60, 110, 70), 1)
        cv2.putText(k, "vua chot nhom #%d" % c["id"], (bx + 24, y),
                    FONT, 0.45, XAM, 1)
        cv2.putText(k, "%s  (%d nguoi)" % (tien_chu(c["tong_tien"]),
                                           c["tong_nguoi"]),
                    (bx + 24, y + 26), FONT, 0.6, XANH, 2)
        cv2.putText(k, "con hoan lai duoc %ds" % int(c["con_hoan_duoc"]),
                    (bx + 24, y + 48), FONT, 0.4, MO, 1)

    # ---- vai nhom da chot gan day ----
    cv2.putText(k, "CHOT GAN DAY", (bx + 18, 478), FONT, 0.46, XAM, 1)
    gd = s["gan_day"]
    if not gd:
        cv2.putText(k, "chua co nhom nao", (bx + 18, 504), FONT, 0.42, MO, 1)
    for i, g in enumerate(gd):
        yy = 504 + i * 24
        cv2.putText(k, "#%d" % g["id"], (bx + 18, yy), FONT, 0.44, XAM, 1)
        cv2.putText(k, g["gio"], (bx + 60, yy), FONT, 0.44, MO, 1)
        cv2.putText(k, "%d ng" % g["tong_nguoi"], (bx + 118, yy), FONT, 0.44,
                    XAM, 1)
        cv2.putText(k, tien_chu(g["tong_tien"]), (W - 150, yy), FONT, 0.48,
                    TRANG, 1)

    # ---- hom nay ----
    y = 596
    cv2.line(k, (bx + 18, y - 26), (W - 40, y - 26), VIEN, 1)
    cv2.putText(k, "HOM NAY (da chot)", (bx + 18, y), FONT, 0.55, TRANG, 2)
    hn = s["hom_nay"]
    cv2.putText(k, tien_chu(hn["tong_tien"]), (bx + 18, y + 46), FONT, 1.0,
                XANH, 2)
    cv2.putText(k, "%d nhom  |  %d nguoi  |  da huy %d nguoi"
                % (hn["so_nhom"], hn["tong_nguoi"], hn["da_huy"]),
                (bx + 18, y + 70), FONT, 0.44, XAM, 1)
    yy = y + 96
    for b in MUC:
        cv2.putText(k, "%s: %d" % (TEN_BAC[b], hn["dem"][b]), (bx + 18, yy),
                    FONT, 0.44, MAU_BAC[b], 1)
        yy += 19

    # ---- nut ----
    NUT_CHOT.ve(k, XANH if n["tong_nguoi"] else MO,
                "CHOT %s  (c)" % tien_chu(n["tong_tien"]) if n["tong_nguoi"]
                else "CHOT NHOM  (c)")
    cho_huy = nhan.get("cho_huy") and gio - nhan["cho_huy"] < 4.0
    NUT_HUY.ve(k, DO if cho_huy else (XAM if n["mo"] else MO),
               "BAM LAN NUA" if cho_huy else "HUY NHOM  (h)")
    NUT_HOAN.ve(k, XANH if (c and c["con_hoan_duoc"] > 0) else MO)
    NUT_THOAT.ve(k, XAM)
    if nhan.get("chu") and gio - nhan.get("luc", 0) < 3.0:
        cv2.putText(k, nhan["chu"], (30, H - 14), FONT, 0.5,
                    nhan.get("mau", XAM), 1)
    else:
        cv2.putText(k, "c chot  |  h huy  |  z hoan lai  |  t nguoi lam thu tuc"
                    "  |  q thoat", (30, H - 14), FONT, 0.46, MO, 1)
    return k


# ---------------------------------------------------------------- chuong trinh

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--cong-web", type=int, default=8080,
                    help="cong cho dien thoai (mac dinh 8080)")
    ap.add_argument("--thu-tuc", type=int, default=0,
                    help="moi nhom moi tu dong tinh san bao nhieu nguoi lam"
                         " thu tuc. 0 = khong, phai tu tich (mac dinh)")
    ap.add_argument("--tu-chot-sau", type=float, default=0.0,
                    help="tu dong chot sau bao nhieu giay khong ai di qua."
                         " 0 = chi chot bang tay (mac dinh)")
    a = ap.parse_args()

    cong = a.port or tim_cong()
    if not cong:
        print("Khong tim thay cong nao. Cac cong dang co:")
        for p in list_ports.comports():
            print("   %s  -  %s" % (p.device, p.description))
        sys.exit(1)
    try:
        d = Doc(cong, a.baud)
    except serial.SerialException as e:
        sys.exit("Khong mo duoc %s: %s  (chuong trinh khac dang giu cong?)"
                 % (cong, e))

    nap_gia()
    so = SoGhi()
    ql = QuanLyNhom(so, d, a.thu_tuc)
    so.ghi("khoi_dong", ghi_chu="cong %s" % cong)
    d.start()

    goc = os.path.dirname(os.path.abspath(__file__))
    try:
        mc = dien_thoai.MayChu(ql, a.cong_web, goc)
        mc.chay()
        dia_chi = mc.dia_chi
    except OSError as e:
        mc, dia_chi = None, "KHONG MO DUOC MAY CHU WEB: %s" % e
        print(dia_chi)
    qr = anh_qr(dia_chi) if mc else None

    print("Dang doc %s" % cong)
    print("Ghi du lieu vao %s" % os.path.abspath(so.duong))
    if mc:
        print("Dien thoai mo: %s" % dia_chi)

    win = "Theo doi cong - q thoat"
    cv2.namedWindow(win)
    cv2.setMouseCallback(win, khi_chuot)
    moc = time.time()
    nhan = {}
    ngay = so.ngay

    def lam(lenh, bac=None):
        r = ql.thuc_hien(lenh, bac)
        nhan["chu"] = r.get("ly_do") or ""
        nhan["mau"] = XANH if r.get("ok") else DO
        nhan["luc"] = time.time()

    try:
        while True:
            sk = d.chot_luot()
            if sk:
                ql.them_luot(sk)
            ql.tu_chot(a.tu_chot_sau)
            if so.ngay != ngay:          # qua nua dem, file va tong sang ngay moi
                ql.doi_ngay()
                ngay = so.ngay

            cv2.imshow(win, ve(ql, d, moc, dia_chi, qr, nhan, a.tu_chot_sau))

            # cua so bi dong bang nut X -> thoat dang hoang, khong de OpenCV sap
            try:
                if cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) < 1:
                    break
            except cv2.error:
                break

            kk = cv2.waitKey(50) & 0xFF
            bam = chuot["bam"]
            chuot["bam"] = None

            if kk == ord("q") or (bam and NUT_THOAT.trong(*bam)):
                break
            if kk == ord("c") or (bam and NUT_CHOT.trong(*bam)):
                lam("chot")
            elif kk == ord("t") or (bam and NUT_TICH.trong(*bam)):
                lam("tich_thu_tuc")
            elif kk == ord("z") or (bam and NUT_HOAN.trong(*bam)):
                lam("hoan_chot")
            elif kk == ord("h") or (bam and NUT_HUY.trong(*bam)):
                # Huy mat tien nen phai bam hai lan trong 4 giay.
                if nhan.get("cho_huy") and time.time() - nhan["cho_huy"] < 4.0:
                    nhan["cho_huy"] = 0
                    lam("huy")
                else:
                    nhan["cho_huy"] = time.time()
    except KeyboardInterrupt:
        pass
    finally:
        if mc:
            mc.dong()
        d.dong()
        so.ghi("tat", ghi_chu="dong chuong trinh")
        so.dong()
        cv2.destroyAllWindows()
    print("Da luu vao %s" % os.path.abspath(duong_log()))


if __name__ == "__main__":
    main()
