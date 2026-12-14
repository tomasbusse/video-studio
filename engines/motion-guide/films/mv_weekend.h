// "I've Been Waiting for the Weekend" (englisch.music, B1, present perfect continuous): a one-minute music video in
// four 15 s motion guides, one place each, from the working week to the weekend. Tomas, 14 Dec 2026: "no boring
// singing into the screen, different scenes, movement, gorgeous 30 male". The lead (Theo, about 30, white shirt,
// navy trousers) sings only in short close-ups while he moves, never standing still and staring into the lens.
//
//   segment 1  office at night       he works late alone, stretches, checks his watch, stands up, walks out fast
//   segment 2  London street, rain   he bursts out into the rain, runs along the pavement, a bus overtakes him,
//                                    he stops at the zebra crossing and spins with his arms wide
//   segment 3  Thames path, morning  he cycles along the river, the bridge ahead, raises a fist as he passes
//   segment 4  rooftop at sunset     he joins his friends, they dance, the camera rises over the skyline
//
// Each segment is its own film (films/mv_weekend_<n>.cpp sets MV_SEGMENT and includes this file); the cut times sit
// on the song's beats (SEG_CUTS, from the song's beat grid) and the close-up with a sung line is the third shot.
#pragma once
#include "../guide.h"
using namespace mg;

#ifndef MV_SEGMENT
#error "set MV_SEGMENT to 1..4"
#endif

// ---------------------------------------------------------------- timing (seconds from the segment's start)
// From the song (ACE take 2): 95.6 bpm, a beat every 0.6276 s, the first at 0.23 s, bar lines (the stressed word
// of each sung line) at 1.485 + 2.5105 k s. The film is song 0.293 - 59.162 s: segments start at 0.293, 15.293,
// 29.727 and 44.162 (all on beats), so segments 2 and 3 use 14.434 s of their 15 s and every cut below is on a
// beat. The sung close-up of each segment is its second or fourth shot (see the requests' "sing" windows).
static const double BEAT = 0.6276;
static const double SEG_CUTS[4][5] = {
    {0.0, 3.703, 6.214, 9.979, 15.0},    // intro: wide, stretch, watch and stand up | line 1 sung walking (10.35-15.0)
    {0.0, 3.766, 9.414, 11.925, 15.0},   // verse: out into the rain | line 3 sung running (5.43-9.41) | bus | crossing
    {0.0, 3.766, 9.414, 11.925, 15.0},   // chorus: river wide | "counting" line sung on the bike (6.11-9.41) | high | fist
    {0.0, 1.883, 6.904, 10.040, 15.0},   // "Now the weekend's here": door | sung walking in (1.88-6.24) | dance | crane
};
static const double BEAT0[4] = {0.565, 0.0, 0.0, 0.0};
static const double* CUT = SEG_CUTS[MV_SEGMENT - 1];

// Time inside shot k as 0..1 (for moves that must finish before the cut).
static inline double in_shot(double t, int k) { return clamp01((t - CUT[k]) / (CUT[k + 1] - CUT[k])); }
static inline double beat_phase(double t) { return (t - BEAT0[MV_SEGMENT - 1]) / BEAT; }

// ---------------------------------------------------------------- people
static inline Look theo_look() {
    Look k;
    k.coat = rgb(0xf1ede6);   // white shirt: the brightest thing in every shot
    k.legs = rgb(0x1e2a48);   // navy trousers
    k.skin = rgb(0xd0a487); k.hair = rgb(0x3b2a1d);
    k.long_coat = false;
    return k;
}
static const double THEO_H = 1.84;

static inline Look friend_look(int i) {
    static const int coats[] = {0xc0392b, 0x1f8a8a, 0xe0b43a, 0x8e6bb8, 0x2f4f8f, 0xd9733f, 0x5d8c4a};
    static const int hairs[] = {0x1a1410, 0x8a5a2b, 0x2b1d14, 0xb98b4e, 0x111111, 0x5a3a22, 0x3a2a1d};
    static const int skins[] = {0xe0bfa6, 0x8d5f45, 0xc89f86, 0xf0d0b8, 0x6e4a36, 0xd6ad8e, 0xb07f62};
    Look k;
    k.coat = rgb(coats[i % 7]); k.hair = rgb(hairs[i % 7]); k.skin = rgb(skins[i % 7]);
    k.legs = rgb(i % 2 ? 0x2a2c33 : 0x3d4c66);
    k.long_coat = false; k.long_hair = (i % 3 != 1);
    return k;
}

// A bicycle: two wheels (rings with four turning spokes), frame, saddle, bars. pos = ground under the crank.
static inline void bicycle(World& w, const V3& pos, double yaw, double wheel_turn) {
    V3 f(std::sin(yaw), 0, std::cos(yaw)), up(0, 1, 0), side = norm(cross(f, up));
    const V3 metal = rgb(0x2f6f5e), tyre = rgb(0x18191c);
    auto P = [&](double a, double h) { return pos + f * a + up * h; };
    for (double cx : {-0.52, 0.55}) {
        V3 c = P(cx, 0.34);
        const int n = 14;
        for (int i = 0; i < n; i++) {
            double a0 = 2 * PI * i / n, a1 = 2 * PI * (i + 1) / n;
            w.beam(c + f * (0.34 * std::cos(a0)) + up * (0.34 * std::sin(a0)),
                   c + f * (0.34 * std::cos(a1)) + up * (0.34 * std::sin(a1)), 0.045, tyre);
        }
        for (int i = 0; i < 4; i++) {
            double a = wheel_turn + PI / 2 * i;
            w.beam(c, c + f * (0.31 * std::cos(a)) + up * (0.31 * std::sin(a)), 0.015, rgb(0x9aa0a6));
        }
    }
    w.beam(P(-0.52, 0.34), P(0, 0.3), 0.04, metal);      // chain stay
    w.beam(P(0, 0.3), P(-0.16, 0.9), 0.045, metal);      // seat tube
    w.beam(P(-0.52, 0.34), P(-0.16, 0.9), 0.035, metal); // seat stay
    w.beam(P(-0.16, 0.86), P(0.42, 0.92), 0.045, metal); // top tube
    w.beam(P(0, 0.3), P(0.42, 0.88), 0.05, metal);       // down tube
    w.beam(P(0.42, 0.88), P(0.55, 0.34), 0.04, metal);   // fork
    w.beam(P(0.42, 0.88), P(0.4, 1.04), 0.04, metal);    // stem
    w.beam(P(0.4, 1.04) - side * 0.26, P(0.4, 1.04) + side * 0.26, 0.035, rgb(0x222326));   // bars
    w.box(P(-0.18, 0.95), side, up, f, 0.08, 0.03, 0.13, rgb(0x2b2018));   // saddle
}

