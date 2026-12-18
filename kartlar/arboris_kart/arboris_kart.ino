// Arboris kart yazilimi (ESP32, Arduino Uno/Nano/Mega ve benzerleri)
//
// Kartina neyi nereye bagladigini asagidaki PARCALAR tablosuna yaz, karta yukle, USB ile bilgisayara tak.
// Gerisini Arboris yapar: kanallari okur, deneyerek neyin neyi etkiledigini bulur, calisanlari dugme yapar.
//
// DIKKAT: motor, role, pompa gibi parcalari pinden dogrudan besleme; surucu devresi kullan. Sebeke gerilimi
// (220 V) baglama. Arboris "Dikkatli" modda yalnizca senin sectigin kanallari dener.
//
// English: list your parts in the PARCALAR table, upload, plug in over USB. Arboris does the rest. Never drive
// motors or relays straight from a pin, and never connect mains voltage.

#include <Arduino.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum Tur { ACIK_KAPALI, PARLAKLIK, ANALOG_SENSOR, DUGME };  // dijital cikis, PWM cikis, analog giris, dijital giris

struct Parca {
  const char *ad;      // kisa ad: harf, rakam, alt cizgi; bosluk yok
  const char *etiket;  // dugmenin ustunde gorunecek ad
  uint8_t pin;
  Tur tur;
  int ust;             // en yuksek deger (analog sensor: Uno'da 1023, ESP32'de 4095)
  int baslangic;       // cikislarin acilis degeri
  bool hafif;          // denenmesi zararsiz mi ("Zararsizlari sec" bunu isaretler)
};

// ---- BURAYI KENDI KARTINA GORE DEGISTIR ----
const char KIMLIK[] = "kartim-1";      // her kartina baska bir ad ver; bosluk yok
const char KART_ADI[] = "Benim kartim";
#if defined(ESP32)
// Klasik ESP32: 6-11 arasi pinler kartin kendi bellegine baglidir, KULLANMA. 34-39 yalnizca giristir.
// S3, C3 gibi turlerde pinler farklidir; kartinin pin semasina bak.
const Parca PARCALAR[] = {
  {"led",   "Lamba",         25, PARLAKLIK,     255,  0, true},
  {"role",  "Role",          26, ACIK_KAPALI,   1,    0, false},
  {"isik",  "Isik sensoru",  34, ANALOG_SENSOR, 4095, 0, false},
  {"dugme", "Dugme",         27, DUGME,         1,    0, false},
};
#else  // Arduino Uno, Nano, Mega
const Parca PARCALAR[] = {
  {"led",   "Lamba",         9,  PARLAKLIK,     255,  0, true},
  {"role",  "Role",          7,  ACIK_KAPALI,   1,    0, false},
  {"isik",  "Isik sensoru",  A0, ANALOG_SENSOR, 1023, 0, false},
  {"dugme", "Dugme",         2,  DUGME,         1,    0, false},
};
#endif
// --------------------------------------------

const int ADET = sizeof(PARCALAR) / sizeof(PARCALAR[0]);
const int SATIR = 97;  // biriktirilecek en uzun satir + bitis
int deger[ADET];
char satir[SATIR];
int boy = 0;
bool tasti = false;

bool yazilir(int i) { return PARCALAR[i].tur == ACIK_KAPALI || PARCALAR[i].tur == PARLAKLIK; }

uint16_t crcEkle(uint16_t x, char c) {
  x ^= (uint16_t)((uint16_t)(uint8_t)c << 8);
  for (uint8_t i = 0; i < 8; i++) x = (x & 0x8000) ? (uint16_t)((x << 1) ^ 0x1021) : (uint16_t)(x << 1);
  return x;
}

