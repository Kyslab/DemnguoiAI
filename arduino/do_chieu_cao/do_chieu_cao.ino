/*
  Do chieu cao bang NHIEU cam bien sieu am gan TREN TRAN, chieu thang xuong.

      chieu cao nguoi = do cao tran - khoang cach nho nhat do duoc

  Vi sao lay khoang cach NHO NHAT: cam bien luon bao vat GAN NO NHAT. Trong cac
  cam bien, cai nao dang nam tren dau nguoi se cho so nho nhat; may cai kia nhin
  hut xuong san nen cho so lon hon. Lay min = lay dung cai dang thay dinh dau.

  Sketch nay chi gui ra KHOANG CACH (mm). Viec tru di do cao tran de cho may tinh
  lam, de doi do cao tran khong phai nap lai chuong trinh.

  ---------------------------------------------------------------------------
  NOI DAY (dang chay 1 cam bien HC-SR04)
      VCC -> 5V     GND -> GND     TRIG -> D7     ECHO -> D11

  Tranh chan D0/D1 (dung cho cong Serial) va D13 (co san den LED tren board).

  THEM CAM BIEN THU HAI: sua 3 dong cau hinh ben duoi thanh
      SO_CAM_BIEN = 2
      CHAN_TRIG[] = { 7, 4 }
      CHAN_ECHO[] = { 11, 5 }
  roi nap lai - phan con lai tu chay. Khi do dat hai cam bien THANG HANG NGANG,
  vuong goc huong nguoi di, cach nhau DUNG BANG be rong chum song tai tam dinh
  dau (~25 cm khi lap o 280 cm). Dat xa nhau hon se tao LO HONG o giua: nguoi di
  dung giua lai khong do duoc.

  ---------------------------------------------------------------------------
  GUI RA Serial 115200, moi dong mot vong quet:
      D <mm_chon> <so_cb_dat> <mm cua tung cam bien...>

      mm_chon   khoang cach nho nhat trong cac cam bien do duoc, -1 neu khong do duoc
      so_cb_dat so cam bien co tieng vong trong vong quet nay
      con lai   so do rieng tung cam bien, -1 neu cai do khong nghe thay gi

  Vi du (1 cam bien):
      D 980 1 980          thay dinh dau cach cam bien 98 cm
      D -1 0 -1            khong ai o duoi, hoac nguoi di ra ngoai vung phu
*/

// ---- Cau hinh: them cam bien chi can them chan vao 2 mang nay ----
const uint8_t SO_CAM_BIEN = 1;
const uint8_t CHAN_TRIG[SO_CAM_BIEN] = { 7 };
const uint8_t CHAN_ECHO[SO_CAM_BIEN] = { 11 };

// HC-SR04 do tot trong khoang 2..400 cm. 26000us ~ 4.4 m ca di lan ve.
const unsigned long CHO_TOI_DA_US = 26000UL;

// Lay nhieu lan roi tinh TRUNG VI: mot lan do hong khong keo lech ket qua.
// Chay 1 cam bien thi du thoi gian de lay 5 mau; them cam bien thi ha xuong 3.
const uint8_t SO_LAN_DO = 5;

// Nghi giua hai lan ping cho tieng vong cu tat han. Mot cam bien thi 12ms la du.
// Khi chay NHIEU cam bien phai nang len ~30ms: song cua cai nay con vang trong
// phong se lot vao tai cai kia va cho ra so do bay ba.
const uint8_t NGHI_GIUA_PING_MS = 12;

// Toc do am thanh 343 m/s o 20 do C -> 0.1715 mm cho moi micro giay (da chia doi
// vi song di roi doi ve). Troi nong hon thi am nhanh hon mot chut: sai so khoang
// 0.17% moi do C, tuc ~2 mm o khoang cach 2 m khi lech 6 do C.
const float MM_MOI_US = 0.1715;

unsigned long doMotLan(uint8_t i) {
  digitalWrite(CHAN_TRIG[i], LOW);
  delayMicroseconds(3);
  digitalWrite(CHAN_TRIG[i], HIGH);
  delayMicroseconds(10);
  digitalWrite(CHAN_TRIG[i], LOW);
  // tra ve 0 neu het thoi gian cho ma khong nghe thay tieng vong
  return pulseIn(CHAN_ECHO[i], HIGH, CHO_TOI_DA_US);
}

// Do mot cam bien SO_LAN_DO lan, tra ve mm hoac -1 neu khong lan nao nghe thay.
long doMotCamBien(uint8_t i) {
  unsigned long us[SO_LAN_DO];
  uint8_t n = 0;

  for (uint8_t lan = 0; lan < SO_LAN_DO; lan++) {
    unsigned long t = doMotLan(i);
    if (t > 0) {
      // chen vao dung cho -> mang luon duoc sap xep, khoi phai sort rieng
      uint8_t j = n;
      while (j > 0 && us[j - 1] > t) {
        us[j] = us[j - 1];
        j--;
      }
      us[j] = t;
      n++;
    }
    delay(NGHI_GIUA_PING_MS);
  }

  if (n == 0) return -1;
  return (long)(us[n / 2] * MM_MOI_US);
}

void setup() {
  for (uint8_t i = 0; i < SO_CAM_BIEN; i++) {
    pinMode(CHAN_TRIG[i], OUTPUT);
    pinMode(CHAN_ECHO[i], INPUT);
    digitalWrite(CHAN_TRIG[i], LOW);
  }
  Serial.begin(115200);
  while (!Serial) { ; }
  Serial.print(F("# "));
  Serial.print(SO_CAM_BIEN);
  Serial.println(F(" cam bien sieu am gan tran"));
  Serial.println(F("# dinh dang: D <mm_chon> <so_cb_dat> <mm tung cam bien...>"));
}

void loop() {
  long mm[SO_CAM_BIEN];
  long chon = -1;
  uint8_t dat = 0;

  // Quet LAN LUOT tung cam bien, khong bao gio ban cung luc - neu ban cung luc
  // thi song cua cai nay se bi cai kia nghe nham thanh tieng vong cua chinh no.
  for (uint8_t i = 0; i < SO_CAM_BIEN; i++) {
    mm[i] = doMotCamBien(i);
    if (mm[i] > 0) {
      dat++;
      if (chon < 0 || mm[i] < chon) chon = mm[i];   // gan nhat = dinh dau
    }
  }

  Serial.print(F("D "));
  Serial.print(chon);
  Serial.print(' ');
  Serial.print(dat);
  for (uint8_t i = 0; i < SO_CAM_BIEN; i++) {
    Serial.print(' ');
    Serial.print(mm[i]);
  }
  Serial.println();
}