// A rider on the bicycle: hips on the saddle, leaning forward, hands on the bars, feet on the pedals.
static inline Pose rider(const V3& pos, double yaw, double crank_cycles) {
    Pose p; p.height = THEO_H;
    V3 f(std::sin(yaw), 0, std::cos(yaw));
    p.pos = pos - f * 0.18; p.yaw = yaw; p.swing = 0; p.drop = -0.06; p.lean = 0.35; p.reach = 1;
    p.legs = 2; p.crank = pos + V3(0, 0.3, 0); p.crank_phase = crank_cycles;
    return p;
}

// ---------------------------------------------------------------- shapes
static inline void city_windows(World& w, double x0, double x1, double y0, double y1, double z, double face, unsigned seed,
                         double lit_share, int lit_col, int dark_col) {
    // A facade of windows on the plane z (face = +1 or -1: which side looks at the camera), 1.4 x 1.9 m every 3 x 3.2 m.
    for (double x = x0 + 0.8; x + 1.4 < x1; x += 3.0)
        for (double y = y0 + 0.7; y + 1.9 < y1; y += 3.2) {
            seed = seed * 1664525u + 1013904223u;
            bool lit = (seed >> 8) / double(1 << 24) < lit_share;
            w.quad({x, y, z - 0.02 * face}, {x + 1.4, y, z - 0.02 * face}, {x + 1.4, y + 1.9, z - 0.02 * face},
                   {x, y + 1.9, z - 0.02 * face}, rgb(lit ? lit_col : dark_col), lit);
        }
}
static inline void side_windows(World& w, double x, double z0, double z1, double y0, double y1, double face, unsigned seed,
                         double lit_share, int lit_col, int dark_col) {
    // The same on a plane x = const (a street facade); face = which way it looks (+1 towards +x).
    for (double z = z0 + 0.8; z + 1.4 < z1; z += 3.0)
        for (double y = y0 + 0.7; y + 1.9 < y1; y += 3.2) {
            seed = seed * 1664525u + 1013904223u;
            bool lit = (seed >> 8) / double(1 << 24) < lit_share;
            double xx = x + 0.03 * face;
            w.quad({xx, y, z}, {xx, y, z + 1.4}, {xx, y + 1.9, z + 1.4}, {xx, y + 1.9, z}, rgb(lit ? lit_col : dark_col), lit);
        }
}

// ================================================================= segment 1: the office at night
#if MV_SEGMENT == 1
static const std::vector<Shot> SHOTS = {
    {"S01 wide: the dark office, he works alone by the window", CUT[0], CUT[1]},
    {"S02 side medium: he leans back and stretches", CUT[1], CUT[2]},
    {"S03 close-up: he checks his watch, stands, shuts the laptop", CUT[2], CUT[3]},
    {"S04 close tracking shot: he walks fast down the aisle, singing", CUT[3], CUT[4]},
};
static const V3 DESK(2.4, 0, 21.0);   // his desk, near the window wall at z = 24
static const V3 SEAT(2.4, 0, 20.35);

static void office(World& w) {
    for (int i = -5; i < 5; i++) for (int j = 0; j < 12; j++) {   // carpet tiles, two tones so the camera move reads
        double x0 = i * 2.0, z0 = j * 2.0;
        w.quad({x0, 0, z0}, {x0 + 2, 0, z0}, {x0 + 2, 0, z0 + 2}, {x0, 0, z0 + 2}, rgb(((i + j) & 1) ? 0x3d424b : 0x464b54));
    }
    w.quad({-10, 3.2, 0}, {10, 3.2, 0}, {10, 3.2, 24}, {-10, 3.2, 24}, rgb(0x262a31));            // ceiling
    for (int j = 1; j < 12; j += 2) w.quad({-6, 3.19, j * 2.0}, {6, 3.19, j * 2.0}, {6, 3.19, j * 2.0 + 0.5},
                                           {-6, 3.19, j * 2.0 + 0.5}, rgb(0x353a42));         // light panels, off
    for (int s = -1; s <= 1; s += 2) w.quad({10.0 * s, 0, 0}, {10.0 * s, 0, 24}, {10.0 * s, 3.2, 24}, {10.0 * s, 3.2, 0}, rgb(0x2d3138));
    w.quad({-10, 0, 0}, {10, 0, 0}, {10, 3.2, 0}, {-10, 3.2, 0}, rgb(0x2d3138));
    // the window wall: floor-to-ceiling glass with thin mullions, the City at night beyond (we are 120 m up)
    for (int i = -6; i <= 6; i++) w.block({i * 1.6 - 0.04, 0, 23.96}, {i * 1.6 + 0.04, 3.2, 24.04}, rgb(0x1b1e23));
    w.block({-10, 0, 23.9}, {10, 0.12, 24.1}, rgb(0x1b1e23));
    unsigned seed = 1214u;
    auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return (seed >> 8) / double(1 << 24); };
    for (int k = 0; k < 26; k++) {
        double x = -90 + k * 7.2 + rnd() * 3, z = 70 + rnd() * 90, wdt = 8 + rnd() * 10, top = -40 + rnd() * 80;
        if (std::fabs(x) < 8 && top > 25) top = 25;   // keep the middle of the view open
        w.block({x, -130, z}, {x + wdt, top, z + 12}, rgb(0x121826));
        city_windows(w, x, x + wdt, top - 60, top, z, 1, seed + k, 0.35, 0xe9c37a, 0x0e1420);
        if (k % 6 == 2) w.sphere({x + wdt / 2, top + 0.8, z + 6}, 0.6, rgb(0xd04030), {0, 0, 0}, {0, 0, 0}, 0, 5);   // aircraft light
    }
    // desks in rows either side of the central aisle (x -1.5..1.5), monitors dark, chairs pushed in
    auto desk = [&](double x, double z, bool his) {
        w.block({x - 0.8, 0.70, z - 0.4}, {x + 0.8, 0.74, z + 0.4}, rgb(0xb9bec6));
        w.block({x - 0.78, 0, z - 0.38}, {x - 0.74, 0.70, z + 0.38}, rgb(0x8d939b));
        w.block({x + 0.74, 0, z - 0.38}, {x + 0.78, 0.70, z + 0.38}, rgb(0x8d939b));
        if (!his) {
            w.block({x - 0.3, 0.78, z + 0.22}, {x + 0.3, 1.16, z + 0.26}, rgb(0x15171b));       // monitor
            w.block({x - 0.25, 0.42, z - 0.85}, {x + 0.25, 0.48, z - 0.35}, rgb(0x2a2d33));     // chair seat
            w.block({x - 0.25, 0.48, z - 0.88}, {x + 0.25, 0.98, z - 0.82}, rgb(0x2a2d33));     // chair back
        }
    };
    for (double z : {5.0, 7.6, 10.2, 12.8, 15.4, 18.0})
        for (double x : {-4.1, -2.4, 2.4, 4.1}) desk(x, z, false);
    desk(DESK.x, DESK.z, true);
    // his desk: an open laptop, a coffee mug, the one warm lamp in the room, a pool of its light
    w.block({DESK.x - 0.2, 0.74, DESK.z - 0.2}, {DESK.x + 0.2, 0.76, DESK.z + 0.08}, rgb(0x9aa0a6));
    w.beam({DESK.x - 0.6, 0.74, DESK.z + 0.25}, {DESK.x - 0.6, 1.12, DESK.z + 0.25}, 0.03, rgb(0x222326));
    w.sphere({DESK.x - 0.6, 1.14, DESK.z + 0.18}, 0.08, rgb(0xffd08a), {0, 0, 0}, {0, 0, 0}, 0, 6);
    for (int tri = 0; tri < 1; tri++) w.quad({DESK.x - 0.78, 0.745, DESK.z - 0.38}, {DESK.x + 0.3, 0.745, DESK.z - 0.38},
                                             {DESK.x + 0.3, 0.745, DESK.z + 0.38}, {DESK.x - 0.78, 0.745, DESK.z + 0.38},
                                             rgb(0xcbb48a), true);
    w.block({DESK.x + 0.45, 0.74, DESK.z - 0.1}, {DESK.x + 0.53, 0.84, DESK.z - 0.02}, rgb(0xe8e2d8));   // mug
}

