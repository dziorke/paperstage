"""The stage: paper cards standing in a real 3D space, lit and filmed on the GPU (moderngl).

Cards made from any sprite (see ink.py) stand in depth. A distant light (moon or sun) and one moving lamp light them,
with soft shadow maps that sharpen towards the contact. A camera with shallow depth of field films them, thin mist can
hang in the distance, and grade.py's plates finish the picture.

    st = Stage()                                # design size: size=(1080, 1920) or the setting `frame`
    st.add_snow(prints=[...])                   # optional ground with footprints
    c = st.card(sprite, x, z, width, yaw=10)    # any sprite -> a paper card
    st.tube(points, radius, color)              # e.g. a red string; st.sphere(...) for pins
    frame = st.render(f, t, cam, torch)         # uint8 RGB (PH, PW, 3), finished

Render inside `with lock.gpu_lock():` when other jobs may use the graphics card.
"""
import importlib, math, sys, time
from pathlib import Path as File
import numpy as np, moderngl

from . import grade, settings

WATCH = None              # stills.py puts a list here: every stage that renders is noted in it
SETS = File(__file__).resolve().parent / "sets"


# ================================================================== small math
def v3(a): return np.asarray(a, np.float64).reshape(3)
def normalize(a): a = v3(a); return a / (np.linalg.norm(a) + 1e-12)


def perspective(fovy, aspect, near, far):
    f = 1 / math.tan(math.radians(fovy) / 2)
    m = np.zeros((4, 4)); m[0, 0] = f / aspect; m[1, 1] = f
    m[2, 2] = (far + near) / (near - far); m[2, 3] = 2 * far * near / (near - far); m[3, 2] = -1
    return m


def ortho(l, r, b, t, n, f):
    m = np.eye(4)
    m[0, 0] = 2 / (r - l); m[1, 1] = 2 / (t - b); m[2, 2] = -2 / (f - n)
    m[0, 3] = -(r + l) / (r - l); m[1, 3] = -(t + b) / (t - b); m[2, 3] = -(f + n) / (f - n)
    return m


def look_at(eye, target, up=(0, 1, 0)):
    eye = v3(eye); f = normalize(v3(target) - eye); s = normalize(np.cross(f, up)); u = np.cross(s, f)
    m = np.eye(4); m[0, :3] = s; m[1, :3] = u; m[2, :3] = -f; m[:3, 3] = -m[:3, :3] @ eye
    return m


def rot_x(a):
    """Rotation about the x axis (tips forwards and back)."""
    c, s = math.cos(a), math.sin(a); m = np.eye(4); m[1, 1] = c; m[1, 2] = -s; m[2, 1] = s; m[2, 2] = c; return m
def rot_y(a):
    """Rotation about the upright axis."""
    c, s = math.cos(a), math.sin(a); m = np.eye(4); m[0, 0] = c; m[0, 2] = s; m[2, 0] = -s; m[2, 2] = c; return m
def rot_z(a):
    """Rotation in the plane of the picture, counter-clockwise."""
    c, s = math.cos(a), math.sin(a); m = np.eye(4); m[0, 0] = c; m[0, 1] = -s; m[1, 0] = s; m[1, 1] = c; return m
def translate(p):
    """Moves by p: card.model = translate((0, 0.3, 0)) @ card.model lifts a card by 30 cm."""
    m = np.eye(4); m[:3, 3] = v3(p); return m


def ease(x):
    """Slow start and slow end: 0 to 1 becomes 0 to 1; values outside are cut."""
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def smoother(x):
    """Like ease, with a softer start and end."""
    x = min(1.0, max(0.0, x)); return x * x * x * (x * (6 * x - 15) + 10)


class Path:
    """Keyframed value (float or vec3): Catmull-Rom through the keys. ease = how much of a slow-in/slow-out
    is applied over the whole path (0 = linear speed, 1 = full smoothstep); a mix keeps it moving from frame 0."""
    def __init__(self, keys, ease=0.65):
        self.t = np.array([k[0] for k in keys], np.float64)
        self.v = np.array([np.atleast_1d(np.asarray(k[1], np.float64)) for k in keys])
        self.ease = ease

    def __call__(self, t):
        t0, t1 = self.t[0], self.t[-1]
        if len(self.t) == 1: return self._out(self.v[0])
        x = min(1.0, max(0.0, (t - t0) / (t1 - t0)))
        x = (1 - self.ease) * x + self.ease * smoother(x)
        s = t0 + (t1 - t0) * x
        i = int(np.clip(np.searchsorted(self.t, s, side="right") - 1, 0, len(self.t) - 2))
        u = (s - self.t[i]) / (self.t[i + 1] - self.t[i])
        p0 = self.v[max(i - 1, 0)]; p1 = self.v[i]; p2 = self.v[i + 1]; p3 = self.v[min(i + 2, len(self.v) - 1)]
        u2, u3 = u * u, u * u * u
        r = 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 + (-p0 + 3 * p1 - 3 * p2 + p3) * u3)
        return self._out(r)

    @staticmethod
    def _out(r): return float(r[0]) if r.shape == (1,) else r


class Camera:
    """Where the picture is taken from: eye looks at target. focus: distance that is sharp (default the target);
    aperture: how fast the rest blurs, 0 = all sharp; max_coc: largest blur."""
    def __init__(self, eye, target, fov=38.0, focus=None, aperture=14.0, max_coc=20.0, near=0.05, far=60.0,
                 up=(0, 1, 0)):
        self.eye, self.target, self.fov = v3(eye), v3(target), fov
        self.up = v3(up)
        self.focus = focus if focus is not None else float(np.linalg.norm(self.target - self.eye))
        self.aperture, self.max_coc, self.near, self.far = aperture, max_coc, near, far


class Torch:
    """Spot light: position, aim point, cone half-angle (deg), colour * intensity (falls off as 1/d^2).
    point=True: an open flame / bare bulb instead. It lights evenly all around, and its shadows are cast
    inside a wide 150 deg frustum around the aim (aim it at what should get shadows; outside it, no shadows)."""
    def __init__(self, pos, aim, cone=13.0, color=(1.0, 0.74, 0.46), intensity=18.0, size=0.10, rng=25.0, point=False):
        self.pos, self.aim, self.cone, self.point = v3(pos), v3(aim), cone, point
        self.color, self.intensity, self.size, self.range = v3(color), intensity, size, rng


class Hermite:
    """Keyframed value with exact velocities: keys (t, value, velocity), cubic Hermite between them.
    For camera moves that must leave or enter a cut at a given speed (see transition())."""
    def __init__(self, keys):
        self.t = np.array([k[0] for k in keys], np.float64)
        self.p = np.array([np.atleast_1d(np.asarray(k[1], np.float64)) for k in keys])
        self.v = np.array([np.atleast_1d(np.asarray(k[2], np.float64)) for k in keys])

    def _seg(self, t):
        if len(self.t) == 1: return 0, 0.0, 1.0
        i = int(np.clip(np.searchsorted(self.t, t, side="right") - 1, 0, len(self.t) - 2))
        dt = self.t[i + 1] - self.t[i]
        return i, float(np.clip((t - self.t[i]) / dt, 0, 1)), dt

    def __call__(self, t):
        i, u, dt = self._seg(t)
        if len(self.t) == 1: return Path._out(self.p[0])
        if t < self.t[0]: return Path._out(self.p[0] + self.v[0] * (t - self.t[0]))           # keep moving outside
        if t > self.t[-1]: return Path._out(self.p[-1] + self.v[-1] * (t - self.t[-1]))
        u2, u3 = u * u, u * u * u
        r = ((2 * u3 - 3 * u2 + 1) * self.p[i] + (u3 - 2 * u2 + u) * dt * self.v[i]
             + (-2 * u3 + 3 * u2) * self.p[i + 1] + (u3 - u2) * dt * self.v[i + 1])
        return Path._out(r)


# ================================================================== shader sources
V = "#version 330\n"
FULL_VS = V + "in vec2 in_pos; void main(){ gl_Position = vec4(in_pos, 0., 1.); }"

