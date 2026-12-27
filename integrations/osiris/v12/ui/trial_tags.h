#ifndef OSIRIS_TRIAL_TAGS_H
#define OSIRIS_TRIAL_TAGS_H

/* Read from the current unpainted probe. The second portrait is Tan's
 * original image even when an Osiris portrait will cover it in this pass. */
static const unsigned char *trial_src(int x, int y) {
    return ui.mapped + 4 * ((size_t)y * ui.w + x);
}

/* Translate an allocated tile without changing its row pitch. Clip a
 * scrolling card against the top of the portrait list, not the window. */
static bool trial_clip(VkBufferImageCopy *tile, int y) {
    int clip = MulDiv(186, ui.h, 720);
    int skip = y < clip ? clip - y : 0;
    if (skip >= (int)tile->imageExtent.height) return false;
    tile->imageOffset.y = y + skip;
    tile->imageExtent.height -= skip;
    return true;
}

static void trial_copy(VkBufferImageCopy tile, int dx, int dy) {
    int x = tile.imageOffset.x + dx, y = tile.imageOffset.y + dy;
    unsigned char *dst = ui.mapped + tile.bufferOffset;
    size_t bytes = 4 * (size_t)tile.imageExtent.width;
    for (unsigned j = 0; j < tile.imageExtent.height; ++j, dst += bytes)
        memcpy(dst, trial_src(x, y + (int)j), bytes);
}

static unsigned trial_narrow(VkBufferImageCopy *out) {
    unsigned n = 0;
    int shift = MulDiv(trial_y - 201, ui.h, 720);
    int top = MulDiv(trial_y, ui.h, 720);
    if (owner == 104) {
        VkBufferImageCopy inner = ui.text[SHEET_END + 7];
        if (trial_clip(&inner, top)) {
            trial_copy(inner, 0, MulDiv(trial_y + 101, ui.h, 720) - top);
            out[n++] = inner;
        }
    }
    /* At 1080p the pink backing extends to x=169. The green rim ends
     * at x=165. Only repair the four intervening columns below the cap. */
    const int end = MulDiv(170, ui.w, 1920);
    VkBufferImageCopy cap = ui.text[SHEET_END + 11];
    if (trial_clip(&cap, cap.imageOffset.y + shift)) {
        int x = cap.imageOffset.x, w = (int)cap.imageExtent.width;
        int first = MulDiv(112, ui.w, 1920);
        int first_y = MulDiv(295, ui.h, 1080) + shift;
        unsigned char *dst = ui.mapped + cap.bufferOffset;
        for (int j = 0; j < (int)cap.imageExtent.height; ++j) {
            int y = cap.imageOffset.y + j;
            const unsigned char *copper = trial_src(x, y);
            for (int i = x; i < x + w; ++i, dst += 4)
                memcpy(dst, y >= first_y && i >= first && i < end ? copper : trial_src(i, y), 4);
        }
        out[n++] = cap;
    }
    VkBufferImageCopy side = ui.text[SHEET_END + 12];
    if (trial_clip(&side, side.imageOffset.y + shift)) {
        int x = side.imageOffset.x, w = (int)side.imageExtent.width;
        int first = MulDiv(166, ui.w, 1920);
        int base = MulDiv(trial_y + 18, ui.h, 720);
        int rows = MulDiv(4, ui.h, 720);
        if (rows < 1) rows = 1;
        unsigned char *dst = ui.mapped + side.bufferOffset;
        for (int j = 0; j < (int)side.imageExtent.height; ++j) {
            int y = side.imageOffset.y + j;
            for (int i = x; i < x + w; ++i, dst += 4)
                memcpy(dst, trial_src(i, i >= first && i < end ? base + j % rows : y), 4);
        }
        out[n++] = side;
    }
    return n;
}

static unsigned trial_expanded(VkBufferImageCopy *out) {
    if (!pair_trial) return 0;
    int dx = MulDiv(128, ui.w, 1280);
    int clip = MulDiv(98, ui.h, 720);
    int shift = MulDiv(shift_y, ui.h, 720);
    unsigned n = 0;
    for (int i = 13; i <= (owner == 104 ? 15 : 14); ++i) {
        VkBufferImageCopy tile = ui.text[SHEET_END + i];
        tile.imageOffset.y += shift;
        if (tile.imageOffset.y < clip) {
            int skip = clip - tile.imageOffset.y;
            if (skip >= (int)tile.imageExtent.height) continue;
            tile.imageOffset.y = clip;
            tile.imageExtent.height -= skip;
        }
        trial_copy(tile, dx, i == 15 ? -MulDiv(2, ui.h, 720) : 0);
        out[n++] = tile;
    }
    return n;
}

static unsigned paired_labels(VkBufferImageCopy *out, int mode) {
    if (!role_page || (!expanded && !pair_trial)) return 0;
    unsigned n = expanded ? trial_expanded(out) : trial_narrow(out);
    bool active = trial_selected;
    bool overview_page = mode == 13 || mode == 16 ||
        ((mode == 5 || mode == 8) && match_set(&overview, 1) >= 0);
    if (active && overview_page &&
        cn_coverage(ui.mapped, ui.w, ui.h, ui.rgba, CN_PALE, 910, 98, 1090, 118) >= 6) {
        VkBufferImageCopy tile = ui.text[SHEET_END + 8];
        int w = (int)tile.imageExtent.width, h = (int)tile.imageExtent.height;
        if (h < 2) return n;
        unsigned char *dst = ui.mapped + tile.bufferOffset;
        const unsigned char *a = trial_src(tile.imageOffset.x, tile.imageOffset.y);
        const unsigned char *b = a + 4 * (h - 1) * ui.w;
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < 4 * w; ++x)
                *dst++ = (unsigned char)((a[x] * (h - 1 - y) + b[x] * y) / (h - 1));
        out[n++] = tile;
    }
    return n;
}
#endif
