"""
Do tim camera IP trong mang LAN (quet cong RTSP 554 va web 80).

    python tim_camera.py                 # tu doan dai mang tu IP may
    python tim_camera.py --mang 192.168.1
"""
import argparse, re, socket, struct, time, uuid, concurrent.futures as cf


def do_onvif(giay=4.0):
    """Goi ONVIF WS-Discovery: camera tu bao dia chi, chay ca tren dai 169.254."""
    msg = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope" '
        'xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing" '
        'xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" '
        'xmlns:dn="http://www.onvif.org/ver10/network/wsdl">'
        '<e:Header><w:MessageID>uuid:%s</w:MessageID>'
        '<w:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>'
        '<w:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action>'
        '</e:Header><e:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types>'
        '</d:Probe></e:Body></e:Envelope>' % uuid.uuid4()
    ).encode()

    thay = {}
    for local in dia_chi_may():
        s_ = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s_.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s_.bind((local, 0))
            s_.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            s_.settimeout(0.4)
            for _ in range(2):
                s_.sendto(msg, ("239.255.255.250", 3702))
            t0 = time.time()
            while time.time() - t0 < giay / len(dia_chi_may() or [1]):
                try:
                    d, addr = s_.recvfrom(8192)
                except socket.timeout:
                    continue
                xa = re.findall(r"https?://([0-9.]+)[:/]", d.decode("utf-8", "ignore"))
                thay.setdefault(addr[0], set()).update(xa)
        except OSError:
            pass
        finally:
            s_.close()
    return thay


def dia_chi_may():
    ips = set()
    for res in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
        ips.add(res[4][0])
    return sorted(ips)


def ip_may():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    finally:
        s.close()


def thu(ip, cong, timeout=0.35):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        return s.connect_ex((ip, cong)) == 0
    except OSError:
        return False
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mang", default=None, help="Vi du 192.168.1")
    a = ap.parse_args()

    print("Dang goi ONVIF (camera tu tra loi, chay ca khi cam thang day LAN)...")
    on = do_onvif()
    if on:
        print("Camera tra loi ONVIF:")
        for ip, xa in on.items():
            them = " (dia chi dich vu: %s)" % ", ".join(sorted(xa)) if xa else ""
            print("  %s%s" % (ip, them))
    else:
        print("  khong camera nao tra loi ONVIF")
    print()

    me = ip_may()
    mang = a.mang or me.rsplit(".", 1)[0]
    print("IP may nay: %s  ->  quet %s.1-254 (cong 554 = RTSP)\n" % (me, mang))

    thay = []
    with cf.ThreadPoolExecutor(max_workers=128) as ex:
        kq = {ex.submit(thu, "%s.%d" % (mang, i), 554): "%s.%d" % (mang, i)
              for i in range(1, 255)}
        for f in cf.as_completed(kq):
            if f.result():
                thay.append(kq[f])

    if not thay:
        print("Khong thay thiet bi nao mo cong 554.")
        print("Kiem tra: camera da cam dien va vao dung mang wifi chua?"
              " RTSP da bat trong app Imou Life chua?")
        return

    print("Thiet bi co cong RTSP (rat co the la camera):")
    for ip in sorted(thay, key=lambda x: int(x.split(".")[-1])):
        web = " + web 80" if thu(ip, 80) else ""
        print("  %s%s" % (ip, web))
    print("\nTiep theo:  python test_rtsp.py --ip <dia chi o tren> --pass <MA XAC THUC>")


if __name__ == "__main__":
    main()