LIGHT = r"""
uniform sampler2D uMoonMap; uniform sampler2D uTorchMap;
uniform mat4 uMoonVP; uniform mat4 uTorchVP;
uniform vec3 uMoonDir; uniform vec3 uMoonCol; uniform float uMoonK; uniform float uMoonTexel;
uniform vec3 uTorchPos; uniform vec3 uTorchDir; uniform vec3 uTorchCol;
uniform float uTorchTan; uniform float uTorchRange; uniform float uTorchK; uniform float uTorchTexel;
uniform float uTorchPoint; uniform float uTorchCosHalf;   // point light (fire): all-round, shadows inside the frustum
uniform vec3 uAmbSky; uniform vec3 uAmbGround;
uniform vec3 uFillDir; uniform vec3 uFillCol; uniform float uFillK;     // cool moonlit fill (unshadowed), scaled per object
uniform vec3 uCamPos; uniform vec3 uHaze; uniform float uHazeK;
// interleaved gradient noise, formula published by J. Jimenez (2014)
float ign(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(.06711056, .00583715)))); }
float hash12(vec2 p){ uvec2 q = uvec2(ivec2(floor(p)) + 32768); uint n = q.x * 1597334677u ^ q.y * 3812015801u; n = (n ^ (n >> 15)) * 2246822519u; return float(n ^ (n >> 13)) / 4294967295.; }
vec2 disc(int i){ return sqrt((float(i) + .5) / 16.) * vec2(cos(float(i) * 2.39996323), sin(float(i) * 2.39996323)); }   // 16 points spread evenly over a disc

// percentage-closer soft shadows on a linear-depth map. persp: 0 = ortho metric, 1 = distance/range
float pcss(sampler2D map, vec2 uv, float d, float bias, float search, float k, float maxr, float persp){
    if (uv.x <= 0. || uv.y <= 0. || uv.x >= 1. || uv.y >= 1. || d >= 1.) return 1.;
    vec2 tx = 1. / vec2(textureSize(map, 0));
    float a = ign(gl_FragCoord.xy) * 6.2831853; float ca = cos(a), sa = sin(a); mat2 R = mat2(ca, sa, -sa, ca);
    float bs = 0., bn = 0.;
    for (int i = 0; i < 16; i += 2) { float b = texture(map, uv + R * disc(i) * search * tx).r; if (b < d - bias) { bs += b; bn += 1.; } }
    if (bn < .5) return 1.;
    float avg = bs / bn;
    float pen = mix(d - avg, (d - avg) / max(avg, 1e-4), persp);
    float r = clamp(pen * k, 1., maxr);
    float lit = 0.;
    for (int i = 0; i < 16; i++) { float b = texture(map, uv + R * disc(i) * r * tx).r; lit += step(d - bias, b); }
    return lit / 16.;
}
float cookie(float r){                       // flashlight beam: hot core, a faint ring, a little spill
    float core = smoothstep(1., .80, r);
    return core * (.55 + .45 * exp(-r * r * 5.)) + .30 * core * exp(-pow((r - .84) / .07, 2.)) + .06 * smoothstep(2.0, 1.0, r);
}
vec3 gTorch; float gMoonS;
vec3 lighting(vec3 p, vec3 n, float trans){
    vec3 amb = mix(uAmbGround, uAmbSky, n.y * .5 + .5);
    float md = dot(n, uMoonDir);
    float mlit = max(md, 0.) + trans * max(-md, 0.);
    gMoonS = 1.;
    {
        vec3 q = p + n * sign(md + 1e-6) * uMoonTexel * 1.5;
        vec4 lp = uMoonVP * vec4(q, 1.); vec3 c = lp.xyz / lp.w * .5 + .5;
        gMoonS = pcss(uMoonMap, c.xy, c.z, 4e-5, 10., uMoonK, 22., 0.);
    }
    vec3 Lv = uTorchPos - p; float dist = length(Lv); vec3 L = Lv / dist;
    float ca = dot(-L, uTorchDir);
    gTorch = vec3(0.);
    vec3 tc = vec3(0.);
    bool pt = uTorchPoint > .5;
    if (ca > .05 || pt) {
        float ck = pt ? 1. : cookie(sqrt(max(1. - ca * ca, 0.)) / ca / uTorchTan);
        if (ck > 0.) {
            float td = dot(n, L);
            vec3 q = p + n * sign(td + 1e-6) * dist * uTorchTexel * 1.5;
            vec4 lp = uTorchVP * vec4(q, 1.); vec2 uv = lp.xy / lp.w * .5 + .5; float d = length(q - uTorchPos) / uTorchRange;
            float ts = (pt && ca < uTorchCosHalf) ? 1. : pcss(uTorchMap, uv, d, 2e-4, 6., uTorchK / max(d * uTorchRange, .1), 16., 1.);
            gTorch = uTorchCol * ck * ts / (dist * dist);
            tc = gTorch * (max(td, 0.) + trans * max(-td, 0.));
        }
    }
    float fd = dot(n, uFillDir);
    vec3 fill = uFillCol * uFillK * (max(fd, 0.) + .5 * trans * max(-fd, 0.));
    return amb + fill + uMoonCol * mlit * gMoonS + tc;
}
vec3 haze(vec3 c, vec3 p){ return mix(c, uHaze, 1. - exp(-length(p - uCamPos) * uHazeK)); }
"""

OUTS = "layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;\n"
CLIP = "uniform vec4 uClipPlane;\n"

# ---------------------------------------------------------------- ground (displaced by the heightfield)
GROUND_VS = V + r"""
in vec2 in_uv;
uniform sampler2D uHeight; uniform vec4 uExt; uniform mat4 uVP;
uniform vec3 uLightPos; uniform float uRange; uniform float uPersp;
out vec3 vPos; out vec2 vUV; out float vD;
void main(){
    vUV = in_uv;
    vPos = vec3(mix(uExt.x, uExt.y, in_uv.x), textureLod(uHeight, in_uv, 0.).r, mix(uExt.z, uExt.w, in_uv.y));
    vec4 cp = uVP * vec4(vPos, 1.); gl_Position = cp;
    vD = uPersp > .5 ? length(vPos - uLightPos) / uRange : cp.z / cp.w * .5 + .5;
}"""

GROUND_FS = V + OUTS + LIGHT + CLIP + r"""
in vec3 vPos; in vec2 vUV; in float vD;
uniform sampler2D uHeight; uniform vec4 uExt;
uniform vec4 uFoot[64]; uniform int uNFoot;
uniform vec3 uSnow; uniform vec3 uPacked; uniform float uGlint;
void main(){
    if (dot(uClipPlane, vec4(vPos, 1.)) < 0.) discard;
    vec2 ts = 1. / vec2(textureSize(uHeight, 0));
    float hl = texture(uHeight, vUV - vec2(ts.x, 0.)).r, hr = texture(uHeight, vUV + vec2(ts.x, 0.)).r;
    float hd = texture(uHeight, vUV - vec2(0., ts.y)).r, hu = texture(uHeight, vUV + vec2(0., ts.y)).r;
    float dx = (uExt.y - uExt.x) * ts.x, dz = (uExt.w - uExt.z) * ts.y;
    vec3 n = normalize(vec3(-(hr - hl) / (2. * dx), 1., -(hu - hd) / (2. * dz)));
    float pk = texture(uHeight, vUV).g;
    vec3 alb = mix(uSnow, uPacked, pk) * (1. + .05 * (hash12(floor(vPos.xz * 160.)) - .5));
    float ao = 1.;
    for (int i = 0; i < uNFoot; i++) {
        vec2 a = uFoot[i].xy, b = uFoot[i].zw, pa = vPos.xz - a, ba = b - a;
        float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0., 1.);
        float d = length(pa - ba * h);
        ao *= 1. - .50 * exp(-d * d / (.05 * .05));
    }
    vec3 c = alb * lighting(vPos, n, 0.) * ao;
    // ice glints: a sparse set of tilted crystal facets in world space
    vec2 cell = floor(vPos.xz * 420.);
    if (hash12(cell) > .982) {
        vec3 g = normalize(n + .9 * vec3(hash12(cell + 7.1) - .5, 0., hash12(cell + 13.7) - .5));
        vec3 Vd = normalize(uCamPos - vPos);
        float fade = smoothstep(10., 3., length(uCamPos - vPos));
        c += uGlint * fade * (gTorch * pow(max(dot(g, normalize(normalize(uTorchPos - vPos) + Vd)), 0.), 220.) * 6.
                             + uMoonCol * gMoonS * pow(max(dot(g, normalize(uMoonDir + Vd)), 0.), 220.) * 3.);
    }
    c = haze(c, vPos);
    o0 = vec4(c, 1.); o1 = vec4(length(vPos - uCamPos), 0., 0., 1.);
}"""

SHADOW_FS = V + r"""
in float vD; out vec4 o; void main(){ o = vec4(vD, 0., 0., 1.); }"""

