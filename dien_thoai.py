"""
May chu web nho cho dien thoai dieu khien - chay ben trong theo_doi.py.

Dien thoai va may tinh phai o cung mang Wi-Fi. Khong dung internet, khong can
cai app: mo trinh duyet, quet ma QR tren man hinh may tinh la vao.

Bao mat: moi yeu cau phai kem dung khoa (tham so ?k=...) nam trong ma QR. Nguoi
khac trong mang Wi-Fi khong co khoa thi khong bam duoc gi. Khoa luu o file
khoa_dien_thoai.txt va khong doi sau khi khoi dong lai, nen luu ky trang web
tren dien thoai mot lan la dung mai.
"""
import json
import os
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

TEP_KHOA = "khoa_dien_thoai.txt"
TEP_TRANG = "trang_dien_thoai.html"


def lay_khoa():
    """Doc khoa cu, chua co thi tao moi. Giu nguyen qua cac lan chay."""
    if os.path.exists(TEP_KHOA):
        k = open(TEP_KHOA, encoding="ascii", errors="ignore").read().strip()
        if k:
            return k
    k = secrets.token_urlsafe(9)
    with open(TEP_KHOA, "w", encoding="ascii") as f:
        f.write(k + "\n")
    return k


def ip_mang_lan():
    """Dia chi IP ma dien thoai can go. Khong thuc su gui goi nao."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class _Tay(BaseHTTPRequestHandler):
    quan_ly = None
    khoa = None
    goc = "."

    # Khong in moi yeu cau ra console - dien thoai hoi lien tuc, se loan het.
    def log_message(self, *a):
        pass

    # ---- tien ich ----
    def _dung_khoa(self, q):
        # compare_digest: so sanh khong de lo do dai khoa qua thoi gian phan hoi
        g = (q.get("k") or [""])[0]
        return secrets.compare_digest(g, self.khoa)

    def _tra_json(self, du_lieu, ma=200):
        b = json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")
        self.send_response(ma)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(b)
        except OSError:
            pass

    def _tra_chu(self, chu, ma=200, kieu="text/plain; charset=utf-8"):
        b = chu.encode("utf-8")
        self.send_response(ma)
        self.send_header("Content-Type", kieu)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(b)
        except OSError:
            pass

    # ---- duong dan ----
    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)

        if u.path in ("/", "/index.html"):
            if not self._dung_khoa(q):
                self._tra_chu("Thieu hoac sai khoa. Hay quet lai ma QR tren"
                              " man hinh may tinh.", 403)
                return
            d = os.path.join(self.goc, TEP_TRANG)
            try:
                # doc moi lan -> sua file HTML roi tai lai trang la thay ngay
                with open(d, encoding="utf-8") as f:
                    self._tra_chu(f.read(), 200, "text/html; charset=utf-8")
            except OSError as e:
                self._tra_chu("Khong doc duoc %s: %s" % (d, e), 500)
            return

        if u.path == "/trang_thai":
            if not self._dung_khoa(q):
                self._tra_json({"loi": "sai khoa"}, 403)
                return
            self._tra_json(self.quan_ly.trang_thai())
            return

        self._tra_chu("khong co trang nay", 404)

    def do_POST(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path != "/lenh":
            self._tra_chu("khong co trang nay", 404)
            return
        if not self._dung_khoa(q):
            self._tra_json({"loi": "sai khoa"}, 403)
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            than = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, OSError):
            self._tra_json({"loi": "noi dung khong doc duoc"}, 400)
            return
        if not isinstance(than, dict):
            self._tra_json({"loi": "noi dung khong doc duoc"}, 400)
            return

        lenh = str(than.get("lenh") or "")
        bac = than.get("bac")
        bac = str(bac) if bac is not None else None
        ket = self.quan_ly.thuc_hien(lenh, bac, than.get("gia"))
        ket["trang_thai"] = self.quan_ly.trang_thai()
        self._tra_json(ket)


class MayChu:
    def __init__(self, quan_ly, cong=8080, goc="."):
        self.khoa = lay_khoa()
        self.ip = ip_mang_lan()
        self.cong = cong
        tay = type("Tay", (_Tay,),
                   {"quan_ly": quan_ly, "khoa": self.khoa, "goc": goc})
        # 0.0.0.0: nghe tren moi card mang de dien thoai trong Wi-Fi goi duoc
        self.sv = ThreadingHTTPServer(("0.0.0.0", cong), tay)
        self.sv.daemon_threads = True
        self.luong = threading.Thread(target=self.sv.serve_forever, daemon=True)

    @property
    def dia_chi(self):
        return "http://%s:%d/?k=%s" % (self.ip, self.cong, self.khoa)

    def chay(self):
        self.luong.start()

    def dong(self):
        try:
            self.sv.shutdown()
            self.sv.server_close()
        except Exception:
            pass
