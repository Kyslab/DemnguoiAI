"""
Do tung camera dang cam: do phan giai that + FPS that + do on dinh.

    python bench_cam.py                 # quet index 0..3
    python bench_cam.py --source 0      # chi do 1 cam
"""
import argparse, statistics as st, time
import cv2


def do_cam(idx, req, secs=2.5):
    c = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
    if not c.isOpened():
        c.release()
        return None
    c.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    c.set(3, req[0]); c.set(4, req[1]); c.set(cv2.CAP_PROP_FPS, 30)
    ok = False
    for _ in range(12):
        ok, f = c.read()
    if not ok:
        c.release()
        return None
    ts = []
    t = time.time()
    while time.time() - t < secs:
        c.read(); ts.append(time.time())
    c.release()
    d = [(ts[i] - ts[i - 1]) * 1000 for i in range(1, len(ts))]
    return f.shape[1], f.shape[0], len(d) / (ts[-1] - ts[0]), st.pstdev(d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=int, default=None)
    ap.add_argument("--max-index", type=int, default=3)
    a = ap.parse_args()

    try:
        from pygrabber.dshow_graph import FilterGraph
        ten = [d.strip() for d in FilterGraph().get_input_devices()]
    except Exception:
        ten = []
    if ten:
        print("Camera dang cam:")
        for i, d in enumerate(ten):
            print("  --source %d  ->  %s" % (i, d))
        print()

    idxs = [a.source] if a.source is not None else range(a.max_index + 1)
    for idx in idxs:
        head = False
        for req in [(1920, 1080), (1280, 720), (640, 480)]:
            r = do_cam(idx, req)
            if r is None:
                if not head:
                    print("index %d: khong dung duoc" % idx)
                break
            if not head:
                print("=== index %d : %s ===" % (idx, ten[idx] if idx < len(ten) else "?"))
                head = True
            w, h, fps, sd = r
            note = "" if fps >= 25 else ("  <- CHAM, tranh dung" if fps < 15 else "")
            print("  xin %4dx%-4d -> that %4dx%-4d  %5.1f FPS  lech chuan %.0f ms%s"
                  % (req[0], req[1], w, h, fps, sd, note))
    print("\nChon dong co FPS cao nhat. Neu 'xin 1920x1080' cho FPS tot nhat thi cu"
          " chay mac dinh (--width 1920 --height 1080).")


if __name__ == "__main__":
    main()
