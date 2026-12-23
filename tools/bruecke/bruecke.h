/* Gemeinsamer Teil der Brücken: schickt den neuesten Stand als JSON-Zeilen an DesktopManager. */
#pragma once
#include <winsock2.h>
#include <windows.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define EXPORT __declspec(dllexport)
#define NO_COLOR 0xFFFFFFFFu
#define RGB24(r, g, b) (((uint32_t)(r) & 255) << 16 | ((uint32_t)(g) & 255) << 8 | ((uint32_t)(b) & 255))

/* Tasten nach HID-Code, dazu G-Tasten und Logo */
#define KEYS 0x120
#define KEY_G 0x100
#define KEY_LOGO 0x110
#define ZONES 32

typedef struct { const char *kind; float x, y; uint32_t color; } Zone;

extern CRITICAL_SECTION lock; /* schützt alles Folgende */
extern uint32_t keys[KEYS], base;
extern Zone zones[ZONES];

void start(const char *api);              /* einmal je Spiel, danach ohne Wirkung */
void send_line(int slot, char *line);     /* übernimmt line; je Platz zählt nur die neueste */
void send_colors(void);                   /* keys, base und zones als Bild, höchstens 30-mal je Sekunde */
void clear_colors(void);
char *text(const char *format, ...);
