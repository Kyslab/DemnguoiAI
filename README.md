# Đếm người qua cổng & bán vé theo chiều cao

Hệ thống đếm khách qua cổng, tự phân loại theo chiều cao để tính tiền vé, và
cho phép thu ngân **chốt tiền từng nhóm bằng điện thoại**.

Chiều cao được xác định bằng **3 cặp cảm biến quang** (tia hồng ngoại cắt ngang
lối đi) đặt ở ba mốc 70 cm, 100 cm và 120 cm — không phải bằng camera.

| Tia cao nhất bị cắt | Kết luận | Vé |
|---|---|---|
| 70 cm | dưới 100 cm | miễn phí |
| 100 cm | 100 – 120 cm | 90.000 đ |
| 120 cm | từ 120 cm | 130.000 đ |

Giá vé sửa được ngay trên điện thoại, không phải sửa mã.

> **Vì sao không dùng camera?** Dự án khởi đầu bằng YOLO + camera (xem mục
> [Phần camera cũ](#phần-camera-cũ)). Cách đó không phân biệt nổi mốc 100 cm và
> 120 cm: tỉ lệ cm/pixel chỉ đúng ở đúng mặt phẳng đặt mốc hiệu chỉnh, người đi
> lệch trước/sau một bước là sai hàng chục centimet — thực đo một người cao
> 156 cm cho kết quả từ 137 đến 208 cm. Cảm biến quang cho câu trả lời nhị phân
> ngay tại độ cao cần phân biệt nên miễn nhiễm với chuyện đó.

---

## Sơ đồ hệ thống

```
        CỔNG                              QUẦY THU NGÂN
  ┌──────────────┐                      ┌──────────────────┐
  │ 3 cặp quang  │                      │   Máy tính       │
  │  70 / 100 /  │── dây ──┐            │   theo_doi.py    │
  │   120 cm     │         │            │                  │
  └──────────────┘         ▼            │  ┌────────────┐  │
                      ┌─────────┐       │  │ Wemos D1   │  │
   nguồn 12V ────────▶│ ESP32   │       │  │ (cầu nối)  │  │
                      └────┬────┘       │  └─────▲──────┘  │
                           │            └────────│─────────┘
                           └── ESP-NOW ──────────┘   USB
                              (sóng 2.4 GHz)
                                                   │ Wi-Fi nội bộ
                                                   ▼
                                            📱 Điện thoại
                                        (chốt tiền / huỷ nhóm)
```

ESP32 gắn tại cổng, bắt tín hiệu cảm biến bằng **ngắt phần cứng** và đóng dấu
thời gian ngay lúc cạnh xảy ra, nên người đi nhanh cũng không lọt. Dữ liệu bay
về máy tính qua **ESP-NOW** — nối thẳng hai con chip, không qua router, không
qua Internet, độ trễ dưới 0,1 giây.

Wemos D1 cắm USB vào máy tính chỉ làm một việc: nhận gói sóng rồi in ra cổng
COM. Máy tính thấy một cổng COM bình thường, không biết dữ liệu đến bằng sóng.

---

## Phần cứng cần có

| Thiết bị | Số lượng | Ghi chú |
|---|---|---|
| Cặp cảm biến quang thu–phát (through-beam), ngõ ra rơ-le | 3 | loại 12 V, có jumper NO/NC |
| ESP32 DevKit (30 chân) | 1 | đặt tại cổng |
| Wemos D1 mini (ESP8266) | 1 | cắm USB vào máy tính |
| Adapter 12 V ≥ 1 A | 1 | nuôi cả 6 cục thu/phát (~135 mA) |
| Adapter 5 V | 1 | nuôi ESP32 |
| Cáp USB **truyền được dữ liệu** | 2 | xem cảnh báo bên dưới |

> ⚠️ **Cáp USB:** rất nhiều cáp rẻ chỉ có dây nguồn, không có dây dữ liệu. Cắm
> vào thì đèn board vẫn sáng nhưng máy tính báo thiết bị lạ (`VID_0000`, Code
> 43). Dự án này đã mất một buổi vì đúng lỗi đó. Nếu board không hiện ra cổng
> COM, **đổi cáp trước khi nghi ngờ driver**.

### Đấu dây cảm biến vào ESP32

| Tia | Dây COM | Dây OUT | Jumper bộ thu |
|---|---|---|---|
| 70 cm | GND của ESP32 | **GPIO 13** | **OUT–NC** |
| 100 cm | GND của ESP32 | **GPIO 25** | **OUT–NC** |
| 120 cm | GND của ESP32 | **GPIO 26** | **OUT–NC** |

Nguồn 12 V của cảm biến **không nối gì** với ESP32. Tiếp điểm rơ-le là công tắc
cơ khí, cách ly hoàn toàn về điện, nên không cần chung mát.

**Jumper phải để OUT–NC**, không phải OUT–NO mặc định của nhà sản xuất:

| Tình huống | Tiếp điểm | Chân ESP32 |
|---|---|---|
| Thông tia, có điện | đóng | LOW |
| Cắt tia (có người) | hở | HIGH |
| Mất điện 12 V hoặc đứt dây | hở mãi | HIGH → phần mềm báo **SỰ CỐ** |

Để NO thì mất điện trông y như "không có ai đi qua" — hỏng âm thầm. Để NC thì
hỏng là biết ngay.

**Đừng dùng GPIO 12** cho việc này. Đó là chân strapping: nếu nó ở mức cao lúc
khởi động (đúng lúc cảm biến chưa có điện) thì ESP32 không boot được. Các chân
cần tránh: **0, 2, 5, 12, 15**. Chân 34–39 cũng không dùng được vì thiếu điện
trở kéo lên bên trong.

Lắp **xen kẽ chiều** các cặp — tia 70 phát bên trái, tia 100 phát bên phải, tia
120 phát bên trái — để đầu phát của cặp này không rọi vào đầu thu của cặp kia.

---

## Cài đặt trên máy tính mới

### 1. Tải mã nguồn

```bash
git clone https://github.com/Kyslab/DemnguoiAI.git
cd DemnguoiAI
```

Không có Git thì vào trang GitHub, bấm **Code → Download ZIP** rồi giải nén.

### 2. Cài Python và thư viện

Cần **Python 3.9 trở lên**. Tải tại <https://www.python.org/downloads/>, lúc cài
nhớ **tích ô “Add python.exe to PATH”** ở màn hình đầu tiên.

Xong rồi bấm đúp:

```
CAI DAT LAN DAU.bat
```

File này tự tạo môi trường riêng `.venv` và tải thư viện (khoảng 1–3 phút, cần
mạng). Muốn làm bằng tay:

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Chỉ bốn thư viện nhẹ: `opencv-python`, `numpy`, `pyserial`, `qrcode`. **Không
cần** torch hay GPU.

### 3. Cài driver cho cáp USB

Wemos D1 dùng chip **CH340**, ESP32 DevKit thường dùng **CP2102**. Windows 11
hay nhận sẵn; nếu Device Manager hiện dấu chấm than (Code 28) thì:

- Cách nhanh: **Device Manager → chuột phải thiết bị → Update driver → Search
  automatically**. Windows Update có sẵn cả hai driver này.
- Hoặc tải thủ công: CH340 từ WCH, CP210x từ Silicon Labs.

Cài xong, mở Device Manager mục **Ports (COM & LPT)** phải thấy ví dụ
`USB-SERIAL CH340 (COM8)`. Nhớ số COM đó — tuy chương trình tự dò được.

### 4. Nạp firmware cho hai board

Cần [arduino-cli](https://arduino.github.io/arduino-cli/latest/installation/).
Mở PowerShell trong thư mục dự án:

```bash
arduino-cli config init
arduino-cli config add board_manager.additional_urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli config add board_manager.additional_urls https://arduino.esp8266.com/stable/package_esp8266com_index.json
arduino-cli core update-index
arduino-cli core install esp32:esp32
arduino-cli core install esp8266:esp8266
```

**Nạp Wemos trước**, vì ESP32 cần biết địa chỉ của nó:

```bash
arduino-cli compile --fqbn esp8266:esp8266:d1_mini arduino/cau_noi_wemos
arduino-cli upload -p COM8 --fqbn esp8266:esp8266:d1_mini arduino/cau_noi_wemos
```

Mở Serial Monitor 115200 (hoặc dùng `arduino-cli monitor -p COM8 -c baudrate=115200`).
Board sẽ in ra địa chỉ MAC của chính nó:

```
# MAC cua cau noi (chep vao sketch ESP32): BC:DD:C2:25:41:EA
```

**Chép địa chỉ đó** vào `arduino/cong_quang/cong_quang.ino`, dòng:

```cpp
uint8_t MAC_CAU_NOI[6] = { 0xBC, 0xDD, 0xC2, 0x25, 0x41, 0xEA };
```

Rồi nạp ESP32 (thay COM7 bằng cổng thật của nó):

```bash
arduino-cli compile --fqbn esp32:esp32:esp32 arduino/cong_quang
arduino-cli upload -p COM7 --fqbn esp32:esp32:esp32 arduino/cong_quang
```

> Dùng Wemos khác thì **bắt buộc** đổi MAC trong firmware ESP32, nếu không hai
> board không bao giờ nói chuyện được với nhau.

### 5. Căn chỉnh cảm biến

Bấm đúp `CHAY DEM NGUOI.bat`, rồi làm bốn phép thử trên màn hình:

1. Cấp 12 V, căn thẳng cả ba cặp → **cả ba ô phải xanh `THONG`**
2. Chắn riêng từng tia → đúng một ô đổi màu (xác nhận GPIO khớp độ cao)
3. Đi qua vài lượt → số lượt tăng đúng
4. Chắn một tia → hai tia kia **vẫn phải xanh** (không nhiễu chéo)

Muốn màn hình chẩn đoán chi tiết hơn (nhật ký từng cạnh, số lần cắt) thì chạy
`kiem_tra_quang.py` — dùng lúc lắp đặt, không dùng khi bán hàng.

---

## Chạy hằng ngày

Bấm đúp:

```
CHAY DEM NGUOI.bat
```

Mở ra hai cửa sổ. **Cửa sổ đen** cứ để yên — tắt nó là tắt chương trình. **Cửa
sổ theo dõi** hiển thị ba tia, nhóm đang đếm, thống kê và mã QR.

Dừng bằng phím `q` hoặc đóng cửa sổ theo dõi. Cả hai cách đều ghi xong dữ liệu
rồi mới thoát.

**Đừng mở hai bản cùng lúc** — bản thứ hai không giành được cổng COM và sẽ báo
`could not open port`.

### Phím tắt trên máy tính

| Phím | Việc |
|---|---|
| `c` | chốt nhóm |
| `h` | huỷ nhóm (bấm hai lần trong 4 giây) |
| `z` | hoàn lại lần chốt vừa rồi |
| `t` | bật/tắt người làm thủ tục |
| `q` | thoát |

### Tham số dòng lệnh

```bash
.venv\Scripts\python.exe theo_doi.py --port COM8      # chỉ định cổng
.venv\Scripts\python.exe theo_doi.py --thu-tuc 1      # mỗi nhóm tự tính sẵn 1 người làm thủ tục
.venv\Scripts\python.exe theo_doi.py --tu-chot-sau 20 # tự chốt sau 20 giây vắng người
.venv\Scripts\python.exe theo_doi.py --cong-web 8080  # đổi cổng web cho điện thoại
```

Thêm tham số vào file `.bat` thì sửa dòng áp chót:

```bat
".venv\Scripts\python.exe" theo_doi.py --thu-tuc 1 %*
```

---

## Dùng điện thoại

Góc dưới màn hình máy tính có **mã QR**. Quét là vào thẳng trang điều khiển.

Điện thoại chỉ cần **cùng mạng Wi-Fi** với máy tính. Không qua Internet, không
cài app. Lưu trang vào màn hình chính một lần là dùng mãi — khoá truy cập nằm
trong `khoa_dien_thoai.txt` và không đổi sau khi khởi động lại.

Trang điện thoại gồm:

- **Nhóm đang đếm** — tổng tiền cỡ chữ lớn để đọc cho khách, kèm dấu tích
  “người làm thủ tục” cho người lớn đứng ở quầy không đi qua cổng.
- **Ba bậc vé** với nút − / + để sửa khi máy đếm sót hoặc đếm dư.
- **CHỐT** — bấm xong tiền mới vào doanh thu.
- **Huỷ cả nhóm** — phải bấm hai lần, tránh chạm nhầm.
- **Hoàn lại** — chốt nhầm thì trong **120 giây** vẫn lấy lại được; nhóm sẽ mở
  lại nguyên như cũ để sửa rồi chốt tiếp.
- **Chốt gần đây** — ba nhóm vừa chốt, tiện đối chiếu khi khách thắc mắc.
- **Tổng hôm nay** ở dưới cùng.
- **⚙** góc trên phải — đổi giá vé.

Mọi nút trên điện thoại đều có trên màn hình máy tính, và hai bên luôn hiện
cùng một con số. Điện thoại hết pin vẫn bán hàng được bình thường.

### Bảo mật

Máy chủ web nghe trên toàn mạng Wi-Fi, ai có khoá đều bấm được. Trong mạng nhà
hoặc mạng cơ quan thì ổn — **đừng chạy trên Wi-Fi công cộng cho khách dùng
chung**. Khoá sinh ngẫu nhiên lần chạy đầu và không được đưa lên Git.

---

## Dữ liệu

Mỗi ngày một file: `log_cong/2026-12-12.csv`, tự sang file mới lúc qua nửa đêm.
Mở bằng Excel được luôn (ghi kèm BOM UTF-8).

Mỗi dòng được ghi ra đĩa **ngay khoảnh khắc xảy ra**, có `flush` và `fsync` —
mất điện đột ngột không mất dữ liệu đã thu.

| `loai` | Nghĩa |
|---|---|
| `luot` | một người đi qua cổng — ghi **luôn luôn** |
| `bo_luot` | bỏ qua: sự cố cảm biến, hoặc lượt quá ngắn (côn trùng, lá rơi) |
| `them_tay` / `bo_tay` | thu ngân bấm + hoặc − |
| `chot` | một nhóm được tính tiền |
| `huy_nhom` | nhóm bị huỷ |
| `hoan_chot` | hoàn lại — ghi số **âm** |
| `doi_gia` | mốc đổi giá vé |
| `khoi_dong` / `tat` | mở và đóng chương trình |

**Doanh thu = cộng cột `tong_tien` của các dòng `chot` và `hoan_chot`.**

Huỷ nhóm **không xoá dấu vết**: những người đã đi qua vẫn nằm nguyên trong các
dòng `luot` kèm số nhóm. Đối soát về sau vẫn thấy được “nhóm 7 có 5 người đi
qua nhưng bị huỷ lúc 14:32”.

Ba cột `cat_70`, `cat_100`, `cat_120` ghi lại tia nào đã bị cắt trong lượt đó —
nghi ngờ một lượt phân loại sai thì mở file ra là thấy căn cứ.

Giá vé lưu ở `gia_ve.json`. Đổi giá hôm nay **không** làm sai doanh thu đã thu,
vì số tiền của nhóm đã chốt được lưu cứng trong CSV theo giá lúc bán.

---

## Các file trong dự án

### Đang dùng

| File | Việc |
|---|---|
| **`CAI DAT LAN DAU.bat`** | chạy một lần trên máy mới |
| **`CHAY DEM NGUOI.bat`** | bấm đúp để bán hàng |
| **`theo_doi.py`** | chương trình chính: đếm, gom nhóm, chốt tiền, ghi CSV |
| **`dien_thoai.py`** | máy chủ web nhỏ cho điện thoại |
| **`trang_dien_thoai.html`** | giao diện trên điện thoại |
| `kiem_tra_quang.py` | màn hình chẩn đoán lúc lắp đặt và căn tia |
| `arduino/cong_quang/` | firmware ESP32 tại cổng |
| `arduino/cau_noi_wemos/` | firmware Wemos D1 làm cầu nối |

### Phần camera cũ

| File | Việc |
|---|---|
| `calibrate.py` | đặt mốc chiều cao + vẽ vạch đếm → `config.json` |
| `count_height.py` | đếm và đo chiều cao bằng YOLO11 + ByteTrack |
| `camera.py` | đọc camera trên luồng riêng (USB/RTSP) |
| `bench_cam.py`, `bench_cpu.py` | đo FPS thật của camera và tốc độ máy |
| `tim_camera.py`, `test_rtsp.py` | dò camera IP trong mạng LAN |
| `export_cpu.py` | xuất mô hình sang OpenVINO/NCNN cho máy yếu |
| `sieu_am.py`, `doc_sieu_am.py`, `hien_sieu_am.py`, `kiem_tra_nhieu.py` | cảm biến siêu âm HC-SR04 — **đã bỏ** |
| `arduino/do_chieu_cao/` | firmware HC-SR04 — **đã bỏ** |

Siêu âm bị loại vì chùm sóng quá hẹp: treo ở 1,94 m thì vùng phủ chỉ khoảng
±7–12 cm tại các mốc cần đo, người đi lệch một chút là trượt.

---

## Khắc phục sự cố

| Hiện tượng | Nguyên nhân thường gặp |
|---|---|
| `CHUA NHAN DUOC NHIP TIM` (chữ đỏ) | ESP32 chưa có điện, hoặc sai MAC trong firmware. Cầu nối Wemos vẫn sống nhưng không nhận được gói nào. |
| `could not open port` | đã có một bản chạy rồi, hoặc chưa cắm cáp USB của Wemos |
| `Khong tim thay cong` | cáp USB không truyền dữ liệu, hoặc chưa cài driver CH340 |
| Một ô tia đỏ `CAT` mãi | chưa cấp 12 V, hai mắt lệch nhau, hoặc jumper để nhầm OUT–NO |
| Ô tia đỏ `SU CO` | tia bị cắt liên tục quá 5 giây — có vật chắn cố định, hoặc đứt dây |
| Trẻ dưới 1 m không được đếm | tia 70 cm chưa nối GPIO 13 hoặc chưa căn thẳng |
| Hai người bị đếm thành một | đi quá sát nhau; chỉnh `DONG_LUOT_SAU` trong `theo_doi.py` |
| Điện thoại báo `Sai khoa` | quét lại mã QR — khoá đã đổi do xoá `khoa_dien_thoai.txt` |
| Điện thoại không vào được | khác mạng Wi-Fi, hoặc tường lửa Windows chặn cổng 8080 |
| ESP32 không khởi động | đang dùng chân strapping (0, 2, 5, 12, 15) cho cảm biến |

### Kiểm tra đường truyền sóng

Cắm Wemos rồi mở Serial Monitor 115200. Cầu nối tự báo mỗi 2 giây:

```
# cau noi song | da nhan 0 goi | goi gan nhat chua co
```

`da nhan 0 goi` nghĩa là Wemos sống nhưng ESP32 không gửi gì — kiểm tra nguồn
ESP32 và địa chỉ MAC. Khi thông, sẽ thấy nhịp tim:

```
N 45001 0 1 1 1
      │ │ │ │ └ tia 120 (1 = cắt)
      │ │ │ └── tia 100
      │ │ └──── tia 70
      │ └────── số gói gửi lỗi
      └──────── ESP32 chạy được 45,0 giây
```

Các dòng khác: `Q <ms> <tia> <1=cắt,0=thông>` cho mỗi lần đổi trạng thái, và
`L <ms> <tia>` khi một tia bị cắt quá lâu.

---

## Giấy phép

Dự án nội bộ. Trọng số `yolo11n.pt` của phần camera thuộc Ultralytics, theo
giấy phép AGPL-3.0.
