/*
  Wemos D1 (ESP8266) - CAU NOI khong day, cam vao may tinh qua USB.

  Nhiem vu duy nhat: nhan goi ESP-NOW tu ESP32 ngoai cong roi in nguyen van ra
  cong Serial. May tinh nhin thay mot cong COM binh thuong, khong he biet du
  lieu den bang song hay bang day - nho vay toan bo code Python chay nguyen.

  ---------------------------------------------------------------------------
  NOI DAY: khong co gi ca. Chi cam cap USB vao may tinh - cap nay vua cap dien
  vua truyen du lieu. KHONG cam them adapter 5V, se la cap dien tu hai nguon.

  ---------------------------------------------------------------------------
  GHEP DOI VOI ESP32
  Luc khoi dong, board in ra dia chi MAC cua chinh no. Dia chi do phai duoc
  chep vao sketch cua ESP32 (bien MAC_CAU_NOI) thi ESP32 moi biet gui cho ai.

  Dia chi do duoc o may nay: bc:dd:c2:25:41:ea

  ---------------------------------------------------------------------------
  KENH SONG phai GIONG NHAU o ca hai ben, neu khong thi khong bao gio nhan duoc.
*/

#include <ESP8266WiFi.h>
#include <espnow.h>

extern "C" {
#include "user_interface.h"
}

const uint8_t KENH = 1;

unsigned long so_goi = 0;
unsigned long goi_cuoi = 0;

// Duoc goi NGAY khi co goi den. Giu that ngan - moi viec nang deu lam o loop().
void khiNhanGoi(uint8_t *mac, uint8_t *du_lieu, uint8_t dai) {
  static char dem[250];
  if (dai >= sizeof(dem)) dai = sizeof(dem) - 1;
  memcpy(dem, du_lieu, dai);
  dem[dai] = '\0';

  // In nguyen van dong ma ESP32 gui sang - may tinh doc nhu doc cong COM thuong
  Serial.println(dem);

  so_goi++;
  goi_cuoi = millis();
}

void setup() {
  Serial.begin(115200);
  delay(300);

  WiFi.mode(WIFI_STA);
  WiFi.disconnect();                 // khong noi vao router nao ca
  wifi_set_channel(KENH);

  Serial.println();
  Serial.println(F("# Wemos D1 - cau noi ESP-NOW"));
  Serial.print(F("# MAC cua cau noi (chep vao sketch ESP32): "));
  Serial.println(WiFi.macAddress());
  Serial.print(F("# kenh song: "));
  Serial.println(KENH);

  if (esp_now_init() != 0) {
    Serial.println(F("# LOI: khong khoi dong duoc ESP-NOW"));
    return;
  }
  // COMBO thay vi SLAVE: nhan on dinh hon khi ben gui la ESP32
  esp_now_set_self_role(ESP_NOW_ROLE_COMBO);
  esp_now_register_recv_cb(khiNhanGoi);

  Serial.println(F("# san sang, dang cho goi tu ESP32"));
}

void loop() {
  // Bao cho may tinh biet cau noi con song, ke ca khi ESP32 im lang.
  // Dong nay bat dau bang '#' nen cac chuong trinh Python deu bo qua.
  static unsigned long lan_cuoi = 0;
  unsigned long gio = millis();
  if (gio - lan_cuoi >= 2000) {
    lan_cuoi = gio;
    Serial.print(F("# cau noi song | da nhan "));
    Serial.print(so_goi);
    Serial.print(F(" goi | goi gan nhat "));
    if (goi_cuoi == 0) {
      Serial.println(F("chua co"));
    } else {
      Serial.print((gio - goi_cuoi) / 1000.0, 1);
      Serial.println(F(" giay truoc"));
    }
  }
  delay(10);
}
