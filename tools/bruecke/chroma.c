/* RzChromaSDK(64).dll: nimmt Effekte wie Razers SDK an und schickt sie im Aufbau seiner REST-Schnittstelle weiter. */
#include "bruecke.h"
#include <objbase.h>

typedef LONG RZRESULT;
enum { OK = 0, INVALID = 87, NOT_FOUND = 1168 };
enum { KEYBOARD = 1, MOUSE, HEADSET, MOUSEPAD, KEYPAD, LINK };
static const char *names[] = {"", "keyboard", "mouse", "headset", "mousepad", "keypad", "chromalink"};

/* Gespeicherte Effekte: der Platz steht in Data1 der GUID, die Zufallszahl daneben */
#define EFFECTS 2048
static struct { GUID id; char *line; int device; } effects[EFFECTS];
static int next;

static RZRESULT keep(int device, char *line, GUID *id)
{
    if (!line) return INVALID;
    if (!id) { /* sofort zeigen */
        send_line(device, line);
        return OK;
    }
    EnterCriticalSection(&lock);
    int place = next++ % EFFECTS;
    free(effects[place].line);
    effects[place].line = line;
    effects[place].device = device;
    CoCreateGuid(&effects[place].id);
    effects[place].id.Data1 = place + 1;
    *id = effects[place].id;
    LeaveCriticalSection(&lock);
    return OK;
}

static char *plain(int device, const char *effect)
{
    return text("{\"device\":\"%s\",\"effect\":\"CHROMA_%s\"}\n", names[device], effect);
}

static char *colored(int device, const char *effect, DWORD color, int led)
{
    char spot[32] = "";
    if (led > 0 && led < 30) sprintf(spot, ",\"led\":%d", led);
    return text("{\"device\":\"%s\",\"effect\":\"CHROMA_%s\",\"param\":{\"color\":%lu%s}}\n", names[device], effect, color, spot);
}

static char *paired(int device, DWORD one, DWORD two)
{
    return text("{\"device\":\"%s\",\"effect\":\"CHROMA_BREATHING\",\"param\":{\"color1\":%lu,\"color2\":%lu}}\n", names[device], one, two);
}

static char *table(char *at, const DWORD *colors, int rows, int columns, int stride)
{
    at += sprintf(at, "[");
    for (int row = 0; row < rows; row++) {
        at += sprintf(at, "%s", row ? ",[" : "[");
        for (int column = 0; column < columns; column++) at += sprintf(at, "%s%lu", column ? "," : "", colors[row * stride + column]);
        at += sprintf(at, "]");
    }
    return at + sprintf(at, "]");
}

static char *grid(int device, const char *effect, const DWORD *colors, int rows, int columns, int stride, const DWORD *over)
{
    char *line = malloc(8192), *at = line;
    if (!line) return NULL;
    at += sprintf(at, "{\"device\":\"%s\",\"effect\":\"CHROMA_%s\",\"param\":", names[device], effect);
    if (over) at += sprintf(at, "{\"color\":");
    at = table(at, colors, rows, columns, stride);
    if (over) {
        at += sprintf(at, ",\"key\":");
        at = table(at, over, 6, 22, 22);
        at += sprintf(at, "}");
    }
    sprintf(at, "}\n");
    return line;
}

static char *row(int device, const char *effect, const DWORD *colors, int count)
{
    char *line = malloc(1024), *at = line;
    if (!line) return NULL;
    at += sprintf(at, "{\"device\":\"%s\",\"effect\":\"CHROMA_%s\",\"param\":[", names[device], effect);
    for (int i = 0; i < count; i++) at += sprintf(at, "%s%lu", i ? "," : "", colors[i]);
    sprintf(at, "]}\n");
    return line;
}

EXPORT RZRESULT Init(void) { start("chroma"); return OK; }
EXPORT RZRESULT InitSDK(void *info) { (void)info; return Init(); }

EXPORT RZRESULT UnInit(void)
{
    for (int device = KEYBOARD; device <= LINK; device++) send_line(device, plain(device, "NONE"));
    return OK;
}

EXPORT RZRESULT CreateKeyboardEffect(int effect, void *param, GUID *id)
{
    const DWORD *raw = param;
    char *line = NULL;
    if (!raw && effect != 0 && effect != 5) return INVALID;
    switch (effect) {
    case 0: line = plain(KEYBOARD, "NONE"); break;
    case 1: line = raw[0] == 2 ? plain(KEYBOARD, "SPECTRUMCYCLING") : paired(KEYBOARD, raw[1], raw[2]); break;
    case 2: line = grid(KEYBOARD, "CUSTOM", raw, 6, 22, 22, NULL); break;
    case 3: line = colored(KEYBOARD, "REACTIVE", raw[1], 0); break;
    case 4: line = colored(KEYBOARD, "STATIC", raw[0], 0); break;
    case 5: line = plain(KEYBOARD, "SPECTRUMCYCLING"); break;
    case 6: line = plain(KEYBOARD, "WAVE"); break;
    case 8: line = grid(KEYBOARD, "CUSTOM_KEY", raw, 6, 22, 22, raw + 6 * 22); break;
    case 9: line = grid(KEYBOARD, "CUSTOM2", raw, 8, 24, 24, raw + 8 * 24); break;
    }
    return keep(KEYBOARD, line, id);
}