static double stand_k(double t) { return t < CUT[2] ? 0 : smooth((in_shot(t, 2) - 0.25) / 0.3); }   // 0 sitting .. 1 standing

static Pose theo(double t) {
    Pose p; p.height = THEO_H;
    if (t < CUT[3]) {
        p.pos = SEAT; p.yaw = 0; p.swing = 0;
        double sit = 1 - stand_k(t);
        p.drop = 0.355 * sit; p.legs = sit > 0.45 ? 1 : 0;
        p.pos.z -= 0.3 * (1 - sit);                          // he pushes the chair back as he stands
        if (t < CUT[1]) { p.reach = 1; p.head_pitch = -0.15 + 0.05 * std::sin(t * 1.3); }   // typing
        else if (t < CUT[2]) {   // he stops typing, leans back and stretches, arms high, then lets them drop
            double k = in_shot(t, 1);
            double stretch = smooth((k - 0.1) / 0.3) * (1 - smooth((k - 0.65) / 0.25));
            p.reach = 1 - smooth(k / 0.15);
            p.lean = -0.22 * stretch; p.arms_up = stretch; p.head_pitch = 0.35 * stretch;
        } else {                 // he checks his watch (late again), stands up, shuts the laptop, turns to go
            double k = in_shot(t, 2);
            p.watch_left = k < 0.24;
            if (p.watch_left) { p.head_pitch = -0.45; p.head_yaw = -0.2; }
            p.reach = (k > 0.58 && k < 0.76) ? 0.7 : 0.0;
            if (k >= 0.24) p.head_pitch = (k < 0.76) ? -0.3 : 0.05;
            p.head_yaw = -0.9 * smooth((k - 0.76) / 0.2);
            p.yaw = -0.8 * smooth((k - 0.85) / 0.15);
        }
    } else {   // he walks fast down the aisle towards the lifts (towards -z), singing
        static const std::vector<Key> path = {{CUT[3], {0.45, 0, 19.0}}, {CUT[4], {0.3, 0, 10.6}}};
        p.pos = at(path, t); p.yaw = PI; p.stride = walked(path, t) / 1.6; p.swing = 0.5;
        p.head_yaw = 0.25 * std::sin(1.3 * (t - CUT[3]));   // glances at the empty desks, never into the lens
    }
    return p;
}

static Camera camera_at(double t, int s) {
    Camera c;
    double hx = wobble(t, 1.0), hy = wobble(t, 2.0);
    V3 head = theo(t).pos + V3(0, 1.25, 0);
    if (s == 0) {          // S1: wide, a slow dolly down the aisle towards his back and the City lights
        c.lens_mm = 28;
        double k = smooth(in_shot(t, 0));
        c.pos = V3(0.2, 1.5, 8.0 + 6.0 * k);
        c.target = mix(V3(1.2, 1.3, 22.0), head, 0.6);
    } else if (s == 1) {   // S2: side medium from his left, a slow arc
        c.lens_mm = 50;
        double a = deg(78 - 28 * smooth(in_shot(t, 1)));
        c.pos = V3(SEAT.x + 2.1 * std::sin(a), 1.25, SEAT.z + 2.1 * std::cos(a));
        c.target = SEAT + V3(0, 1.05, 0.15);
    } else if (s == 2) {   // S3: close-up, three-quarter front, handheld, rising as he stands
        c.lens_mm = 50;
        double k = stand_k(t);
        c.pos = V3(SEAT.x + 1.0 + 0.02 * hx, 1.25 + 0.4 * k + 0.015 * hy, SEAT.z + 1.55);
        c.target = theo(t).pos + V3(0, 1.08 + 0.55 * k, 0);
        c.roll = deg(0.8) * hy;
    } else {               // S4: close tracking shot, backwards in front of him down the aisle, head and shoulders
        c.lens_mm = 50;
        V3 me = theo(t).pos;
        c.pos = V3(me.x + 0.25 + 0.02 * hx, 1.82 + 0.015 * hy, me.z - 2.1);
        c.target = me + V3(0, 1.72, 0);
        c.roll = deg(0.6) * hx;
    }
    return c;
}

