// Mind the Gap, episode 1, cold open (Scene 1), as a 15 s motion guide for HappyWan.
// Shot list: requests/motion-film/mtg-ep01-cold-open.json (from script.md Scene 1, without the two spoken lines).
//
//   S1 0-4 s    wide, handheld, inside the station; tilts down from the arched glass entrance as Lena runs in
//   S2 4-8 s    close tracking shot (head and shoulders), backwards in front of Lena; phone at her ear, she talks
//               (lines go in close-ups only: the lips follow our voice only there, Tomas 2026-12-14)
//   S3 8-12 s   side-on medium from the left, the camera pans with her up the escalator; she checks her watch
//   S4 12-15 s  close-up at the top, camera almost still; she stops for a breath and looks up past the camera
//
// The world: the entrance glass is the plane z = 0 (outside is z < 0), the concourse runs along +z under an arched
// steel-and-glass roof (episode 1's station: the guide decides the architecture, so the arches must be in it), the
// escalator rises along +z on the left (x about -3.25) to a mezzanine at 6 m. People walk on paths; nothing is random at run
// time, so the guide is the same on every machine.
#include "../guide.h"
using namespace mg;

static const std::vector<Shot> SHOTS = {
    {"S01 wide: Lena runs in from the rain", 0.0, 4.0},
    {"S02 close tracking shot: Lena on the phone", 4.0, 8.0},
    {"S03 side-on medium from the left: up the escalator", 8.0, 12.0},
    {"S04 close-up: top of the escalator, she looks up", 12.0, 15.0},
};

// ---------------------------------------------------------------- the place
static const double ESC_X = -3.25, ESC_Z0 = 26.5, ESC_Z1 = 36.5, ESC_TOP = 6.0, ESC_HALF = 0.65;
static double esc_y(double z) { return clamp01((z - ESC_Z0) / (ESC_Z1 - ESC_Z0)) * ESC_TOP; }
static const double ESC_SPEED_Z = 0.43;   // the steps move about 0.5 m/s along the slope

// The roof: one segmental arch across the hall, 24 m span, springing at 10 m on the side walls, crown at 16 m.
static const double HALL_HALF = 12.0, SPRING = 10.0, ARCH_R = 15.0, ARCH_YC = 1.0, HALL_END = 46.0;
static double arch_y(double x) { return ARCH_YC + std::sqrt(std::max(0.0, ARCH_R * ARCH_R - x * x)); }

