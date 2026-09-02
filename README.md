# Đếm người qua cổng + đo chiều cao (webcam)

YOLO11 phát hiện người → ByteTrack bám ID → đếm khi cắt qua vạch → đo chiều cao
bằng tỉ lệ cm/pixel lấy từ mốc chiều cao dán sẵn tại cổng.

## Cài đặt

Cần Python 3.9 trở lên.

```bash
pip install -r requirements.txt
```

Chạy được trên máy chỉ có CPU (xem mục "Chạy trên máy không có GPU"). Máy có GPU
NVIDIA thì cài torch bản CUDA riêng theo hướng dẫn tại https://pytorch.org để
nhanh hơn vài lần.

Trọng số mô hình `yolo11n.pt` tự tải về lần chạy đầu tiên (~5 MB, cần mạng).

## Các file trong dự án

| File | Việc |
|---|---|
| `calibrate.py` | Hiệu chỉnh: đặt mốc chiều cao + vẽ vạch đếm → `config.json` |
| `count_height.py` | Chạy chính: đếm người, đo chiều cao, phân bậc vé, ghi CSV |
| `camera.py` | Đọc camera trên luồng riêng (USB/RTSP), xoay hình, dò tên thiết bị |
| `bench_cam.py` | Đo độ phân giải/FPS **thật** của camera — kiểm chứng hàng trước khi dùng |
| `bench_cpu.py` | Đo tốc độ xử lý trên máy đích (không cần camera) |
| `tim_camera.py` | Dò camera IP trong mạng LAN (quét cổng + ONVIF) |
| `test_rtsp.py` | Thử các định dạng đường dẫn RTSP, tìm cái chạy được |
| `export_cpu.py` | Xuất mô hình sang OpenVINO/ONNX để chạy nhanh hơn trên CPU |

## 1. Đặt mốc chiều cao
Dán một thước/vạch dấu lên tường **ngay tại mặt phẳng người đi qua** (cùng khoảng
cách tới camera với người), ví dụ vạch ở 170 cm tính từ sàn.

## 2. Hiệu chỉnh (chạy 1 lần, chạy lại nếu xê dịch camera)
```bash
python calibrate.py --ref-cm 170
```
- Click 2 điểm trên mốc: **chân mốc (sàn)** rồi **vạch 170 cm**.
- Click 2 điểm để vẽ **vạch đếm** ngang lối đi.
- Nhấn `s` để lưu `config.json` (`r` làm lại, `q` thoát).

## 3. Chạy
```bash
python count_height.py
```
Tuỳ chọn hay dùng:
- `--source 1` chọn webcam khác, hoặc `--source video.mp4`, hoặc RTSP camera IP
- `--save out.mp4` ghi lại video có overlay
- `--model yolo11s.pt` mô hình to hơn, chính xác hơn (chậm hơn chút)
- `--offset-cm 2` bù trừ nếu đo luôn thiếu/thừa cố định
- `--device cpu` nếu không dùng GPU

Phím tắt: `q` thoát · `r` reset bộ đếm · `p` tạm dừng.

Kết quả ghi vào `log_nguoi.csv`: thời gian, ID, hướng (VÀO/RA), chiều cao (cm).

## Bậc giá vé theo chiều cao
Mặc định: `--tiers "100:0,120:90000,inf:130000"`
- dưới 100 cm: miễn phí
- 100 – dưới 120 cm: 90.000 đ
- từ 120 cm trở lên: 130.000 đ

Chương trình tự tính tiền vé cho từng khách VÀO, cộng dồn doanh thu hiển thị
trên màn hình và ghi cột `gia_ve` vào `log_nguoi.csv`. Đổi bậc giá bằng cách
truyền lại `--tiers`, ví dụ `--tiers "100:0,130:100000,inf:150000"`.

## Cách đo chiều cao
`chiều cao = (chiều cao khung người tính bằng pixel) × cm_per_px`, trong đó
`cm_per_px = ref_cm / (số pixel giữa 2 điểm mốc)`. Chỉ lấy mẫu khi khung người
nằm trọn trong ảnh; lúc cắt vạch lấy **trung vị 5 mẫu gần vạch nhất** → ổn định,
không bị nhiễu bởi 1 khung xấu.

## Chạy trên máy không có GPU

Chương trình tự dò: có GPU thì dùng GPU, không thì chạy CPU. Ép CPU bằng
`--device cpu`.

**Bước 1 — đo tốc độ ngay trên máy đích** (không cần webcam):
```bash
python bench_cpu.py
```
Cần tối thiểu **8 khung/giây** để đếm đáng tin. Số đo trên Ryzen 5 5600H (6 nhân),
chạy CPU thuần: imgsz 640 = 20,9 fps · 480 = 27,3 · 416 = 34,6 · 320 = 47,6.

**Bước 2 — nếu chưa đủ nhanh, giảm kích thước ảnh vào:**
```bash
python count_height.py --device cpu --imgsz 416
```
Giảm imgsz làm mô hình khó thấy người ở xa, nhưng cổng hẹp thì người luôn to
trong khung nên ảnh hưởng ít. Không nên xuống dưới 320.

