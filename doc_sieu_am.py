"""
Doc cam bien HC-SR04 qua Arduino - dung de KIEM TRA day noi va hieu chinh do cao tran.

    python doc_sieu_am.py                      # xem khoang cach thoi gian thuc
    python doc_sieu_am.py --tran-cm 250        # doi luon ra chieu cao nguoi
    python doc_sieu_am.py --port COM5

Nhan Ctrl+C de dung.
"""
import argparse
import statistics as st
import sys
import time

import serial
from serial.tools import list_ports


def tim_cong():
    """Doan cong Arduino: uu tien thiet bi co ten CH340 / Arduino."""
    for p in list_ports.comports():
        ten = "%s %s" % (p.description or "", p.manufacturer or "")
        if any(k in ten for k in ("CH340", "Arduino", "USB-SERIAL", "wch")):
            return p.device
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None, help="Vi du COM4 (mac dinh: tu do)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--tran-cm", type=float, default=None,
                    help="Do cao tran (cm) tinh tu san toi mat cam bien."
                         " Co so nay thi in luon chieu cao nguoi.")
    a = ap.parse_args()

    cong = a.port or tim_cong()
    if not cong:
        print("Khong tim thay cong Arduino. Cac cong dang co:")
        for p in list_ports.comports():
            print("   %s  -  %s" % (p.device, p.description))
        sys.exit(1)

    try:
        s = serial.Serial(cong, a.baud, timeout=2)
    except serial.SerialException as e:
        sys.exit("Khong mo duoc %s: %s\n(Dong Serial Monitor cua Arduino IDE neu dang mo)"
                 % (cong, e))

    print("Dang doc %s ... (Ctrl+C de dung)" % cong)
    time.sleep(2.2)          # Uno tu reset khi mo cong, cho no khoi dong xong
    s.reset_input_buffer()

    mau = []
    hong = 0
    try:
        while True:
            ln = s.readline().decode("ascii", "replace").strip()
            if not ln or ln.startswith("#"):
                continue
            phan = ln.split()
            if len(phan) < 3 or phan[0] != "D":
                continue
            mm, n = int(phan[1]), int(phan[2])
            rieng = [int(x) for x in phan[3:]]

            if mm < 0:
                hong += 1
                print("  khong co tieng vong  (lan hong thu %d)" % hong)
                continue

            mau.append(mm)
            if len(mau) > 20:
                mau.pop(0)
            on_dinh = st.pstdev(mau) if len(mau) > 2 else 0.0

            chi_tiet = ("  [" + " ".join(
                ("%d" % round(v / 10.0)) if v > 0 else "--" for v in rieng) + "]") if rieng else ""
            dong = "  %4d cm   (%d cam bien thay%s, dao dong +-%.1f cm)" % (
                round(mm / 10.0), n, chi_tiet, on_dinh / 10.0)
            if a.tran_cm is not None:
                dong += "   ->  nguoi cao %d cm" % round(a.tran_cm - mm / 10.0)
            print(dong)
    except KeyboardInterrupt:
        pass
    finally:
        s.close()

    if mau:
        print("\nTrung binh %.1f cm | thap nhat %.1f | cao nhat %.1f | %d lan khong co vong"
              % (st.mean(mau) / 10.0, min(mau) / 10.0, max(mau) / 10.0, hong))


if __name__ == "__main__":
    main()