static void station(World& w, double t) {
    // floor: big wet tiles (two tones, so the camera's movement reads), darker pavement outside
    for (int i = -8; i < 8; i++) for (int j = -6; j < 31; j++) {
        double x0 = i * 1.5, z0 = j * 1.5;
        if (z0 >= 37.0) continue;   // under the mezzanine slab's top we keep the floor too, but end at the back
        V3 col = (z0 < 0) ? rgb(((i + j) & 1) ? 0x474d55 : 0x50565e) : rgb(((i + j) & 1) ? 0x5d6872 : 0x6a747d);
        w.quad({x0, 0, z0}, {x0 + 1.5, 0, z0}, {x0 + 1.5, 0, z0 + 1.5}, {x0, 0, z0 + 1.5}, col);
    }
    // outside: bright rainy daylight behind the glass, a dark kerb line
    w.quad({-40, -1, -14}, {40, -1, -14}, {40, 22, -14}, {-40, 22, -14}, rgb(0xe9eef2), true);
    w.block({-12, 0, -6.2}, {12, 0.15, -6.0}, rgb(0x3b4047));
    // the glass entrance fills the arch: mullions every 1.5 m up to the arch, three transoms, doors between x = -3 and 0
    for (int i = -8; i <= 8; i++) {
        double x = i * 1.5;
        w.block({x - 0.06, 0, -0.06}, {x + 0.06, arch_y(x), 0.06}, rgb(0x2f353c));
    }
    w.block({-12, 2.55, -0.07}, {12, 2.7, 0.07}, rgb(0x2f353c));
    w.block({-12, 7.0, -0.07}, {12, 7.15, 0.07}, rgb(0x2f353c));
    w.block({-12, SPRING - 0.08, -0.07}, {12, SPRING + 0.08, 0.07}, rgb(0x2f353c));
    // side walls with dark panels (boards and screens, always out of focus, no text)
    for (int s = -1; s <= 1; s += 2) {
        double x = 12 * s;
        w.quad({x, 0, 0}, {x, 0, HALL_END}, {x, SPRING, HALL_END}, {x, SPRING, 0}, rgb(0x7f878e));
        for (int k = 0; k < 5; k++) {
            double z0 = 3 + k * 7.5;
            w.quad({x - 0.05 * s, 3.2, z0}, {x - 0.05 * s, 3.2, z0 + 4}, {x - 0.05 * s, 5.0, z0 + 4}, {x - 0.05 * s, 5.0, z0},
                   rgb(0x262b31));
        }
    }
    // columns with a girder along their tops
    for (int s = -1; s <= 1; s += 2) {
        for (int k = 0; k < 5; k++) {
            double x = 7 * s, z = 4 + k * 8;
            w.block({x - 0.3, 0, z - 0.3}, {x + 0.3, 9.2, z + 0.3}, rgb(0x8b939a));
        }
        w.block({7 * s - 0.25, 9.2, 0}, {7 * s + 0.25, 9.7, HALL_END}, rgb(0x3a4047));
    }
    // the arched roof: dark steel ribs every 4 m, thin purlins along the hall, bright glass between (unlit)
    const int seg = 16;
    for (int i = 0; i < seg; i++) {
        double x0 = -HALL_HALF + 2 * HALL_HALF * i / seg, x1 = -HALL_HALF + 2 * HALL_HALF * (i + 1) / seg;
        double y0 = arch_y(x0), y1 = arch_y(x1);
        w.quad({x0, y0, 0}, {x1, y1, 0}, {x1, y1, HALL_END}, {x0, y0, HALL_END}, rgb(0xd5dde4), true);
        for (int k = 0; k <= 11; k++) w.beam({x0, y0 - 0.25, k * 4.0}, {x1, y1 - 0.25, k * 4.0}, 0.32, rgb(0x353b42));
        if (i % 2 == 0 && i > 0) w.beam({x0, y0 - 0.2, 0}, {x0, y0 - 0.2, HALL_END}, 0.1, rgb(0x353b42));
    }
    // back wall up into the arch, and the high board Lena looks up at in S4 (behind the camera there)
    for (int i = 0; i < seg; i++) {
        double x0 = -HALL_HALF + 2 * HALL_HALF * i / seg, x1 = -HALL_HALF + 2 * HALL_HALF * (i + 1) / seg;
        w.quad({x0, 0, HALL_END}, {x1, 0, HALL_END}, {x1, arch_y(x1), HALL_END}, {x0, arch_y(x0), HALL_END}, rgb(0x7a8289));
    }
    w.quad({-8, 8.5, 45.9}, {2, 8.5, 45.9}, {2, 10.8, 45.9}, {-8, 10.8, 45.9}, rgb(0x20252b));
    // mezzanine at 6 m from z = 37, with a glass balustrade (a top rail) and a gap for the escalator
    w.block({-12, 5.75, 37.0}, {12, 6.0, 46}, rgb(0x6f777e));
    w.block({-12, 6.0, 37.0}, {ESC_X - ESC_HALF - 0.1, 7.05, 37.08}, rgb(0x9aa6ae));
    w.block({ESC_X + ESC_HALF + 0.1, 6.0, 37.0}, {12, 7.05, 37.08}, rgb(0x9aa6ae));
    // escalator: a truss under it, two balustrades with black handrails, moving steps, flat landings
    V3 dir = norm(V3(0, ESC_TOP, ESC_Z1 - ESC_Z0));
    V3 nrm = norm(cross(V3(1, 0, 0), dir));
    double L = len(V3(0, ESC_TOP, ESC_Z1 - ESC_Z0));
    V3 mid(ESC_X, ESC_TOP / 2, (ESC_Z0 + ESC_Z1) / 2);
    w.box(mid - nrm * 0.45, {1, 0, 0}, nrm, dir, ESC_HALF + 0.15, 0.4, L / 2 + 0.6, rgb(0x7a838b));
    for (int s = -1; s <= 1; s += 2) {
        V3 off(s * (ESC_HALF + 0.08), 0, 0);
        w.box(mid + off + nrm * 0.45, {1, 0, 0}, nrm, dir, 0.06, 0.5, L / 2 + 0.6, rgb(0xb4c0c8));
        w.beam(V3(ESC_X, 1.0, ESC_Z0 - 1.2) + off, V3(ESC_X, 1.0, ESC_Z0) + off, 0.1, rgb(0x16181b));
        w.beam(V3(ESC_X, 1.0, ESC_Z0) + off, V3(ESC_X, ESC_TOP + 1.0, ESC_Z1) + off, 0.1, rgb(0x16181b));
        w.beam(V3(ESC_X, ESC_TOP + 1.0, ESC_Z1) + off, V3(ESC_X, ESC_TOP + 1.0, ESC_Z1 + 1.0) + off, 0.1, rgb(0x16181b));
    }
    double step = 0.4, phase = std::fmod(t * ESC_SPEED_Z, step);
    for (double z = ESC_Z0 + phase; z < ESC_Z1; z += step) {
        double y = esc_y(z);
        w.block({ESC_X - ESC_HALF, y - 0.22, z}, {ESC_X + ESC_HALF, y, z + step - 0.04},
                rgb(((int)std::floor((z - phase) / step) & 1) ? 0x2e3237 : 0x3a3f45));
    }
    w.block({ESC_X - ESC_HALF, -0.01, ESC_Z0 - 1.2}, {ESC_X + ESC_HALF, 0.02, ESC_Z0}, rgb(0x9aa2a9));
    w.block({ESC_X - ESC_HALF, ESC_TOP - 0.02, ESC_Z1}, {ESC_X + ESC_HALF, ESC_TOP + 0.01, ESC_Z1 + 1.0}, rgb(0x9aa2a9));
}

