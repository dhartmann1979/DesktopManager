/* LogitechLed.dll: das Ziel, das LogitechLedEnginesWrapper.dll in Spielen über die Registry findet. Farben kommen in Prozent. */
#include "bruecke.h"
#include "tabellen.h"

static uint32_t saved_keys[KEYS], saved_base;
static int target = 7;

static uint32_t percent(int r, int g, int b)
{
#define PART(v) ((v) < 0 ? 0 : (v) > 100 ? 255 : (v) * 255 / 100)
    return RGB24(PART(r), PART(g), PART(b));
}

static int by_scan(int code)
{
    if (code >= 0xFFF1 && code <= 0xFFF9) return KEY_G + code - 0xFFF0;
    if (code == 0xFFFF1 || code == 0xFFFF2) return KEY_LOGO;
    for (size_t i = 0; i < sizeof scans / sizeof *scans; i++)
        if (scans[i].code == code) return scans[i].usage;
    return -1;
}

static bool paint(int key, uint32_t color)
{
    if (key < 0 || key >= KEYS) return false;
    EnterCriticalSection(&lock);
    keys[key] = color;
    LeaveCriticalSection(&lock);
    send_colors();
    return true;
}

EXPORT bool LogiLedInit(void) { start("logitech"); return true; }
EXPORT bool LogiLedInitWithName(const char *name) { (void)name; return LogiLedInit(); }
EXPORT bool LogiLedGetSdkVersion(int *major, int *minor, int *build)
{
    if (major) *major = 9;
    if (minor) *minor = 0;
    if (build) *build = 0;
    return true;
}
EXPORT bool LogiLedGetConfigOptionNumber(const wchar_t *path, double *value) { (void)path; (void)value; return false; }
EXPORT bool LogiLedGetConfigOptionBool(const wchar_t *path, bool *value) { (void)path; (void)value; return false; }
EXPORT bool LogiLedGetConfigOptionColor(const wchar_t *path, int *r, int *g, int *b) { (void)path; (void)r; (void)g; (void)b; return false; }
EXPORT bool LogiLedGetConfigOptionRect(const wchar_t *path, int *x, int *y, int *w, int *h) { (void)path; (void)x; (void)y; (void)w; (void)h; return false; }
EXPORT bool LogiLedGetConfigOptionString(const wchar_t *path, wchar_t *value, int size) { (void)path; (void)value; (void)size; return false; }
EXPORT bool LogiLedGetConfigOptionKeyInput(const wchar_t *path, wchar_t *value, int size) { (void)path; (void)value; (void)size; return false; }
EXPORT bool LogiLedGetConfigOptionSelect(const wchar_t *path, wchar_t *value, int *size, const wchar_t *values, int length)
{ (void)path; (void)value; (void)size; (void)values; (void)length; return false; }
EXPORT bool LogiLedGetConfigOptionRange(const wchar_t *path, int *value, int low, int high) { (void)path; (void)value; (void)low; (void)high; return false; }
EXPORT bool LogiLedSetConfigOptionLabel(const wchar_t *path, wchar_t *label) { (void)path; (void)label; return true; }

EXPORT bool LogiLedSetTargetDevice(int kinds) { target = kinds; return true; }

EXPORT bool LogiLedSaveCurrentLighting(void)
{
    EnterCriticalSection(&lock);
    memcpy(saved_keys, keys, sizeof keys);
    saved_base = base;
    LeaveCriticalSection(&lock);
    return true;
}

EXPORT bool LogiLedRestoreLighting(void)
{
    clear_colors();
    send_colors();
    return true;
}

EXPORT bool LogiLedSetLighting(int r, int g, int b)
{
    EnterCriticalSection(&lock);
    base = percent(r, g, b);
    if (target & 4) for (int i = 0; i < KEYS; i++) keys[i] = NO_COLOR;
    LeaveCriticalSection(&lock);
    send_colors();
    return true;
}

EXPORT bool LogiLedSetLightingForTargetZone(int device, int zone, int r, int g, int b)
{
    static const char *kinds[] = {[0] = NULL, [3] = "mouse", [4] = "mousemat", [8] = "headset", [14] = "other"};
    static const float spots[][2] = {{0.5f, 0.5f}, {0.5f, 0.82f}, {0.5f, 0.25f}, {0.0f, 0.5f}, {0.99f, 0.5f}};
    if (device == 0) {
        EnterCriticalSection(&lock);
        for (int i = 0; i < 0x100; i++) keys[i] = percent(r, g, b);
        LeaveCriticalSection(&lock);
    } else {
        const char *kind = device > 0 && device < 15 ? kinds[device] : NULL;
        if (!kind || zone < 0) return false;
        int place = (device % 4) * 5 + zone % 5;
        EnterCriticalSection(&lock);
        zones[place] = (Zone){kind, spots[zone % 5][0], spots[zone % 5][1], percent(r, g, b)};
        LeaveCriticalSection(&lock);
    }
    send_colors();
    return true;
}

