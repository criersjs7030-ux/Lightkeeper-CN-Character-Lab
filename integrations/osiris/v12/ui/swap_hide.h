#ifndef OSIRIS_SWAP_HIDE_H
#define OSIRIS_SWAP_HIDE_H

/* Same-frame video memory only. The probe must include x=289..327 through
 * y=422. The original pixels and the two tightly packed write tiles occupy
 * disjoint ranges of ui.buffer. Call again on every frame, even on a CB hit. */
static const unsigned char *swap_pixel(int x, int y) {
    return ui.mapped + 4 * ((size_t)y * ui.w + x);
}

/* Q and the neighbouring gold node are concentric arcs. Follow each arc
 * to unoccluded rows above/below the old button. The two Newton steps
 * solve (dx + shift)^2 + sample_y^2 = dx^2 + dy^2, with dx far from 0. */
static float swap_arc(int x, int y, int row, float cx, float cy) {
    float dx = x - cx, dy = y - cy, sy = row - cy;
    float aspect = (float)ui.w * 720 / ((float)ui.h * 1280);
    float delta = (dy * dy - sy * sy) * aspect * aspect;
    float shift = delta / (2 * dx);
    return x + delta / (2 * dx + shift);
}

static void swap_repair(VkBufferImageCopy tile, bool diamond, bool tree) {
    int l = tile.imageOffset.x, t = tile.imageOffset.y;
    int r = l + (int)tile.imageExtent.width - 1, b = t + (int)tile.imageExtent.height - 1;
    unsigned char *dst = ui.mapped + tile.bufferOffset;
    float sx = ui.w / 1280.f, sy = ui.h / 720.f;
    int split = MulDiv(330, ui.w, 1280);
    int mirror = MulDiv(2861, ui.w, 1920) - 1;
    int last_q_sample = MulDiv(337, ui.w, 1280) - 2;
    int top = tree ? MulDiv(389, ui.h, 720) : t + 1;
    for (int y = t; y <= b; ++y) for (int x = l; x <= r; ++x, dst += 4) {
        const unsigned char *orig = swap_pixel(x, y);
        int ay, by;
        float ax, bx;
        if (diamond) {
            /* The super's bottom-right edge is diagonal. Interpolate along
             * the edge between its two visible ends, retaining its live glow.
             * The top sampling row stays below the white sword. */
            if (y <= top || y == b || x == l || x == r) {
                memcpy(dst, orig, 4);
                continue;
            }
            float slope = sx / sy;
            int up = (int)((r - x) / slope), down = (int)((x - l) / slope);
            if (up > y - top) up = y - top;
            if (down > b - y) down = b - y;
            ay = y - up;   ax = x + up * slope;
            by = y + down; bx = x - down * slope;
        } else if (tree) {
            /* Only one circle is present in the overview. Its clean left
             * circumference is the mirror of the lower right arc. Leave
             * the white glyph just outside the badge untouched. */
            if (x - l < sx || y - t < sy || r - x < sx || b - y < sy) {
                memcpy(dst, orig, 4);
                continue;
            }
            ax = bx = (float)(mirror - x);
            ay = y; by = y + 1;
        } else {
            /* Coordinates measured on the 1920x1080 canvas, in pixel centres. */
            float cx = (x < split ? 415.f : 575.5f) * ui.w / 1920.f - .5f;
            float cy = 290.f * ui.h / 1080.f - .5f;
            ay = t - 1; by = b + 2;
            ax = swap_arc(x, y, ay, cx, cy);
            bx = swap_arc(x, y, by, cx, cy);
            if (live.compare) {
                if (ax > last_q_sample) ax = (float)last_q_sample;
                if (bx > last_q_sample) bx = (float)last_q_sample;
            }
        }
        if (by <= ay) {
            memcpy(dst, orig, 4);
            continue;
        }
        int ia = (int)ax, ib = (int)bx;
        const unsigned char *a = swap_pixel(ia, ay), *z = swap_pixel(ib, by);
        float weight = (float)(y - ay) / (by - ay);
        int ex = x - l < r - x ? x - l : r - x;
        int ey = y - t < b - y ? y - t : b - y;
        float margin = tree && !diamond ? 1.f : 0.f;
        float mix = (ex + .5f) / sx - margin, vertical = (ey + .5f) / sy - margin;
        if (vertical < mix) mix = vertical;
        if (mix > 1.f) mix = 1.f;
        for (int c = 0; c < 3; ++c) {
            float first = a[c] + (a[c + 4] - a[c]) * (ax - ia);
            float last = z[c] + (z[c + 4] - z[c]) * (bx - ib);
            float color = first + weight * (last - first);
            dst[c] = (unsigned char)(orig[c] + mix * (color - orig[c]) + .5f);
        }
        dst[3] = orig[3];
    }
}

/* A selected skill separates from its alternate node and its swap badge
 * moves. In the single Q circle and the selected diamond, mirror just
 * that badge from the unobstructed left edge of the same icon. Preserve
 * the reserved buffer footprint at fractional resolutions. */
static void swap_mirror_badge(VkBufferImageCopy *tile, bool diamond) {
    int l = MulDiv(diamond ? 284 : 304, ui.w, 1280);
    int t = MulDiv(diamond ? 270 : 204, ui.h, 720);
    int mirror = MulDiv(diamond ? 832 : 830, ui.w, 1920) - 1;
    int w = (int)tile->imageExtent.width, h = (int)tile->imageExtent.height;
    unsigned char *dst = ui.mapped + tile->bufferOffset;
    tile->imageOffset.x = l;
    tile->imageOffset.y = t;
    float sx = ui.w / 1280.f, sy = ui.h / 720.f;
    for (int j = 0; j < h; ++j) for (int i = 0; i < w; ++i, dst += 4) {
        const unsigned char *orig = swap_pixel(l + i, t + j);
        const unsigned char *src = swap_pixel(mirror - l - i, t + j);
        int ex = i < w - 1 - i ? i : w - 1 - i;
        int ey = j < h - 1 - j ? j : h - 1 - j;
        float mix = (ex + .5f) / (sx * 2.f), v = (ey + .5f) / (sy * 2.f);
        if (v < mix) mix = v;
        if (mix > 1.f) mix = 1.f;
        for (int c = 0; c < 3; ++c)
            dst[c] = (unsigned char)(orig[c] + mix * (src[c] - orig[c]) + .5f);
        dst[3] = orig[3];
    }
}

static unsigned hide_swaps(VkBufferImageCopy *out, int kind) {
    VkBufferImageCopy q = ui.text[SHEET_END + 5];
    VkBufferImageCopy super_tile = ui.text[SHEET_END + 6];
    int node = kind % 10;
    if (node == 0) swap_repair(q, false, false);
    else swap_mirror_badge(&q, false);
    if (node == 2) swap_mirror_badge(&super_tile, true);
    else swap_repair(super_tile, true, false);
    if (live.compare && node == 0) {
        /* Retain the uncropped tile's row pitch. Avoid overlapping the
         * comparison sheet in the same vkCmdCopyBufferToImage. */
        q.bufferRowLength = q.imageExtent.width;
        q.imageExtent.width = MulDiv(337, ui.w, 1280) - q.imageOffset.x;
    }
    out[0] = q;
    out[1] = super_tile;
    return 2;
}

static unsigned hide_tree_swaps(VkBufferImageCopy *out) {
    out[0] = ui.text[SHEET_END + 9];
    out[1] = ui.text[SHEET_END + 10];
    swap_repair(out[0], false, true);
    swap_repair(out[1], true, true);
    return 2;
}
#endif
