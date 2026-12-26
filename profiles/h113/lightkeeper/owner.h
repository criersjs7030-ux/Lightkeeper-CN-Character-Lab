/* Enable the custom material only for the independent h113 profile.
 * Missing, truncated, stale or unrelated owner names leave the original draw. */
#pragma once
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static bool h113_enabled(void) {
    static volatile LONG enabled;
    LONG state = InterlockedCompareExchange(&enabled, 0, 0);
    if (!state) {
        const char *value = getenv("DRGATE_H113_RENDER");
        state = value && !strcmp(value, "1") ? 1 : -1;
        InterlockedExchange(&enabled, state);
    }
    return state == 1;
}
static bool h113_owner(void) {
    char name[8] = {0};
    FILE *source = fopen("runtime/portrait.owner", "rb");
    if (!source) return false;
    size_t n = fread(name, 1, sizeof name, source);
    bool ok = !ferror(source) && feof(source);
    fclose(source);
    while (n && (name[n-1] == '\r' || name[n-1] == '\n')) --n;
    return ok && n == 4 && !memcmp(name, "h113", 4);
}
