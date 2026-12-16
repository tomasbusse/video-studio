// guide.h: a tiny software renderer for motion guides ("grey boxes").
//
// A motion guide is a rough moving sketch of a film: simple shapes for people and places, the real camera
// positions, lenses and moves, and the cuts at the right frames. It goes to a reference-to-video model (HappyWan)
// with reference pictures, so the model knows where everyone is, where the camera goes and when it cuts.
//
// Header only, C++17, no libraries, no GPU. A film is one .cpp file that includes this header, builds its world
// per frame and writes raw RGB frames to stdout; render.sh pipes them into ffmpeg. Runs the same on the Mac,
// in GitHub Actions and in a cloud container.
//
// Idea from Chase AI's "GPT 6.3 Astra + C++" video (14 Dec 2026, starter kit cth9191/cpp-motion-guide, MIT);
// this file is our own, written for our films.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

namespace mg {

// ------------------------------------------------------------------------------------------------ maths
struct V3 {
    double x = 0, y = 0, z = 0;
    V3() = default;
    V3(double x_, double y_, double z_) : x(x_), y(y_), z(z_) {}
    V3 operator+(const V3& o) const { return {x + o.x, y + o.y, z + o.z}; }
    V3 operator-(const V3& o) const { return {x - o.x, y - o.y, z - o.z}; }
    V3 operator*(double s) const { return {x * s, y * s, z * s}; }
    V3 operator-() const { return {-x, -y, -z}; }
};
inline double dot(const V3& a, const V3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline V3 cross(const V3& a, const V3& b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
inline double len(const V3& a) { return std::sqrt(dot(a, a)); }
inline V3 norm(const V3& a) { double l = len(a); return l > 1e-12 ? a * (1.0 / l) : V3(0, 1, 0); }
inline V3 mix(const V3& a, const V3& b, double t) { return a + (b - a) * t; }
inline double clamp01(double t) { return t < 0 ? 0 : (t > 1 ? 1 : t); }
inline double smooth(double t) { t = clamp01(t); return t * t * (3 - 2 * t); }
inline V3 rgb(int hex) { return {((hex >> 16) & 255) / 255.0, ((hex >> 8) & 255) / 255.0, (hex & 255) / 255.0}; }
constexpr double PI = 3.14159265358979323846;
inline double deg(double d) { return d * PI / 180.0; }

// Rotate v about the unit axis k by angle a (Rodrigues).
inline V3 rotate(const V3& v, const V3& k, double a) {
    double c = std::cos(a), s = std::sin(a);
    return v * c + cross(k, v) * s + k * (dot(k, v) * (1 - c));
}

// Smooth pseudo-random wobble for a handheld camera: a sum of sines with odd periods, about -1..1.
inline double wobble(double t, double seed) {
    return 0.5 * std::sin(t * 1.7 + seed) + 0.3 * std::sin(t * 3.1 + seed * 2.3) + 0.2 * std::sin(t * 5.3 + seed * 4.1);
}

// ------------------------------------------------------------------------------------------------ world
struct Tri { V3 a, b, c; V3 col; bool unlit = false; };

struct World {
    std::vector<Tri> tris;
    void tri(const V3& a, const V3& b, const V3& c, const V3& col, bool unlit = false) { tris.push_back({a, b, c, col, unlit}); }
    void quad(const V3& a, const V3& b, const V3& c, const V3& d, const V3& col, bool unlit = false) {
        tri(a, b, c, col, unlit); tri(a, c, d, col, unlit);
    }
    // A box from its centre, half sizes along its own axes (ax, ay, az must be unit and perpendicular).
    void box(const V3& c, const V3& ax, const V3& ay, const V3& az, double hx, double hy, double hz, const V3& col) {
        V3 X = ax * hx, Y = ay * hy, Z = az * hz;
        V3 p[8] = {c - X - Y - Z, c + X - Y - Z, c + X + Y - Z, c - X + Y - Z,
                   c - X - Y + Z, c + X - Y + Z, c + X + Y + Z, c - X + Y + Z};
        quad(p[0], p[1], p[2], p[3], col); quad(p[5], p[4], p[7], p[6], col);
        quad(p[4], p[0], p[3], p[7], col); quad(p[1], p[5], p[6], p[2], col);
        quad(p[3], p[2], p[6], p[7], col); quad(p[4], p[5], p[1], p[0], col);
    }
    // An axis-aligned box from two corners.
    void block(const V3& lo, const V3& hi, const V3& col) {
        box((lo + hi) * 0.5, {1, 0, 0}, {0, 1, 0}, {0, 0, 1}, (hi.x - lo.x) / 2, (hi.y - lo.y) / 2, (hi.z - lo.z) / 2, col);
    }
    // A square-section beam from p0 to p1 (limbs, rails, poles).
    void beam(const V3& p0, const V3& p1, double thick, const V3& col) {
        V3 d = p1 - p0; double L = len(d); if (L < 1e-6) return;
        V3 ax = d * (1.0 / L);
        V3 helper = std::fabs(ax.y) < 0.9 ? V3(0, 1, 0) : V3(1, 0, 0);
        V3 s1 = norm(cross(ax, helper)), s2 = cross(s1, ax);
        box((p0 + p1) * 0.5, s1, ax, s2, thick / 2, L / 2, thick / 2, col);
    }
    // A sphere; faces whose normal points along `face` get colour `front`, the rest `back` (a face on a head).
    void sphere(const V3& c, double r, const V3& back, const V3& face = {0, 0, 0}, const V3& front = {0, 0, 0},
                double face_cos = 0.25, int seg = 10) {
        bool has_face = len(face) > 0.5;
        for (int i = 0; i < seg; i++) for (int j = 0; j < 2 * seg; j++) {
            auto P = [&](int a, int b) {
                double th = PI * a / seg, ph = 2 * PI * b / (2 * seg);
                return c + V3(std::sin(th) * std::cos(ph), std::cos(th), std::sin(th) * std::sin(ph)) * r;
            };
            V3 a = P(i, j), b = P(i + 1, j), cc = P(i + 1, j + 1), d = P(i, j + 1);
            V3 mid = norm(((a + b + cc + d) * 0.25) - c);
            V3 col = (has_face && dot(mid, face) > face_cos) ? front : back;
            quad(a, b, cc, d, col);
        }
    }
    // A cone (an open umbrella, a lamp shade): apex up.
    void cone(const V3& base_c, double r, double h, const V3& col, int seg = 12) {
        V3 apex = base_c + V3(0, h, 0);
        for (int i = 0; i < seg; i++) {
            double a0 = 2 * PI * i / seg, a1 = 2 * PI * (i + 1) / seg;
            V3 p0 = base_c + V3(std::cos(a0) * r, 0, std::sin(a0) * r), p1 = base_c + V3(std::cos(a1) * r, 0, std::sin(a1) * r);
            tri(p0, p1, apex, col); tri(p0, base_c, p1, col * 0.6);
        }
    }
};

// ------------------------------------------------------------------------------------------------ people
// A person is boxes and a ball: legs, a coat or body, arms, a head with a face side, so the generator can read
// where someone is, which way they face and walk, and roughly what their arms do.
struct Pose {
    V3 pos;                // feet, on the ground
    double yaw = 0;        // facing: 0 = +z, positive turns towards +x
    double stride = 0;     // walk phase in cycles (distance / stride length)
    double swing = 0.45;   // leg swing in radians (0.4 walk, 0.7 run)
    double head_pitch = 0; // + looks up
    double head_yaw = 0;   // + turns the head towards +x
    bool phone_right = false;   // right hand at the ear
    bool watch_left = false;    // left wrist raised in front of the chest
    double knee_lift = 0;       // lifts the stepping foot (stairs, an escalator someone walks up)
    double height = 1.72;
    // Added 2026-12-14 for the music video (all off by default, so older films draw exactly as before):
    double lean = 0;            // upper body tipped forward from the hips (radians; cycling, running hard)
    double drop = 0;            // hips this much lower than standing (metres before scaling; sitting is about 0.38)
    int legs = 0;               // 0 walking/standing, 1 sitting (thighs forward, shins down), 2 pedalling
    V3 crank;                   // pedalling: the bike's crank centre in the world
    double crank_phase = 0;     // pedalling: crank angle in cycles
    double arms_up = 0;         // 0..1: both hands up above the head (dancing, cheering)
    double arms_wide = 0;       // 0..1: both arms out to the sides (spinning in the rain)
    double reach = 0;           // 0..1: both hands forward at waist height (handlebars, a keyboard)
    double right_up = 0;        // 0..1: only the right hand up (a wave, a fist in the air)
};

struct Look {
    V3 coat = rgb(0x4a4e57), legs = rgb(0x2b2d33), skin = rgb(0xc89f86), hair = rgb(0x3a2c22);
    bool long_coat = true;
    bool long_hair = false;
    bool bag = false; V3 bag_col = rgb(0x5a3a22);
    int umbrella = 0;      // 0 none, 1 closed (a stick), 2 open above the head
    V3 umbrella_col = rgb(0x1c1d22);
};

inline void person(World& w, const Pose& p, const Look& k) {
    const V3 up(0, 1, 0);
    V3 fwd(std::sin(p.yaw), 0, std::cos(p.yaw));
    V3 right = norm(cross(fwd, up));   // the person's own right: facing +z (towards a camera looking -z) it is -x,
                                       // the viewer's left. (Before 2026-12-14 this was mirrored: Lena held the phone to her left ear.)
    double s = p.height / 1.72;
    double ph = 2 * PI * p.stride, sw = p.swing;
    double bob = 0.025 * std::fabs(std::sin(ph)) * (sw > 0.05 ? 1 : 0);
    // The upper body hangs from the hips: lowered by `drop`, tipped forward by `lean` (both 0 = upright, as before).
    V3 hips = p.pos + up * ((0.86 - p.drop + bob) * s);
    auto Lb = [&](double x, double y, double z) {
        V3 v = (right * x + up * (y - 0.86) + fwd * z) * s;
        return hips + (p.lean != 0 ? rotate(v, right, -p.lean) : v);
    };
    V3 bup = p.lean != 0 ? rotate(up, right, -p.lean) : up, bfwd = p.lean != 0 ? rotate(fwd, right, -p.lean) : fwd;
    // legs from the hips
    for (int side = -1; side <= 1; side += 2) {
        V3 hip = Lb(0.1 * side, 0.86, 0);
        if (p.legs == 1) {          // sitting: thigh forward, shin down to the floor
            V3 knee = hip + fwd * (0.46 * s) + up * (0.02 * s);
            V3 foot(knee.x + fwd.x * 0.06, p.pos.y, knee.z + fwd.z * 0.06);
            w.beam(hip, knee, 0.14 * s, k.legs); w.beam(knee, foot, 0.12 * s, k.legs);
        } else if (p.legs == 2) {   // pedalling: hip, knee, pedal on the crank circle
            double a = 2 * PI * p.crank_phase + (side > 0 ? PI : 0);
            V3 pedal = p.crank + right * (0.11 * side) + fwd * (0.17 * std::cos(a)) + up * (0.17 * std::sin(a));
            V3 m = (hip + pedal) * 0.5;
            V3 knee = m + fwd * (0.2 * s) + up * (0.06 * s);
            w.beam(hip, knee, 0.14 * s, k.legs); w.beam(knee, pedal, 0.12 * s, k.legs);
        } else {                    // walking or standing: the legs swing opposite each other
            double a = sw * std::sin(ph) * side;
            V3 foot = hip + rotate(V3(0, -0.84 * s, 0), right, a)
                      + (up + fwd * 0.3) * (p.knee_lift * s * std::max(0.0, std::sin(ph) * side));
            w.beam(hip, foot, 0.13 * s, k.legs);
        }
    }
    // body: a coat to the knee or a jacket to the hip
    double lo = k.long_coat ? 0.52 : 0.82;
    w.box(Lb(0, (lo + 1.46) / 2, 0), right, bup, bfwd, 0.22 * s, (1.46 - lo) / 2 * s, 0.13 * s, k.coat);
    // arms
    for (int side = -1; side <= 1; side += 2) {
        V3 sh = Lb(0.27 * side, 1.42, 0);
        V3 hand;
        if (side == 1 && p.phone_right) hand = Lb(0.13, 1.58, 0.06);
        else if (side == -1 && p.watch_left) hand = Lb(-0.06, 1.32, 0.34);
        else hand = sh + rotate(V3(0, -0.62 * s, 0), right, -sw * 0.8 * std::sin(ph) * side);
        if (p.reach > 0) hand = mix(hand, Lb(0.2 * side, 1.12, 0.5), clamp01(p.reach));
        if (p.arms_wide > 0) hand = mix(hand, sh + right * (0.6 * s * side) + up * (0.12 * s), clamp01(p.arms_wide));
        double upk = clamp01(p.arms_up + (side == 1 ? p.right_up : 0));
        if (upk > 0) hand = mix(hand, sh + right * (0.14 * s * side) + up * (0.6 * s) + fwd * (0.05 * s), upk);
        w.beam(sh, hand, 0.1 * s, k.coat);
        w.sphere(hand, 0.045 * s, k.skin, {0, 0, 0}, {0, 0, 0}, 0, 5);
    }
    // head: hair on top and at the back, the face on the side it looks to, a nose and two eyes, so the
    // generator can read which way each person looks
    V3 hc = Lb(0, 1.6, 0.0);
    V3 lk_flat = rotate(fwd, up, p.head_yaw);
    V3 tilt_axis = norm(cross(lk_flat, up));
    V3 look = rotate(lk_flat, tilt_axis, -p.head_pitch);
    V3 head_up = rotate(up, tilt_axis, -p.head_pitch);
    if (p.lean != 0) {   // a leaning rider still looks ahead: the head tips only half as far as the body
        look = rotate(look, right, -p.lean * 0.5); head_up = rotate(head_up, right, -p.lean * 0.5);
    }
    V3 side = norm(cross(head_up, look));
    double r = 0.115 * s;
    const int seg = 10;
    for (int i = 0; i < seg; i++) for (int j = 0; j < 2 * seg; j++) {
        auto P = [&](int a, int b) {
            double th = PI * a / seg, phi = 2 * PI * b / (2 * seg);
            return hc + V3(std::sin(th) * std::cos(phi), std::cos(th), std::sin(th) * std::sin(phi)) * r;
        };
        V3 a = P(i, j), b = P(i + 1, j), cc = P(i + 1, j + 1), d = P(i, j + 1);
        V3 n = norm((a + b + cc + d) * 0.25 - hc);
        bool face = dot(n, look) > 0.05 && dot(n, head_up) < 0.5;
        w.quad(a, b, cc, d, face ? k.skin : k.hair);
    }
    w.beam(hc + look * (r * 0.8) - head_up * (r * 0.05), hc + look * (r * 1.25) - head_up * (r * 0.25), 0.035 * s,
           k.skin * 0.9);                                                   // nose
    for (int e = -1; e <= 1; e += 2)
        w.sphere(hc + look * (r * 0.88) + side * (e * r * 0.36) + head_up * (r * 0.18), 0.014 * s, rgb(0x15161a),
                 {0, 0, 0}, {0, 0, 0}, 0, 4);                               // eyes
    if (k.long_hair)                                                        // hair to the shoulders
        w.box(hc - look * (r * 0.55) - head_up * (r * 0.9), side, head_up, look, r * 1.0, r * 0.95, r * 0.45, k.hair);
    w.beam(Lb(0, 1.44, 0), Lb(0, 1.52, 0), 0.08 * s, k.skin);   // neck
    if (k.bag) w.box(Lb(-0.3, 1.0, -0.02), right, up, fwd, 0.05 * s, 0.14 * s, 0.17 * s, k.bag_col);   // on the left shoulder
    if (k.umbrella == 1) w.beam(Lb(-0.32, 0.25, 0.05), Lb(-0.3, 1.0, 0.05), 0.04 * s, k.umbrella_col);
    if (k.umbrella == 2) {
        w.beam(Lb(0.2, 1.25, 0.1), Lb(0.05, 2.05, 0.05), 0.025 * s, k.umbrella_col);
        w.cone(Lb(0.05, 1.98, 0.05), 0.55 * s, 0.22 * s, k.umbrella_col);
    }
}

// ------------------------------------------------------------------------------------------------ paths
struct Key { double t; V3 p; };
// Position on a keyframed path (linear between keys, held before the first and after the last).
inline V3 at(const std::vector<Key>& ks, double t) {
    if (t <= ks.front().t) return ks.front().p;
    for (size_t i = 1; i < ks.size(); i++)
        if (t <= ks[i].t) return mix(ks[i - 1].p, ks[i].p, (t - ks[i - 1].t) / (ks[i].t - ks[i - 1].t));
    return ks.back().p;
}
// Distance walked along the path up to time t (drives the walk phase).
inline double walked(const std::vector<Key>& ks, double t) {
    double d = 0;
    for (size_t i = 1; i < ks.size(); i++) {
        if (t <= ks[i - 1].t) break;
        double f = std::min(1.0, (t - ks[i - 1].t) / (ks[i].t - ks[i - 1].t));
        V3 a = ks[i - 1].p, b = ks[i].p; a.y = b.y = 0;
        d += len(b - a) * f;
    }
    return d;
}
inline double heading(const std::vector<Key>& ks, double t, double fallback = 0) {
    V3 a = at(ks, t - 0.05), b = at(ks, t + 0.05);
    V3 d = b - a; d.y = 0;
    return len(d) < 1e-4 ? fallback : std::atan2(d.x, d.z);
}

// ------------------------------------------------------------------------------------------------ camera
struct Camera {
    V3 pos, target;
    double lens_mm = 35;    // on a 36 mm wide (full-frame) sensor
    double roll = 0;        // radians
};

struct Style {
    V3 sky_top = rgb(0xb9c4cf), sky_bottom = rgb(0xdfe5ea);
    V3 fog = rgb(0xc9d2da); double fog_density = 0.02, fog_max = 0.65;
    V3 light = norm(V3(-0.35, 1.0, 0.45)); double ambient = 0.5;
};

// ------------------------------------------------------------------------------------------------ renderer
struct Frame {
    int W, H; std::vector<float> rgb; std::vector<float> depth;
    Frame(int w, int h) : W(w), H(h), rgb(size_t(w) * h * 3), depth(size_t(w) * h) {}
};

namespace detail {
struct CV { double x, y, z; };   // camera space: x right, y up, z forward (>0 in front)

inline void raster(Frame& f, const CV v[3], double fpx, const V3& col) {
    double sx[3], sy[3], iz[3];
    for (int i = 0; i < 3; i++) {
        iz[i] = 1.0 / v[i].z;
        sx[i] = f.W * 0.5 + fpx * v[i].x * iz[i];
        sy[i] = f.H * 0.5 - fpx * v[i].y * iz[i];
    }
    double area = (sx[1] - sx[0]) * (sy[2] - sy[0]) - (sx[2] - sx[0]) * (sy[1] - sy[0]);
    if (std::fabs(area) < 1e-9) return;
    int x0 = std::max(0, (int)std::floor(std::min({sx[0], sx[1], sx[2]})));
    int x1 = std::min(f.W - 1, (int)std::ceil(std::max({sx[0], sx[1], sx[2]})));
    int y0 = std::max(0, (int)std::floor(std::min({sy[0], sy[1], sy[2]})));
    int y1 = std::min(f.H - 1, (int)std::ceil(std::max({sy[0], sy[1], sy[2]})));
    float r = (float)col.x, g = (float)col.y, b = (float)col.z;
    for (int y = y0; y <= y1; y++) {
        double py = y + 0.5;
        for (int x = x0; x <= x1; x++) {
            double px = x + 0.5;
            double w0 = ((sx[1] - px) * (sy[2] - py) - (sx[2] - px) * (sy[1] - py)) / area;
            double w1 = ((sx[2] - px) * (sy[0] - py) - (sx[0] - px) * (sy[2] - py)) / area;
            double w2 = 1 - w0 - w1;
            if (w0 < 0 || w1 < 0 || w2 < 0) continue;
            float d = (float)(w0 * iz[0] + w1 * iz[1] + w2 * iz[2]);   // 1/z: bigger is nearer
            size_t i = size_t(y) * f.W + x;
            if (d <= f.depth[i]) continue;
            f.depth[i] = d; f.rgb[i * 3] = r; f.rgb[i * 3 + 1] = g; f.rgb[i * 3 + 2] = b;
        }
    }
}
}  // namespace detail

// Draw the world through the camera into a frame (cleared to the sky first).
inline void render(const World& w, const Camera& cam, const Style& st, Frame& f) {
    using detail::CV;
    for (int y = 0; y < f.H; y++) {
        V3 c = mix(st.sky_top, st.sky_bottom, double(y) / (f.H - 1));
        for (int x = 0; x < f.W; x++) {
            size_t i = size_t(y) * f.W + x;
            f.rgb[i * 3] = (float)c.x; f.rgb[i * 3 + 1] = (float)c.y; f.rgb[i * 3 + 2] = (float)c.z; f.depth[i] = 0;
        }
    }
    V3 fw = norm(cam.target - cam.pos);
    V3 rt = norm(cross(fw, V3(0, 1, 0)));
    V3 up = cross(rt, fw);
    if (cam.roll != 0) { rt = rotate(rt, fw, cam.roll); up = rotate(up, fw, cam.roll); }
    double fpx = cam.lens_mm / 36.0 * f.W;
    const double near = 0.05;
    for (const Tri& t : w.tris) {
        V3 n = norm(cross(t.b - t.a, t.c - t.a));
        V3 centre = (t.a + t.b + t.c) * (1.0 / 3);
        if (dot(n, cam.pos - centre) < 0) n = -n;   // two-sided
        double shade = t.unlit ? 1.0 : st.ambient + (1 - st.ambient) * std::max(0.0, dot(n, st.light));
        double dist = len(centre - cam.pos);
        double fogf = std::min(st.fog_max, 1 - std::exp(-dist * st.fog_density));
        V3 col = mix(t.col * shade, st.fog, fogf);
        CV in[3];
        const V3* P[3] = {&t.a, &t.b, &t.c};
        for (int i = 0; i < 3; i++) { V3 d = *P[i] - cam.pos; in[i] = {dot(d, rt), dot(d, up), dot(d, fw)}; }
        // clip against the near plane (a triangle becomes up to 2)
        CV out[4]; int m = 0;
        for (int i = 0; i < 3; i++) {
            const CV& a = in[i]; const CV& b = in[(i + 1) % 3];
            bool ain = a.z >= near, bin = b.z >= near;
            if (ain) out[m++] = a;
            if (ain != bin) {
                double s = (near - a.z) / (b.z - a.z);
                out[m++] = {a.x + (b.x - a.x) * s, a.y + (b.y - a.y) * s, near};
            }
        }
        if (m < 3) continue;
        CV t1[3] = {out[0], out[1], out[2]};
        detail::raster(f, t1, fpx, col);
        if (m == 4) { CV t2[3] = {out[0], out[2], out[3]}; detail::raster(f, t2, fpx, col); }
    }
}

// Downsample a supersampled frame by an integer factor and write it as 8-bit RGB.
inline void write_rgb(const Frame& f, int ss, FILE* out) {
    int W = f.W / ss, H = f.H / ss;
    std::vector<uint8_t> row(size_t(W) * 3);
    for (int y = 0; y < H; y++) {
        for (int x = 0; x < W; x++) {
            double acc[3] = {0, 0, 0};
            for (int j = 0; j < ss; j++) for (int i = 0; i < ss; i++) {
                size_t k = (size_t(y * ss + j) * f.W + (x * ss + i)) * 3;
                acc[0] += f.rgb[k]; acc[1] += f.rgb[k + 1]; acc[2] += f.rgb[k + 2];
            }
            for (int c = 0; c < 3; c++) {
                double v = acc[c] / (ss * ss);
                row[size_t(x) * 3 + c] = (uint8_t)std::lround(255 * clamp01(v));
            }
        }
        fwrite(row.data(), 1, row.size(), out);
    }
}

// ------------------------------------------------------------------------------------------------ the film
// A film is a list of shots; each shot has a time range and a camera as a function of time.
struct Shot {
    std::string name;      // e.g. "S01 wide"
    double start, end;     // seconds
};

struct Options {
    int width = 854, height = 480, fps = 24, ss = 2;
    double only_from = -1, only_to = -1;   // --shot N or --from/--to: render part of the film
    double still = -1;                     // --still T: one frame as PPM
};

// Common command line: --width W --height H --fps F --ss N --still T --from A --to B --shot N
inline Options parse(int argc, char** argv, const std::vector<Shot>& shots) {
    Options o;
    for (int i = 1; i < argc; i++) {
        std::string a = argv[i];
        auto next = [&]() { if (i + 1 >= argc) { fprintf(stderr, "%s needs a value\n", a.c_str()); exit(2); } return std::string(argv[++i]); };
        if (a == "--width") o.width = std::stoi(next());
        else if (a == "--height") o.height = std::stoi(next());
        else if (a == "--fps") o.fps = std::stoi(next());
        else if (a == "--ss") o.ss = std::stoi(next());
        else if (a == "--still") o.still = std::stod(next());
        else if (a == "--from") o.only_from = std::stod(next());
        else if (a == "--to") o.only_to = std::stod(next());
        else if (a == "--shot") {
            int n = std::stoi(next());
            if (n < 1 || n > (int)shots.size()) { fprintf(stderr, "no shot %d\n", n); exit(2); }
            o.only_from = shots[n - 1].start; o.only_to = shots[n - 1].end;
        } else if (a == "--list") {
            for (size_t k = 0; k < shots.size(); k++)
                printf("%zu\t%.3f\t%.3f\t%s\n", k + 1, shots[k].start, shots[k].end, shots[k].name.c_str());
            exit(0);
        } else { fprintf(stderr, "unknown option %s\n", a.c_str()); exit(2); }
    }
    return o;
}

inline int shot_at(const std::vector<Shot>& shots, double t) {
    for (size_t i = 0; i < shots.size(); i++) if (t >= shots[i].start && t < shots[i].end) return (int)i;
    return (int)shots.size() - 1;
}

// Render frames: build(world, t, shot) fills the world, camera(t, shot) places the camera.
template <class Build, class Cam>
int run(const Options& o, const std::vector<Shot>& shots, const Style& st, Build build, Cam camera) {
    double total = shots.back().end;
    Frame f(o.width * o.ss, o.height * o.ss);
    auto draw = [&](double t, FILE* out) {
        int s = shot_at(shots, t);
        World w; build(w, t, s);
        render(w, camera(t, s), st, f);
        write_rgb(f, o.ss, out);
    };
    if (o.still >= 0) {
        printf("P6\n%d %d\n255\n", o.width, o.height);
        draw(o.still, stdout);
        return 0;
    }
    int n = (int)std::lround(total * o.fps);
    for (int i = 0; i < n; i++) {
        double t = (i + 0.5) / o.fps;   // sample mid-frame so a cut lands exactly on its frame
        if (o.only_from >= 0 && (t < o.only_from || t >= o.only_to)) continue;
        draw(t, stdout);
    }
    return 0;
}

}  // namespace mg