# ---------------------------------------------------------------- paper cards
CARD_VS = V + r"""
in vec2 in_st;
uniform mat4 uVP; uniform mat4 uModel; uniform vec2 uSize; uniform float uBend; uniform float uCurl;
uniform float uThick; uniform int uLayers;
uniform vec3 uLightPos; uniform float uRange; uniform float uPersp;
out vec2 vUV; out vec3 vPos; out vec3 vN; out float vY; out float vD; flat out int vLayer;
void main(){
    vLayer = gl_InstanceID;
    float u = 2. * in_st.x - 1.;
    float y = (1. - in_st.y) * uSize.y, x = u * .5 * uSize.x;
    float z = -uBend * .5 * uSize.x * u * u - uCurl * y * y / uSize.y;
    vec3 nl = normalize(vec3(2. * uBend * u, 2. * uCurl * y / uSize.y, 1.));
    float off = uLayers > 1 ? (float(gl_InstanceID) / float(uLayers - 1) - .5) * uThick : 0.;
    vec4 wp = uModel * vec4(vec3(x, y, z) + nl * off, 1.);
    vPos = wp.xyz; vN = mat3(uModel) * nl; vUV = in_st; vY = y;
    vec4 cp = uVP * wp; gl_Position = cp;
    vD = uPersp > .5 ? length(vPos - uLightPos) / uRange : cp.z / cp.w * .5 + .5;
}"""

CARD_FS = V + OUTS + LIGHT + CLIP + r"""
in vec2 vUV; in vec3 vPos; in vec3 vN; in float vY; in float vD; flat in int vLayer;
uniform sampler2D uTex; uniform int uLayers; uniform vec3 uBack; uniform vec3 uEdge;
uniform float uEmit; uniform float uTrans; uniform float uFootAO; uniform float uLit;
uniform sampler2D uGlow; uniform vec3 uGlowCol;                       // optional emission mask (e.g. light through cuts)
uniform int uAdd;                                                     // additive light card (flames): soft, no paper
uniform float uGain;                                                  // per-card radiance scale (a plate carried into another stage)
void main(){
    if (dot(uClipPlane, vec4(vPos, 1.)) < 0.) discard;
    vec4 s = texture(uTex, vUV);
    float a = s.a;
    if (uAdd == 1) {
        if (vLayer != uLayers - 1 || a < 1e-3) discard;
        vec2 e = smoothstep(0., .06, vUV) * smoothstep(1., .94, vUV);   // never a hard card edge
        float ae = a * e.x * e.y;                                       // premultiplied over: keeps the flame's colour
        o0 = vec4(pow(s.rgb / a, vec3(2.2)) * uEmit * ae * uGain, ae); o1 = vec4(0.); return;
    }
    float ac = clamp((a - .5) / max(fwidth(a), 1e-4) + .5, 0., 1.);       // crisp alpha for alpha-to-coverage
    if (ac <= 0.) discard;
    bool front = vLayer == uLayers - 1;
    vec3 alb = front ? s.rgb / max(a, 1e-4) : (vLayer == 0 ? uBack : uEdge);
    alb = pow(clamp(alb, 0., 1.), vec3(2.2));
    vec3 n = normalize(vN); if (dot(n, uCamPos - vPos) < 0.) n = -n;
    float ao = mix(1., .62 + .38 * smoothstep(0., .16, vY), uFootAO);
    vec3 c = alb * mix(vec3(1.), lighting(vPos, n, uTrans), uLit) * ao + alb * uEmit;
    if (front) c += texture(uGlow, vUV).r * uGlowCol;
    c = haze(c, vPos) * uGain;
    o0 = vec4(c, ac); o1 = vec4(length(vPos - uCamPos), 0., 0., ac);
}"""

CARD_SHADOW_FS = V + r"""
in vec2 vUV; in float vD; uniform sampler2D uTex; out vec4 o;
void main(){ if (texture(uTex, vUV).a < .5) discard; o = vec4(vD, 0., 0., 1.); }"""

# ---------------------------------------------------------------- plain meshes (string, pins)
MESH_VS = V + r"""
in vec3 in_pos; in vec3 in_nrm;
uniform mat4 uVP; uniform vec3 uLightPos; uniform float uRange; uniform float uPersp;
out vec3 vPos; out vec3 vN; out float vD;
void main(){
    vPos = in_pos; vN = in_nrm; vec4 cp = uVP * vec4(in_pos, 1.); gl_Position = cp;
    vD = uPersp > .5 ? length(vPos - uLightPos) / uRange : cp.z / cp.w * .5 + .5;
}"""

MESH_FS = V + OUTS + LIGHT + CLIP + r"""
in vec3 vPos; in vec3 vN; in float vD;
uniform vec3 uColor; uniform float uGloss;
void main(){
    if (dot(uClipPlane, vec4(vPos, 1.)) < 0.) discard;
    vec3 n = normalize(vN); vec3 Vd = normalize(uCamPos - vPos);
    if (dot(n, Vd) < 0.) n = -n;
    vec3 c = uColor * lighting(vPos, n, .2);
    c += uGloss * gTorch * pow(max(dot(n, normalize(normalize(uTorchPos - vPos) + Vd)), 0.), 60.);
    c += uGloss * .4 * uMoonCol * gMoonS * pow(max(dot(n, normalize(uMoonDir + Vd)), 0.), 60.);
    c = haze(c, vPos);
    o0 = vec4(c, 1.); o1 = vec4(length(vPos - uCamPos), 0., 0., 1.);
}"""

# ---------------------------------------------------------------- post: resolve, DOF, composite
RESOLVE_FS = V + OUTS + r"""
uniform sampler2DMS uC; uniform sampler2DMS uD; uniform int uS;
void main(){
    ivec2 q = ivec2(gl_FragCoord.xy); vec3 c = vec3(0.); float d = 0.;
    for (int i = 0; i < uS; i++) { c += texelFetch(uC, q, i).rgb; float di = texelFetch(uD, q, i).r; d += di <= 0. ? 1e4 : di; }
    o0 = vec4(c / float(uS), 1.); o1 = vec4(d / float(uS), 0., 0., 1.);
}"""

DOF_FS = V + r"""
uniform sampler2D uCol; uniform sampler2D uDep; uniform float uFocus; uniform float uAperture; uniform float uMaxCoc;
out vec4 o;
float coc(float d){ return clamp(uAperture * abs(1. - uFocus / d), 0., uMaxCoc); }
void main(){
    ivec2 q = ivec2(gl_FragCoord.xy); vec2 sz = vec2(textureSize(uDep, 0)); vec2 uv = (gl_FragCoord.xy) / sz;
    float d0 = texelFetch(uDep, q, 0).r; float c0 = coc(d0);
    vec3 acc = texelFetch(uCol, q, 0).rgb; float ws = 1.;
    if (uMaxCoc > .5) {
        const int N = 64;
        float rot = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) * 6.2831853;
        float lod = clamp(log2(max(c0, 1.) * .22), 0., 3.);
        for (int i = 0; i < N; i++) {
            float r = sqrt((float(i) + .5) / float(N)) * uMaxCoc;
            float ang = float(i) * 2.39996323 + rot;
            vec2 o2 = vec2(cos(ang), sin(ang)) * r;
            ivec2 qi = clamp(q + ivec2(round(o2)), ivec2(0), ivec2(sz) - 1);
            float d = texelFetch(uDep, qi, 0).r;
            float cc = coc(d);
            if (d > d0) cc = min(cc, c0 * 1.5 + .5);          // a sharp subject never takes in the blurred background
            float w = clamp(cc - r + 1., 0., 1.);
            acc += textureLod(uCol, (vec2(qi) + .5) / sz, lod).rgb * w; ws += w;
        }
    }
    o = vec4(acc / ws, 1.);
}"""