EXPORT RZRESULT CreateMouseEffect(int effect, void *param, GUID *id)
{
    const DWORD *raw = param;
    char *line = NULL;
    if (!raw && effect != 0 && effect != 5 && effect != 7) return INVALID;
    switch (effect) {
    case 0: line = plain(MOUSE, "NONE"); break;
    case 1: line = colored(MOUSE, "BLINKING", raw[1], (int)raw[0]); break;
    case 2: line = raw[1] == 3 ? plain(MOUSE, "SPECTRUMCYCLING") : paired(MOUSE, raw[2], raw[1] == 1 ? raw[2] : raw[3]); break;
    case 3: line = row(MOUSE, "CUSTOM", raw, 30); break;
    case 4: line = colored(MOUSE, "REACTIVE", raw[2], (int)raw[0]); break;
    case 5: line = plain(MOUSE, "SPECTRUMCYCLING"); break;
    case 6: line = colored(MOUSE, "STATIC", raw[1], (int)raw[0]); break;
    case 7: line = plain(MOUSE, "WAVE"); break;
    case 8: line = grid(MOUSE, "CUSTOM2", raw, 9, 7, 7, NULL); break;
    }
    return keep(MOUSE, line, id);
}

EXPORT RZRESULT CreateHeadsetEffect(int effect, void *param, GUID *id)
{
    const DWORD *raw = param;
    char *line = NULL;
    if (!raw && effect != 0 && effect != 3) return INVALID;
    switch (effect) {
    case 0: line = plain(HEADSET, "NONE"); break;
    case 1: line = colored(HEADSET, "STATIC", raw[0], 0); break;
    case 2: line = colored(HEADSET, "BREATHING", raw[0], 0); break;
    case 3: line = plain(HEADSET, "SPECTRUMCYCLING"); break;
    case 4: line = row(HEADSET, "CUSTOM", raw, 5); break;
    }
    return keep(HEADSET, line, id);
}

EXPORT RZRESULT CreateMousepadEffect(int effect, void *param, GUID *id)
{
    const DWORD *raw = param;
    char *line = NULL;
    if (!raw && effect != 0 && effect != 3 && effect != 5) return INVALID;
    switch (effect) {
    case 0: line = plain(MOUSEPAD, "NONE"); break;
    case 1: line = raw[0] == 2 ? plain(MOUSEPAD, "SPECTRUMCYCLING") : paired(MOUSEPAD, raw[1], raw[2]); break;
    case 2: line = row(MOUSEPAD, "CUSTOM", raw, 15); break;
    case 3: line = plain(MOUSEPAD, "SPECTRUMCYCLING"); break;
    case 4: line = colored(MOUSEPAD, "STATIC", raw[0], 0); break;
    case 5: line = plain(MOUSEPAD, "WAVE"); break;
    case 6: line = row(MOUSEPAD, "CUSTOM2", raw, 20); break;
    }
    return keep(MOUSEPAD, line, id);
}

EXPORT RZRESULT CreateKeypadEffect(int effect, void *param, GUID *id)
{
    const DWORD *raw = param;
    char *line = NULL;
    if (!raw && effect != 0 && effect != 4 && effect != 6) return INVALID;
    switch (effect) {
    case 0: line = plain(KEYPAD, "NONE"); break;
    case 1: line = raw[0] == 2 ? plain(KEYPAD, "SPECTRUMCYCLING") : paired(KEYPAD, raw[1], raw[2]); break;
    case 2: line = grid(KEYPAD, "CUSTOM", raw, 4, 5, 5, NULL); break;
    case 3: line = colored(KEYPAD, "REACTIVE", raw[1], 0); break;
    case 4: line = plain(KEYPAD, "SPECTRUMCYCLING"); break;
    case 5: line = colored(KEYPAD, "STATIC", raw[0], 0); break;
    case 6: line = plain(KEYPAD, "WAVE"); break;
    }
    return keep(KEYPAD, line, id);
}

EXPORT RZRESULT CreateChromaLinkEffect(int effect, void *param, GUID *id)
{
    const DWORD *raw = param;
    if (effect == 0) return keep(LINK, plain(LINK, "NONE"), id);
    if (!raw || effect > 2 || effect < 0) return INVALID;
    return keep(LINK, effect == 1 ? row(LINK, "CUSTOM", raw, 5) : colored(LINK, "STATIC", raw[0], 0), id);
}