static void build(World& w, double t, int) {
    office(w);
    person(w, theo(t), theo_look());
}

static Style style() {
    Style st;
    st.sky_top = rgb(0x0a0f1c); st.sky_bottom = rgb(0x1f2a44);
    st.fog = rgb(0x141a28); st.fog_density = 0.012; st.fog_max = 0.6;
    st.light = norm(V3(-0.3, 0.8, 0.6)); st.ambient = 0.55;
    return st;
}
#endif

// ================================================================= segment 2: the London street at night, rain
#if MV_SEGMENT == 2
static const std::vector<Shot> SHOTS = {
    {"S01 wide: he bursts out of the office door into the rain and runs", CUT[0], CUT[1]},
    {"S02 close tracking shot: he runs along the pavement, sings", CUT[1], CUT[2]},
    {"S03 low wide: a red bus overtakes him on the road", CUT[2], CUT[3]},
    {"S04 medium: at the zebra crossing he spins, arms wide", CUT[3], CUT[4]},
};
// The street runs along z. Road x -4..4 (traffic keeps left: going +z at x = +2, going -z at x = -2), pavements
// x 4..7 and -7..-4 at 0.15 m, house fronts at x = +-7. He runs along the +x pavement in +z.
static const double PAVE = 0.15;
static const V3 CROSS(5.0, PAVE, 41.0);   // where he stops: the kerb by the zebra crossing

static void street(World& w, double t) {
    for (int j = -4; j < 40; j++) {   // road in two tones every 4 m (wet asphalt), lane dashes
        double z0 = j * 4.0;
        w.quad({-4, 0, z0}, {4, 0, z0}, {4, 0, z0 + 4}, {-4, 0, z0 + 4}, rgb((j & 1) ? 0x262a31 : 0x2c3038));
        w.quad({-0.07, 0.005, z0}, {0.07, 0.005, z0}, {0.07, 0.005, z0 + 2}, {-0.07, 0.005, z0 + 2}, rgb(0xa9adb2));
    }
    for (int k = 0; k < 6; k++) {     // the zebra crossing: white stripes along the traffic, side by side across the road
        double x0 = -3.8 + k * 1.3;
        w.quad({x0, 0.006, 40.0}, {x0 + 0.65, 0.006, 40.0}, {x0 + 0.65, 0.006, 43.0}, {x0, 0.006, 43.0}, rgb(0xd8dadc));
    }
    for (int s = -1; s <= 1; s += 2) {
        for (int j = -4; j < 80; j++) {   // pavement slabs
            double z0 = j * 2.0, xa = 4.0 * s, xb = 7.0 * s;
            w.quad({xa, PAVE, z0}, {xb, PAVE, z0}, {xb, PAVE, z0 + 2}, {xa, PAVE, z0 + 2}, rgb((j & 1) ? 0x474b52 : 0x50545b));
        }
        w.block({std::min(3.9 * s, 4.05 * s), 0, -16}, {std::max(3.9 * s, 4.05 * s), PAVE, 160}, rgb(0x6b6f75));   // kerb
        // house fronts: brick terraces 14 m high, windows above, lit shopfronts below
        double x = 7.0 * s;
        w.quad({x, 0, -16}, {x, 0, 160}, {x, 14, 160}, {x, 14, -16}, rgb(s > 0 ? 0x5a3f36 : 0x4f3a33));
        side_windows(w, x, -16, 160, 3.4, 14, -s, s > 0 ? 77u : 91u, 0.4, 0xd9b36c, 0x1d2026);
        for (double z0 = -14; z0 < 150; z0 += 6.5) {
            if (s > 0 && z0 > 1 && z0 < 9) continue;   // the office door's bay
            double xx = x - 0.03 * s;
            w.quad({xx, 0.4, z0}, {xx, 0.4, z0 + 4.2}, {xx, 2.9, z0 + 4.2}, {xx, 2.9, z0}, rgb(0xd8b47a), true);
        }
        // street lamps on the kerb every 14 m, a warm light on an arm over the road
        for (double z = -7; z < 150; z += 14) {
            w.beam({4.4 * s, PAVE, z}, {4.4 * s, 5.6, z}, 0.12, rgb(0x1e2024));
            w.beam({4.4 * s, 5.6, z}, {3.6 * s, 5.6, z}, 0.08, rgb(0x1e2024));
            w.sphere({3.6 * s, 5.45, z}, 0.2, rgb(0xffd59a), {0, 0, 0}, {0, 0, 0}, 0, 6);
        }
        // Belisha beacons at the zebra crossing: black-and-white poles, orange globes
        w.beam({4.3 * s, PAVE, 39.6}, {4.3 * s, 2.6, 39.6}, 0.1, rgb(0xdedede));
        w.sphere({4.3 * s, 2.8, 39.6}, 0.2, rgb(0xff9a2a), {0, 0, 0}, {0, 0, 0}, 0, 6);
    }
    // the office: a tall lit glass door in a dark stone bay on the +x side at z = 5
    w.quad({6.97, 0, 3.6}, {6.97, 0, 6.4}, {6.97, 3.4, 6.4}, {6.97, 3.4, 3.6}, rgb(0x3a3d42));
    w.quad({6.95, PAVE, 4.3}, {6.95, PAVE, 5.7}, {6.95, 2.6, 5.7}, {6.95, 2.6, 4.3}, rgb(0xcfd8de), true);
    // the red double-decker going +z in the left lane (x = +2): it comes from behind him in S3 and overtakes
    double bz = (t < CUT[2] || t >= CUT[3]) ? -200 : 12.0 + 13.0 * (t - CUT[2]);   // passes him about 1.9 s into S3
    {
        double x0 = 0.8, x1 = 3.3, z0 = bz - 5.5, z1 = bz + 5.5;
        w.block({x0, 0.35, z0}, {x1, 4.4, z1}, rgb(0xb3261e));
        for (int deck = 0; deck < 2; deck++) {
            double y0 = deck ? 2.75 : 1.2, y1 = deck ? 3.9 : 2.3;
            for (double xs : {x0 - 0.01, x1 + 0.01})
                w.quad({xs, y0, z0 + 0.6}, {xs, y0, z1 - 0.8}, {xs, y1, z1 - 0.8}, {xs, y1, z0 + 0.6}, rgb(0xe8d29a), true);
            w.quad({x0 + 0.2, y0, z1 + 0.01}, {x1 - 0.2, y0, z1 + 0.01}, {x1 - 0.2, y1, z1 + 0.01}, {x0 + 0.2, y1, z1 + 0.01},
                   rgb(0xe8d29a), true);
        }
        for (double zw : {z0 + 1.6, z1 - 2.0}) for (double xs : {x0 - 0.05, x1 + 0.05})
            w.block({xs - 0.06, 0, zw - 0.5}, {xs + 0.06, 0.95, zw + 0.5}, rgb(0x111214));
    }
    // a black taxi going -z in the far lane early in S1, and one parked further up
    for (double tz : {60.0, 25.0}) {   // black taxis parked in the far lane
        w.block({-3.6, 0.3, tz - 2.2}, {-1.9, 1.55, tz + 2.2}, rgb(0x141518));
        w.block({-3.5, 1.55, tz - 1.0}, {-2.0, 1.85, tz + 1.0}, rgb(0x141518));
    }
}

