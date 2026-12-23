/* CUESDK*.dll: Corsairs SDK bis Fassung 3. Drei Geräte: Tastatur, Maus, Headset. */
#include "bruecke.h"
#include "tabellen.h"

enum { CE_Success, CE_ServerNotFound, CE_NoControl, CE_ProtocolHandshakeMissing, CE_IncompatibleProtocol, CE_InvalidArguments };
typedef struct { int type; int leds; } ChannelDevice;
typedef struct { int leds, count; ChannelDevice *devices; } Channel;
typedef struct { int type; const char *model; int physical, logical, caps, leds, channels; Channel *channel; char id[128]; } Device;
typedef struct { int id; double top, left, height, width; } Position;
typedef struct { int count; Position *list; } Positions;
typedef struct { int id, r, g, b; } Led;
typedef struct { const char *sdk, *server; int sdk_protocol, server_protocol; bool breaking; } Details;

#define COUNT (int)(sizeof cue_old / sizeof *cue_old)
static const struct { int id; const char *kind; float x, y; } extras[] = {
    {148, "mouse", 0.5f, 0.82f}, {149, "mouse", 0.5f, 0.25f}, {150, "mouse", 0.0f, 0.5f}, {151, "mouse", 0.99f, 0.5f},
    {152, "headset", 0.13f, 0.65f}, {153, "headset", 0.87f, 0.65f},
};
static Device devices[] = {
    {2, "K95 RGB PLATINUM", 1, 1, 1, COUNT, 0, NULL, "desktopmanager-keyboard"},
    {1, "M65 RGB ELITE", 6, 0, 1, 4, 0, NULL, "desktopmanager-mouse"},
    {3, "VOID RGB ELITE", 0, 0, 1, 2, 0, NULL, "desktopmanager-headset"},
};
static Position places[COUNT + 6];
static Positions lists[4];
static int error;

static bool set(int size, const Led *leds)
{
    if (size < 0 || (size && !leds)) { error = CE_InvalidArguments; return false; }
    EnterCriticalSection(&lock);
    for (int i = 0; i < size; i++) {
        uint32_t color = RGB24(leds[i].r, leds[i].g, leds[i].b);
        if (leds[i].id > 0 && leds[i].id < 148)
            for (int k = 0; k < COUNT; k++) if (cue_old[k].code == leds[i].id) keys[cue_old[k].usage] = color;
        if (leds[i].id == 154) keys[KEY_LOGO] = color;
        for (int k = 0; k < 6; k++) if (extras[k].id == leds[i].id) zones[k] = (Zone){extras[k].kind, extras[k].x, extras[k].y, color};
    }
    LeaveCriticalSection(&lock);
    error = CE_Success;
    return true;
}

EXPORT Details CorsairPerformProtocolHandshake(void)
{
    start("corsair");
    return (Details){"3.0.378", "3.38.61", 6, 6, false};
}
EXPORT int CorsairGetLastError(void) { return error; }
EXPORT int CorsairGetDeviceCount(void) { return 3; }
EXPORT Device *CorsairGetDeviceInfo(int index) { return index >= 0 && index < 3 ? &devices[index] : NULL; }

static void fill(void)
{
    if (lists[3].count) return;
    for (int i = 0; i < COUNT; i++) places[i] = (Position){cue_old[i].code, cue_old[i].y * 19 - 9, cue_old[i].x * 19 - 9, 18, 18};
    for (int i = 0; i < 6; i++) places[COUNT + i] = (Position){extras[i].id, extras[i].y * 100, 460 + extras[i].x * 60, 10, 10};
    lists[0] = (Positions){COUNT, places};
    lists[1] = (Positions){4, places + COUNT};
    lists[2] = (Positions){2, places + COUNT + 4};
    lists[3] = (Positions){COUNT + 6, places};
}
EXPORT Positions *CorsairGetLedPositions(void) { fill(); return &lists[3]; }
EXPORT Positions *CorsairGetLedPositionsByDeviceIndex(int index) { fill(); return index >= 0 && index < 3 ? &lists[index] : NULL; }

EXPORT int CorsairGetLedIdForKeyName(char name)
{
    if (name >= 'a' && name <= 'z') name -= 32;
    int usage = name >= 'A' && name <= 'Z' ? 4 + name - 'A' : name >= '1' && name <= '9' ? 0x1E + name - '1' : name == '0' ? 0x27 : 0;
    for (int i = 0; usage && i < COUNT; i++) if (cue_old[i].usage == usage) return cue_old[i].code;
    return 0;
}

EXPORT bool CorsairSetLedsColors(int size, Led *leds) { bool ok = set(size, leds); send_colors(); return ok; }
typedef void (*Done)(void *context, bool result, int error);
EXPORT bool CorsairSetLedsColorsAsync(int size, Led *leds, Done done, void *context)
{
    bool ok = CorsairSetLedsColors(size, leds);
    if (done) done(context, ok, error);
    return ok;
}
EXPORT bool CorsairSetLedsColorsBufferByDeviceIndex(int index, int size, Led *leds) { (void)index; return set(size, leds); }
EXPORT bool CorsairSetLedsColorsFlushBuffer(void) { send_colors(); return true; }
EXPORT bool CorsairSetLedsColorsFlushBufferAsync(Done done, void *context) { send_colors(); if (done) done(context, true, 0); return true; }
EXPORT bool CorsairGetLedsColors(int size, Led *leds)
{
    for (int i = 0; leds && i < size; i++) {
        leds[i].r = leds[i].g = leds[i].b = 0;
        for (int k = 0; k < COUNT; k++)
            if (cue_old[k].code == leds[i].id && keys[cue_old[k].usage] != NO_COLOR) {
                uint32_t c = keys[cue_old[k].usage];
                leds[i].r = c >> 16; leds[i].g = c >> 8 & 255; leds[i].b = c & 255;
            }
    }
    return leds != NULL;
}
EXPORT bool CorsairGetLedsColorsByDeviceIndex(int index, int size, Led *leds) { (void)index; return CorsairGetLedsColors(size, leds); }
EXPORT bool CorsairRequestControl(int mode) { (void)mode; return true; }
EXPORT bool CorsairReleaseControl(int mode) { (void)mode; clear_colors(); send_colors(); return true; }
EXPORT bool CorsairSetLayerPriority(int priority) { (void)priority; return true; }
EXPORT bool CorsairRegisterKeypressCallback(void *callback, void *context) { (void)callback; (void)context; return true; }
EXPORT bool CorsairGetBoolPropertyValue(int index, int property, bool *value) { (void)index; (void)property; (void)value; error = CE_InvalidArguments; return false; }
EXPORT bool CorsairGetInt32PropertyValue(int index, int property, int *value) { (void)index; (void)property; (void)value; error = CE_InvalidArguments; return false; }
EXPORT bool CorsairSubscribeForEvents(void *handler, void *context) { (void)handler; (void)context; return true; }
EXPORT bool CorsairUnsubscribeFromEvents(void) { return true; }