COMPOSITE_FS = V + CLIP + r"""
uniform sampler2D uImg; uniform sampler2D uDep; uniform sampler2D uMist;
uniform sampler2D uVig; uniform sampler2D uGrain; uniform sampler2D uPaper; uniform sampler2D uSpeck;
uniform mat4 uInvVP; uniform vec3 uCamPos;
uniform vec3 uTorchPos; uniform vec3 uTorchDir; uniform vec3 uTorchCol; uniform float uTorchTan;
uniform float uBeam; uniform float uBeamNear; uniform float uBeamCore; uniform float uTime;
uniform float uMistK; uniform vec2 uMistDepth; uniform vec3 uMistTint; uniform vec2 uMistShift;
uniform float uExposure; uniform int uFinish; uniform vec2 uSize;
out vec4 o;
float h13(vec3 p){ uvec3 q = uvec3(ivec3(floor(p)) + 32768); uint n = q.x * 1597334677u ^ q.y * 3812015801u ^ q.z * 2798796415u; n = (n ^ (n >> 15)) * 2246822519u; return float(n ^ (n >> 13)) / 4294967295.; }
float vn(vec3 p){ vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
    return mix(mix(mix(h13(i), h13(i + vec3(1,0,0)), f.x), mix(h13(i + vec3(0,1,0)), h13(i + vec3(1,1,0)), f.x), f.y),
               mix(mix(h13(i + vec3(0,0,1)), h13(i + vec3(1,0,1)), f.x), mix(h13(i + vec3(0,1,1)), h13(i + vec3(1,1,1)), f.x), f.y), f.z); }
// filmic curve: the fit published by K. Narkowicz (2016)
vec3 aces(vec3 x){ return clamp(x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14), 0., 1.); }
void main(){
    ivec2 px = ivec2(gl_FragCoord.xy);
    ivec2 q = ivec2(px.x, int(uSize.y) - 1 - px.y);            // output rows top-first (numpy / ffmpeg order)
    vec2 uv = (vec2(q) + .5) / uSize;
    vec3 c = texelFetch(uImg, q, 0).rgb;
    float d = texelFetch(uDep, q, 0).r;
    vec4 w = uInvVP * vec4(uv * 2. - 1., 1., 1.); vec3 rd = normalize(w.xyz / w.w - uCamPos);
    if (uBeam > 0.) {                                         // torch beam in the air (no shadows, faint)
        float tmax = min(d, 16.); float st = tmax / 28.; float j = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
        float acc = 0.;
        for (int i = 0; i < 28; i++) {
            float tt = (float(i) + j) * st;
            vec3 p = uCamPos + rd * tt; vec3 v = p - uTorchPos; float dist = length(v);
            if (dot(uClipPlane, vec4(p, 1.)) < 0.) continue;
            if (tt < uBeamNear * .25) continue;
            float ca = dot(v / dist, uTorchDir);
            if (ca <= .05) continue;
            float r = sqrt(max(1. - ca * ca, 0.)) / ca / uTorchTan;
            acc += smoothstep(uBeamCore, uBeamCore * .4, r) * (.45 + .9 * vn(p * 2.2 + vec3(uTime * .15, 0., uTime * .07))) / (1. + dist * dist * .12) * st
                   * smoothstep(uBeamNear * .25, uBeamNear, tt);     // no glow right in front of the lens
        }
        c += uTorchCol * acc * uBeam;
    }
    if (uMistK > 0.) {
        vec4 m = texture(uMist, uv * .92 + .04 + uMistShift);
        float far = smoothstep(uMistDepth.x, uMistDepth.y, d) * uMistK;
        float lm = dot(m.rgb, vec3(.2126, .7152, .0722));
        c = mix(c, uMistTint * (.35 + 2.2 * lm), clamp(m.a * far, 0., 1.));
    }
    vec3 g = pow(aces(c * uExposure), vec3(1. / 2.2)) * 255.;
    if (uFinish == 1) {                                         // the same as grade.finish
        g = g * texelFetch(uVig, px, 0).r + texelFetch(uGrain, px, 0).r;
        g *= texelFetch(uPaper, px, 0).r;
        g *= texelFetch(uSpeck, px, 0).r;
    }
    o = vec4(clamp(g, 0., 255.) / 255., 1.);
}"""

NOISE = r"""
float cell(vec2 p){ uvec2 q = uvec2(ivec2(floor(p)) + 32768); uint n = q.x * 1597334677u ^ q.y * 3812015801u; n = (n ^ (n >> 15)) * 2246822519u; return float(n ^ (n >> 13)) / 4294967295.; }
float smoothNoise(vec2 p){
    vec2 i = floor(p), f = p - i; f = f * f * (3. - 2. * f);
    return mix(mix(cell(i), cell(i + vec2(1, 0)), f.x), mix(cell(i + vec2(0, 1)), cell(i + 1.), f.x), f.y);
}
float layers(vec2 p, int n){                            // 0..1, each layer finer, turned and half as strong
    float sum = 0., amp = .5, all = 0.;
    for (int i = 0; i < n; i++) { sum += amp * smoothNoise(p); all += amp; amp *= .5; p = mat2(1.6, 1.2, -1.2, 1.6) * p + 19.7; }
    return sum / all;
}
"""

# The ground: R = height in metres, G = how packed the surface is. Wind ripples on a broad slope, with footprints
# pressed in: a ball and a heel joined by an arch, a raised rim where the snow went, optional boot lugs.
HEIGHT_FS = V + NOISE + r"""
uniform vec4 uExt; uniform vec2 uRes; uniform float uSlope; uniform float uCm; uniform float uExag; uniform float uRipple;
uniform float uBroad; uniform float uLug;
uniform vec4 uPA[128]; uniform vec4 uPB[128]; uniform int uNP;      // (x, z, direction), (load, side, scale)
out vec4 o;
float ripples(vec2 w){                                  // cm
    vec2 q = w + .35 * vec2(layers(w * .9, 3), layers(w * .9 + 7., 3));
    return .9 * (layers(q * vec2(2.2, 7.), 4) - .5) + .35 * (layers(w * 34., 3) - .5);
}
float ellipse(vec2 p, vec2 c, vec2 r){ return (length((p - c) / r) - 1.) * min(r.x, r.y); }
float sole(vec2 p){                                     // cm to the outline of a foot 26 cm long, < 0 inside; y = towards the toe
    float d = ellipse(p, vec2(.6, 6.), vec2(4.6, 7.)), heel = ellipse(p, vec2(-.3, -8.6), vec2(3.2, 4.2));
    float arch = max(abs(p.x - .9) - 2.5, abs(p.y + 3.) - 6.);
    float k = 2.; float a = min(heel, arch); float h = clamp(.5 + .5 * (d - a) / k, 0., 1.);
    return mix(d, a, h) - k * h * (1. - h);
}
void main(){
    vec2 uv = gl_FragCoord.xy / uRes;
    vec2 w = vec2(mix(uExt.x, uExt.y, uv.x), mix(uExt.z, uExt.w, uv.y));
    float cm = uRipple * ripples(w), packed_ = 0.;
    for (int i = 0; i < uNP; i++) {
        vec2 d = w - uPA[i].xy, dir = uPA[i].zw; float size = uCm * uPB[i].z;
        if (dot(d, d) > 900. * size * size) continue;
        vec2 p = vec2(dot(d, vec2(dir.y, -dir.x)) * uPB[i].y, dot(d, dir)) / size;
        float s = sole(p) + .5 * (smoothNoise(w * 90.) - .5), load = uPB[i].x;
        float inside = smoothstep(.7, -1.1, s);
        float bed = 3.2 * load * (1. + .12 * p.y / 13.);
        bed -= uLug * .6 * step(.45, fract(p.y / 2.6)) * smoothstep(-.6, -1.2, s);
        cm = mix(cm, cm * .25 - bed, inside) + .8 * load * exp(-pow((s - 1.5) / 1.1, 2.)) * (.7 + .6 * smoothNoise(w * 40.));
        packed_ = max(packed_, inside * clamp(load, 0., 1.));
    }
    float broad = uSlope * -w.y + uBroad * (.09 * sin(w.x * .33 + .5) * cos(w.y * .23 + .4) + .05 * (layers(w * vec2(.8, 1.5) + 3., 3) - .5));
    o = vec4(broad + cm * uCm * uExag, packed_, 0., 1.);
}"""

# Drifting mist as a small picture: rgb = the light it scatters, a = how much it hides.
MIST_FS = V + NOISE + r"""
uniform float uTime; uniform vec2 uResolution; out vec4 o;
void main(){
    vec2 p = gl_FragCoord.xy / uResolution.y; float t = uTime * .06;
    vec2 q = p * vec2(1.6, 3.4) + vec2(t, 0.);
    vec2 bend = vec2(layers(q + vec2(0., t * .7), 3), layers(q + 5.2 - vec2(t * .5, 0.), 3)) - .5;
    float body = layers(q + 1.7 * bend, 5);
    float low = smoothstep(1., .15, p.y);                    // thicker towards the ground
    float a = smoothstep(.30, .78, body) * mix(.45, 1., low);
    float lit = .10 + .26 * smoothstep(.35, .85, layers(q + 1.7 * bend + vec2(.12, .2), 4));
    o = vec4(vec3(lit) * a, a);
}"""


class ShaderTex:
    """A fragment shader (FULL_VS, uniforms uTime / uResolution + extra) drawn every frame into an RGBA8 texture
    with mipmaps; Stage.shader_card() puts it on a paper card. uniforms(f, t) -> dict of extra uniform values."""
    def __init__(self, st, source, res, uniforms=None, speed=1.0, t0=0.0):
        ctx = st.ctx; self.res = tuple(res); self.uniforms = uniforms; self.speed, self.t0 = speed, t0
        self.prog = ctx.program(vertex_shader=FULL_VS, fragment_shader=source)
        self.vao = ctx.vertex_array(self.prog, [(st.tri, "2f", "in_pos")])
        self.tex = ctx.texture(self.res, 4); self.fb = ctx.framebuffer([self.tex])
        self.tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); self.tex.repeat_x = self.tex.repeat_y = False

    def __call__(self, st, f, t):
        self.fb.use(); self.fb.clear(0, 0, 0, 0)
        setu(self.prog, uTime=self.t0 + t * self.speed, uResolution=self.res, **(self.uniforms(f, t) if self.uniforms else {}))
        self.vao.render(moderngl.TRIANGLES); self.tex.build_mipmaps()


