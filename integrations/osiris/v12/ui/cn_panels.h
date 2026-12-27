#ifndef LK_CN_PANELS_H
#define LK_CN_PANELS_H

#include <stdbool.h>
#include <stddef.h>

enum cn_ink { CN_WHITE, CN_PALE, CN_ORANGE, CN_PURPLE, CN_GOLD };

/* Sample every other pixel in a half-open 1280 x 720 reference box.
 * Only the three copied rectangles are populated, even on a wide frame. */
static int cn_coverage(const unsigned char *pixels, int w, int h, bool rgba,
                       enum cn_ink ink, int x0, int y0, int x1, int y1)
{
    int hits = 0;
    for (int y = y0; y < y1; y += 2) {
        int iy = ((2 * y + 1) * h) / 1440;
        const unsigned char *row = pixels + (size_t)iy * w * 4;
        for (int x = x0; x < x1; x += 2) {
            int ix = ((2 * x + 1) * w) / 2560;
            const unsigned char *p = row + 4 * ix;
            int r = p[rgba ? 0 : 2], g = p[1], b = p[rgba ? 2 : 0];
            switch (ink) {
            case CN_WHITE:  hits += r > 153 && g > 153 && b > 153; break;
            case CN_PALE:   hits += r > 106 && g > 106 && b > 106; break;
            case CN_ORANGE: hits += r > 145 && r > g + 38 && g > b + 35; break;
            case CN_PURPLE: hits += b > r + 19 && b > g + 18 && g < 120; break;
            case CN_GOLD:   hits += r > 161 && g > 125 && g > b + 46; break;
            }
        }
    }
    return 100 * hits / (((x1 - x0 + 1) / 2) * ((y1 - y0 + 1) / 2));
}

static int cn_panel_kind(const unsigned char *pixels, int w, int h, bool rgba)
{
    if (!pixels || w < 640 || h < 360 || w > 32768 || h > 32768) return 0;
#define CN_BOX(c, x, y, r, b) cn_coverage(pixels, w, h, rgba, CN_##c, x, y, r, b)
    /* Relic heading, three arcs around the selected second node and the
     * four-character skill name. The adjacent skill has a similar heading. */
    if (CN_BOX(WHITE, 174, 17, 198, 49) >= 17 &&
        CN_BOX(ORANGE, 346, 153, 423, 231) >= 43 &&
        CN_BOX(WHITE, 363, 138, 406, 157) >= 8 &&
        CN_BOX(WHITE, 363, 229, 406, 249) >= 8 &&
        CN_BOX(WHITE, 421, 171, 439, 216) >= 9 &&
        CN_BOX(WHITE, 825, 126, 850, 155) >= 12 &&
        CN_BOX(WHITE, 850, 126, 897, 155) >= 19 &&
        CN_BOX(WHITE, 875, 130, 884, 144) >= 32 && /* left radical of third glyph */
        CN_BOX(WHITE, 898, 126, 922, 155) >= 16 &&
        CN_BOX(WHITE, 926, 126, 954, 155) <= 4 &&
        CN_BOX(PALE, 886, 101, 958, 125) >= 6)
        return 1;

    /* Chaos heading split by a colon, difficulty rows and reward caption. */
    if (CN_BOX(WHITE, 196, 18, 246, 48) >= 19 &&
        CN_BOX(WHITE, 102, 18, 172, 48) >= 18 &&
        CN_BOX(WHITE, 176, 18, 192, 48) <= 13 &&
        CN_BOX(PURPLE, 320, 106, 425, 143) >= 72 &&
        CN_BOX(PALE, 61, 126, 114, 155) >= 10 &&
        CN_BOX(PALE, 61, 198, 114, 227) >= 8 &&
        CN_BOX(WHITE, 828, 325, 897, 350) >= 10 &&
        CN_BOX(WHITE, 899, 325, 950, 350) <= 4)
        return 2;

    /* Reward preview modal. The caller also checks the preceding panel. */
    if (CN_BOX(WHITE, 156, 81, 190, 114) >= 27 &&
        CN_BOX(WHITE, 201, 79, 258, 115) >= 18 &&
        CN_BOX(WHITE, 258, 79, 316, 115) >= 18 &&
        CN_BOX(WHITE, 320, 79, 399, 115) <= 3 &&
        CN_BOX(WHITE, 161, 137, 392, 163) >= 9 &&
        CN_BOX(GOLD, 795, 136, 849, 163) >= 9 &&
        CN_BOX(WHITE, 1071, 80, 1088, 116) >= 5 &&
        CN_BOX(WHITE, 177, 243, 351, 269) >= 13)
        return 3;
#undef CN_BOX
    return 0;
}

#endif
