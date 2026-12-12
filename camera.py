"""Doc webcam tren luong rieng - giao dien khong phai cho cam, het giat."""
import os
import threading
import time

import cv2


def ten_camera(idx):
    """Ten thiet bi ung voi --source <idx>, hoac None neu khong tra duoc."""
    try:
        from pygrabber.dshow_graph import FilterGraph
        ds = FilterGraph().get_input_devices()
        return ds[idx].strip() if 0 <= idx < len(ds) else None
    except Exception:
        return None


def liet_ke_camera():
    try:
        from pygrabber.dshow_graph import FilterGraph
        return [d.strip() for d in FilterGraph().get_input_devices()]
    except Exception:
        return []


class Camera:
    XOAY = {0: None, 90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180,
            270: cv2.ROTATE_90_COUNTERCLOCKWISE}

    def __init__(self, src=0, width=1280, height=720, fps=30, mjpg=True, exposure=None,
                 max_fail=60, rotate=0):
        self.max_fail = max_fail
        if rotate not in self.XOAY:
            raise ValueError("rotate chi nhan 0, 90, 180 hoac 270")
        self.rotate = rotate
        self._xoay = self.XOAY[rotate]
        self.src = int(src) if str(src).isdigit() else src
        self.la_rtsp = isinstance(self.src, str) and self.src.lower().startswith(("rtsp", "http"))
        if self.la_rtsp:
            # RTSP qua TCP: chong xe hinh / mat goi khi chay tren mang LAN dai
            os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS",
                                  "rtsp_transport;tcp|stimeout;5000000")
            backend = cv2.CAP_FFMPEG
        else:
            backend = cv2.CAP_DSHOW if isinstance(self.src, int) else cv2.CAP_ANY
        # nguon la FILE video: phai doc dung nhip FPS, khong doc vut het roi bo khung
        self.la_file = not self.la_rtsp and not isinstance(self.src, int)
        self.cap = cv2.VideoCapture(self.src, backend)
        self.name = ten_camera(self.src) if isinstance(self.src, int) else str(self.src)
        if not self.cap.isOpened():
            raise RuntimeError("Khong mo duoc nguon video: %s" % src)
        if self.la_rtsp:
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if isinstance(self.src, int):
            if mjpg:
                self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            self.cap.set(cv2.CAP_PROP_FPS, fps)
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if exposure is not None:
                self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
                self.cap.set(cv2.CAP_PROP_EXPOSURE, exposure)

        # webcam USB re thuong tra ve loi o vai lan doc dau - lam nong toi 3 giay
        frame, t_start = None, time.time()
        while time.time() - t_start < 3.0:
            ok, f = self.cap.read()
            if ok and f is not None:
                frame = self._quay(f)
                break
            time.sleep(0.05)
        if frame is None:
            self.cap.release()
            raise RuntimeError("Khong doc duoc khung hinh tu: %s (thu lai trong 3 giay)" % src)
        self.frame = frame
        self.seq = 0
        self.stopped = False
        self.n_fail = 0          # tong so khung loi (de chan doan)
        self.lock = threading.Lock()
        self.t = threading.Thread(target=self._loop, daemon=True)
        self.t.start()

    def _loop(self):
        lien_tiep = 0
        nhip = 1.0 / (self.cap.get(cv2.CAP_PROP_FPS) or 25) if self.la_file else 0.0
        ke_tiep = time.time()
        while not self.stopped:
            if nhip:
                cho = ke_tiep - time.time()
                if cho > 0:
                    time.sleep(cho)
                ke_tiep = max(ke_tiep + nhip, time.time())
            ok, f = self.cap.read()
            if not ok:
                # khung loi le te la binh thuong voi webcam USB re -
                # chi bo cuoc khi that bai lien tuc (cam bi rut ra / mat ket noi)
                self.n_fail += 1
                lien_tiep += 1
                if lien_tiep >= self.max_fail:
                    self.stopped = True
                    break
                time.sleep(0.01)
                continue
            lien_tiep = 0
            f = self._quay(f)
            with self.lock:
                self.frame = f
                self.seq += 1

    def _quay(self, f):
        return f if self._xoay is None else cv2.rotate(f, self._xoay)

    def read(self):
        """Tra ve (ok, frame) - luon la khung moi nhat, khong cho cam."""
        with self.lock:
            return (not self.stopped), self.frame.copy()

    def read_new(self, last_seq):
        """Tra ve (ok, frame, seq); frame la None neu chua co khung moi."""
        with self.lock:
            if self.seq == last_seq:
                return (not self.stopped), None, last_seq
            return (not self.stopped), self.frame.copy(), self.seq

    @property
    def size(self):
        w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return (h, w) if self.rotate in (90, 270) else (w, h)

    @property
    def fps(self):
        return self.cap.get(cv2.CAP_PROP_FPS) or 25

    def release(self):
        self.stopped = True
        self.t.join(timeout=1)
        self.cap.release()