**Bước 3 — nếu vẫn chậm, xuất mô hình sang OpenVINO** (nhanh gấp 2–3 lần trên CPU):
```bash
pip install openvino
```
```bash
python export_cpu.py
```
```bash
python count_height.py --model yolo11n_openvino_model --device cpu
```

Lưu ý: **độ phân giải camera không ảnh hưởng tốc độ xử lý** — mọi khung hình đều
được co về đúng `imgsz` trước khi nhận diện. Đo thực tế: cam 640×480 và 1920×1080
tốn thời gian như nhau. Cam độ phân giải cao chỉ tốn thêm chút chi phí co ảnh,
đổi lại đo chiều cao chính xác hơn nhiều.

## Lắp camera DỰNG ĐỨNG (khuyên dùng)

Webcam có cảm biến 16:9, cạnh dài nằm ngang. Nhưng thứ cần đo là chiều cao, nên
xoay camera 90° (dựng đứng) thì cạnh dài thành cạnh dọc — vừa mở rộng tầm nhìn
dọc, vừa tăng gấp đôi độ chính xác.

Xoay camera vật lý 90° rồi thêm `--rotate 90` (nếu hình bị lộn ngược thì dùng `270`):

```bash
python calibrate.py --rotate 90 --ref-cm 120
```
```bash
python count_height.py
```
`count_height.py` tự đọc góc xoay đã lưu trong `config.json`, không cần nhập lại.

Lợi ích đo được trên máy này (webcam 1280×720):

| | Nằm ngang | Dựng đứng |
|---|---|---|
| Số dòng ảnh để đo | 720 | **1280** |
| Góc nhìn dọc (cam 78°) | 43° | **70°** |
| Khoảng cách cần để phủ 220 cm | 2,77 m | **1,56 m** |
| Sai số (cam 1080p) | ±0,6 cm | **±0,3 cm** |

## Chọn camera và độ phân giải

Liệt kê cam đang cắm: mỗi cam là một chỉ số `--source 0`, `--source 1`, ...

Nhiều webcam USB rẻ có bẫy driver: **xin đúng độ phân giải tối đa thì bị đẩy về
chế độ chậm**. Ví dụ cam TIGA trên máy này — xin 1280×720 chỉ được 10 FPS, nhưng
xin 1920×1080 lại nhận được đúng 1280×720 ở 30 FPS. Vì vậy mặc định của cả hai
chương trình là xin `1920×1080`; cam sẽ tự hạ về chế độ cao nhất mà nó chạy nhanh.

Muốn tự đo cam của mình:
```bash
python bench_cam.py
```

## Dùng camera IP (RTSP)

Khi máy tính đặt xa cổng, dùng camera IP nối bằng dây mạng thay cho webcam USB.
Truyền địa chỉ RTSP vào `--source`:

```bash
python calibrate.py --source "rtsp://admin:matkhau@192.168.1.108:554/cam/realmonitor?channel=1&subtype=0" --ref-cm 120
```
```bash
python count_height.py --source "rtsp://admin:matkhau@192.168.1.108:554/cam/realmonitor?channel=1&subtype=0"
```

Chương trình tự nhận biết địa chỉ RTSP và ép truyền qua TCP (chống xé hình khi
đi dây LAN dài), đọc trên luồng riêng và chỉ giữ khung mới nhất.

Đường dẫn RTSP theo hãng (thay IP, tài khoản, mật khẩu):
- Dahua / KBVision: `rtsp://user:pass@IP:554/cam/realmonitor?channel=1&subtype=0`
- Hikvision: `rtsp://user:pass@IP:554/Streaming/Channels/101`
- Imou / Ezviz: `rtsp://admin:MA_XAC_THUC@IP:554/h264/ch1/main/av_stream`

Luôn dùng **luồng chính** (main stream, `subtype=0`) vì luồng phụ chỉ có độ phân
giải thấp, đo chiều cao sẽ kém chính xác.

## Mẹo để đo chính xác (±2–3 cm)
1. **Camera đặt ngang tầm ngực (~1.4 m), trục ống kính nằm ngang**, không chúc
   xuống — chúc xuống gây méo phối cảnh làm sai số chiều cao.
2. **Camera vuông góc với hướng đi**, nhìn ngang người đi qua (side view), mốc
   chiều cao ở cùng mặt phẳng đó.
3. Cổng hẹp, mỗi lần 1 người, **toàn thân từ đỉnh đầu tới bàn chân đều trong khung**.
4. Vạch đếm đặt đúng chỗ người đi ngang qua mốc.
5. Ánh sáng đều, nền tương phản với người.
6. Đo thử vài người đã biết chiều cao rồi chỉnh `--offset-cm` cho khớp.

Hạn chế: đội mũ/tóc cao sẽ đo dôi ra; nếu người đi lệch xa/gần hơn mặt phẳng mốc
thì sai số tăng (~1 cm cho mỗi ~2% lệch khoảng cách).
