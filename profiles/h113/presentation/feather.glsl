// model_v8 / rig / actor.dat. Only the 114 collar feather cards; the
// head plumes, brows, hood, scarf and neck share no moving vertices.
void featherMotion(inout vec4 p, inout vec3 bindNormal, float seconds, int mode) {
    int id = gl_VertexIndex;
    if (tint.a != 1.0 || !((id >= 18380 && id < 18390) ||
                          (id >= 19160 && id < 20650))) return;

    // An ellipsoid holds every root (max radius 0.202861 m). Evaluate in
    // rest space so both sides of every duplicated seam deform identically.
    vec3 d = pos - vec3(0., 1.55, .005);
    float radius = length(d * vec3(1., .65, 1.));
    float span = radius - .204;
    if (span <= 0.) return;
    vec3 u = normalize(d);
    vec3 tangent = normalize(vec3(-u.z, 0., u.x));
    vec3 lift = cross(tangent, u);
    float m = min(span * 8., 1.);
    float gate = m * m * (3. - 2. * m);
    float soft = 1. / (1. + 1.65 * span);
    float strength = mode == 1 ? 1.0 : .74;
    float reach = span * soft * gate * strength;

    // Three travelling waves with a delayed, flexible tip. Integer harmonics
    // match both the twelve-second idle clip and the sixty-second clock.
    float a = seconds * .523598775598299;
    vec3 lag = vec3(4., 4.65, 6.1);
    vec3 phase = vec3(3., 5., 8.) * a - lag * span +
                 vec3(dot(u, vec3(1.82, -.43, -1.2)),
                      dot(u, vec3(-2.4, 1.75, 2.2)),
                      dot(u, vec3(4.2, 3.1, -3.8)));
    vec3 s = sin(phase);
    vec3 c = cos(phase);
    vec3 heave = vec3(.113, .043, .018);
    vec2 drift = vec2(.029, .020);
    // Keep the static lift and wave clocks intact. Full gain on long tips,
    // fading at the bases, short front collar and more tightly packed back.
    float f = min(span * 12., 1.);
    float extra = .04 + .115 * smoothstep(-.75, -.38, u.z);
    extra *= smoothstep(.18, .60, abs(u.x)) * (1. - .5 * smoothstep(.30, .57, u.z));
    float gain = 1. + extra * f * f * (3. - 2. * f);
    vec3 wave = lift * dot(heave, s) + tangent * dot(drift, c.xy);
    vec3 bend = .024 * lift + gain * wave;
    p.xyz += reach * bend;

    // Inverse transpose of the longitudinal bend, before bone skinning.
    float slope = strength * soft * (gate * soft + span * 48. * m * (1. - m));
    vec3 db = tangent * dot(drift, s.xy * lag.xy) - lift * dot(heave, c * lag);
    float dGain = extra * 72. * f * (1. - f);
    vec3 delta = bend * slope + reach * (gain * db + dGain * wave);
    vec3 grad = d * vec3(1., .4225, 1.) / radius;
    bindNormal -= grad * (dot(bindNormal, delta) / (1. + dot(grad, delta)));
}