// ---------------------------------------------------------------- Lena
static Look lena_look() {
    Look k;
    k.coat = rgb(0xd29f22);   // mustard coat: the one warm colour in a grey station
    k.legs = rgb(0x24252b); k.skin = rgb(0xdcb59c); k.hair = rgb(0x9a7848);
    k.long_coat = true; k.long_hair = true; k.bag = true; k.bag_col = rgb(0x4e3320);
    return k;
}

// Her path per shot (cuts may skip a little time, as films do).
static const std::vector<Key> LENA_S1 = {{0.0, {-2.1, 0, -2.2}}, {0.65, {-1.9, 0, 0.2}}, {4.0, {-1.4, 0, 10.4}}};
static const std::vector<Key> LENA_S2 = {{4.0, {-1.35, 0, 10.6}}, {8.0, {-1.0, 0, 19.0}}};
static const std::vector<Key> LENA_S3 = {{8.0, {-3.55, 0, 24.8}}, {8.75, {-3.55, 0, 26.5}}, {12.0, {-3.55, 0, 32.6}}};
static const V3 LENA_S4(-3.25, ESC_TOP, 37.6);

static Pose lena_pose(double t) {
    Pose p; p.height = 1.70;
    if (t < 4.0) {
        p.pos = at(LENA_S1, t); p.yaw = heading(LENA_S1, t); p.stride = walked(LENA_S1, t) / 2.3; p.swing = 0.7;
    } else if (t < 8.0) {
        p.pos = at(LENA_S2, t); p.yaw = heading(LENA_S2, t); p.stride = walked(LENA_S2, t) / 1.55; p.swing = 0.5;
        p.phone_right = true;
    } else if (t < 12.0) {
        p.pos = at(LENA_S3, t); p.pos.y = esc_y(p.pos.z); p.yaw = 0;
        p.stride = walked(LENA_S3, t) / 1.3; p.swing = 0.42; p.knee_lift = 0.22;   // climbing the moving steps
        p.watch_left = t > 9.9 && t < 10.9;   // the watch check, well before the cut (it slipped into S4 at 10.6-11.75 s)
        if (p.watch_left) { p.head_pitch = -0.5; p.head_yaw = -0.25; }
    } else {
        p.pos = LENA_S4; p.yaw = 0; p.swing = 0;
        double look = smooth((t - 12.8) / 0.8);
        p.head_pitch = 0.45 * look; p.head_yaw = -0.18 * look;
    }
    return p;
}

// ---------------------------------------------------------------- the crowd
struct Walker { V3 p0, v; Look look; double height, stride_len; double from = -1, to = 99; bool on_escalator = false; };