/* Blinken und Pulsieren: einmal die Farbe, danach wieder der alte Stand */
typedef struct { uint32_t color, first, second; int key, wait; } Flash;
static LONG turn;

static DWORD WINAPI flash(void *raw)
{
    Flash f = *(Flash *)raw;
    free(raw);
    LONG mine = turn;
    uint32_t before;
    EnterCriticalSection(&lock);
    before = f.key < 0 ? base : keys[f.key];
    LeaveCriticalSection(&lock);
    DWORD end = GetTickCount() + (f.first ? f.first : 3600000);
    for (int on = 1; (int)(end - GetTickCount()) > 0 && turn == mine; on = !on) {
        EnterCriticalSection(&lock);
        *(f.key < 0 ? &base : &keys[f.key]) = on ? f.color : f.second;
        LeaveCriticalSection(&lock);
        send_colors();
        Sleep(f.wait < 50 ? 50 : f.wait);
    }
    EnterCriticalSection(&lock);
    *(f.key < 0 ? &base : &keys[f.key]) = before;
    LeaveCriticalSection(&lock);
    send_colors();
    return 0;
}

static bool blink(int key, uint32_t color, uint32_t other, int length, int wait)
{
    if (key >= KEYS) return false;
    Flash *f = malloc(sizeof *f);
    if (!f) return false;
    *f = (Flash){color, length, other, key, wait};
    HANDLE thread = CreateThread(NULL, 0, flash, f, 0, NULL);
    if (!thread) { free(f); return false; }
    CloseHandle(thread);
    return true;
}

EXPORT bool LogiLedFlashLighting(int r, int g, int b, int length, int wait) { return blink(-1, percent(r, g, b), 0, length, wait); }
EXPORT bool LogiLedPulseLighting(int r, int g, int b, int length, int wait) { return blink(-1, percent(r, g, b), 0, length, wait * 4); }
EXPORT bool LogiLedStopEffects(void) { InterlockedIncrement(&turn); return true; }
EXPORT bool LogiLedFlashSingleKey(int key, int r, int g, int b, int length, int wait)
{ return by_scan(key) >= 0 && blink(by_scan(key), percent(r, g, b), 0, length, wait); }
EXPORT bool LogiLedPulseSingleKey(int key, int r, int g, int b, int r2, int g2, int b2, int length, bool endless)
{ return by_scan(key) >= 0 && blink(by_scan(key), percent(r2, g2, b2), percent(r, g, b), endless ? 0 : length, 500); }
EXPORT bool LogiLedStopEffectsOnKey(int key) { (void)key; return LogiLedStopEffects(); }

EXPORT bool LogiLedSetLightingFromBitmap(unsigned char *bitmap)
{
    if (!bitmap) return false;
    EnterCriticalSection(&lock);
    for (size_t i = 0; i < sizeof bits / sizeof *bits; i++) {
        const unsigned char *at = bitmap + bits[i].code; /* Blau, Grün, Rot, Deckkraft */
        if (!excluded[bits[i].usage]) keys[bits[i].usage] = RGB24(at[2], at[1], at[0]);
    }
    LeaveCriticalSection(&lock);
    send_colors();
    return true;
}

EXPORT bool LogiLedExcludeKeysFromBitmap(int *list, int count)
{
    memset(excluded, 0, sizeof excluded);
    for (int i = 0; list && i < count; i++) if (by_scan(list[i]) >= 0) excluded[by_scan(list[i])] = 1;
    return true;
}

EXPORT bool LogiLedSetLightingForKeyWithScanCode(int code, int r, int g, int b) { return paint(by_scan(code), percent(r, g, b)); }
EXPORT bool LogiLedSetLightingForKeyWithHidCode(int code, int r, int g, int b) { return code > 0 && code < 0x100 && paint(code, percent(r, g, b)); }
EXPORT bool LogiLedSetLightingForKeyWithQuartzCode(int code, int r, int g, int b) { (void)code; (void)r; (void)g; (void)b; return false; }
EXPORT bool LogiLedSetLightingForKeyWithKeyName(int key, int r, int g, int b) { return paint(by_scan(key), percent(r, g, b)); }

EXPORT bool LogiLedSaveLightingForKey(int key)
{
    int at = by_scan(key);
    if (at >= 0) saved_keys[at] = keys[at];
    return at >= 0;
}
EXPORT bool LogiLedRestoreLightingForKey(int key) { int at = by_scan(key); return at >= 0 && paint(at, saved_keys[at]); }

EXPORT void LogiLedShutdown(void)
{
    LogiLedStopEffects();
    clear_colors();
    send_colors();
}