# ================================================================== geometry helpers
def grid(nx, ny):
    u, v = np.meshgrid(np.linspace(0, 1, nx, dtype=np.float32), np.linspace(0, 1, ny, dtype=np.float32))
    vert = np.stack([u.ravel(), v.ravel()], 1)
    i = np.arange(nx * ny, dtype=np.uint32).reshape(ny, nx)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()
    idx = np.stack([a, b, c, b, d, c], 1).ravel().astype(np.uint32)
    return vert, idx


def tube_mesh(pts, radius, sides=8):
    pts = np.asarray(pts, np.float64); n = len(pts)
    t = np.gradient(pts, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    ref = np.array([0, 1, 0.0])
    pos, nrm = [], []
    for k in range(n):
        a = np.cross(t[k], ref)
        if np.linalg.norm(a) < 1e-4: a = np.cross(t[k], [1, 0, 0])
        a /= np.linalg.norm(a); b = np.cross(t[k], a)
        for s in range(sides):
            th = 2 * math.pi * s / sides; d = a * math.cos(th) + b * math.sin(th)
            pos.append(pts[k] + d * radius); nrm.append(d)
    idx = []
    for k in range(n - 1):
        for s in range(sides):
            i0 = k * sides + s; i1 = k * sides + (s + 1) % sides; j0 = i0 + sides; j1 = i1 + sides
            idx += [i0, i1, j0, i1, j1, j0]
    return np.asarray(pos, np.float32), np.asarray(nrm, np.float32), np.asarray(idx, np.uint32)


def sphere_mesh(c, r, nu=16, nv=10):
    pos, nrm = [], []
    for j in range(nv + 1):
        th = math.pi * j / nv
        for i in range(nu + 1):
            ph = 2 * math.pi * i / nu
            d = np.array([math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph)])
            pos.append(v3(c) + d * r); nrm.append(d)
    idx = []
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i; b = a + nu + 1
            idx += [a, b, a + 1, a + 1, b, b + 1]
    return np.asarray(pos, np.float32), np.asarray(nrm, np.float32), np.asarray(idx, np.uint32)


def catenary(p0, p1, sag, n=48):
    """A hanging string between two 3D points; sag in world units at the middle."""
    p0, p1 = v3(p0), v3(p1); t = np.linspace(0, 1, n)[:, None]
    p = p0 * (1 - t) + p1 * t
    p[:, 1] -= sag * 4 * t[:, 0] * (1 - t[:, 0])
    return p


# ================================================================== uniforms
def setu(prog, **kw):
    for k, v in kw.items():
        try: u = prog[k]
        except KeyError: continue
        if isinstance(v, np.ndarray) and v.shape == (4, 4):
            u.write(np.ascontiguousarray(v.T, np.float32).tobytes())
        elif isinstance(v, np.ndarray) and v.ndim == 2:                       # vec4 arrays, zero-padded
            buf = np.zeros((u.array_length, v.shape[1]), np.float32); buf[:len(v)] = v[:u.array_length]
            u.write(buf.tobytes())
        elif isinstance(v, (tuple, list, np.ndarray)):
            u.value = tuple(float(x) for x in np.asarray(v).ravel())
        elif isinstance(v, bool) or isinstance(v, (int, np.integer)):
            u.value = int(v)
        else:
            u.value = float(v)


# ================================================================== scene objects
class Snow:
    """Snow floor: a heightfield (R = height, G = compaction) computed once on the GPU (HEIGHT_FS),
    over extent (x0, x1, z0, z1), plus a broad slope rising away from the camera (y = slope * -z).
    prints: dicts {x, z, dir: (dx, dz) toe direction, side: +1/-1, pressure: -1 light .. 1 heavy, scale}."""
    def __init__(self, st, extent=(-10, 10, -10.5, 4.5), res=(4096, 3072), slope=0.12, cm=1 / 125, exaggerate=1.6,
                 lug=0.0, ripple=0.8, broad=1.0, prints=(), mesh_step=4):
        ctx = st.ctx; self.ext = extent; self.res = res
        prog = ctx.program(vertex_shader=FULL_VS, fragment_shader=HEIGHT_FS)
        pa = np.zeros((128, 4), np.float32); pb = np.zeros((128, 4), np.float32)
        assert len(prints) <= 128
        for i, p in enumerate(prints):
            d = normalize((p["dir"][0], 0, p["dir"][1]))
            pr = p.get("pressure", 0.0)
            load = 1 + min(max(pr, -1), 0) + 0.30 * min(max(pr, 0), 1)
            pa[i] = (p["x"], p["z"], d[0], d[2]); pb[i] = (load, p.get("side", 1), p.get("scale", 1.0), 0)
        tex = ctx.texture(res, 2, dtype="f4")
        fbo = ctx.framebuffer([tex]); fbo.use()
        setu(prog, uExt=extent, uRes=res, uSlope=slope, uCm=cm, uExag=exaggerate, uRipple=ripple, uBroad=broad, uLug=lug,
             uPA=pa, uPB=pb, uNP=len(prints))
        ctx.vertex_array(prog, [(st.tri, "2f", "in_pos")]).render(moderngl.TRIANGLES)
        ctx.finish()
        self.data = np.frombuffer(tex.read(), np.float32).reshape(res[1], res[0], 2).copy()
        fbo.release(); prog.release()
        tex.filter = (moderngl.LINEAR, moderngl.LINEAR); tex.repeat_x = False; tex.repeat_y = False
        self.tex = tex
        nx, nz = res[0] // mesh_step + 1, res[1] // mesh_step + 1
        vert, idx = grid(nx, nz)
        self.vbo = ctx.buffer(vert.tobytes()); self.ibo = ctx.buffer(idx.tobytes())
        self.vao = ctx.vertex_array(st.p_ground, [(self.vbo, "2f", "in_uv")], index_buffer=self.ibo, index_element_size=4)
        self.vao_sh = ctx.vertex_array(st.p_ground_sh, [(self.vbo, "2f", "in_uv")], index_buffer=self.ibo, index_element_size=4)

    def height(self, x, z):
        x0, x1, z0, z1 = self.ext; W, H = self.res
        fx = (x - x0) / (x1 - x0) * W - 0.5; fz = (z - z0) / (z1 - z0) * H - 0.5
        ix, iz = int(np.clip(math.floor(fx), 0, W - 2)), int(np.clip(math.floor(fz), 0, H - 2))
        ax, az = np.clip(fx - ix, 0, 1), np.clip(fz - iz, 0, 1)
        h = self.data[..., 0]
        return float((h[iz, ix] * (1 - ax) + h[iz, ix + 1] * ax) * (1 - az) + (h[iz + 1, ix] * (1 - ax) + h[iz + 1, ix + 1] * ax) * az)


