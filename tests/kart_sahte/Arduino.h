// Kart yazilimini bilgisayarda derleyip sinamak icin en kucuk sahte Arduino. Pinler sahte, yazilim gercek:
// 9. pindeki lamba A0'daki isik sensorunu aydinlatir.
#pragma once
#include <stdint.h>
#include <stdio.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
enum { LOW, HIGH, INPUT, OUTPUT, INPUT_PULLUP, A0 = 14 };
static int pin_[32];
inline void pinMode(int, int) {}
inline void analogWrite(int p, int v) { pin_[p] = v; }
inline void digitalWrite(int p, int v) { pin_[p] = v; }
inline int analogRead(int) { static int n = 0; n = (n + 5) % 7; return 100 + pin_[9] * 3 + n; }
inline int digitalRead(int) { return HIGH; }
struct Seri {
  int c = -1;
  void begin(long) {}
  int available() { return c >= 0; }
  int read() { int x = c; c = -1; return x; }
  void write(uint8_t b) { putchar(b); }
  void print(const char *s) { fputs(s, stdout); }
};
static Seri Serial;
void setup();
void loop();
int main() {
#ifdef _WIN32
  _setmode(0, _O_BINARY); _setmode(1, _O_BINARY);
#endif
  setup();
  for (int c; (c = getchar()) != EOF;) { Serial.c = c; loop(); if (c == '\n') fflush(stdout); }
}
