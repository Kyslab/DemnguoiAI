"""
Do toc do xu ly tren MAY DICH (khong GPU). Chay trong 1 phut, khong can webcam.

    python bench_cpu.py
    python bench_cpu.py --model yolo11n_openvino_model   (neu da xuat OpenVINO)
"""
import argparse, platform, time
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="yolo11n.pt")
    ap.add_argument("--sizes", default="640,480,416,320")
    ap.add_argument("--runs", type=int, default=12)
    a = ap.parse_args()

    import torch
    from ultralytics import YOLO

    print("May: %s | CPU: %s" % (platform.node(), platform.processor()))
    print("So nhan logic: %d | CUDA: %s"
          % (torch.get_num_threads(), torch.cuda.is_available()))
    print("Mo hinh: %s\n" % a.model)

    model = YOLO(a.model)
    frame = (np.random.rand(480, 640, 3) * 255).astype("uint8")

    print("%-8s %12s %12s   %s" % ("imgsz", "ms/khung", "khung/giay", "danh gia"))
    for sz in [int(x) for x in a.sizes.split(",")]:
        for _ in range(3):
            model.predict(frame, imgsz=sz, device="cpu", verbose=False)
        t = time.time()
        for _ in range(a.runs):
            model.predict(frame, imgsz=sz, device="cpu", verbose=False)
        ms = (time.time() - t) / a.runs * 1000
        fps = 1000 / ms
        if fps >= 15:
            note = "TOT - chay muot"
        elif fps >= 8:
            note = "DU DUNG - khach di cham qua cong"
        elif fps >= 4:
            note = "YEU - de sot nguoi di nhanh"
        else:
            note = "KHONG DUNG DUOC"
        print("%-8d %12.1f %12.1f   %s" % (sz, ms, fps, note))

    print("\nCan it nhat 8 khung/giay de dem tin cay. Neu khong dat, xem README"
          " muc 'Chay tren may khong GPU' (xuat OpenVINO nhanh gap 2-3 lan).")


if __name__ == "__main__":
    main()
