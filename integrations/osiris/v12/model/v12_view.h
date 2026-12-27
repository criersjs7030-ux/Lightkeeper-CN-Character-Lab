/* V12 card selection, stage framing and field rendering. */
#include "orbit_pose.h"
extern volatile LONG m9_orbit_enabled, osiris_orbit_mdeg;
extern volatile LONG m8_showcase, m8_talent, m8_relic;

static bool m_intro(VkCommandBuffer cb, unsigned n, bool indexed) {
    unsigned mode = model_target & 255;
    if ((mode != 13 && mode != 14) || gpu.ready != 1 || cb != mr.cb || !mr.pipe) return false;
    mpipe p;
    if (!get(&mps, (uint64_t)mr.pipe, &p, sizeof p)) return false;
    // Separate the host's entrance caption from the surrounding roster text.
    // Its two borders and label must follow the same marker in a single frame.
    static _Thread_local unsigned caption;
    static _Thread_local long frame;
    if (frame != model_seq) { caption = 0; frame = model_seq; }
    if (!indexed && p.vs == 0x261d4d47 && p.fs == 0xe7a58915 && n == 6) {
        caption = 1;
        return false;
    }
    if (caption && !indexed && p.vs == 0xfbe4dfb5) {
        if (caption <= 2 && n == 54 && p.fs == 0x6475f948) { ++caption; return true; }
        if (caption == 3 && n == 6 && p.fs == 0x7ef0346d) { caption = 0; return true; }
    }
    caption = 0;
    // The preview sword and the field Super share a mesh.
    if (n == 24264 && (p.vs == 0x241f254f || p.vs == 0xcf8d1b62)) return true;
    if ((n == 10797 || n == 378) &&
        (p.vs == 0x3e207b6e || p.vs == 0xcf8d1b62 || p.vs == 0xb9fdcb0c)) return true;
    if (n == 402 && p.vs == 0xedccf2cd && p.fs == 0x69a0e456) return true;
    if (n == 6 && p.vs == 0xde48701f && p.fs == 0xa466d9dc) return true;
    if (p.colors != 1) return false;
    if (!indexed && p.stride == 24 && p.vs == 0xab7f1ea9 && p.fs == 0x567d29c0) return true;
    if (!indexed && n == 6 && p.stride == 24 && p.vs == 0x536b6d5c && p.fs == 0x103a48ff) return true;
    if (indexed && n == 6 && p.stride == 8 && p.fs == 0x48c31a15 &&
        (p.vs == 0xe065ef40 || p.vs == 0x7712cbd1)) return true;
    switch (p.vs) {
    case 0x4a3adc11: case 0x57dc2e3e: case 0x95a6416d: case 0xea88678f:
    case 0x491c9fbd: case 0x880fe6db: case 0x0e5c6838: case 0x6caa69a3:
    case 0x67178160: case 0x75fc0788: return true;
    default: return false;
    }
}
#define m_overview_fx m_intro

static void m_card_pose(float *pose, bool crystal) {
    m_overview(pose, crystal);
    LONG yaw = m9_orbit_enabled ? InterlockedCompareExchange(&osiris_orbit_mdeg, 0, 0) : 0;
    orbit_pose(pose, yaw * .00001745329252f);
    if (m8_showcase) pose[3] += .352f;
    if (m8_talent) {
        for (int k = 0; k < 4; ++k) {
            pose[k] = 1.47f * pose[k] - .219f * pose[12+k];
            pose[4+k] = 1.47f * pose[4+k] - .412f * pose[12+k];
        }
    } else if (m8_relic) {
        for (int k = 0; k < 4; ++k) {
            pose[k] = 1.82f * pose[k] - .036f * pose[12+k];
            pose[4+k] = 1.82f * pose[4+k] - .681f * pose[12+k];
        }
    }
}

static bool m_draw(VkCommandBuffer cb, unsigned n, unsigned instances, unsigned start, int base, unsigned fi) {
    const LONG seq = model_seq, target = model_target;
    int who = target >> 8, mode = target & 255;
    bool preview = mode == 13 || mode == 14;
    bool playing = mode == 90 && who == 113;
    if ((!playing && !preview) || gpu.ready != 1 || cb != mr.cb || !mr.pipe) return false;
    if (m_intro(cb, n, true)) return true;
    if (!mr.vbo[0] || !mr.ibo || !mr.s[0] || !mr.s[1] || instances != 1 || base || start || fi)
        return false;
    if (playing && (n == 12024 || n == 17229 || n == 17814)) return fp_draw(cb, n, seq);
    static _Thread_local long stow_frame;
    bool stowed = stow_frame > 0 && seq >= stow_frame && seq - stow_frame <= 1;
    if (playing && (n == 3342 || n == 312 || (n == 5976 && stowed))) return m_shadow(cb, n, seq);
    mpipe p;
    if (!get(&mps, (uint64_t)mr.pipe, &p, sizeof p)) return false;
    if (n == 28440) {
        bool face = p.vs == 0x3589d9b4 && p.fs == 0x5235bc33;
        if (face && playing) stow_frame = seq;
        return face || (p.vs == 0x252515b5 && p.fs == 0xf8c24a6f);
    }
    if (playing && n == 24264 && stowed && p.vs == 0x241f254f && p.fs == 0x0b1ed367 && p.colors == 5)
        return true;

    const int part = m_part(n);
    bool body = part == 0 || part == 3;
    bool menu = n == 15762 || n == 17814 || n == 16899 || n == 1152;
    if (playing && part < 0) return false;
    if (preview && !menu && !(part >= 0 && (m8_showcase || m8_talent))) return false;
    if (preview && p.vs == 0xcf8d1b62 && p.fs == 0xf8c24a6f) return true;
    if (playing && p.fireStreams) return m_solar(cb, n, seq, p.fireStreams, part);
    if (!p.replacement || p.vs != 0x3e207b6e || p.fs != 0x76e5588e) return false;
    if (part >= 3 && (p.stride != 24 || p.colors != 5)) return false;
    const float *u = m_pose();
    if (!u) return false;
    if (playing) base_part[part] = (actor_draw){seq, mr.vbo[0], mr.ibo, mr.vb[0], mr.ib};

    // The overview uses a complete local pose. Issue the replacement once on
    // the upper-body pass, or on the full body when the panels are hidden.
    if (!body && n != 15762) return true;
    unsigned slot = m_slot();
    float *pose = (float *)(gpu.pose.data + slot * 4096);
    if (preview) {
        m_card_pose(pose, who == 113 && mode == 13);
    } else {
        memcpy(pose, u + 1556, 28 * sizeof(float));
        memcpy(pose + 28, u + 4, 3 * sizeof(float));
        if (part == 3) {
            for (unsigned j = 0; j < 68; ++j)
                memcpy(pose + 32 + 12*j, u + 20 + 12*lod_joint[j], 48);
        } else {
            memcpy(pose + 32, u + 20, 68 * 48);
        }
        bool solar = last_solar > 0 && seq >= last_solar && seq - last_solar <= 1;
        h113_field(pose, m_time(), solar ? -1 : 0);
    }
    m_emit(cb, &p, slot);
    return true;
}
