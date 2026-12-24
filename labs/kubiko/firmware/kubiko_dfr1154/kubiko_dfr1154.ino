// DFR1154, Arduino-ESP32 3.2.1, USB CDC on boot, OPI PSRAM.
#include <Arduino.h>
#include <ESP_I2S.h>
#include <esp_camera.h>
#include <img_converters.h>

constexpr unsigned chunkSize = 2048;
constexpr unsigned maxPCM = 8 * 1024 * 1024;

void sendBlob(const uint8_t *data, size_t size) {
  Serial.printf("DATA %u\n", unsigned(size));
  while (size) {
    size_t sent = Serial.write(data, min(size, size_t(chunkSize)));
    if (!sent) return;
    data += sent;
    size -= sent;
  }
}

void recordMic() {
  I2SClass mic;
  mic.setPinsPdmRx(38, 39);
  if (!mic.begin(I2S_MODE_PDM_RX, 16000, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO)) {
    Serial.println("ERR microphone");
    return;
  }
  size_t bytes = 0;
  digitalWrite(3, HIGH);
  uint8_t *wav = mic.recordWAV(5, &bytes);
  digitalWrite(3, LOW);
  mic.end();
  if (wav && bytes) sendBlob(wav, bytes);
  else Serial.println("ERR enregistrement");
  free(wav);
}

void snapshot() {
  camera_config_t c = {};
  c.pin_pwdn = c.pin_reset = -1;
  c.pin_xclk = 5;
  c.pin_sccb_sda = 8;
  c.pin_sccb_scl = 9;
  c.pin_d0 = 16; c.pin_d1 = 18; c.pin_d2 = 21; c.pin_d3 = 17;
  c.pin_d4 = 14; c.pin_d5 = 7; c.pin_d6 = 6; c.pin_d7 = 4;
  c.pin_vsync = 1; c.pin_href = 2; c.pin_pclk = 15;
  c.xclk_freq_hz = 20000000;
  c.pixel_format = PIXFORMAT_RGB565;  // GC2145, conversion JPEG en mémoire
  c.frame_size = FRAMESIZE_QVGA;
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.fb_count = 1;
  if (esp_camera_init(&c) != ESP_OK) {
    Serial.println("ERR camera");
    return;
  }
  camera_fb_t *frame = esp_camera_fb_get();
  uint8_t *jpeg = nullptr;
  size_t length = 0;
  bool ok = frame && frame2jpg(frame, 80, &jpeg, &length);
  if (frame) esp_camera_fb_return(frame);
  esp_camera_deinit();
  if (ok) sendBlob(jpeg, length);
  else Serial.println("ERR capture");
  free(jpeg);
}

void playPCM(unsigned rate, unsigned remaining) {
  I2SClass speaker;
  speaker.setPins(45, 46, 42);
  if (!speaker.begin(I2S_MODE_STD, rate, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO)) {
    Serial.println("ERR haut-parleur");
    return;
  }
  uint8_t buffer[chunkSize];
  while (remaining) {
    unsigned count = min(remaining, chunkSize);
    Serial.printf("NEXT %u\n", count);
    if (Serial.readBytes(buffer, count) != count || speaker.write(buffer, count) != count) {
      Serial.println("ERR lecture interrompue");
      return;
    }
    remaining -= count;
  }
  // Laisser les derniers échantillons sortir du DMA avant de fermer I2S.
  memset(buffer, 0, sizeof(buffer));
  for (int i = 0; i < 8; ++i) speaker.write(buffer, sizeof(buffer));
  speaker.end();
  Serial.println("OK");
}

void setup() {
  pinMode(3, OUTPUT);
  Serial.setRxBufferSize(4096);
  Serial.begin(115200);
  Serial.setTimeout(3000);
}

void loop() {
  if (!Serial.available()) { delay(1); return; }
  String command = Serial.readStringUntil('\n');
  unsigned rate, length;
  if (command == "HELLO") Serial.println("KUBIKO DFR1154 1");
  else if (command == "REC") recordMic();
  else if (command == "PHOTO") snapshot();
  else if (sscanf(command.c_str(), "PLAY %u %u", &rate, &length) == 2 &&
           rate >= 8000 && rate <= 48000 && length && length <= maxPCM && length % 2 == 0) {
    playPCM(rate, length);
  } else Serial.println("ERR commande");
}
