/* iCUESDK*.dll: Corsairs SDK ab Fassung 4 */
#include "bruecke.h"
#include "tabellen.h"

enum { CE_Success, CE_NotConnected, CE_NoControl, CE_IncompatibleProtocol, CE_InvalidArguments, CE_InvalidOperation, CE_DeviceNotFound };
typedef char Id[128];
typedef struct { int major, minor, patch; } Version;
typedef struct { Version client, server, host; } Session;
typedef struct { int state; Session details; } Changed;
typedef struct { int type; Id id, serial, model; int leds, channels; } Device;
typedef struct { unsigned int id; double x, y; } Position;
typedef struct { unsigned int id; unsigned char r, g, b, a; } Led;
typedef struct { int types; } Filter;

#define COUNT (int)(sizeof cue_new / sizeof *cue_new)
static const Session session = {{4, 0, 84}, {4, 0, 84}, {5, 9, 105}};
static const Device devices[] = {
    {1, "desktopmanager-keyboard", "", "K70 RGB PRO", COUNT, 0},
    {2, "desktopmanager-mouse", "", "M65 RGB ELITE", 4, 0},
    {8, "desktopmanager-headset", "", "VOID RGB ELITE", 2, 0},
};
/* Gruppe in der oberen Hälfte der Nummer: 4 Maus, 6 Headset */
static const struct { unsigned int id; const char *kind; float x, y; } extras[] = {
    {4 << 16 | 1, "mouse", 0.5f, 0.82f}, {4 << 16 | 2, "mouse", 0.5f, 0.25f}, {4 << 16 | 3, "mouse", 0.0f, 0.5f}, {4 << 16 | 4, "mouse", 0.99f, 0.5f},
    {6 << 16 | 1, "headset", 0.13f, 0.65f}, {6 << 16 | 2, "headset", 0.87f, 0.65f},
};

static int find(const char *id)
{
    for (int i = 0; id && i < 3; i++) if (!strcmp(devices[i].id, id)) return i;
    return -1;
}

typedef void (*Handler)(void *context, const Changed *event);
typedef struct { Handler handler; void *context; } Call;
static DWORD WINAPI report(void *raw)
{
    Call call = *(Call *)raw;
    free(raw);
    Changed event = {2, session}; /* verbindet, dann verbunden */
    call.handler(call.context, &event);
    event.state = 6;
    call.handler(call.context, &event);
    return 0;
}

EXPORT int CorsairConnect(Handler handler, void *context)
{
    if (!handler) return CE_InvalidArguments;
    start("corsair");
    Call *call = malloc(sizeof *call);
    if (!call) return CE_InvalidOperation;
    *call = (Call){handler, context};
    HANDLE thread = CreateThread(NULL, 0, report, call, 0, NULL);
    if (thread) CloseHandle(thread);
    return CE_Success;
}
EXPORT int CorsairGetSessionDetails(Session *details) { if (!details) return CE_InvalidArguments; *details = session; return CE_Success; }
EXPORT int CorsairDisconnect(void) { clear_colors(); send_colors(); return CE_Success; }

EXPORT int CorsairGetDevices(const Filter *filter, int most, Device *list, int *size)
{
    if (!filter || !list || !size) return CE_InvalidArguments;
    *size = 0;
    for (int i = 0; i < 3 && *size < most; i++) if (filter->types & devices[i].type) list[(*size)++] = devices[i];
    return CE_Success;
}
EXPORT int CorsairGetDeviceInfo(const char *id, Device *info)
{
    if (find(id) < 0) return CE_DeviceNotFound;
    if (!info) return CE_InvalidArguments;
    *info = devices[find(id)];
    return CE_Success;
}
EXPORT int CorsairGetLedPositions(const char *id, int most, Position *list, int *size)
{
    int device = find(id);
    if (device < 0) return CE_DeviceNotFound;
    if (!list || !size) return CE_InvalidArguments;
    *size = 0;
    if (device == 0) {
        for (int i = 0; i < COUNT && *size < most; i++) list[(*size)++] = (Position){cue_new[i].code, cue_new[i].x * 19, cue_new[i].y * 19};
        return CE_Success;
    }
    for (int i = 0; i < 6 && *size < most; i++)
        if ((extras[i].id >> 16 == 4) == (device == 1)) list[(*size)++] = (Position){extras[i].id, extras[i].x * 60, extras[i].y * 100};
    return CE_Success;
}

