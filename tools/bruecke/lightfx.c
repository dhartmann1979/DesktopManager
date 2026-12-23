/* LightFX.dll: Alienwares Schnittstelle. Ein Gerät mit vier Lichtern, erst LFX_Update zeigt die Farben. */
#include "bruecke.h"

#define API EXPORT unsigned int WINAPI
enum { OK, FAILURE, NOT_READY, NO_DEVICE, NO_LIGHT, TOO_SMALL };
typedef struct { unsigned char red, green, blue, brightness; } Color;
typedef struct { unsigned char x, y, z; } Position;
#define LIGHTS 4
static const struct { const char *name, *kind; float x, y; Position at; } lights[LIGHTS] = {
    {"Left", "headset", 0.13f, 0.65f, {0, 1, 1}}, {"Right", "headset", 0.87f, 0.65f, {2, 1, 1}},
    {"Front", "mouse", 0.5f, 0.5f, {1, 0, 0}}, {"Keyboard", "", 0, 0, {1, 1, 1}},
};
static Color colors[LIGHTS];
static int ready;

static unsigned int copy(char *to, unsigned int size, const char *from)
{
    if (!to || size <= strlen(from)) return TOO_SMALL;
    strcpy(to, from);
    return OK;
}

static uint32_t mixed(Color c)
{
    return RGB24(c.red * c.brightness / 255, c.green * c.brightness / 255, c.blue * c.brightness / 255);
}

API LFX_Initialize(void) { start("lightfx"); ready = 1; return OK; }
API LFX_Release(void) { ready = 0; clear_colors(); send_colors(); return OK; }
API LFX_Reset(void) { if (!ready) return NOT_READY; memset(colors, 0, sizeof colors); return OK; }
API LFX_Update(void)
{
    if (!ready) return NOT_READY;
    EnterCriticalSection(&lock);
    for (int i = 0; i < LIGHTS - 1; i++) zones[i] = (Zone){lights[i].kind, lights[i].x, lights[i].y, mixed(colors[i])};
    base = mixed(colors[LIGHTS - 1]);
    LeaveCriticalSection(&lock);
    send_colors();
    return OK;
}
API LFX_UpdateDefault(void) { return LFX_Update(); }
API LFX_GetNumDevices(unsigned int *count) { if (!count) return FAILURE; *count = 1; return ready ? OK : NOT_READY; }
API LFX_GetDeviceDescription(unsigned int device, char *name, unsigned int size, unsigned char *type)
{
    if (device) return NO_DEVICE;
    if (type) *type = 6;
    return copy(name, size, "DesktopManager");
}
API LFX_GetNumLights(unsigned int device, unsigned int *count) { if (device) return NO_DEVICE; if (!count) return FAILURE; *count = LIGHTS; return OK; }
API LFX_GetLightDescription(unsigned int device, unsigned int light, char *name, unsigned int size)
{ return device ? NO_DEVICE : light >= LIGHTS ? NO_LIGHT : copy(name, size, lights[light].name); }
API LFX_GetLightLocation(unsigned int device, unsigned int light, Position *at)
{ if (device) return NO_DEVICE; if (light >= LIGHTS || !at) return NO_LIGHT; *at = lights[light].at; return OK; }
API LFX_GetLightColor(unsigned int device, unsigned int light, Color *color)
{ if (device) return NO_DEVICE; if (light >= LIGHTS || !color) return NO_LIGHT; *color = colors[light]; return OK; }
API LFX_SetLightColor(unsigned int device, unsigned int light, const Color *color)
{ if (device) return NO_DEVICE; if (light >= LIGHTS || !color) return NO_LIGHT; colors[light] = *color; return OK; }
API LFX_Light(unsigned int place, unsigned int raw)
{
    if (!ready) return NOT_READY;
    /* 27 Orte in drei Dritteln: Bit 0, 3, 6 … links, Bit 2, 5, 8 … rechts. 0xAARRGGBB */
    Color c = {raw >> 16 & 255, raw >> 8 & 255, raw & 255, raw >> 24};
    if (place & 0x01249249) colors[0] = c;
    if (place & 0x04924924) colors[1] = c;
    if (place & 0x000001FF) colors[2] = c;
    if (place & 0x0003FE00) colors[3] = c;
    return OK;
}
API LFX_SetLightActionColor(unsigned int device, unsigned int light, unsigned int action, const Color *color) { (void)action; return LFX_SetLightColor(device, light, color); }
API LFX_SetLightActionColorEx(unsigned int device, unsigned int light, unsigned int action, const Color *one, const Color *two) { (void)action; (void)two; return LFX_SetLightColor(device, light, one); }
API LFX_ActionColor(unsigned int place, unsigned int action, unsigned int color) { (void)action; return LFX_Light(place, color); }
API LFX_ActionColorEx(unsigned int place, unsigned int action, unsigned int one, unsigned int two) { (void)action; (void)two; return LFX_Light(place, one); }
API LFX_SetTiming(int time) { (void)time; return OK; }
API LFX_GetVersion(char *version, unsigned int size) { return copy(version, size, "5.0.0.0"); }
