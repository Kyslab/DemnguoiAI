/*
  ESP32 tai cong - doc 2 cap cam bien quang (tia hong ngoai cat ngang loi di).

  Gui ket qua bang HAI duong cung luc:
    - ESP-NOW khong day sang cau noi Wemos cam o may tinh  (duong chinh)
    - cong USB cua chinh ESP32                             (de doi chieu / go roi)
  Hai duong gui y het nhau, nen cam USB vao ESP32 van thay duoc moi thu.

  ---------------------------------------------------------------------------
  NOI DAY
      Tia  70 cm:  COM -> GND cua ESP32 ,  OUT -> GPIO 13
      Tia 100 cm:  COM -> GND cua ESP32 ,  OUT -> GPIO 25
      Tia 120 cm:  COM -> GND cua ESP32 ,  OUT -> GPIO 26

  Tia 70 cm la tia THAP NHAT: no bat duoc ca tre nho duoi 1 m, va chinh no mo
  dau mot luot di qua. Khong co no thi tre duoi 1 m khong cat tia nao ca va he
  thong khong he biet co nguoi vua di qua.

  Jumper tren CA HAI bo thu phai o vi tri OUT-NC (khong phai OUT-NO mac dinh).
  Voi NC thi:
      thong tia  -> tiep diem DONG -> chan doc LOW
      cat tia    -> tiep diem HO   -> chan doc HIGH
      mat dien / dut day -> HO mai mai -> phan mem bao su co
  Nguon 12V cua cam bien KHONG noi gi voi ESP32: tiep diem ro-le la cong tac
  co khi, cach ly hoan toan ve dien.

  ---------------------------------------------------------------------------
  VI SAO DUNG NGAT PHAN CUNG
  Nguoi di nhanh co the cat tia chi trong ~100ms. Neu doc bang vong lap thi
  moi viec khac (gui song, cho doi) deu co the lam lo mat canh do. Ngat phan
  cung ghi lai thoi diem NGAY LUC canh xay ra, khong phu thuoc vong lap dang
  ban gi. Nho vay moc thoi gian van dung ke ca khi goi tin bi tre tren duong.

  ---------------------------------------------------------------------------
  GUI RA (ca hai duong), Serial 115200:
      Q <ms> <tia> <trang_thai>   mot lan doi trang thai
                                  tia: 100 hoac 120
                                  trang_thai: 1 = dang bi cat, 0 = da thong lai
      N <ms> <loi> <t70> <t100> <t120>
                                  nhip tim moi 500ms. <loi> = so goi gui that bai.
                                  Phan trang thai de CUOI de them tia khong vo
                                  dinh dang cu.
      L <ms> <tia>                tia bi cat qua lau -> nghi la SU CO

  Vi du:
      Q 48213 100 1    luc 48.213 giay, tia 100cm bi cat
      Q 48450 120 1    237ms sau, tia 120cm cung bi cat -> nguoi cao >=120
      Q 48690 120 0    tia 120 thong lai
      Q 48755 100 0    tia 100 thong lai -> het mot luot di qua
*/

#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

// ---- Cau hinh cam bien ----
// Xep theo DO CAO TANG DAN - phan phan loai bac ve dua vao thu tu nay.
const uint8_t SO_TIA = 3;
const uint8_t CHAN[SO_TIA]    = { 13, 25, 26 };   // GPIO
const uint16_t MOC_CM[SO_TIA] = { 70, 100, 120 }; // do cao lap dat (cm)

// Doi thanh false neu jumper de o OUT-NO thay vi OUT-NC.
const bool CAT_TIA_LA_MUC_CAO = true;

// Ro-le co khi nay vai mili giay moi lan dong mo. Bo qua canh trong khoang nay,
// NHUNG van giu moc thoi gian cua canh DAU TIEN - khong mat do chinh xac.
const unsigned long CHONG_DOI_MS = 15;