EXPORT int CorsairSetLedColorsBuffer(const char *id, int size, const Led *leds)
{
    if (find(id) < 0) return CE_DeviceNotFound;
    if (size < 0 || (size && !leds)) return CE_InvalidArguments;
    EnterCriticalSection(&lock);
    for (int i = 0; i < size; i++) {
        uint32_t color = RGB24(leds[i].r * leds[i].a / 255, leds[i].g * leds[i].a / 255, leds[i].b * leds[i].a / 255);
        if (leds[i].id >> 16 == 1 && (leds[i].id & 0xFFFF) < 0x10) keys[KEY_G + (leds[i].id & 0xFFFF)] = color;
        for (int k = 0; k < COUNT; k++) if ((unsigned int)cue_new[k].code == leds[i].id) keys[cue_new[k].usage] = color;
        for (int k = 0; k < 6; k++) if (extras[k].id == leds[i].id) zones[k] = (Zone){extras[k].kind, extras[k].x, extras[k].y, color};
    }
    LeaveCriticalSection(&lock);
    return CE_Success;
}
EXPORT int CorsairSetLedColors(const char *id, int size, const Led *leds) { int e = CorsairSetLedColorsBuffer(id, size, leds); send_colors(); return e; }
typedef void (*Done)(void *context, int error);
EXPORT int CorsairSetLedColorsFlushBufferAsync(Done done, void *context) { send_colors(); if (done) done(context, CE_Success); return CE_Success; }
EXPORT int CorsairGetLedColors(const char *id, int size, Led *leds)
{
    if (find(id) < 0) return CE_DeviceNotFound;
    for (int i = 0; leds && i < size; i++) {
        leds[i].r = leds[i].g = leds[i].b = 0;
        leds[i].a = 255;
        for (int k = 0; k < COUNT; k++)
            if ((unsigned int)cue_new[k].code == leds[i].id && keys[cue_new[k].usage] != NO_COLOR) {
                uint32_t c = keys[cue_new[k].usage];
                leds[i].r = c >> 16; leds[i].g = c >> 8; leds[i].b = c;
            }
    }
    return leds ? CE_Success : CE_InvalidArguments;
}
EXPORT int CorsairGetLedLuidForKeyName(const char *id, char name, unsigned int *led)
{
    if (find(id) != 0) return CE_DeviceNotFound;
    if (name >= 'a' && name <= 'z') name -= 32;
    int usage = name >= 'A' && name <= 'Z' ? 4 + name - 'A' : name >= '1' && name <= '9' ? 0x1E + name - '1' : name == '0' ? 0x27 : 0;
    for (int i = 0; led && usage && i < COUNT; i++) if (cue_new[i].usage == usage) { *led = cue_new[i].code; return CE_Success; }
    return CE_InvalidArguments;
}
EXPORT int CorsairSetLayerPriority(unsigned int priority) { (void)priority; return CE_Success; }
EXPORT int CorsairRequestControl(const char *id, int level) { (void)id; (void)level; return CE_Success; }
EXPORT int CorsairReleaseControl(const char *id) { (void)id; return CE_Success; }
EXPORT int CorsairSubscribeForEvents(void *handler, void *context) { (void)handler; (void)context; return CE_Success; }
EXPORT int CorsairUnsubscribeFromEvents(void) { return CE_Success; }
EXPORT int CorsairConfigureKeyEvent(const char *id, const void *config) { (void)id; (void)config; return CE_Success; }
EXPORT int CorsairGetDevicePropertyInfo(const char *id, int property, unsigned int index, int *type, unsigned int *flags)
{ (void)id; (void)property; (void)index; (void)type; (void)flags; return CE_InvalidArguments; }
EXPORT int CorsairReadDeviceProperty(const char *id, int property, unsigned int index, void *value)
{ (void)id; (void)property; (void)index; (void)value; return CE_InvalidArguments; }
EXPORT int CorsairWriteDeviceProperty(const char *id, int property, unsigned int index, const void *value)
{ (void)id; (void)property; (void)index; (void)value; return CE_InvalidArguments; }
EXPORT int CorsairFreeProperty(void *value) { (void)value; return CE_Success; }
