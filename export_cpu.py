"""
Xuat mo hinh sang dinh dang chay nhanh tren CPU (khong can GPU).

    pip install openvino                # nhanh nhat tren CPU Intel/AMD
    python export_cpu.py                # tao thu muc yolo11n_openvino_model/

Sau do chay:
    python count_height.py --model yolo11n_openvino_model --device cpu
"""
import argparse, sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="yolo11n.pt")
    ap.add_argument("--format", default="openvino", choices=["openvino", "onnx", "ncnn"])
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--int8", action="store_true",
                    help="Luong tu hoa 8-bit: nhanh gap doi nua, kem chinh xac mot chut")
    a = ap.parse_args()

    goi = {"openvino": "openvino", "onnx": "onnx onnxruntime", "ncnn": "ncnn"}[a.format]
    try:
        __import__(a.format if a.format != "onnx" else "onnxruntime")
    except ImportError:
        sys.exit("Thieu thu vien. Chay truoc:  pip install %s" % goi)

    from ultralytics import YOLO
    path = YOLO(a.model).export(format=a.format, imgsz=a.imgsz, int8=a.int8)
    print("\nDa xuat: %s" % path)
    print("Chay:  python count_height.py --model %s --device cpu --imgsz %d"
          % (path, a.imgsz))


if __name__ == "__main__":
    main()