// Tia bi cat lien tuc qua lau thi khong con la nguoi di qua nua: nhieu kha nang
// dau phat mat dien, dut day, hoac co vat chan co dinh.
const unsigned long NGUONG_SU_CO_MS = 5000;

const unsigned long NHIP_TIM_MS = 500;

// ---- Cau hinh khong day ----
// MAC cua cau noi Wemos. Doc duoc khi nap sketch cau_noi_wemos va xem Serial.
uint8_t MAC_CAU_NOI[6] = { 0xBC, 0xDD, 0xC2, 0x25, 0x41, 0xEA };

// Phai GIONG het ben cau noi, khac kenh thi khong bao gio nhan duoc goi nao.
const uint8_t KENH = 1;

bool co_khong_day = false;
volatile unsigned long goi_loi = 0;

// ---- Trang thai dung chung giua ngat va vong lap ----
volatile bool dang_cat[SO_TIA]          = { false, false, false };
volatile unsigned long moc_canh[SO_TIA] = { 0, 0, 0 };  // thoi diem canh gan nhat
volatile bool co_canh_moi[SO_TIA]       = { false, false, false };
volatile bool canh_la_cat[SO_TIA]       = { false, false, false };

unsigned long bat_dau_cat[SO_TIA] = { 0, 0, 0 };
bool da_bao_su_co[SO_TIA]         = { false, false, false };
unsigned long nhip_tim_cuoi = 0;

portMUX_TYPE khoa = portMUX_INITIALIZER_UNLOCKED;

void IRAM_ATTR xuLyNgat(void *arg) {
  uint32_t i = (uint32_t)arg;
  unsigned long gio = millis();

  portENTER_CRITICAL_ISR(&khoa);
  // Trong khoang chong doi thi bo qua - day la tiep diem dang nay, khong phai
  // nguoi moi di qua.
  if (gio - moc_canh[i] >= CHONG_DOI_MS) {
    bool muc = digitalRead(CHAN[i]);
    bool cat = CAT_TIA_LA_MUC_CAO ? muc : !muc;
    if (cat != dang_cat[i]) {
      dang_cat[i]    = cat;
      moc_canh[i]    = gio;
      canh_la_cat[i] = cat;
      co_canh_moi[i] = true;
    }
  }
  portEXIT_CRITICAL_ISR(&khoa);
}

// Chu ky ham nay doi theo phien ban nhan ESP32: tu 3.x nhan wifi_tx_info_t
// thay vi dia chi MAC. Chi can biet goi do thanh cong hay khong.
void khiGuiXong(const wifi_tx_info_t *tin, esp_now_send_status_t tt) {
  if (tt != ESP_NOW_SEND_SUCCESS) goi_loi++;
}

// Gui mot dong ra CA HAI duong: khong day va USB.
void phat(const char *dong) {
  Serial.println(dong);
  if (co_khong_day) {
    esp_now_send(MAC_CAU_NOI, (const uint8_t *)dong, strlen(dong));
  }
}