static Look commuter_look(unsigned& seed, int umbrella) {
    auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return (seed >> 8) / double(1 << 24); };
    static const int coats[] = {0x3c4048, 0x4b5059, 0x2f333a, 0x55504a, 0x3a4552, 0x5c6168, 0x2d3640, 0x4a463f};
    static const int hairs[] = {0x2a211b, 0x3b2f25, 0x15130f, 0x6b5a44, 0x8a8a88};
    static const int skins[] = {0xc89f86, 0xb07f62, 0x8d5f45, 0xe0bfa6, 0x6e4a36};
    Look k;
    k.coat = rgb(coats[int(rnd() * 8) % 8]); k.legs = rgb(0x26282d);
    k.hair = rgb(hairs[int(rnd() * 5) % 5]); k.skin = rgb(skins[int(rnd() * 5) % 5]);
    k.long_coat = rnd() < 0.6; k.umbrella = umbrella;
    return k;
}

// Cameras are needed to keep people out of the lens (see camera_at below).
static Camera camera_at(double t, int s);

static std::vector<Walker> make_crowd() {
    std::vector<Walker> out;
    unsigned seed = 20261214u;
    auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return (seed >> 8) / double(1 << 24); };
    auto ok = [&](const Walker& w) {
        for (double t = 0; t < 15; t += 0.1) {
            V3 p = w.p0 + w.v * t; if (t < w.from || t > w.to) continue;
            int s = shot_at(SHOTS, t);
            Camera c = camera_at(t, s);
            V3 dc = c.pos - p; dc.y = 0;
            if (len(dc) < 1.4) return false;
            V3 dl = lena_pose(t).pos - p; dl.y = 0;
            if (len(dl) < 0.9) return false;
            if (s < 3) {   // nobody walks between the lens and Lena
                V3 a = c.pos, b = lena_pose(t).pos; a.y = b.y = 0; V3 q = p; q.y = 0;
                V3 ab = b - a; double u = clamp01(dot(q - a, ab) / std::max(1e-9, dot(ab, ab)));
                if (u > 0.02 && u < 0.98 && len(a + ab * u - q) < 0.75) return false;
            }
            for (int k = 0; k < 5; k++) for (int q = -1; q <= 1; q += 2) {   // columns
                V3 d = V3(7.0 * q, 0, 4 + k * 8) - p; d.y = 0; if (len(d) < 0.7) return false;
            }
            if (p.x > ESC_X - 1.1 && p.x < ESC_X + 1.1 && p.z > ESC_Z0 - 1.6 && p.z < ESC_Z1 + 0.5) return false;
            if (std::fabs(p.x) > 11.3 || p.z > 36.2) return false;
        }
        return true;
    };
    // inside: people crossing and walking along the concourse
    int tries = 0;
    while (out.size() < 38 && tries++ < 4000) {
        Walker w;
        double ang = (rnd() < 0.6) ? (rnd() < 0.5 ? 0 : PI) + (rnd() - 0.5) * 0.5 : (rnd() < 0.5 ? PI / 2 : -PI / 2) + (rnd() - 0.5) * 0.6;
        double sp = 1.1 + rnd() * 0.5;
        w.v = V3(std::sin(ang), 0, std::cos(ang)) * sp;
        w.p0 = V3(-10.5 + rnd() * 21, 0, 1.0 + rnd() * 34) - w.v * 7.5;   // centred on the middle of the film
        w.height = 1.6 + rnd() * 0.3; w.stride_len = 1.35 + rnd() * 0.2;
        w.look = commuter_look(seed, 0);   // inside nobody carries an open umbrella (the first film had them)
        if (ok(w)) out.push_back(w);
    }
    // outside in the rain, walking along the glass: umbrellas closed (v5: the model carried the guide's open ones
    // indoors, so the guide shows none)
    for (int i = 0; i < 9; i++) {
        Walker w;
        double dirx = (i % 2) ? 1 : -1;
        w.v = V3(dirx * (1.0 + rnd() * 0.4), 0, 0);
        w.p0 = V3(-dirx * (14 - rnd() * 6) - w.v.x * 3, 0, -1.6 - rnd() * 3.4);
        w.height = 1.65 + rnd() * 0.25; w.stride_len = 1.4;
        w.look = commuter_look(seed, 1);
        bool clear = true;
        for (double t = 0; t < 1.2; t += 0.1) { V3 d = lena_pose(t).pos - (w.p0 + w.v * t); d.y = 0; if (len(d) < 1.0) clear = false; }
        if (clear) out.push_back(w);
    }
    // on the escalator: nobody near Lena. A rider standing still while the camera follows her slides down the
    // frame, and the model read it as a down escalator (v5); one rider far ahead, near the top, stays.
    for (double z12 : {36.2}) {
        Walker w;
        w.p0 = V3(ESC_X + 0.32, 0, z12 - ESC_SPEED_Z * 12.0);
        w.v = V3(0, 0, ESC_SPEED_Z); w.on_escalator = true; w.height = 1.65 + rnd() * 0.25; w.stride_len = 1;
        w.look = commuter_look(seed, 0);
        out.push_back(w);
    }
    return out;
}