static Pose theo(double t) {
    Pose p; p.height = THEO_H;
    static const std::vector<Key> S1 = {{0.0, {8.2, PAVE, 5.0}}, {0.35, {8.2, PAVE, 5.0}}, {1.0, {6.0, PAVE, 5.4}},
                                        {1.5, {5.5, PAVE, 6.6}}, {3.8, {5.4, PAVE, 13.4}}};
    static const std::vector<Key> S3 = {{0, {5.5, PAVE, 31.6}}, {1, {5.5, PAVE, 38.6}}};
    if (t < CUT[1]) {
        std::vector<Key> k1 = S1; k1.back().t = CUT[1];
        p.pos = at(k1, t); p.yaw = heading(k1, t, -PI / 2); p.stride = walked(k1, t) / 2.4; p.swing = 0.7; p.lean = 0.08;
    } else if (t < CUT[2]) {
        std::vector<Key> k2 = {{CUT[1], {5.5, PAVE, 15.4}}, {CUT[2], {5.5, PAVE, 30.6}}};
        p.pos = at(k2, t); p.yaw = 0; p.stride = walked(k2, t) / 2.4; p.swing = 0.65; p.lean = 0.08;
    } else if (t < CUT[3]) {
        std::vector<Key> k3 = {{CUT[2], S3[0].p}, {CUT[3], S3[1].p}};
        p.pos = at(k3, t); p.yaw = 0; p.stride = walked(k3, t) / 2.4; p.swing = 0.7; p.lean = 0.1;
        double k = in_shot(t, 2);
        if (k > 0.45 && k < 0.6) p.knee_lift = 0.5;   // a jump over a puddle
    } else {   // at the kerb by the crossing: looks up into the rain, arms open, turns slowly round
        double k = in_shot(t, 3);
        p.pos = CROSS; p.swing = 0;
        p.yaw = -PI / 2 + 2.2 * smooth((k - 0.2) / 0.75);
        p.arms_wide = smooth((k - 0.1) / 0.3); p.head_pitch = 0.55 * smooth((k - 0.05) / 0.3);
    }
    return p;
}

static Camera camera_at(double t, int s) {
    Camera c;
    double hx = wobble(t, 1.0), hy = wobble(t, 2.0), hz = wobble(t, 3.0);
    Pose me = theo(t);
    if (s == 0) {          // S1: wide from the far pavement, handheld, finds the door, pans with him as he runs
        c.lens_mm = 28;
        c.pos = V3(-1.0 + 0.04 * hx, 1.75 + 0.03 * hy, 12.5 + 0.03 * hz);
        V3 door(6.9, 1.5, 5.0), him = me.pos + V3(0, 1.3, 0);
        c.target = mix(door, him, smooth((t - 0.9) / 1.4)) + V3(0, 0.05 * hy, 0);
        c.roll = deg(1.0) * hy;
    } else if (s == 1) {   // S2: close tracking shot backwards in front of him, head and shoulders
        c.lens_mm = 50;
        c.pos = V3(me.pos.x - 0.15 + 0.03 * hx, 1.85 + 0.025 * hy, me.pos.z + 2.1);
        c.target = me.pos + V3(0, 1.62, 0);
        c.roll = deg(1.2) * hx;
    } else if (s == 2) {   // S3: low wide on the pavement, he runs at the lens, the bus overtakes on the road
        c.lens_mm = 20;
        c.pos = V3(4.75, 0.45, 41.5);
        c.target = mix(V3(4.6, 1.3, 30.0), me.pos + V3(-0.4, 1.0, 0), 0.6);
    } else {               // S4: medium, the camera circles slowly round him from the road side
        c.lens_mm = 35;
        double a = -0.75 + 1.4 * smooth(in_shot(t, 3));
        c.pos = V3(CROSS.x - 3.1 * std::cos(a), 1.35 + 0.5 * in_shot(t, 3), CROSS.z + 3.1 * std::sin(a));
        c.target = CROSS + V3(0, 1.35, 0);
    }
    return c;
}

static void build(World& w, double t, int) {
    street(w, t);
    person(w, theo(t), theo_look());
    // a few people far up the street under umbrellas, walking away (nobody near him)
    for (int i = 0; i < 5; i++) {
        Pose p; p.height = 1.7 + 0.05 * (i % 3);
        double sp = 1.2 + 0.1 * i, z0 = 50 + 9 * i;
        double xs = (i % 2) ? -5.4 : -6.2;
        p.pos = V3(i == 2 ? 6.2 : xs, PAVE, z0 + sp * t); p.yaw = 0; p.stride = sp * t / 1.4; p.swing = 0.4;
        Look k = friend_look(i); k.coat = rgb(0x2a2d33); k.long_coat = true; k.umbrella = 2;
        person(w, p, k);
    }
}

static Style style() {
    Style st;
    st.sky_top = rgb(0x0b1020); st.sky_bottom = rgb(0x232b3d);
    st.fog = rgb(0x1c2333); st.fog_density = 0.02; st.fog_max = 0.65;
    st.light = norm(V3(0.2, 1.0, -0.3)); st.ambient = 0.5;
    return st;
}
#endif