void setup() {
  Serial.begin(115200);
  delay(300);

  for (uint32_t i = 0; i < SO_TIA; i++) {
    pinMode(CHAN[i], INPUT_PULLUP);
    bool muc = digitalRead(CHAN[i]);
    dang_cat[i] = CAT_TIA_LA_MUC_CAO ? muc : !muc;
    attachInterruptArg(digitalPinToInterrupt(CHAN[i]), xuLyNgat, (void *)i, CHANGE);
  }

  Serial.println();
  Serial.print(F("# ESP32 cong quang - "));
  Serial.print(SO_TIA);
  Serial.println(F(" tia"));
  Serial.print(F("# "));
  for (uint8_t i = 0; i < SO_TIA; i++) {
    if (i) Serial.print(F(" | "));
    Serial.print(F("tia "));
    Serial.print(MOC_CM[i]);
    Serial.print(F("cm -> GPIO "));
    Serial.print(CHAN[i]);
  }
  Serial.println();
  Serial.print(F("# jumper: "));
  Serial.println(CAT_TIA_LA_MUC_CAO ? F("OUT-NC (cat tia = HIGH)")
                                    : F("OUT-NO (cat tia = LOW)"));

  // ---- khong day ----
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();                 // khong noi vao router nao ca
  esp_wifi_set_channel(KENH, WIFI_SECOND_CHAN_NONE);
  Serial.print(F("# MAC cua ESP32: "));
  Serial.println(WiFi.macAddress());

  if (esp_now_init() != ESP_OK) {
    Serial.println(F("# LOI: khong khoi dong duoc ESP-NOW - chi con duong USB"));
  } else {
    esp_now_register_send_cb(khiGuiXong);
    esp_now_peer_info_t ban = {};
    memcpy(ban.peer_addr, MAC_CAU_NOI, 6);
    ban.channel = KENH;
    ban.encrypt = false;
    ban.ifidx = WIFI_IF_STA;
    if (esp_now_add_peer(&ban) != ESP_OK) {
      Serial.println(F("# LOI: khong ghep doi duoc voi cau noi"));
    } else {
      co_khong_day = true;
      Serial.print(F("# gui khong day toi "));
      for (int i = 0; i < 6; i++) {
        if (i) Serial.print(':');
        Serial.printf("%02X", MAC_CAU_NOI[i]);
      }
      Serial.print(F(" tren kenh "));
      Serial.println(KENH);
    }
  }

  Serial.println(F("# Q <ms> <tia> <1=cat,0=thong> | N <ms> <loi> <trang thai tung tia> | L <ms> <tia>"));
}

void loop() {
  char dong[96];

  // --- bao cac canh moi ---
  for (uint8_t i = 0; i < SO_TIA; i++) {
    bool moi, la_cat;
    unsigned long gio;
    portENTER_CRITICAL(&khoa);
    moi = co_canh_moi[i];
    la_cat = canh_la_cat[i];
    gio = moc_canh[i];
    co_canh_moi[i] = false;
    portEXIT_CRITICAL(&khoa);

    if (!moi) continue;

    // moc thoi gian LUC XAY RA, khong phai luc gui
    snprintf(dong, sizeof(dong), "Q %lu %u %d", gio, MOC_CM[i], la_cat ? 1 : 0);
    phat(dong);

    if (la_cat) {
      bat_dau_cat[i] = gio;
      da_bao_su_co[i] = false;
    }
  }

  // --- tia bi cat qua lau = su co, khong phai nguoi ---
  unsigned long gio = millis();
  for (uint8_t i = 0; i < SO_TIA; i++) {
    bool cat;
    portENTER_CRITICAL(&khoa);
    cat = dang_cat[i];
    portEXIT_CRITICAL(&khoa);
    if (cat && !da_bao_su_co[i] && gio - bat_dau_cat[i] > NGUONG_SU_CO_MS) {
      snprintf(dong, sizeof(dong), "L %lu %u", gio, MOC_CM[i]);
      phat(dong);
      da_bao_su_co[i] = true;
    }
  }

  // --- nhip tim: may tinh biet duong truyen con song ---
  if (gio - nhip_tim_cuoi >= NHIP_TIM_MS) {
    nhip_tim_cuoi = gio;
    bool tt[SO_TIA];
    portENTER_CRITICAL(&khoa);
    for (uint8_t i = 0; i < SO_TIA; i++) tt[i] = dang_cat[i];
    portEXIT_CRITICAL(&khoa);
    int n = snprintf(dong, sizeof(dong), "N %lu %lu", gio, goi_loi);
    for (uint8_t i = 0; i < SO_TIA && n > 0 && n < (int)sizeof(dong); i++) {
      n += snprintf(dong + n, sizeof(dong) - n, " %d", tt[i] ? 1 : 0);
    }
    phat(dong);
  }

  delay(2);
}
