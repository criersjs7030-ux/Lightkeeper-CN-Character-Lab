#ifndef CN_OSIRIS_PAINT_H
#define CN_OSIRIS_PAINT_H

/* C17, Win32. Rasterize only when preparing the roster tiles. */
#include <stdbool.h>
#include <windows.h>

typedef struct {
    UINT32 version;
    void (WINAPI *debug)(int, char *);
    BOOL suppress_thread;
    BOOL suppress_codecs;
} OsirisGdiStartup;

extern int WINAPI GdiplusStartup(ULONG_PTR *, const OsirisGdiStartup *, void *);
extern void WINAPI GdiplusShutdown(ULONG_PTR);
extern int WINAPI GdipCreateFromHDC(HDC, void **);
extern int WINAPI GdipDeleteGraphics(void *);
extern int WINAPI GdipLoadImageFromFile(const WCHAR *, void **);
extern int WINAPI GdipGetImageWidth(void *, UINT *);
extern int WINAPI GdipGetImageHeight(void *, UINT *);
extern int WINAPI GdipDisposeImage(void *);
extern int WINAPI GdipSetInterpolationMode(void *, int);
extern int WINAPI GdipSetPixelOffsetMode(void *, int);
extern int WINAPI GdipDrawImageRectRectI(void *, void *, int, int, int, int,
    int, int, int, int, int, const void *, BOOL (WINAPI *)(void *), void *);

static bool osiris_tile(void *graphics, int x, int y, int side) {
    const WCHAR *path = L"osiris_avatar.png";
    void *image = NULL;
    if (GdipLoadImageFromFile(path, &image) != 0) return false;
    UINT w = 0, h = 0;
    bool ok = GdipGetImageWidth(image, &w) == 0 && GdipGetImageHeight(image, &h) == 0;
    if (ok && w == h && w > 0) {
        int extent = (int)w;
        ok = GdipDrawImageRectRectI(graphics, image, x, y, side, side,
                0, 0, extent, extent,
                2, NULL, NULL, NULL) == 0;
    } else {
        ok = false;
    }
    GdipDisposeImage(image);
    return ok;
}

static bool osiris_portrait(HDC dc, int x, int y, int side) {
    const OsirisGdiStartup startup = {1, NULL, FALSE, TRUE};
    ULONG_PTR token = 0;
    void *graphics = NULL;
    bool drawn = false;
    if (GdiplusStartup(&token, &startup, NULL) != 0) return false;
    if (GdipCreateFromHDC(dc, &graphics) == 0) {
        GdipSetInterpolationMode(graphics, 7); /* HighQualityBicubic */
        GdipSetPixelOffsetMode(graphics, 4);   /* Half */
        drawn = osiris_tile(graphics, x, y, side);
        if (!drawn) LOGW("Osiris: missing or invalid square osiris_avatar.png");
        GdipDeleteGraphics(graphics);
    }
    GdiplusShutdown(token);
    return drawn;
}


#endif