static const std::vector<Walker>& crowd() { static std::vector<Walker> c = make_crowd(); return c; }

// ---------------------------------------------------------------- cameras
static Camera camera_at(double t, int s) {
    Camera c;
    double hx = wobble(t, 1.0), hy = wobble(t, 2.0), hz = wobble(t, 3.0);
    if (s == 0) {          // S1: handheld wide, tilts down from the arched glass to the doors, pans to follow her in
        c.lens_mm = 32;   // 24 mm left her tiny for the first seconds (v5)
        c.pos = V3(2.6 + 0.04 * hx, 1.65 + 0.03 * hy, 12.6 + 0.03 * hz);
        V3 arch(-1.4, 7.8, 0.5), doors(-1.4, 1.9, 0.5), her = at(LENA_S1, t) + V3(0, 1.3, 0);
        V3 follow = mix(doors, her, 0.92 * smooth((t - 0.9) / 2.6));
        c.target = mix(arch, follow, smooth(t / 0.7)) + V3(0.08 * hz, 0.06 * hx, 0);
        c.roll = deg(1.2) * hy;
    } else if (s == 1) {   // S2: close tracking shot backwards in front of her (head and shoulders), slight handheld
        // 85 mm: at 50 mm and 1.9 m the frame ran from her waist up, and the model framed it even wider (v5)
        c.lens_mm = 85;
        V3 her = at(LENA_S2, t);
        c.pos = V3(her.x + 0.12 + 0.02 * hx, 1.58 + 0.015 * hy, her.z + 1.9);
        c.target = her + V3(0.02 * hz, 1.52, 0);
        c.roll = deg(0.8) * hx;
    } else if (s == 2) {   // S3: side-on from the LEFT (her watch side), pans up with her
        c.lens_mm = 40;   // high enough to look over the left balustrade
        Pose p = lena_pose(t);
        c.pos = V3(ESC_X - 3.1 + 0.02 * hx, 2.35 + 0.9 * p.pos.y, 29.2);
        c.target = p.pos + V3(0, 1.15, 0.25) + V3(0.03 * hz, 0.03 * hy, 0);
        c.roll = deg(0.4) * hy;
    } else {               // S4: close-up, almost still, a slow push in
        c.lens_mm = 50;
        double k = smooth((t - 12.0) / 3.0);
        c.pos = V3(-3.1, ESC_TOP + 1.56, 38.8 - 0.3 * k) + V3(0.006 * hx, 0.006 * hy, 0);
        c.target = LENA_S4 + V3(0, 1.58, 0);
    }
    return c;
}

// ---------------------------------------------------------------- the frame
static void build(World& w, double t, int) {
    station(w, t);
    person(w, lena_pose(t), lena_look());
    for (const Walker& c : crowd()) {
        Pose p; p.height = c.height;
        p.pos = c.p0 + c.v * t;
        if (c.on_escalator) { p.pos.y = esc_y(p.pos.z); if (p.pos.z > ESC_Z1 + 0.2) continue; p.swing = 0; }
        else { p.stride = len(c.v) * t / c.stride_len; p.swing = 0.42; }
        p.yaw = std::atan2(c.v.x, c.v.z);
        person(w, p, c.look);
    }
}

int main(int argc, char** argv) {
    Options o = parse(argc, argv, SHOTS);
    Style st;
    st.fog = rgb(0xbfc8d0); st.fog_density = 0.018; st.fog_max = 0.55;
    st.light = norm(V3(0.35, 1.0, 0.45));   // from the right of the concourse, so the escalator side is lit
    st.sky_top = rgb(0xcdd6de); st.sky_bottom = rgb(0xe4e9ed);
    return run(o, SHOTS, st, build, camera_at);
}
