// Kartin Bluetooth kolunu bilgisayarda derlemek icin en kucuk sahte kitaplik: her soz gercek kitapliktaki imzayla.
// Gelen baytlar standart giristen, giden bildirimler standart cikisa.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <string>
inline void delay(unsigned long) {}
class BLEDescriptor {};
class BLECharacteristic;
class BLECharacteristicCallbacks { public: virtual ~BLECharacteristicCallbacks() {} virtual void onWrite(BLECharacteristic *) {} };
class BLECharacteristic {
  std::string v_;
  BLECharacteristicCallbacks *g_ = nullptr;
 public:
  static const uint32_t PROPERTY_WRITE = 8, PROPERTY_WRITE_NR = 32, PROPERTY_NOTIFY = 16;
  void addDescriptor(BLEDescriptor *) {}
  void setCallbacks(BLECharacteristicCallbacks *g) { g_ = g; }
  void setValue(uint8_t *d, size_t n) { v_.assign((char *)d, n); }
  uint8_t *getData() { return (uint8_t *)&v_[0]; }
  size_t getLength() { return v_.size(); }
  void notify() { if (v_.size() > 20) putchar('!'); fwrite(v_.data(), 1, v_.size(), stdout); }
  void gelsin(const std::string &s) { v_ = s; g_->onWrite(this); }
};
class BLEServer;
class BLEServerCallbacks { public: virtual ~BLEServerCallbacks() {} virtual void onDisconnect(BLEServer *) {} };
class BLEService {
 public:
  BLECharacteristic yaz, oku;
  BLECharacteristic *createCharacteristic(const char *, uint32_t p) { return p == BLECharacteristic::PROPERTY_NOTIFY ? &oku : &yaz; }
  void start() {}
};
class BLEServer {
 public:
  BLEService s;
  void setCallbacks(BLEServerCallbacks *) {}
  BLEService *createService(const char *) { return &s; }
};
class BLEAdvertising { public: void addServiceUUID(const char *) {} };
struct BLEDevice {
  static BLEServer *sunucu() { static BLEServer s; return &s; }
  static void init(const char *) {}
  static BLEServer *createServer() { return sunucu(); }
  static BLEAdvertising *getAdvertising() { static BLEAdvertising a; return &a; }
  static void startAdvertising() {}
};
