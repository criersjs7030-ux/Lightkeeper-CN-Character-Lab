#ifndef LK_CN_HUD_FACE_H
#define LK_CN_HUD_FACE_H

/* Include after detect.h. The probe is the unpainted top-right HUD at
   1280x720 reference coordinates. The caller checks the active owner. */
static bool hud_matches(void) {
    if (!ui.mapped || ui.w < 810 || ui.h < 454) return false;
    /* The white shortcut next to the portrait disappears in the roster,
       reward dialog and menus. Do not require the small element diamond:
       it is absent in Haven. */
    int white = 0, bright = 0, core = 0;
    for (int y = 26; y < 47; ++y) {
        for (int x = 1173; x < 1194; ++x) {
            const unsigned char *p = pt(x, y);
            white += p[0] > 96 && p[1] > 96 && p[2] > 96;
            if (p[0] > 212 && p[1] > 212 && p[2] > 212) {
                ++bright;
                core += x >= 1179 && x < 1188 && y >= 28 && y < 44 &&
                        p[0] > 220 && p[1] > 220 && p[2] > 220;
            }
        }
    }
    // Snow can lift nearly the entire translucent button above 96.
    // Confirm its white central glyph and the portrait's own amber
    // edges in this frame. Never retain a cached portrait after switching.
    if (white < 45) return false;
    if (white > 220 && !(osiris_deployed && owner == 113 &&
                         bright >= 40 && bright <= 220 && core >= 30)) return false;

    /* Sample every pixel of the thin amber frame, including both sides
       of each edge to allow for fractional resolution scaling. */
    static const int edges[4][4] = {
        {1208, 24, 1211, 63}, {1253, 24, 1257, 63},
        {1212, 19, 1253, 22}, {1212, 63, 1253, 67}
    };
    int amber = 0, sides = 0;
    for (int i = 0; i < 4; ++i) {
        const int *box = edges[i];
        int count = 0;
        for (int y = box[1]; y < box[3]; ++y) {
            for (int x = box[0]; x < box[2]; ++x) {
                const unsigned char *p = pt(x, y);
                int r = p[ui.rgba ? 0 : 2], g = p[1], b = p[ui.rgba ? 2 : 0];
                count += r > 78 && r > g + 19 && g > b + 14;
            }
        }
        amber += count;
        sides += count >= 15;
    }
    if (amber < 150 || sides < 3) return false;

    /* Native clients may retain the previous deployed icon on a trial.
       Ownership comes from portrait.owner, never the previous icon art. */
    return true;
}

/* Source tile: panel_box(1210,21,1254,65). Keep the native I key, the
   diamond tip and the lower border. Each copy reads the full source pitch.
   Eight non-overlapping rectangles suffice at every supported resolution. */
static unsigned hud_spans(VkBufferImageCopy tile, VkBufferImageCopy *out) {
    static const unsigned rects[8][4] = {
        { 0,  0, 44, 34}, { 0, 34, 34, 40},
        { 0, 40, 20, 41}, {24, 40, 34, 41},
        { 0, 41, 19, 42}, {25, 41, 34, 42},
        { 0, 42, 18, 43}, {26, 42, 34, 43}
    };
    unsigned w = tile.imageExtent.width, h = tile.imageExtent.height;
    unsigned stride = tile.bufferRowLength ? tile.bufferRowLength : w;
    if (!out || !w || !h || w > 512 || h > 512 || stride < w) return 0;
    bool key=false;
    for(int y=55;y<63;y++)for(int x=1245;x<1253;x++){
        const unsigned char *p=pt(x,y);
        if(p[0]>180 && p[1]>180 && p[2]>180)key=true;
    }
    unsigned count = 0;
    for (int i = 0; i < 8; ++i) {
        const unsigned *box = rects[i];
        unsigned left = (box[0] * w + 22) / 44, right = (box[2] * w + 22) / 44;
        if(!key && box[2]==34)right=w;
        unsigned top = (box[1] * h + 22) / 44, bottom = (box[3] * h + 22) / 44;
        if (left >= right || top >= bottom) continue;
        VkBufferImageCopy part = tile;
        part.bufferOffset += 4ULL * (top * (VkDeviceSize)stride + left);
        part.bufferRowLength = stride;
        part.imageOffset.x += (int)left;
        part.imageOffset.y += (int)top;
        part.imageExtent.width = right - left;
        part.imageExtent.height = bottom - top;
        out[count++] = part;
    }
    return count;
}

#endif