class Card:
    """A paper card from a premultiplied RGBA sprite. (x, z) is the middle of its bottom edge; it stands on the snow,
    sunk by `sink`. width in world units (height follows the sprite). yaw turns it (deg, + faces right),
    tilt leans the top back (deg), roll tips it sideways, bend bows the sides back, curl bows the top back.
    layers x thick = the paper body (a white edge between the printed front and the plain back)."""
    def __init__(self, st, sprite, x, z, width, y=None, yaw=0.0, tilt=0.0, roll=0.0, bend=0.03, curl=0.0, sink=0.02,
                 thick=0.008, layers=6, back=(0.86, 0.84, 0.79), edge=(0.95, 0.94, 0.90), emit=0.0, trans=0.15,
                 lit=1.0, foot_ao=1.0, shadow=True, foot=True, aniso=8.0, fill=1.0, glow=None, glow_col=(0.0, 0.0, 0.0),
                 additive=False, name=None, role=None):
        """fill: scale of the stage's cool fill light on this card. glow: optional float mask (any size, same aspect
        as the sprite, 0..1) added as emission glow_col (linear) on the printed front, e.g. moonlight through cuts.
        additive: the card is light, not paper (flames): its print (colour x emit, soft alpha) is blended over the
        scene after the opaque cards, premultiplied-over, depth-tested but writing no depth; no paper body, no
        lighting, edges faded. (Pure additive washes a flame to white over bright snow; over keeps its colour.)
        name: what stills.py calls it. role: what is meant, so that stills.py does not warn: "background" = other
        things may lie over it, "hidden" = it is covered on purpose."""
        if role not in (None, "background", "hidden"): raise ValueError(f"role {role!r}: use \"background\", \"hidden\" or None")
        self.name, self.role, self.origin = name, role, _origin()
        self.st = st; h, w = sprite.shape[:2]; self.additive = additive
        self.size = (float(width), float(width) * h / w)
        self.bend, self.curl, self.thick, self.layers = bend, curl, thick, layers
        self.back, self.edge, self.emit, self.trans, self.lit, self.foot_ao = back, edge, emit, trans, lit, foot_ao
        self.shadow, self.foot, self.fill = shadow, foot, fill
        self.gain, self.haze = 1.0, None        # radiance scale; haze=(colour, k) overrides the stage's (transition plates)
        self.glow_col = v3(glow_col); self.glow = None
        if glow is not None:
            g = np.clip(np.asarray(glow, np.float32), 0, 1)
            self.glow = st.ctx.texture((g.shape[1], g.shape[0]), 1, np.ascontiguousarray(g).tobytes(), dtype="f4")
            self.glow.filter = (moderngl.LINEAR, moderngl.LINEAR); self.glow.repeat_x = self.glow.repeat_y = False
        if y is None:
            if st.snow is not None:
                c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); hw = width * 0.45
                y = min(st.snow.height(x, z), st.snow.height(x - c * hw, z + s * hw), st.snow.height(x + c * hw, z - s * hw))
            else: y = 0.0
        self.base = v3((x, y - sink, z))
        self.model = translate(self.base) @ rot_y(math.radians(yaw)) @ rot_x(-math.radians(tilt)) @ rot_z(math.radians(roll))
        data = np.clip(sprite * 255 + 0.5, 0, 255).astype(np.uint8)
        self.tex = st.ctx.texture((w, h), 4, np.ascontiguousarray(data).tobytes())
        self.tex.build_mipmaps(); self.tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self.tex.anisotropy = aniso; self.tex.repeat_x = False; self.tex.repeat_y = False

    def point(self, u, v, front=1.0):
        """World position of sprite point (u, v) (0..1, v = 0 at the top), on the front (+1) or back (-1) face."""
        W, H = self.size; uu = 2 * u - 1; y = (1 - v) * H; x = uu * 0.5 * W
        z = -self.bend * 0.5 * W * uu * uu - self.curl * y * y / H
        nl = normalize((2 * self.bend * uu, 2 * self.curl * y / H, 1))
        p = np.array([x, y, z]) + nl * front * self.thick * 0.5
        return (self.model @ np.append(p, 1))[:3]

    def move_to(self, u, v, p):
        """Shift the card so sprite point (u, v) (mid-thickness) sits at world point p."""
        off = v3(p) - self.point(u, v, 0.0)
        self.base = self.base + off; self.model = translate(off) @ self.model; self.st.moon_dirty = True
        return self

    def outline(self, n=6, inset=0.0):
        """World points around the card's border (both faces), for screen bounding-box tests."""
        us = np.linspace(inset, 1 - inset, n)
        ring = [(u, inset) for u in us] + [(u, 1 - inset) for u in us] + [(inset, v) for v in us] + [(1 - inset, v) for v in us]
        return np.array([self.point(u, v, s) for u, v in ring for s in (1.0, -1.0)])

    def foot_segment(self):
        a = self.point(0.06, 1.0, 0); b = self.point(0.94, 1.0, 0)
        return (a[0], a[2], b[0], b[2])


class Mesh:
    def __init__(self, st, pos, nrm, idx, color, gloss=0.0, shadow=True):
        ctx = st.ctx
        self.vbo = ctx.buffer(np.hstack([pos, nrm]).astype(np.float32).tobytes()); self.ibo = ctx.buffer(idx.tobytes())
        self.vao = ctx.vertex_array(st.p_mesh, [(self.vbo, "3f 3f", "in_pos", "in_nrm")], index_buffer=self.ibo, index_element_size=4)
        self.vao_sh = ctx.vertex_array(st.p_mesh_sh, [(self.vbo, "3f 12x", "in_pos")], index_buffer=self.ibo, index_element_size=4)
        self.color = np.power(np.asarray(color, np.float64), 2.2); self.gloss = gloss; self.shadow = shadow


# ================================================================== the stage
def frame_size(default="1920x1080"):
    """Design size (w, h) from the setting `frame` (FRAME), e.g. 1920x1080 or 1080x1920."""
    return settings.frame(default)


def project(vp, pts, size):
    """World points (N,3) -> pixel coords (N,2) in a size=(w,h) frame (y down) and a bool mask 'in front of the camera'."""
    p = np.c_[np.asarray(pts, np.float64), np.ones(len(pts))] @ vp.T
    front = p[:, 3] > 1e-6
    ndc = p[:, :3] / np.where(front, p[:, 3], 1e-6)[:, None]
    return np.c_[(ndc[:, 0] * 0.5 + 0.5) * size[0], (0.5 - ndc[:, 1] * 0.5) * size[1]], front


def set_names():
    """The names that load_set knows."""
    return sorted(p.stem for p in SETS.glob("*.py") if p.stem != "__init__")


def preset(cameras, st, name):
    """(start, end) of a set's camera preset for the shape of this stage; a fixed camera gives the same twice."""
    shape = "916" if st.H > st.W else "169"
    if name not in cameras[shape]:
        other = [k for k in cameras["169" if shape == "916" else "916"] if k == name]
        raise ValueError(f"there is no camera {name!r} for {'upright' if shape == '916' else 'wide'} pictures"
                         f"{' (only for the other shape)' if other else ''}; there are {', '.join(cameras[shape])}")
    p = cameras[shape][name]
    both = {k: v for k, v in p.items() if k not in ("a", "b")}                 # e.g. one fov for start and end
    return ({**both, **p["a"]}, {**both, **p["b"]}) if "a" in p else (p, p)


def _origin():
    """Where a card was made: ("set", name) for the furniture of a set, else ("script", "film.py:82 < 90")."""
    f, lines, script = sys._getframe(2), [], None
    while f is not None:
        file = File(f.f_code.co_filename)
        if file.parent == SETS and f.f_code.co_name == "build": return "set", file.stem
        if file.is_file() and SETS.parent not in file.parents and (script is None or file == script):
            script = file; lines.append(str(f.f_lineno))
        f = f.f_back
    return "script", f"{script.name}:{' < '.join(lines[:3])}" if script else "unknown place"


def load_set(name):
    """A set from paperstage/sets by name: a module with build(st), light(st), camera(), move() and its lamp."""
    if name not in set_names(): raise ValueError(f"there is no set {name!r}; there are {', '.join(set_names())}")
    return importlib.import_module(f".sets.{name}", __package__)


def open_context():
    """An OpenGL 3.3 context without a window."""
    try: return moderngl.create_standalone_context(require=330)
    except Exception as e:
        raise settings.Missing(f"no OpenGL 3.3 here: {e}\n  Next: update the graphics driver. A remote desktop or a virtual machine often offers no OpenGL; run it on the\n"
                               "  computer itself. python -m paperstage.doctor checks it.") from e