// ================================================================= segment 3: the Thames path, Saturday morning
#if MV_SEGMENT == 3
static const std::vector<Shot> SHOTS = {
    {"S01 wide side-on tracking: he cycles along the river", CUT[0], CUT[1]},
    {"S02 close tracking shot in front: he rides and sings", CUT[1], CUT[2]},
    {"S03 high wide rising: the path, the trees, the bridge ahead", CUT[2], CUT[3]},
    {"S04 low front: he rides at the lens, fist in the air, passes", CUT[3], CUT[4]},
};
// The path runs along z (x -2..2, he keeps left: x = +0.6, riding +z), the river wall and railings at x = 2.3,
// the Thames beyond (x > 2.6, water 2.5 m down), plane trees on the land side at x = -3.5, a stone bridge at z = 190.
static const double SPEED = 4.6;   // m/s on the bike
static double ride_z(double t) {
    // one continuous ride; each shot picks up a little further on (cuts skip a few metres, as films do)
    return SPEED * t + (t >= CUT[1] ? 4 : 0) + (t >= CUT[2] ? 6 : 0) + (t >= CUT[3] ? 8 : 0);
}

static void riverside(World& w) {
    for (int j = -8; j < 70; j++) {   // path and grass in bands every 4 m
        double z0 = j * 4.0;
        w.quad({-2, 0, z0}, {2, 0, z0}, {2, 0, z0 + 4}, {-2, 0, z0 + 4}, rgb((j & 1) ? 0x9c8f78 : 0xa69a83));
        w.quad({-30, 0, z0}, {-2, 0, z0}, {-2, 0, z0 + 4}, {-30, 0, z0 + 4}, rgb((j & 1) ? 0x6f7d4f : 0x768456));
    }
    w.block({2.0, 0, -32}, {2.6, 0.9, 280}, rgb(0xb0a58f));   // the river wall
    for (double z = -32; z < 280; z += 2.0) w.beam({2.3, 0.9, z}, {2.3, 1.75, z}, 0.05, rgb(0x16181b));   // railings
    w.beam({2.3, 1.75, -32}, {2.3, 1.75, 280}, 0.06, rgb(0x16181b));
    w.beam({2.3, 1.3, -32}, {2.3, 1.3, 280}, 0.04, rgb(0x16181b));
    for (int j = -2; j < 30; j++) {   // the river, sunlit, in long bands
        double z0 = j * 12.0;
        w.quad({2.6, -2.5, z0}, {260, -2.5, z0}, {260, -2.5, z0 + 12}, {2.6, -2.5, z0 + 12}, rgb((j & 1) ? 0x6f8ea0 : 0x7a98a9));
    }
    for (int k = 0; k < 24; k++) {    // the far bank: low warm buildings
        double z0 = -40 + k * 14, hgt = 10 + (k * 37 % 23);
        w.block({250, -2.5, z0}, {268, hgt, z0 + 12}, rgb((k & 1) ? 0xb9aa8f : 0xa89a80));
    }
    for (double z = -30; z < 260; z += 9.0) {   // plane trees on the land side
        w.beam({-3.5, 0, z}, {-3.5, 3.6, z}, 0.3, rgb(0x4a3b2c));
        w.sphere({-3.5, 5.2, z}, 2.3, rgb(0x5f7240), {0, 0, 0}, {0, 0, 0}, 0, 7);
        if (int(z) % 27 == 0) w.block({-2.9, 0, z + 3}, {-2.3, 0.45, z + 5}, rgb(0x5b4a38));   // a bench
    }
    // the stone bridge across the river ahead: deck, parapet and piers
    w.block({2.0, 7.0, 186}, {262, 8.6, 196}, rgb(0xc1b49a));
    w.block({2.0, 8.6, 186}, {262, 9.6, 186.6}, rgb(0xb3a68c));
    for (double x = 20; x < 262; x += 30) w.block({x - 2.5, -2.5, 186.5}, {x + 2.5, 7.0, 195.5}, rgb(0xb3a68c));
    w.block({-30, 0, 186}, {2.0, 8.6, 196}, rgb(0xb3a68c));   // its land end (the path passes under an arch)
    w.block({-1.9, 0, 185.9}, {1.9, 3.6, 196.1}, rgb(0x2e2a26));
    w.sphere({70, 26, 420}, 7, rgb(0xfff0c8), {0, 0, 0}, {0, 0, 0}, 0, 8);   // the low sun ahead, over the river
}

static Camera camera_at(double t, int s);

static void build(World& w, double t, int) {
    riverside(w);
    double z = ride_z(t);
    V3 bike(0.6, 0, z);
    bicycle(w, bike, 0, -SPEED * t / 0.34);
    Pose p = rider(bike, 0, SPEED * t / 2.1);
    if (t >= CUT[3]) {   // S4: the right fist goes up for a moment
        double k = in_shot(t, 3);
        p.right_up = smooth((k - 0.08) / 0.1) * (1 - smooth((k - 0.45) / 0.1));
        p.head_yaw = 0.0;
    }
    person(w, p, theo_look());
    // a few people on the path coming the other way, on the land side (x = -1.2)
    for (int i = 0; i < 4; i++) {
        Pose q; q.height = 1.68 + 0.05 * i;
        double sp = (i == 1) ? 2.8 : 1.3;   // one jogger
        q.pos = V3(-1.2 + 0.3 * (i % 2), 0, 70 + 30 * i - sp * t); q.yaw = PI; q.stride = sp * t / (sp > 2 ? 2.0 : 1.4);
        q.swing = sp > 2 ? 0.65 : 0.4;
        if (std::fabs(q.pos.z - z) < 3) q.pos.x = -1.6;   // keep clear of him as they pass
        person(w, q, friend_look(i + 2));
    }
}

