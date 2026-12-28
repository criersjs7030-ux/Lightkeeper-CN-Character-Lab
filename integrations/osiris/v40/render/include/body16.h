#ifndef BODY16_H
#define BODY16_H
/* Names in this local renderer's namespace. Never pass these as a client charid. */
#define B16_OSIRIS 0x4f530071u
#define B16_TAN 104u
#define B16_NATIVE 0u
typedef struct {
    unsigned id;
    const char *mesh, *silhouette, *albedo, *emission, *normal, *detail;
} Body16Asset;
static const Body16Asset body16_osiris = {
    B16_OSIRIS, "../model_v8/rig/actor.dat", "../model_v8/rig/fire_mesh.dat",
    "../model_v8/rig/atlas.rgba", "../model_v8/rig/emission.rgba",
    "../model_v8/rig/normal.rgba", "../native16/hd/full8192.bin"
};
static const Body16Asset *body16_asset(unsigned id) {
    return id==body16_osiris.id ? &body16_osiris : 0;
}
typedef struct { unsigned magic, active, selected; } Body16Snapshot;
static int body16_known(unsigned id) {
    return id==B16_NATIVE || id==B16_TAN || body16_asset(id)!=0;
}
static int body16_valid(Body16Snapshot x) {
    return x.magic==0x36315342u && body16_known(x.active) && body16_known(x.selected);
}
/* The existing mesh pass consumes (actor number << 8) | source of the pose.
   The field does not depend on the HUD, and a preview does not change deployment. */
static int body16_route(Body16Snapshot x, int page, int mode, int showcase, int talent) {
    if (!body16_valid(x)) return 0;
    int preview = mode!=90 && (page || showcase==13 || talent==13);
    unsigned slot=preview ? x.selected : x.active;
    if (!body16_asset(slot)) return slot==B16_TAN ? (104<<8) : 0;
    return (113<<8) | (preview ? 13 : 90);
}
#endif
