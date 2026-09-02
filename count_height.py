"""
Dem nguoi di qua cong hep + do chieu cao theo moc da hieu chinh.

Chay:  python count_height.py                 (webcam 0, dung config.json)
       python count_height.py --source video.mp4 --save out.mp4

Phim tat: q = thoat, r = reset bo dem, p = tam dung.
"""
import argparse, csv, json, os, sys, time
from collections import defaultdict, deque

import cv2
import numpy as np
from ultralytics import YOLO

from camera import Camera, liet_ke_camera


def side_of_line(p, a, b):
    """Dau cua diem p so voi duong thang a-b (>0 mot ben, <0 ben kia)."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def dist_to_line(p, a, b):
    a, b, p = np.array(a, float), np.array(b, float), np.array(p, float)
    d = b - a
    n = np.linalg.norm(d)
    return abs(np.cross(d, p - a)) / n if n else 1e9


def parse_tiers(text):
    """'100:0,120:90000,inf:130000' -> [(100.0, 0), (120.0, 90000), (inf, 130000)]"""
    out = []
    for part in text.split(","):
        k, v = part.split(":")
        k = float("inf") if k.strip().lower() in ("inf", "max") else float(k)
        out.append((k, int(float(v))))
    return sorted(out)


def price_of(cm, tiers):
    for lim, gia in tiers:
        if cm < lim:
            return gia
    return tiers[-1][1]


def vnd(x):
    return "{:,.0f}d".format(x).replace(",", ".")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="0")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--model", default="yolo11n.pt")
    ap.add_argument("--conf", type=float, default=0.4)
    ap.add_argument("--imgsz", type=int, default=640,
                    help="Nho hon = nhanh hon tren CPU (640/480/416/320)")
    ap.add_argument("--device", default="auto", help="auto | cpu | 0 (GPU)")
    ap.add_argument("--threads", type=int, default=0,
                    help="So nhan CPU dung cho mo hinh (0 = de he thong tu chon)")
    ap.add_argument("--offset-cm", type=float, default=0.0,
                    help="Bu tru chieu cao (cm), vi du +2 neu khung luon cat mat toc")
    ap.add_argument("--min-samples", type=int, default=3)
    ap.add_argument("--tiers", default="100:0,120:90000,inf:130000",
                    help="Bac gia ve 'nguong_cm:gia,...' - duoi nguong dau tien la mien phi")
    ap.add_argument("--save", default=None, help="Ghi video ket qua ra file")
    ap.add_argument("--csv", default="log_nguoi.csv")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--rotate", type=int, default=None, choices=[0, 90, 180, 270],
                    help="Xoay hinh; mac dinh lay theo luc hieu chinh")
    ap.add_argument("--exposure", type=float, default=None,
                    help="Khoa phoi sang, vd -6 (mac dinh: tu dong)")
    a = ap.parse_args()

    if not os.path.exists(a.config):
        sys.exit("Chua co %s - chay 'python calibrate.py --ref-cm 170' truoc." % a.config)
    cfg = json.load(open(a.config, encoding="utf-8"))
    A, B = cfg["line"]
    cm_per_px = cfg["cm_per_px"]
    cal_w, cal_h = cfg["frame_size"]

    ds = liet_ke_camera()
    if ds:
        print("Camera dang cam: " + " | ".join("%d=%s" % (i, d) for i, d in enumerate(ds)))
    try:
        xoay = a.rotate if a.rotate is not None else cfg.get("rotate", 0)
        cap = Camera(a.source, a.width, a.height, exposure=a.exposure, rotate=xoay)
    except RuntimeError as e:
        sys.exit(str(e))
    print(">> Dang dung: --source %s = %s%s"
          % (a.source, cap.name or "?", "  (xoay %d do)" % xoay if xoay else ""))
    if cfg.get("camera") and cap.name and cfg["camera"] != cap.name:
        print("  CANH BAO: hieu chinh truoc day lam tren camera '%s', gio dang chay"
              " camera '%s'. Phai chay lai calibrate.py." % (cfg["camera"], cap.name))
    ok, frame = cap.read()
    H, W = frame.shape[:2]
    if [W, H] != [cal_w, cal_h]:
        sx, sy = W / cal_w, H / cal_h
        A = [A[0] * sx, A[1] * sy]
        B = [B[0] * sx, B[1] * sy]
        cm_per_px = cm_per_px / sy
        print("Canh lai theo do phan giai %dx%d (hieu chinh o %dx%d)" % (W, H, cal_w, cal_h))
    floor_y = cfg.get("floor_y", H - 1)
    if [W, H] != [cal_w, cal_h]:
        floor_y *= H / cal_h
    A = (int(A[0]), int(A[1]))
    B = (int(B[0]), int(B[1]))

    tam_do = floor_y * cm_per_px
    print("Tam do chieu cao: tu san len den %.0f cm (dinh khung hinh)" % tam_do)
    if tam_do < 190:
        print("  CANH BAO: nguoi cao hon %.0f cm se bi cut dau trong khung."
              " Chuong trinh van dem va xep bac ve cao nhat, nhung khong do duoc"
              " so cm chinh xac. Muon do het, lui camera ra xa hoac ha thap/nghieng"
              " len de thay tron nguoi cao 190 cm." % tam_do)

    if a.device == "auto":
        import torch
        a.device = 0 if torch.cuda.is_available() else "cpu"
    if a.device == "cpu" and a.threads > 0:
        import torch
        torch.set_num_threads(a.threads)
    print("Thiet bi tinh toan: %s | mo hinh %s | imgsz %d"
          % ("GPU" if a.device != "cpu" else "CPU", a.model, a.imgsz))
    model = YOLO(a.model)
    writer = None
    if a.save:
        fps = cap.fps
        writer = cv2.VideoWriter(a.save, cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))

    new_csv = not os.path.exists(a.csv)
    fcsv = open(a.csv, "a", newline="", encoding="utf-8-sig")
    wcsv = csv.writer(fcsv)
    if new_csv:
        wcsv.writerow(["thoi_gian", "id", "huong", "chieu_cao_cm", "gia_ve",
                       "cach_do", "so_mau"])

    tiers = parse_tiers(a.tiers)
    print("Bac gia ve: " + " | ".join(
        ("<%s cm: %s" % ("inf" if lim == float("inf") else int(lim), vnd(g)))
        for lim, g in tiers))

    last_seq = 0
    cao_hon_khung = {}
    prev_side = {}
    samples = defaultdict(lambda: deque(maxlen=60))   # id -> (dist_to_line, height_cm)
    last_h = {}
    counted = {}                                      # id -> (huong, cm)
    n_in = n_out = 0
    doanh_thu = 0
    can_kiem_tra = 0
    dem_bac = defaultdict(int)
    paused = False
    t0, nf, fps_show = time.time(), 0, 0.0

    win = "Dem nguoi + do chieu cao (q thoat, r reset, p dung)"
    while True:
        if not paused:
            ok, frame, last_seq = cap.read_new(last_seq)
            if not ok:
                break
            if frame is None:
                if (cv2.waitKey(2) & 0xFF) == ord("q"):
                    break
                continue
            res = model.track(frame, persist=True, classes=[0], conf=a.conf,
                              imgsz=a.imgsz, device=a.device, tracker="bytetrack.yaml",
                              verbose=False)[0]
            vis = frame.copy()

            if res.boxes is not None and res.boxes.id is not None:
                boxes = res.boxes.xyxy.cpu().numpy()
                ids = res.boxes.id.cpu().numpy().astype(int)
                for (x1, y1, x2, y2), tid in zip(boxes, ids):
                    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
                    # diem BAN CHAN moi la diem buoc qua vach ke tren san
                    chan = (cx, y2)
                    dau_bi_cat = y1 <= 3
                    chan_bi_cat = y2 >= H - 3

                    if dau_bi_cat:
                        # khong thay dinh dau -> chac chan cao hon tam do
                        cao_hon_khung[tid] = True
                        h_cm, kieu = None, "cut dau"
                    elif chan_bi_cat:
                        # khong thay ban chan -> do tu mat san da hieu chinh
                        h_cm, kieu = (floor_y - y1) * cm_per_px + a.offset_cm, "uoc tu san"
                    else:
                        h_cm, kieu = (y2 - y1) * cm_per_px + a.offset_cm, "day du"

                    if h_cm is not None and 40 < h_cm < 230:
                        samples[tid].append((dist_to_line(chan, A, B), h_cm, kieu))
                        last_h[tid] = h_cm

                    s = side_of_line(chan, A, B)
                    ps = prev_side.get(tid)
                    if ps is not None and ps * s < 0 and tid not in counted:
                        near = sorted(samples[tid], key=lambda x: x[0])[:5]
                        huong = "VAO" if s > 0 else "RA"
                        if len(near) >= a.min_samples:
                            cm = float(np.median([v for _, v, _ in near]))
                            kieu = max(set(k for _, _, k in near),
                                       key=[k for _, _, k in near].count)
                        elif cao_hon_khung.get(tid):
                            cm, kieu = None, "cao hon %.0fcm" % tam_do
                        else:
                            cm, kieu = None, "KHONG DO DUOC"
                        if huong == "VAO":
                            n_in += 1
                        else:
                            n_out += 1
                        gia = price_of(cm, tiers) if cm is not None else (
                            tiers[-1][1] if cao_hon_khung.get(tid) else None)
                        counted[tid] = (huong, cm, gia, kieu)
                        if huong == "VAO" and gia is not None:
                            doanh_thu += gia
                            dem_bac[gia] += 1
                        if huong == "VAO" and gia is None:
                            can_kiem_tra += 1
                        wcsv.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), tid, huong,
                                       round(cm, 1) if cm is not None else "",
                                       gia if gia is not None else "CAN KIEM TRA",
                                       kieu, len(samples[tid])])
                        fcsv.flush()
                        print("#%d %s - %s - ve %s [%s]"
                              % (tid, huong,
                                 "cao %.1f cm" % cm if cm is not None else "khong do duoc",
                                 vnd(gia) if gia is not None else "CAN KIEM TRA", kieu))
                    prev_side[tid] = s

                    col = (0, 200, 0) if tid in counted else (255, 180, 0)
                    cv2.rectangle(vis, (int(x1), int(y1)), (int(x2), int(y2)), col, 2)
                    cv2.circle(vis, (int(chan[0]), int(chan[1])), 5, (0, 0, 255), -1)
                    txt = "ID%d" % tid
                    if tid in counted:
                        _h, _g = counted[tid][1], counted[tid][2]
                        txt += " %s %s %s" % (
                            counted[tid][0],
                            "%.0fcm" % _h if _h is not None else ">%.0fcm" % tam_do,
                            vnd(_g) if _g is not None else "?")
                    elif tid in last_h:
                        txt += " ~%.0fcm" % last_h[tid]
                    cv2.putText(vis, txt, (int(x1), int(y1) - 7),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, col, 2)

            # ve duong dem keo dai het khung (viec xet cat vach dung duong thang vo han)
            if B[0] != A[0]:
                m = (B[1] - A[1]) / (B[0] - A[0])
                P1 = (0, int(A[1] - m * A[0]))
                P2 = (W, int(A[1] + m * (W - A[0])))
            else:
                P1, P2 = (A[0], 0), (A[0], H)
            cv2.line(vis, P1, P2, (0, 0, 160), 1)
            cv2.line(vis, A, B, (0, 0, 255), 3)
            if "ref_points" in cfg:
                r1, r2 = cfg["ref_points"]
                cv2.line(vis, tuple(r1), tuple(r2), (0, 255, 255), 2)
                cv2.putText(vis, "moc %.0fcm" % cfg["ref_cm"], (r1[0] + 6, r1[1]),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)

            nf += 1
            if nf % 10 == 0:
                fps_show = 10 / max(time.time() - t0, 1e-6)
                t0 = time.time()
            cv2.rectangle(vis, (0, 0), (W, 60), (0, 0, 0), -1)
            cv2.putText(vis, "VAO: %d   RA: %d   DOANH THU: %s   %.0f FPS"
                        % (n_in, n_out, vnd(doanh_thu), fps_show),
                        (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.putText(vis, "CAM: %s" % (cap.name or a.source), (W - 320, H - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
            bac_txt = "   ".join("%s x%d" % (vnd(g), n) for g, n in sorted(dem_bac.items()))
            if can_kiem_tra:
                bac_txt += "   CAN KIEM TRA x%d" % can_kiem_tra
            cv2.putText(vis, bac_txt or "chua co khach", (8, 48),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)

            if writer:
                writer.write(vis)
            cv2.imshow(win, vis)

        k = cv2.waitKey(1) & 0xFF
        if k == ord("q"):
            break
        if k == ord("p"):
            paused = not paused
        if k == ord("r"):
            n_in = n_out = 0
            doanh_thu = 0
            can_kiem_tra = 0
            dem_bac.clear()
            counted.clear()
            samples.clear()
            prev_side.clear()

    cap.release()
    if writer:
        writer.release()
    fcsv.close()
    cv2.destroyAllWindows()
    print("Ket thuc. VAO=%d RA=%d  Doanh thu=%s. Nhat ky: %s"
          % (n_in, n_out, vnd(doanh_thu), a.csv))


if __name__ == "__main__":
    main()