class Stage:
    def __init__(self, size=None, scale=None, msaa=4, moon_res=4096, torch_res=2048, mist_res=None, ctx=None):
        """size: design (w, h), (1080, 1920) for upright videos; default is the setting `frame`, else 1920x1080. scale:
        pixels per design unit, default is the setting `scale`, else 1 (2 = 4K). A film with several stages needs
        ctx=first_stage.ctx for all others: only one context can draw at a time."""
        self.ctx = ctx = ctx if ctx is not None else open_context()
        self.W, self.H = size or frame_size()
        self.scale = float(scale if scale is not None else settings.scale())
        if mist_res is None: mist_res = (384, 216) if self.W >= self.H else (216, 384)
        self.PW, self.PH = int(round(self.W * self.scale)), int(round(self.H * self.scale))
        self.msaa = msaa
        self.tri = ctx.buffer(np.array([-1, -1, 3, -1, -1, 3], np.float32).tobytes())
        P = lambda vs, fs: ctx.program(vertex_shader=vs, fragment_shader=fs)
        self.p_ground, self.p_ground_sh = P(GROUND_VS, GROUND_FS), P(GROUND_VS, SHADOW_FS)
        self.p_card, self.p_card_sh = P(CARD_VS, CARD_FS), P(CARD_VS, CARD_SHADOW_FS)
        self.p_mesh, self.p_mesh_sh = P(MESH_VS, MESH_FS), P(MESH_VS, SHADOW_FS)
        self.p_resolve, self.p_dof, self.p_comp = P(FULL_VS, RESOLVE_FS), P(FULL_VS, DOF_FS), P(FULL_VS, COMPOSITE_FS)
        self.p_mist = P(FULL_VS, MIST_FS)
        fs = lambda p: ctx.vertex_array(p, [(self.tri, "2f", "in_pos")])
        self.q_resolve, self.q_dof, self.q_comp, self.q_mist = fs(self.p_resolve), fs(self.p_dof), fs(self.p_comp), fs(self.p_mist)
        cv, ci = grid(33, 9)
        self.card_vbo, self.card_ibo = ctx.buffer(cv.tobytes()), ctx.buffer(ci.tobytes())
        self.card_vao = ctx.vertex_array(self.p_card, [(self.card_vbo, "2f", "in_st")], index_buffer=self.card_ibo, index_element_size=4)
        self.card_vao_sh = ctx.vertex_array(self.p_card_sh, [(self.card_vbo, "2f", "in_st")], index_buffer=self.card_ibo, index_element_size=4)
        self.snow_obj = None; self.cards = []; self.meshes = []
        self.pre_render = []                                    # callables fn(st, f, t) run before each frame (shader textures)
        # light defaults (linear colours)
        self.moon_dir = normalize((-0.55, 0.62, 0.56)); self.moon_col = v3((0.40, 0.50, 0.78)) * 0.62
        self.moon_box = (-4.5, 4.5, -0.8, 3.0, -5.5, 4.5)      # x0,x1,y0,y1,z0,z1 the moon shadow map covers
        self.moon_soft = 0.05                                   # penumbra per unit of blocker gap
        self.amb_sky = v3((0.050, 0.070, 0.135)); self.amb_ground = v3((0.055, 0.060, 0.075))
        self.fill_dir = normalize((0.30, 0.50, 0.81)); self.fill_col = v3((0.0, 0.0, 0.0))   # off unless a set turns it on
        self.fill_ground = 1.0; self.fill_mesh = 1.0
        self.haze_col = v3((0.045, 0.060, 0.105)); self.haze_k = 0.035
        self.snow_col = (0.80, 0.84, 0.90); self.packed_col = (0.55, 0.63, 0.80); self.glint = 1.0
        self.exposure = 1.9; self.beam = 0.035; self.beam_near = 2.0; self.beam_core = 1.0
        # beam_near: metres from the lens with no in-air glow; beam_core: glowing fraction of the cone radius
        self.mist_k = 0.0; self.mist_depth = (5.0, 11.0); self.mist_tint = (0.50, 0.58, 0.76); self.mist_speed = 0.5
        self.finish = True
        # targets
        S = (self.PW, self.PH)
        self.ms_col = ctx.texture(S, 4, dtype="f2", samples=msaa); self.ms_dep = ctx.texture(S, 1, dtype="f4", samples=msaa)
        self.ms_z = ctx.depth_renderbuffer(S, samples=msaa)
        self.fb_main = ctx.framebuffer([self.ms_col, self.ms_dep], self.ms_z)
        self.col = ctx.texture(S, 4, dtype="f2"); self.dep = ctx.texture(S, 1, dtype="f4")
        self.col.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); self.col.repeat_x = self.col.repeat_y = False
        self.dep.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self.fb_res = ctx.framebuffer([self.col, self.dep])
        self.dofc = ctx.texture(S, 4, dtype="f2"); self.dofc.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self.fb_dof = ctx.framebuffer([self.dofc])
        self.outc = ctx.texture(S, 4, dtype="f1"); self.fb_out = ctx.framebuffer([self.outc])
        self.mist = ctx.texture(mist_res, 4, dtype="f2"); self.mist.repeat_x = self.mist.repeat_y = False
        self.fb_mist = ctx.framebuffer([self.mist]); self.mist_res = mist_res
        def shadow_target(n):
            t = ctx.texture((n, n), 1, dtype="f4"); t.filter = (moderngl.NEAREST, moderngl.NEAREST); t.repeat_x = t.repeat_y = False
            return t, ctx.framebuffer([t], ctx.depth_renderbuffer((n, n)))
        self.moon_map, self.fb_moon = shadow_target(moon_res); self.torch_map, self.fb_torch = shadow_target(torch_res)
        self.torch_res = torch_res; self.moon_res = moon_res
        self.moon_dirty = True
        self.no_glow = ctx.texture((1, 1), 1, np.zeros(1, np.float32).tobytes(), dtype="f4")
        self._finish_tex = None
        self.timing = {}

    # ---------------------------------------------------------------- building
    @property
    def snow(self): return self.snow_obj

    def add_snow(self, **kw):
        """Covers the ground with snow; takes every argument of Snow. Cards made afterwards stand on it."""
        self.snow_obj = Snow(self, **kw); self.moon_dirty = True; return self.snow_obj

    def card(self, sprite, x, z, width, **kw):
        """Stands a sprite on the stage, the middle of its bottom edge at (x, z); kw is every option of Card, such as y, yaw,
        tilt=90 (lying flat), roll, name. The height follows from the sprite. st.cards lists what is drawn: take a card out and it is gone."""
        c = Card(self, sprite, x, z, width, **kw); self.cards.append(c); self.moon_dirty = True; return c

    def shader_card(self, source, res, x, z, width, uniforms=None, speed=1.0, t0=0.0, aspect=None, **kw):
        """A paper card whose print is a live shader (a fragment shader source), redrawn every frame. res = texture (w, h);
        the card's aspect (w / h) follows it unless aspect is given (the texture then stretches, e.g. a flame made
        wider than tall). t0 offsets the shader's clock (several cards of one shader then move apart).
        Defaults: unlit, no shadow, no foot."""
        kw = {"lit": 0.0, "shadow": False, "foot": False, "foot_ao": 0.0, "fill": 0.0, "layers": 3, **kw}
        ch = res[1] if aspect is None else max(1, int(round(res[0] / aspect)))
        c = self.card(np.zeros((ch, res[0], 4), np.float32), x, z, width, **kw)
        sh = ShaderTex(self, source, res, uniforms, speed, t0)
        c.tex.release(); c.tex = sh.tex; c.shader = sh; self.pre_render.append(sh)
        return c

    def read_depth(self):
        """Distance from the camera per output pixel of the last render (PH, PW), rows top-first; 1e4 = nothing."""
        d = np.frombuffer(self.dep.read(), np.float32).reshape(self.PH, self.PW)
        return d[::-1]

    def tube(self, pts, radius=0.006, color=(0.70, 0.06, 0.07), sides=8, gloss=0.15):
        """A string or wire along points, e.g. from catenary()."""
        m = Mesh(self, *tube_mesh(pts, radius, sides), color, gloss); self.meshes.append(m); self.moon_dirty = True; return m

    def sphere(self, c, r, color=(0.78, 0.10, 0.10), gloss=0.9):
        """A ball, e.g. the head of a pin, with its centre at c."""
        m = Mesh(self, *sphere_mesh(c, r), color, gloss); self.meshes.append(m); self.moon_dirty = True; return m

    # ---------------------------------------------------------------- passes
    def _moon_vp(self):
        x0, x1, y0, y1, z0, z1 = self.moon_box
        c = np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
        view = look_at(c + self.moon_dir * 30, c)
        corners = np.array([[x, y, z, 1] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
        lc = (view @ corners.T).T
        l, r, b, t = lc[:, 0].min(), lc[:, 0].max(), lc[:, 1].min(), lc[:, 1].max()
        self.moon_range = 60.0
        return ortho(l, r, b, t, 0.1, 60.1) @ view, max(r - l, t - b) / self.moon_res

    def _draw_shadow(self, fb, vp, light_pos, rng, persp):
        ctx = self.ctx
        fb.use(); fb.clear(1.0, 1.0, 1.0, 1.0, depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST); ctx.disable(moderngl.CULL_FACE)
        common = dict(uVP=vp, uLightPos=light_pos, uRange=rng, uPersp=persp)
        if self.snow_obj is not None:
            setu(self.p_ground_sh, uHeight=3, uExt=self.snow_obj.ext, **common); self.snow_obj.tex.use(3)
            self.snow_obj.vao_sh.render(moderngl.TRIANGLES)
        setu(self.p_card_sh, uTex=0, uLayers=1, uThick=0.0, **common)
        for c in self.cards:
            if not c.shadow: continue
            setu(self.p_card_sh, uModel=c.model, uSize=c.size, uBend=c.bend, uCurl=c.curl); c.tex.use(0)
            self.card_vao_sh.render(moderngl.TRIANGLES)
        setu(self.p_mesh_sh, **common)
        for m in self.meshes:
            if m.shadow: m.vao_sh.render(moderngl.TRIANGLES)

    def view_proj(self, cam):
        return perspective(cam.fov, self.PW / self.PH, cam.near, cam.far) @ look_at(cam.eye, cam.target, cam.up)

    def render(self, f, t, cam, torch, read=True, clip_plane=(0, 0, 0, 0)):
        """The finished picture of frame f at time t. The shadows of the distant light are kept between frames: after moving,
        adding or removing a card set st.moon_dirty = True."""
        ctx = self.ctx
        T0 = time.perf_counter()
        if WATCH is not None: WATCH.append((self, f, t, cam, torch))
        for fn in self.pre_render: fn(self, f, t)
        # moon shadow (static scene: once)
        if self.moon_dirty:
            self.moon_vp, self.moon_texel = self._moon_vp()
            self._draw_shadow(self.fb_moon, self.moon_vp, (0, 0, 0), 1.0, 0.0)
            self.moon_dirty = False
        # torch shadow
        tdir = normalize(torch.aim - torch.pos)
        half = math.radians(75) if torch.point else min(math.radians(torch.cone) * 1.6 + math.radians(4), math.radians(80))
        # (clamped: a cone over ~47 deg would ask for a shadow frustum past 160 deg, and past 180 the projection flips)
        up = (0, 1, 0) if abs(tdir[1]) < 0.95 else (1, 0, 0)
        torch_vp = perspective(math.degrees(half) * 2, 1.0, 0.05, torch.range) @ look_at(torch.pos, torch.pos + tdir, up)
        self._draw_shadow(self.fb_torch, torch_vp, torch.pos, torch.range, 1.0)
        # main pass
        vp = self.view_proj(cam)
        U = dict(uVP=vp, uCamPos=cam.eye, uClipPlane=clip_plane, uFillDir=self.fill_dir, uFillCol=self.fill_col,
                 uMoonMap=1, uTorchMap=2, uMoonVP=self.moon_vp, uMoonDir=self.moon_dir, uMoonCol=self.moon_col,
                 uMoonK=self.moon_range * self.moon_soft / self.moon_texel, uMoonTexel=self.moon_texel,
                 uTorchVP=torch_vp, uTorchPos=torch.pos, uTorchDir=tdir, uTorchCol=torch.color * torch.intensity,
                 uTorchTan=math.tan(math.radians(torch.cone)), uTorchRange=torch.range,
                 uTorchPoint=float(torch.point), uTorchCosHalf=math.cos(half * 0.92),
                 uTorchK=torch.size * self.torch_res / (2 * math.tan(half)), uTorchTexel=2 * math.tan(half) / self.torch_res,
                 uAmbSky=self.amb_sky, uAmbGround=self.amb_ground, uHaze=self.haze_col, uHazeK=self.haze_k,
                 uLightPos=(0, 0, 0), uRange=1.0, uPersp=0.0)
        self.moon_map.use(1); self.torch_map.use(2)
        self.fb_main.use(); self.fb_main.clear(0, 0, 0, 0, depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST); ctx.disable(moderngl.CULL_FACE)
        if self.snow_obj is not None:
            s = self.snow_obj
            feet = np.array([c.foot_segment() for c in self.cards if c.foot][:64], np.float32).reshape(-1, 4)
            setu(self.p_ground, uHeight=3, uExt=s.ext, uFoot=feet, uNFoot=len(feet), uSnow=self.snow_col,
                 uPacked=self.packed_col, uGlint=self.glint, uFillK=self.fill_ground, **U)
            s.tex.use(3); s.vao.render(moderngl.TRIANGLES)
        setu(self.p_card, uTex=0, uGlow=4, uAdd=0, **U)
        def draw_cards(cards):
            for c in cards:
                setu(self.p_card, uModel=c.model, uSize=c.size, uBend=c.bend, uCurl=c.curl, uThick=c.thick, uLayers=c.layers,
                     uBack=c.back, uEdge=c.edge, uEmit=c.emit, uTrans=c.trans, uLit=c.lit, uFootAO=c.foot_ao, uFillK=c.fill,
                     uGlowCol=c.glow_col, uGain=c.gain, uHaze=self.haze_col if c.haze is None else c.haze[0],
                     uHazeK=self.haze_k if c.haze is None else c.haze[1])
                c.tex.use(0); (c.glow or self.no_glow).use(4); self.card_vao.render(moderngl.TRIANGLES, instances=c.layers)
        ctx.enable_direct(0x809E)                                   # GL_SAMPLE_ALPHA_TO_COVERAGE
        draw_cards([c for c in self.cards if not c.additive])
        ctx.disable_direct(0x809E)
        setu(self.p_mesh, uFillK=self.fill_mesh, **U)
        for m in self.meshes:
            setu(self.p_mesh, uColor=m.color, uGloss=m.gloss); m.vao.render(moderngl.TRIANGLES)
        add = [c for c in self.cards if c.additive]
        if add:                                                     # light cards: soft, over the scene, no depth write
            ctx.enable(moderngl.BLEND); ctx.blend_func = (moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA); self.fb_main.depth_mask = False
            setu(self.p_card, uAdd=1); draw_cards(add); setu(self.p_card, uAdd=0)
            self.fb_main.depth_mask = True; ctx.disable(moderngl.BLEND)
        ctx.disable(moderngl.DEPTH_TEST)
        # resolve -> DOF
        self.fb_res.use(); self.ms_col.use(0); self.ms_dep.use(1)
        setu(self.p_resolve, uC=0, uD=1, uS=self.msaa); self.q_resolve.render(moderngl.TRIANGLES)
        self.col.build_mipmaps()
        self.fb_dof.use(); self.col.use(0); self.dep.use(1)
        setu(self.p_dof, uCol=0, uDep=1, uFocus=cam.focus, uAperture=cam.aperture * self.scale, uMaxCoc=cam.max_coc * self.scale)
        self.q_dof.render(moderngl.TRIANGLES)
        # mist
        if self.mist_k > 0:
            self.fb_mist.use()
            setu(self.p_mist, uTime=t * self.mist_speed + 0.7, uResolution=self.mist_res)
            self.q_mist.render(moderngl.TRIANGLES)
        # composite + grade
        self.fb_out.use()
        fin = self._finish_textures(f)
        self.dofc.use(0); self.dep.use(1); self.mist.use(2)
        for k, tx in enumerate(fin): tx.use(3 + k)
        setu(self.p_comp, uImg=0, uDep=1, uMist=2, uVig=3, uGrain=4, uPaper=5, uSpeck=6, uInvVP=np.linalg.inv(vp), uCamPos=cam.eye,
             uTorchPos=torch.pos, uTorchDir=tdir, uTorchCol=torch.color * torch.intensity, uTorchTan=math.tan(math.radians(torch.cone)),
             uBeam=self.beam, uBeamNear=self.beam_near, uBeamCore=self.beam_core, uTime=t, uMistK=self.mist_k, uMistDepth=self.mist_depth, uMistTint=np.power(self.mist_tint, 2.2),
             uMistShift=(cam.eye[0] * 0.012, 0.0), uExposure=self.exposure, uFinish=int(self.finish), uSize=(self.PW, self.PH),
             uClipPlane=clip_plane)
        self.q_comp.render(moderngl.TRIANGLES)
        if not read: return None
        b = self.fb_out.read(components=3, alignment=1)
        self.timing = {"render_read_ms": (time.perf_counter() - T0) * 1000}
        return np.frombuffer(b, np.uint8).reshape(self.PH, self.PW, 3)

    # ---------------------------------------------------------------- finish
    def _finish_textures(self, f):
        """grade.py's plates as textures (uploaded once): [vignette, grain, fibre, dust] for frame f."""
        if self._finish_tex is None:
            def up(a):
                tx = self.ctx.texture((self.PW, self.PH), 1, np.ascontiguousarray(a, np.float32).tobytes(), dtype="f4")
                tx.filter = (moderngl.NEAREST, moderngl.NEAREST); return tx
            v, g, p, d = grade.plates(self.PW, self.PH, self.scale)
            self._finish_tex = up(v), [up(a) for a in g], up(p), [up(a) for a in d]
        v, g, p, d = self._finish_tex; i, j = grade.turn_of(f)
        return [v, g[i], p, d[j]]


class Move:
    """A camera move between two presets: start dict and end dict with eye, target, fov and optional focus /
    aperture / max_coc. u(t) = mix of linear and smoothstep by `ease` (0 = constant speed, for transitions)."""
    def __init__(self, a, b, dur, ease=0.5, clamp=True):
        self.a, self.b, self.dur, self.e, self.clamp = a, b, dur, ease, clamp

    def at(self, u):
        lerp = lambda k: None if self.a.get(k) is None else (np.asarray(self.a[k], np.float64) * (1 - u) + np.asarray(self.b.get(k, self.a[k]), np.float64) * u)
        foc = lerp("focus")
        return Camera(lerp("eye"), lerp("target"), fov=float(lerp("fov")), focus=None if foc is None else float(foc),
                      aperture=float(self.a.get("aperture", 8.0)), max_coc=float(self.a.get("max_coc", 14.0)))

    def __call__(self, t):
        x = t / self.dur
        if self.clamp or self.e: x = min(1.0, max(0.0, x))       # ease 0 + clamp False: keeps flying past the ends
        return self.at((1 - self.e) * x + self.e * x * x * (3 - 2 * x))
