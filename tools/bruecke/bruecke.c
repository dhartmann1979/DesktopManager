#include "bruecke.h"
#include <stdarg.h>

#define PORT 54238
#define SLOTS 8

__attribute__((used)) static const char mark[] = "DesktopManager-Bruecke 1";

CRITICAL_SECTION lock;
uint32_t keys[KEYS], base = NO_COLOR;
Zone zones[ZONES];

static char *lines[SLOTS];
static int fresh[SLOTS], colors_changed, started;
static const char *service;
static HANDLE wake;

char *text(const char *format, ...)
{
    va_list args;
    va_start(args, format);
    int size = _vscprintf(format, args) + 1;
    va_end(args);
    char *out = malloc(size);
    if (!out) return NULL;
    va_start(args, format);
    vsnprintf(out, size, format, args);
    va_end(args);
    return out;
}

static char *picture(void)
{
    char *out = malloc(KEYS * 20 + ZONES * 64 + 128), *at = out;
    if (!out) return NULL;
    at += sprintf(at, "{");
    if (base != NO_COLOR) at += sprintf(at, "\"base\":%u,", base);
    at += sprintf(at, "\"keys\":{");
    for (int i = 0, n = 0; i < KEYS; i++) {
        if (keys[i] == NO_COLOR) continue;
        int usage = i >= KEY_LOGO ? 0x2000 : i >= KEY_G ? 0x1000 + i - KEY_G : i;
        at += sprintf(at, "%s\"%d\":%u", n++ ? "," : "", usage, keys[i]);
    }
    at += sprintf(at, "},\"zones\":{");
    static const char *kinds[] = {"mouse", "headset", "mousemat", "other"};
    for (int k = 0, m = 0; k < 4; k++) {
        int n = 0;
        for (int i = 0; i < ZONES; i++) {
            if (!zones[i].kind || zones[i].color == NO_COLOR || strcmp(zones[i].kind, kinds[k])) continue;
            /* Ganzzahlen, damit die Spracheinstellung des Spiels kein Komma hineinbringt */
            at += n++ ? sprintf(at, ",") : sprintf(at, "%s\"%s\":[", m++ ? "," : "", kinds[k]);
            at += sprintf(at, "[0.%03d,0.%03d,%u]", (int)(zones[i].x * 999), (int)(zones[i].y * 999), zones[i].color);
        }
        if (n) at += sprintf(at, "]");
    }
    sprintf(at, "}}\n");
    return out;
}

static int push(SOCKET s, const char *data)
{
    int left = (int)strlen(data);
    while (left > 0) {
        int sent = send(s, data, left, 0);
        if (sent <= 0) return 0;
        data += sent;
        left -= sent;
    }
    return 1;
}

static int hello(SOCKET s)
{
    char path[1024] = "", clean[2048], *to = clean;
    GetModuleFileNameA(NULL, path, sizeof path - 1);
    for (const char *from = path; *from; from++) {
        if (*from == '\\' || *from == '"') *to++ = '\\';
        if ((unsigned char)*from >= 32 && (unsigned char)*from < 127) *to++ = *from;
    }
    *to = 0;
    char *line = text("{\"api\":\"%s\",\"app\":\"%s\"}\n", service, clean);
    int ok = line && push(s, line);
    free(line);
    return ok;
}

static DWORD WINAPI run(void *unused)
{
    (void)unused;
    WSADATA data;
    if (WSAStartup(MAKEWORD(2, 2), &data)) return 0;
    for (;; Sleep(3000)) {
        struct sockaddr_in to = {.sin_family = AF_INET, .sin_port = htons(PORT)};
        to.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
        if (s == INVALID_SOCKET) continue;
        DWORD wait = 2000;
        setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, (char *)&wait, sizeof wait);
        int ok = !connect(s, (struct sockaddr *)&to, sizeof to) && hello(s);
        if (ok) { /* den letzten Stand noch einmal */
            EnterCriticalSection(&lock);
            for (int i = 0; i < SLOTS; i++) fresh[i] = lines[i] != NULL;
            LeaveCriticalSection(&lock);
        }
        while (ok) {
            WaitForSingleObject(wake, INFINITE);
            for (int i = 0; ok && i < SLOTS; i++) {
                char *copy = NULL;
                EnterCriticalSection(&lock);
                if (i == 0 && colors_changed) {
                    free(lines[0]);
                    lines[0] = picture();
                    fresh[0] = 1;
                    colors_changed = 0;
                }
                if (fresh[i] && lines[i]) copy = _strdup(lines[i]);
                fresh[i] = 0;
                LeaveCriticalSection(&lock);
                if (copy) ok = push(s, copy);
                free(copy);
            }
            Sleep(33);
        }
        closesocket(s);
        SetEvent(wake);
    }
}

void start(const char *api)
{
    EnterCriticalSection(&lock);
    if (!started) {
        started = 1;
        service = api;
        wake = CreateEventA(NULL, FALSE, TRUE, NULL);
        /* Der Thread läuft weiter, wenn das Spiel die DLL loslässt. Deshalb bleibt sie geladen. */
        HMODULE self;
        GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, (char *)&run, &self);
        HANDLE thread = CreateThread(NULL, 0, run, NULL, 0, NULL);
        if (thread) CloseHandle(thread);
    }
    LeaveCriticalSection(&lock);
}

void send_line(int slot, char *line)
{
    EnterCriticalSection(&lock);
    free(lines[slot]);
    lines[slot] = line;
    fresh[slot] = 1;
    LeaveCriticalSection(&lock);
    if (wake) SetEvent(wake);
}

void send_colors(void)
{
    EnterCriticalSection(&lock);
    colors_changed = 1;
    LeaveCriticalSection(&lock);
    if (wake) SetEvent(wake);
}

void clear_colors(void)
{
    EnterCriticalSection(&lock);
    for (int i = 0; i < KEYS; i++) keys[i] = NO_COLOR;
    for (int i = 0; i < ZONES; i++) zones[i].color = NO_COLOR;
    base = NO_COLOR;
    LeaveCriticalSection(&lock);
}

BOOL WINAPI DllMain(HINSTANCE self, DWORD reason, void *reserved)
{
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(self);
        InitializeCriticalSection(&lock);
        for (int i = 0; i < KEYS; i++) keys[i] = NO_COLOR;
        for (int i = 0; i < ZONES; i++) zones[i].color = NO_COLOR;
    }
    return TRUE;
}