/* Data1 der bekannten Geräte und ihre Art */
static const struct { DWORD first; int kind; } devices[] = {
    {0x2ea1bb63, KEYBOARD}, {0xed1c1b82, KEYBOARD}, {0x18c5ad9b, KEYBOARD}, {0x872ab2a9, KEYBOARD}, {0x5af60076, KEYBOARD},
    {0x2d84dd51, KEYBOARD}, {0x803378c1, KEYBOARD}, {0xc83bdfe8, KEYBOARD}, {0xf2bedfaf, KEYBOARD}, {0xa73ac338, KEYBOARD},
    {0xf85e7473, KEYBOARD}, {0x16bb5abd, KEYBOARD}, {0x35f6f18d, KEYBOARD}, {0xaec50d91, MOUSE}, {0x7ec00450, MOUSE},
    {0xff8a5929, MOUSE}, {0xd527cbdc, MOUSE}, {0xd714c50b, MOUSE}, {0xf1876328, MOUSE}, {0x52c15681, MOUSE}, {0x195d70f5, MOUSE},
    {0x77834867, MOUSE}, {0xcd1e09a5, HEADSET}, {0xdf3164d7, HEADSET}, {0x7fb8a36e, HEADSET}, {0xfb357780, HEADSET},
    {0x80f95a94, MOUSEPAD}, {0x00f0545c, KEYPAD}, {0x9d24b0ab, KEYPAD},
};

static int kind_of(const GUID *id)
{
    for (size_t i = 0; i < sizeof devices / sizeof *devices; i++)
        if (devices[i].first == id->Data1) return devices[i].kind;
    return LINK;
}

EXPORT RZRESULT CreateEffect(GUID device, int effect, void *param, GUID *id)
{
    int kind = kind_of(&device);
    /* Vorn stehen Size und Param, danach erst die Farben */
    const DWORD *raw = param ? (const DWORD *)((char *)param + sizeof(size_t) + sizeof(DWORD)) : NULL;
    static const int rows[] = {0, 6, 9, 0, 0, 4, 0}, columns[] = {0, 22, 7, 5, 15, 5, 5};
    switch (effect) {
    case 0: return keep(kind, plain(kind, "NONE"), id);
    case 1: return keep(kind, plain(kind, "WAVE"), id);
    case 2: return keep(kind, plain(kind, "SPECTRUMCYCLING"), id);
    }
    if (!raw) return INVALID;
    switch (effect) {
    case 3: return keep(kind, raw[0] == 3 ? plain(kind, "SPECTRUMCYCLING") : paired(kind, raw[1], raw[0] == 1 ? raw[1] : raw[2]), id);
    case 4: return keep(kind, colored(kind, "BLINKING", raw[0], 0), id);
    case 5: return keep(kind, colored(kind, "REACTIVE", raw[1], 0), id);
    case 6: return keep(kind, colored(kind, "STATIC", raw[0], 0), id);
    case 7: return keep(kind, rows[kind] ? grid(kind, kind == MOUSE ? "CUSTOM2" : "CUSTOM", raw, rows[kind], columns[kind], 30, NULL)
                                         : row(kind, "CUSTOM", raw, columns[kind]), id);
    }
    return INVALID;
}

static int find(const GUID *id)
{
    int place = (int)id->Data1 - 1;
    return place >= 0 && place < EFFECTS && effects[place].line && IsEqualGUID(&effects[place].id, id) ? place : -1;
}

EXPORT RZRESULT SetEffect(GUID id)
{
    EnterCriticalSection(&lock);
    int place = find(&id), device = place < 0 ? 0 : effects[place].device;
    char *line = place < 0 ? NULL : _strdup(effects[place].line);
    LeaveCriticalSection(&lock);
    if (!line) return NOT_FOUND;
    send_line(device, line);
    return OK;
}

EXPORT RZRESULT DeleteEffect(GUID id)
{
    EnterCriticalSection(&lock);
    int place = find(&id);
    if (place >= 0) {
        free(effects[place].line);
        effects[place].line = NULL;
    }
    LeaveCriticalSection(&lock);
    return place < 0 ? NOT_FOUND : OK;
}

/* Fenstern sagt WM_CHROMA_EVENT, dass sie jetzt das Licht haben */
#define WM_CHROMA_EVENT (WM_APP + 0x2000)
EXPORT RZRESULT RegisterEventNotification(HWND window)
{
    PostMessageA(window, WM_CHROMA_EVENT, 1, 1);
    return OK;
}
EXPORT RZRESULT UnregisterEventNotification(void) { return OK; }

typedef struct { int type; DWORD connected; } Info;
EXPORT RZRESULT QueryDevice(GUID device, Info *info)
{
    if (!info) return INVALID;
    info->type = kind_of(&device) == LINK ? 8 : kind_of(&device);
    info->connected = 1;
    return OK;
}
EXPORT RZRESULT IsActive(BOOL *active) { if (active) *active = TRUE; return OK; }
EXPORT RZRESULT IsConnected(Info *info) { if (info) info->connected = 1; return OK; }
EXPORT RZRESULT SetEventName(const wchar_t *name) { (void)name; return OK; }