static Camera camera_at(double t, int s) {
    Camera c;
    double hx = wobble(t, 1.0), hy = wobble(t, 2.0);
    double z = ride_z(t);
    V3 head(0.6, 1.62, z + 0.05);
    if (s == 0) {          // S1: wide, side-on, tracking with him from the grass; the river and far bank behind him
        c.lens_mm = 28;
        c.pos = V3(-7.0, 1.7 + 0.02 * hy, z - 0.6);
        c.target = V3(0.6, 1.2, z + 0.4);
    } else if (s == 1) {   // S2: close tracking shot backwards in front of him, head and shoulders, sun behind the lens
        c.lens_mm = 50;
        c.pos = V3(0.45 + 0.02 * hx, 1.62 + 0.015 * hy, z + 2.5);
        c.target = head;
        c.roll = deg(0.7) * hx;
    } else if (s == 2) {   // S3: high wide behind him, rising; he rides away towards the bridge
        c.lens_mm = 24;
        double k = smooth(in_shot(t, 2));
        double z2 = ride_z(CUT[2]);
        c.pos = V3(-0.6, 2.5 + 7.5 * k, z2 - 6.0 + 2.6 * (t - CUT[2]));
        c.target = V3(0.6, 0.5 + 1.5 * k, z + 9.0 + 6.0 * k);   // he stays in the lower third as he pulls away
    } else {               // S4: low on the path ahead, he rides at the lens and passes; the camera pans after him
        c.lens_mm = 28;
        double zc = ride_z(CUT[3]) + 0.68 * SPEED * (CUT[4] - CUT[3]);
        c.pos = V3(-1.2, 0.6, zc);
        V3 him(0.6, 1.3, z);
        V3 ahead = (z < zc - 0.6) ? him : mix(him, V3(0.9, 1.4, zc - 40), smooth((z - zc + 0.6) / 4.0));
        c.target = ahead;
    }
    return c;
}

static Style style() {
    Style st;
    st.sky_top = rgb(0x8fb6d8); st.sky_bottom = rgb(0xf3dcae);
    st.fog = rgb(0xead8b2); st.fog_density = 0.006; st.fog_max = 0.6;
    st.light = norm(V3(0.45, 0.7, 0.55)); st.ambient = 0.55;
    return st;
}
#endif

// ================================================================= segment 4: the rooftop party at sunset
#if MV_SEGMENT == 4
static const std::vector<Shot> SHOTS = {
    {"S01 wide: he steps out onto the rooftop, his friends cheer", CUT[0], CUT[1]},
    {"S02 close tracking shot: he walks into the party, singing", CUT[1], CUT[2]},
    {"S03 medium, orbiting inside the circle: they all dance", CUT[2], CUT[3]},
    {"S04 crane up and back: the rooftop, the skyline, the sunset", CUT[3], CUT[4]},
};
// Deck x -9..9, z 0..14 at y = 0; glass railing on three sides; the stair house with the door at the back left;
// the skyline beyond the railing at z > 14 under an orange sky; the friends dance in a ring round (0.5, 0, 8.5).
static const V3 RING(0.5, 0, 8.0);
static const int NF = 7;

static void rooftop(World& w) {
    for (int j = 0; j < 14; j++)   // decking planks in bands
        w.quad({-9, 0, j * 1.0}, {9, 0, j * 1.0}, {9, 0, j + 1.0}, {-9, 0, j + 1.0}, rgb((j & 1) ? 0x8a6a4c : 0x94735a));
    auto glass = [&](V3 a, V3 b) { w.block(a, b, rgb(0x9fb4c0)); };
    glass({-9.05, 0, 0}, {-8.95, 1.1, 14}); glass({8.95, 0, 0}, {9.05, 1.1, 14}); glass({-9, 0, 13.95}, {9, 1.1, 14.05});
    w.block({-9, 0, -0.3}, {9, 1.1, 0}, rgb(0x6d625a));
    w.block({-9, 0, 0}, {-5, 3.0, 3}, rgb(0x7d726a));   // the stair house
    w.quad({-7.6, 0, 3.01}, {-6.6, 0, 3.01}, {-6.6, 2.2, 3.01}, {-7.6, 2.2, 3.01}, rgb(0x2a2a2a));
    // string lights over the dance floor: four poles, sagging wires, warm bulbs
    V3 poles[4] = {{-5, 0, 4}, {6, 0, 4}, {6, 0, 13}, {-5, 0, 13}};
    for (auto& q : poles) w.beam(q, q + V3(0, 3.0, 0), 0.07, rgb(0x2b2b2b));
    for (int i = 0; i < 4; i++) {
        V3 a = poles[i] + V3(0, 3.0, 0), b = poles[(i + 1) % 4] + V3(0, 3.0, 0);
        for (int k = 0; k < 10; k++) {
            double u0 = k / 10.0, u1 = (k + 1) / 10.0;
            V3 p0 = mix(a, b, u0) - V3(0, 0.6 * std::sin(PI * u0), 0), p1 = mix(a, b, u1) - V3(0, 0.6 * std::sin(PI * u1), 0);
            w.beam(p0, p1, 0.02, rgb(0x333333));
            w.sphere(p0 - V3(0, 0.06, 0), 0.06, rgb(0xffe0a0), {0, 0, 0}, {0, 0, 0}, 0, 4);
        }
    }
    for (V3 q : {V3(-8, 0, 12.8), V3(8, 0, 12.8), V3(8, 0, 1.2)}) {   // potted olive trees
        w.block(q + V3(-0.4, 0, -0.4), q + V3(0.4, 0.7, 0.4), rgb(0x9a8a78));
        w.beam(q + V3(0, 0.7, 0), q + V3(0, 1.6, 0), 0.08, rgb(0x5a4a38));
        w.sphere(q + V3(0, 2.0, 0), 0.7, rgb(0x7d8a5f), {0, 0, 0}, {0, 0, 0}, 0, 6);
    }
    // the skyline: towers dark against the sunset, a dome, a pointed glass tower; we are 40 m up
    unsigned seed = 4040u;
    auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return (seed >> 8) / double(1 << 24); };
    for (int k = 0; k < 48; k++) {   // a ring of towers 120-380 m away in every direction, most below us
        double a = 2 * PI * k / 48 + rnd() * 0.1, r = 120 + rnd() * 260;
        double x = 0.5 + r * std::sin(a), z = 7 + r * std::cos(a), wd = 10 + rnd() * 14, top = -25 + rnd() * 45;
        w.block({x, -220, z}, {x + wd, top, z + 14}, rgb(k % 3 ? 0x3b3550 : 0x463d58));
        city_windows(w, x, x + wd, top - 30, top, z, 1, seed + k, 0.15, 0xffc98a, 0x2e2a40);
    }
    w.cone({55, -220, 300}, 22, 290, rgb(0x55607a), 4);                          // a pointed glass tower
    w.sphere({30, 6, 520}, 12, rgb(0xffb35a), {0, 0, 0}, {0, 0, 0}, 0, 8);     // the sun on the horizon
}

