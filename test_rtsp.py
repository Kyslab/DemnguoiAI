"""
Thu cac dinh dang duong dan RTSP pho bien, tim cai nao chay duoc.

    python test_rtsp.py --ip 192.168.1.108 --pass MA_XAC_THUC

MA_XAC_THUC (safety code) in o nhan duoi than camera Imou.
"""
import argparse, os, time
import cv2

MAU = [
    ("Dahua/Imou luong chinh", "rtsp://{u}:{p}@{ip}:554/cam/realmonitor?channel=1&subtype=0"),
    ("Dahua/Imou + Onvif",     "rtsp://{u}:{p}@{ip}:554/cam/realmonitor?channel=1&subtype=0&unicast=true&proto=Onvif"),
    ("Imou h264 main",         "rtsp://{u}:{p}@{ip}:554/h264/ch1/main/av_stream"),
    ("Hikvision",              "rtsp://{u}:{p}@{ip}:554/Streaming/Channels/101"),
    ("Duong dan goc",          "rtsp://{u}:{p}@{ip}:554/"),
]


def thu(url, giay=6.0):
    os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|stimeout;4000000"
    c = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
    if not c.isOpened():
        c.release()
        return None
    t0 = time.time()
    f = None
    while time.time() - t0 < 3 and f is None:
        ok, f = c.read()
        if not ok:
            f = None
    if f is None:
        c.release()
        return None
    n, t = 0, time.time()
    while time.time() - t < giay / 2:
        ok, _ = c.read()
        n += ok
    fps = n / (time.time() - t)
    kq = (f.shape[1], f.shape[0], fps)
    c.release()
    return kq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ip", required=True)
    ap.add_argument("--user", default="admin")
    ap.add_argument("--pass", dest="mk", required=True, help="Ma xac thuc duoi than camera")
    a = ap.parse_args()

    chay = []
    for ten, mau in MAU:
        url = mau.format(u=a.user, p=a.mk, ip=a.ip)
        print("Thu %-24s ..." % ten, end=" ", flush=True)
        r = thu(url)
        if r:
            print("OK  %dx%d  %.1f FPS" % r)
            chay.append((r[0] * r[1], url, r))
        else:
            print("khong duoc")

    if not chay:
        print("\nKhong duong dan nao chay. Kiem tra lai:")
        print("  - Ma xac thuc (safety code) in duoi than camera, khong phai mat khau app")
        print("  - Da bat RTSP trong app Imou Life (Cai dat thiet bi)")
        print("  - May tinh va camera cung mot mang")
        return

    chay.sort(reverse=True)
    _, url, r = chay[0]
    print("\nDUNG DUONG DAN NAY (do phan giai cao nhat: %dx%d, %.1f FPS):" % r)
    print("  %s\n" % url)
    print("Hieu chinh:")
    print('  python calibrate.py --source "%s" --ref-cm 120' % url)
    print("Chay dem:")
    print('  python count_height.py --source "%s"' % url)


if __name__ == "__main__":
    main()