// Cevap bellege sigdirilmaz, parca parca yazilir; saglama yazarken hesaplanir.
uint16_t cevapCrc;
void yaz(const char *s) {
  for (; *s; s++) { cevapCrc = crcEkle(cevapCrc, *s); Serial.write((uint8_t)*s); }
}
void yazSayi(long v) { char b[14]; snprintf(b, sizeof b, "%ld", v); yaz(b); }
void basla(long no) { cevapCrc = 0xFFFF; yazSayi(no); yaz(" "); }
void bitir() { char b[8]; snprintf(b, sizeof b, "*%04X\n", (unsigned)cevapCrc); Serial.print(b); }

void uygula(int i, long v) {
  if (v < 0) v = 0;
  if (v > PARCALAR[i].ust) v = PARCALAR[i].ust;
  deger[i] = (int)v;
  if (PARCALAR[i].tur == PARLAKLIK) analogWrite(PARCALAR[i].pin, deger[i]);
  else digitalWrite(PARCALAR[i].pin, deger[i] ? HIGH : LOW);
}

int okuParca(int i) {
  if (yazilir(i)) return deger[i];
  if (PARCALAR[i].tur == ANALOG_SENSOR) return analogRead(PARCALAR[i].pin);
  return digitalRead(PARCALAR[i].pin) == LOW ? 1 : 0;  // dugme GND'ye bagli: basilinca LOW
}

// "12 5" gibi bir sayi okur; sayi yoksa false
bool sayi(const char **p, long *v) {
  char *son;
  while (**p == ' ') (*p)++;
  *v = strtol(*p, &son, 10);
  if (son == *p || (*son && *son != ' ')) return false;
  *p = son;
  return true;
}

void isle() {
  char *yildiz = strrchr(satir, '*');
  if (!yildiz || strlen(yildiz + 1) != 4) return;  // bozuk satira cevap yok: Arboris yeniden sorar
  uint16_t x = 0xFFFF;
  for (const char *c = satir; c < yildiz; c++) x = crcEkle(x, *c);
  char *son;
  if (strtoul(yildiz + 1, &son, 16) != x || *son) return;
  *yildiz = 0;

  const char *p = satir;
  long no, i, v;
  if (!sayi(&p, &no)) return;
  while (*p == ' ') p++;
  basla(no);
  if (!strcmp(p, "TANI")) {
    yaz("KART 1 "); yaz(KIMLIK); yaz(" "); yazSayi(ADET); yaz(" "); yaz(KART_ADI);
  } else if (!strcmp(p, "OKU")) {
    yaz("D");
    for (int k = 0; k < ADET; k++) { yaz(" "); yazSayi(okuParca(k)); }
  } else if (!strncmp(p, "K ", 2) && (p += 2, sayi(&p, &i)) && !*p && i >= 0 && i < ADET) {
    const Parca &k = PARCALAR[i];
    yaz("K "); yazSayi(i); yaz(" "); yaz(k.ad); yaz(yazilir(i) ? " rw 0 " : " r 0 "); yazSayi(k.ust);
    yaz(k.hafif ? " 1 " : " 0 "); yaz(k.etiket);
  } else if (!strncmp(p, "YAZ ", 4) && (p += 4, sayi(&p, &i)) && sayi(&p, &v) && !*p && i >= 0 && i < ADET) {
    if (yazilir(i)) { uygula(i, v); yaz("T "); yazSayi(i); yaz(" "); yazSayi(deger[i]); }
    else yaz("H yazilamaz");
  } else {
    yaz("H anlamadim");
  }
  bitir();
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < ADET; i++) {
    if (yazilir(i)) { pinMode(PARCALAR[i].pin, OUTPUT); uygula(i, PARCALAR[i].baslangic); }
    else if (PARCALAR[i].tur == DUGME) pinMode(PARCALAR[i].pin, INPUT_PULLUP);
  }
}

void loop() {
  while (Serial.available() > 0) {  // parcalar satir sonuna kadar birikir, sonra birlestirilmis satir islenir
    char c = (char)Serial.read();
    if (c == '\n') {
      satir[boy] = 0;
      if (!tasti && boy) isle();
      boy = 0; tasti = false;
    } else if (c != '\r') {
      if (boy < SATIR - 1) satir[boy++] = c; else tasti = true;
    }
  }
}
