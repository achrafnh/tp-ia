// DFR1154, Arduino-ESP32 3.2.1, USB CDC on boot, OPI PSRAM.
#include <Arduino.h>
#include <ESP_I2S.h>
#include <ESP_SR.h>
#include <atomic>
#include <esp_camera.h>
#include <img_converters.h>
#include <WiFi.h>
#include <NetworkClientSecure.h>
#include <Preferences.h>

struct Pairing {
  char ssid[33], password[65], host[16], key[65];
};
static_assert(sizeof(Pairing) == 179);
Pairing pairing = {};
NetworkClientSecure server;
Stream *transport = &Serial;
bool waitingForButton = false;
bool buttonReleased = false;
uint32_t lastAttempt = 0;

constexpr unsigned chunkSize = 2048;
constexpr unsigned maxPCM = 8 * 1024 * 1024;

I2SClass wakeMic;
bool wakeRunning = false;
Stream *wakeTransport = nullptr;
std::atomic<bool> wakeDetected{false};

void onWakeEvent(sr_event_t event, int command_id, int phrase_id) {
  if (event == SR_EVENT_WAKEWORD) {
    wakeDetected.store(true);
  }
}

void stopWakeWord() {
  if (wakeRunning) {
    ESP_SR.end();
    wakeMic.end();
    wakeRunning = false;
  }
  wakeDetected.store(false);
  wakeTransport = nullptr;
}

void startWakeWord() {
  stopWakeWord();

  wakeMic.setPinsPdmRx(38, 39);
  wakeMic.setTimeout(1000);

  if (!wakeMic.begin(I2S_MODE_PDM_RX, 16000,
      I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO)) {
    transport->println("ERR wake microphone");
    return;
  }

  ESP_SR.onEvent(onWakeEvent);

  if (!ESP_SR.begin(wakeMic, nullptr, 0,
      SR_CHANNELS_MONO, SR_MODE_WAKEWORD)) {
    wakeMic.end();
    transport->println("ERR wakenet");
    return;
  }

  wakeTransport = transport;
  wakeRunning = true;
}

void sendBlob(const uint8_t *data, size_t size) {
  transport->printf("DATA %u\n", unsigned(size));
  while (size) {
    size_t sent = transport->write(data, min(size, size_t(chunkSize)));
    if (!sent) return;
    data += sent;
    size -= sent;
  }
}

void recordMic() {
  I2SClass mic;
  mic.setPinsPdmRx(38, 39);
  if (!mic.begin(I2S_MODE_PDM_RX, 16000, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO)) {
    transport->println("ERR microphone");
    return;
  }
  size_t bytes = 0;
  digitalWrite(3, HIGH);
  uint8_t *wav = mic.recordWAV(5, &bytes);
  digitalWrite(3, LOW);
  mic.end();
  if (wav && bytes) sendBlob(wav, bytes);
  else transport->println("ERR enregistrement");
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
    transport->println("ERR camera");
    return;
  }
  camera_fb_t *frame = esp_camera_fb_get();
  uint8_t *jpeg = nullptr;
  size_t length = 0;
  bool ok = frame && frame2jpg(frame, 80, &jpeg, &length);
  if (frame) esp_camera_fb_return(frame);
  esp_camera_deinit();
  if (ok) sendBlob(jpeg, length);
  else transport->println("ERR capture");
  free(jpeg);
}

void playPCM(unsigned rate, unsigned remaining) {
  I2SClass speaker;
  speaker.setPins(45, 46, 42);
  if (!speaker.begin(I2S_MODE_STD, rate, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO)) {
    transport->println("ERR haut-parleur");
    return;
  }
  uint8_t buffer[chunkSize];
  while (remaining) {
    unsigned count = min(remaining, chunkSize);
    transport->printf("NEXT %u\n", count);
    if (transport->readBytes(buffer, count) != count || speaker.write(buffer, count) != count) {
      transport->println("ERR lecture interrompue");
      return;
    }
    remaining -= count;
  }
  // Laisser les derniers échantillons sortir du DMA avant de fermer I2S.
  memset(buffer, 0, sizeof(buffer));
  for (int i = 0; i < 8; ++i) speaker.write(buffer, sizeof(buffer));
  speaker.end();
  transport->println("OK");
}

void startWifi() {
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(pairing.ssid, pairing.password);
  server.setPreSharedKey("kubiko-dfr1154", pairing.key);
  server.setHandshakeTimeout(5);
}

void provision() {
  Pairing next = {};
  Serial.println("CONFIG");
  if (Serial.readBytes(reinterpret_cast<char *>(&next), sizeof(next)) != sizeof(next) ||
      !next.ssid[0] || next.ssid[32] || next.password[64] || !next.host[0] ||
      next.host[15] || next.key[64] || strspn(next.key, "0123456789abcdef") != 64) {
    Serial.println("ERR configuration");
    return;
  }
  Preferences prefs;
  if (!prefs.begin("kubiko", false) || prefs.putBytes("wifi1", &next, sizeof(next)) != sizeof(next)) {
    Serial.println("ERR stockage");
    return;
  }
  prefs.end();
  server.stop();
  waitingForButton = false;
  pairing = next;
  Serial.println("OK");
  startWifi();
}

void setup() {
  pinMode(3, OUTPUT);
  Serial.setRxBufferSize(4096);
  Serial.begin(115200);
  Serial.setTimeout(3000);
  pinMode(0, INPUT_PULLUP);
  Preferences prefs;
  if (prefs.begin("kubiko", true) && prefs.getBytesLength("wifi1") == sizeof(pairing) &&
      prefs.getBytes("wifi1", &pairing, sizeof(pairing)) == sizeof(pairing)) {
    startWifi();
  }
}

void loop() {
  if (wakeRunning && wakeDetected.exchange(false)) {
    Stream *target = wakeTransport;
    stopWakeWord();
    if (target == &Serial || server.connected()) {
      target->println("TALK");
    }
  }

  if (Serial.available()) {
    transport = &Serial;
  } else if (server.connected()) {
    if (waitingForButton) {
      if (digitalRead(0) == HIGH) buttonReleased = true;
      else if (buttonReleased) {
        waitingForButton = false;
        server.println("TALK");
      }
    }
    if (!server.available()) { delay(2); return; }
    transport = &server;
  } else {
    waitingForButton = false;
    if (pairing.host[0] && WiFi.status() == WL_CONNECTED && millis() - lastAttempt >= 5000) {
      server.stop();
      lastAttempt = millis();
      // Dans le core 3.2.1 la surcharge PSK prépare la session TLS.
      // Terminer sa négociation avant de lire la moindre commande.
      server.setPlainStart();
      if (server.connect(pairing.host, 8465, 3000) && !server.startTLS()) server.stop();
    }
    delay(2);
    return;
  }
  String command = transport->readStringUntil('\n');
  unsigned rate, length;
  if (command == "WIFI1" && transport == &Serial) provision();
  else if (command == "WAKE") {
    startWakeWord();
  }
  else if (command == "WAIT" && transport == &server) {
    waitingForButton = true;
    buttonReleased = digitalRead(0) == HIGH;
  }
  else if (command == "HELLO") transport->println("KUBIKO DFR1154 1");
  else if (command == "REC") {
    stopWakeWord();
    recordMic();
  }
  else if (command == "PHOTO") snapshot();
  else if (sscanf(command.c_str(), "PLAY %u %u", &rate, &length) == 2 &&
           rate >= 8000 && rate <= 48000 && length && length <= maxPCM && length % 2 == 0) {
    playPCM(rate, length);
  } else transport->println("ERR commande");
}
