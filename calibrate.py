"""
Hieu chinh camera cho he thong dem nguoi + do chieu cao.

Chay:  python calibrate.py --ref-cm 170
Thao tac tren cua so video:
  Buoc 1: click 2 diem tren MOC CHIEU CAO (diem 1 = chan moc cham san,
          diem 2 = vach danh dau o do cao --ref-cm).
  Buoc 2: click 2 diem de ve DUONG DEM (vach ngang loi di).
  Phim: r = lam lai, s = luu va thoat, q = thoat khong luu.
"""
import argparse, json, sys, time
import cv2

from camera import Camera, liet_ke_camera

CFG = "config.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="0", help="0 = webcam, hoac duong dan video/RTSP")
    ap.add_argument("--ref-cm", type=float, required=True, help="Chieu cao that cua moc (cm)")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--rotate", type=int, default=0, choices=[0, 90, 180, 270],
                    help="Xoay hinh khi lap camera dung dung (90 hoac 270)")
    ap.add_argument("--exposure", type=float, default=None,
                    help="Khoa phoi sang, vd -6 (mac dinh: tu dong)")
    a = ap.parse_args()

    ds = liet_ke_camera()
    if ds:
        print("Camera dang cam:")
        for i, d in enumerate(ds):
            print("  --source %d  ->  %s" % (i, d))
    try:
        cap = Camera(a.source, a.width, a.height, exposure=a.exposure, rotate=a.rotate)
    except RuntimeError as e:
        sys.exit(str(e))
    print(">> Dang dung: --source %s = %s  (%dx%d)"
          % (a.source, cap.name or "?", cap.size[0], cap.size[1]))

    pts = {"ref": [], "line": []}

    def on_mouse(ev, x, y, flags, _):
        if ev != cv2.EVENT_LBUTTONDOWN:
            return
        if len(pts["ref"]) < 2:
            pts["ref"].append([x, y])
        elif len(pts["line"]) < 2:
            pts["line"].append([x, y])

    win = "Calibrate - 1) 2 diem moc chieu cao  2) 2 diem duong dem"
    cv2.namedWindow(win)
    cv2.setMouseCallback(win, on_mouse)

    bao, bao_het, bao_mau = "", 0.0, (0, 0, 255)

    def nhac(text, mau=(0, 0, 255), giay=4.0):
        nonlocal bao, bao_het, bao_mau
        bao, bao_het, bao_mau = text, time.time() + giay, mau
        print(text, flush=True)

    last_seq, nf, t0, fps_show = 0, 0, time.time(), 0.0
    while True:
        ok, frame, last_seq = cap.read_new(last_seq)
        if not ok:
            break
        if frame is None:
            if (cv2.waitKey(5) & 0xFF) == ord("q"):
                break
            continue
        nf += 1
        if nf % 10 == 0:
            fps_show = 10 / max(time.time() - t0, 1e-6)
            t0 = time.time()
        h, w = frame.shape[:2]
        vis = frame.copy()

        for p in pts["ref"]:
            cv2.circle(vis, tuple(p), 5, (0, 255, 255), -1)
        if len(pts["ref"]) == 2:
            cv2.line(vis, tuple(pts["ref"][0]), tuple(pts["ref"][1]), (0, 255, 255), 2)
        for p in pts["line"]:
            cv2.circle(vis, tuple(p), 5, (0, 0, 255), -1)
        if len(pts["line"]) == 2:
            cv2.line(vis, tuple(pts["line"][0]), tuple(pts["line"][1]), (0, 0, 255), 2)

        hop_le = False
        if len(pts["ref"]) == 2:
            _dy = abs(pts["ref"][0][1] - pts["ref"][1][1])
            _dx = abs(pts["ref"][0][0] - pts["ref"][1][0])
            hop_le = _dy >= 40 and _dy >= _dx

        if len(pts["ref"]) < 2:
            msg = "Click %d diem DOC theo moc (%.0fcm): duoi = san, tren = vach" % (
                2 - len(pts["ref"]), a.ref_cm)
        elif len(pts["line"]) < 2:
            msg = "Click %d diem cho DUONG DEM" % (2 - len(pts["line"]))
        elif not hop_le:
            msg = "SAI: moc phai THANG DUNG (diem duoi = san, diem tren = vach). Nhan 'r' lam lai"
        else:
            msg = "OK: %.3f cm/pixel  -  nhan 's' de luu, 'r' lam lai" % (
                a.ref_cm / abs(pts["ref"][0][1] - pts["ref"][1][1]))
        cv2.rectangle(vis, (0, 0), (w, 34), (0, 0, 0), -1)
        cv2.putText(vis, msg, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(vis, "%.0f FPS" % fps_show, (w - 90, h - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)
        cv2.putText(vis, "CAM: %s" % (cap.name or a.source), (8, h - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)

        san_sang = len(pts["ref"]) == 2 and len(pts["line"]) == 2 and hop_le
        tt = "Moc: %d/2   Vach dem: %d/2   %s" % (
            len(pts["ref"]), len(pts["line"]),
            "SAN SANG - nhan 's' de luu" if san_sang else "chua du dieu kien luu")
        cv2.rectangle(vis, (0, h - 62), (w, h - 30), (0, 0, 0), -1)
        cv2.putText(vis, tt, (8, h - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (0, 255, 0) if san_sang else (0, 200, 255), 2)

        if time.time() < bao_het:
            (tw, th), _ = cv2.getTextSize(bao, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
            x0 = max((w - tw) // 2, 4)
            cv2.rectangle(vis, (x0 - 8, h // 2 - 26), (x0 + tw + 8, h // 2 + 8), (0, 0, 0), -1)
            cv2.putText(vis, bao, (x0, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.7, bao_mau, 2)
        cv2.imshow(win, vis)

        k = cv2.waitKey(1) & 0xFF
        if k == ord("q"):
            break
        if k == ord("r"):
            pts = {"ref": [], "line": []}
        if k in (ord("s"), 13):
            if len(pts["ref"]) < 2:
                nhac("CHUA LUU: con thieu %d diem moc" % (2 - len(pts["ref"])))
                continue
            if not hop_le:
                nhac("CHUA LUU: 2 diem moc phai THANG DUNG - nhan 'r' lam lai")
                continue
            if len(pts["line"]) < 2:
                nhac("CHUA LUU: con thieu %d diem vach dem" % (2 - len(pts["line"])))
                continue
            dy = abs(pts["ref"][0][1] - pts["ref"][1][1])
            cfg = {
                "frame_size": [w, h],
                "ref_points": pts["ref"],
                "ref_cm": a.ref_cm,
                "cm_per_px": a.ref_cm / dy,
                "line": pts["line"],
                # y (pixel) cua mat san tai vi tri moc - dung de kiem tra chan nguoi
                "floor_y": max(pts["ref"][0][1], pts["ref"][1][1]),
                "rotate": a.rotate,
                "camera": cap.name or str(a.source),
            }
            with open(CFG, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
            nhac("DA LUU %s  -  %.4f cm/pixel" % (CFG, cfg["cm_per_px"]), (0, 255, 0), 2.0)
            cv2.imshow(win, vis)
            cv2.waitKey(1200)
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