static double dance(double t, double phase_off) { return 0.5 + 0.5 * std::sin(PI * beat_phase(t) + phase_off); }

static Pose friend_pose(int i, double t) {
    Pose p; p.height = 1.62 + 0.04 * (i % 4);
    double a = 2 * PI * i / NF + 0.25;
    p.pos = RING + V3(2.6 * std::sin(a), 0, 2.6 * std::cos(a));
    p.yaw = std::atan2(RING.x - p.pos.x, RING.z - p.pos.z) + 0.3 * std::sin(PI * beat_phase(t) * 0.5 + i);
    double bounce = std::fabs(std::sin(PI * beat_phase(t) + 0.3 * i));
    p.pos.y += 0.06 * bounce; p.swing = 0;
    double cheer = (t > CUT[0] + 0.7 && t < CUT[2]) ? smooth((t - CUT[0] - 0.7) / 0.35) * (1 - smooth((t - CUT[2] + 0.8) / 0.6)) : 0;   // they see him come out
    p.arms_up = std::max(cheer, (i % 2 ? dance(t, i) : 0.4 * dance(t, i)));
    p.head_pitch = 0.1 * bounce;
    return p;
}

static Pose theo(double t) {
    Pose p; p.height = THEO_H;
    if (t < CUT[2]) {   // out of the door (S1), then across the deck into the circle, singing (S2)
        std::vector<Key> k1 = {{CUT[0], {-7.1, 0, 2.4}}, {CUT[0] + 0.25, {-7.1, 0, 2.4}}, {CUT[0] + 0.85, {-7.0, 0, 3.4}},
                               {CUT[1], {-6.6, 0, 4.1}}, {CUT[2], {-1.3, 0, 7.3}}};
        p.pos = at(k1, t); p.yaw = heading(k1, t, 0); p.stride = walked(k1, t) / 1.5; p.swing = 0.45;
        p.right_up = smooth((t - CUT[0] - 0.9) / 0.25) * (1 - smooth((t - CUT[1] + 0.4) / 0.3));   // a wave back to them
        if (t >= CUT[1]) p.head_yaw = 0.35 * std::sin(1.6 * (t - CUT[1]));   // he sings to the friends on either side
    } else {            // dancing: in the ring, bouncing on the beat, arms up on every other bar
        double k = smooth((t - CUT[2]) / 1.2);
        p.pos = mix(V3(-1.3, 0, 7.3), RING + V3(-0.1, 0, -0.2), k);
        double bounce = std::fabs(std::sin(PI * beat_phase(t)));
        p.pos.y += 0.07 * bounce; p.swing = 0;
        p.yaw = PI + 0.45 * std::sin(PI * beat_phase(t) * 0.5);
        p.arms_up = dance(t, 0.0);
        p.head_pitch = 0.08 * bounce;
    }
    return p;
}

static Camera camera_at(double t, int s) {
    Camera c;
    double hx = wobble(t, 1.0), hy = wobble(t, 2.0);
    Pose me = theo(t);
    if (s == 0) {          // S1: wide from the front left, the stair door opens and he steps out
        c.lens_mm = 24;
        double k = smooth(in_shot(t, 0));
        c.pos = V3(-2.4 + 0.6 * k, 1.75, 13.0);
        c.target = mix(V3(-7.0, 1.4, 3.0), me.pos + V3(0, 1.2, 0), smooth((t - CUT[0] - 0.3) / 1.2));
    } else if (s == 1) {   // S2: close tracking shot backwards in front of him as he walks in, head and shoulders
        c.lens_mm = 50;
        V3 f(std::sin(me.yaw), 0, std::cos(me.yaw));
        V3 cpos = me.pos; cpos.y = 0;
        c.pos = cpos + f * 2.0 + V3(0.02 * hx, 1.8 + 0.015 * hy, 0);
        c.target = cpos + V3(0, 1.72, 0);
        c.roll = deg(1.0) * hx;
    } else if (s == 2) {   // S3: medium, orbiting inside the circle, his friends dancing behind him
        c.lens_mm = 28;
        double a = deg(-60 + 100 * in_shot(t, 2));
        V3 cpos = me.pos; cpos.y = 0;
        c.pos = cpos + V3(2.0 * std::sin(a), 1.5, -2.0 * std::cos(a));
        c.target = cpos + V3(0, 1.35, 0);
    } else {               // S4: crane up and back over the street, the whole party, then the skyline and the sun
        c.lens_mm = 20;
        double k = smooth(in_shot(t, 3));
        c.pos = V3(0.5, 2.0 + 12.0 * k, 1.5 - 7.0 * k);
        c.target = mix(RING + V3(0, 1.0, 0), V3(6, 2, 160), 0.7 * smooth((in_shot(t, 3) - 0.3) / 0.7));
    }
    return c;
}

static void build(World& w, double t, int) {
    rooftop(w);
    for (int i = 0; i < NF; i++) person(w, friend_pose(i, t), friend_look(i));
    // two more friends by the stair house who cheer him as he comes out (they stay there, behind him in S2)
    for (int i = 0; i < 2; i++) {
        Pose q; q.height = 1.7 - 0.06 * i; q.swing = 0;
        q.pos = i ? V3(-4.6, 0, 1.6) : V3(-8.2, 0, 5.4);
        q.yaw = std::atan2(-6.8 - q.pos.x, 3.8 - q.pos.z);
        q.arms_up = (t > CUT[0] + 0.6) ? smooth((t - CUT[0] - 0.6) / 0.35) * (0.6 + 0.4 * dance(t, i)) : 0;
        q.pos.y += 0.05 * std::fabs(std::sin(PI * beat_phase(t) + i));
        person(w, q, friend_look(NF + i));
    }
    person(w, theo(t), theo_look());
}

static Style style() {
    Style st;
    st.sky_top = rgb(0x5d5a8c); st.sky_bottom = rgb(0xf4a65c);
    st.fog = rgb(0xd89a6a); st.fog_density = 0.004; st.fog_max = 0.7;
    st.light = norm(V3(0.3, 0.45, 0.85)); st.ambient = 0.5;
    return st;
}
#endif

int main(int argc, char** argv) {
    Options o = parse(argc, argv, SHOTS);
    return run(o, SHOTS, style(), build, camera_at);
}
