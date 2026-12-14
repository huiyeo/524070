// 524070.xyz — Optical Glass & Moss Caustics Cyclic Go Board
// Implements ADR-0001 (Go-native gestures: 拈子 / 落子 / 闲子) and
// ADR-0002 (Optical Glass & Moss Caustics + 14-intersection toroidal cyclic board).

const GRID_STEP = 0.48;
const PERIOD_CELLS = 14;
const PERIOD = PERIOD_CELLS * GRID_STEP; // 6.72 world units (half-period 3.36 > stone fog end 3.25)
const STONE_R = 0.215;
const STONE_H = 0.092;
const SOUND_STORAGE_KEY = "524070-sound";

// Calibrated Preset 1 ("澄澈深庭"): [mossThresh, velvetBoost, causticStr, waterRefractStr]
const SCENE_TUNE = [0.47, 1.15, 0.72, 1.0];

const VERT_SRC = `
attribute vec2 aPos;
void main() {
  gl_Position = vec4(aPos, 0.0, 1.0);
}
`;

const BAKE_SIZE = 512;
const CAUSTIC_BAKE_SIZE = 256;
const BED_H_SCALE = 0.22;

const BAKE_COMMON_GLSL = `
precision highp float;

const float PERIOD = 6.72;
const float BED_H_SCALE = 0.22;

float hash21(vec2 p) {
  p = fract(p * vec2(127.1, 311.7));
  p += dot(p, p + 34.23);
  return fract(p.x * p.y);
}

vec2 hash22(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.xx + p3.yz) * p3.zy);
}

float noise2T(vec2 uv, float freq) {
  vec2 p = uv * freq;
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  vec2 i0 = mod(i, freq);
  vec2 i1 = mod(i + 1.0, freq);
  return mix(
    mix(hash21(i0), hash21(vec2(i1.x, i0.y)), f.x),
    mix(hash21(vec2(i0.x, i1.y)), hash21(i1), f.x),
    f.y
  );
}

float fbm2T(vec2 uv, float freq) {
  return 0.62 * noise2T(uv, freq) + 0.38 * noise2T(uv + vec2(0.17, 0.31), freq * 2.0);
}

float mossPillowDomesT(vec2 uv, float freq) {
  vec2 p = uv * freq;
  vec2 n = floor(p), f = fract(p);
  float md = 8.0;
  for (int j = -1; j <= 1; j++) {
    for (int i = -1; i <= 1; i++) {
      vec2 g = vec2(float(i), float(j));
      vec2 cell = mod(n + g + freq, freq);
      vec2 o = hash22(cell) * 0.78 + 0.11;
      vec2 r = g + o - f;
      float d = dot(r, r);
      if (d < md) md = d;
    }
  }
  return sqrt(max(1.0 - clamp(md * 1.45, 0.0, 1.0), 0.0));
}

float mossMacroT(vec2 uv) {
  vec2 w = vec2(noise2T(uv + vec2(0.31, 0.0), 3.0), noise2T(uv + vec2(0.0, 0.73), 3.0)) - 0.5;
  float base = fbm2T(uv + w * (0.75 / PERIOD), 4.0);
  float edgeClump = (noise2T(uv, 37.0) - 0.5) * 0.095 + (noise2T(uv, 94.0) - 0.5) * 0.04;
  return base + edgeClump;
}
`;

const BAKE_BED_FRAG = BAKE_COMMON_GLSL + `
uniform vec4 uTune;
uniform float uBakeSize;

void main() {
  vec2 uv = gl_FragCoord.xy / uBakeSize;
  float mMacro = mossMacroT(uv);
  float thresh = uTune.x;
  float mask = smoothstep(thresh - 0.012, thresh + 0.032, mMacro);

  vec2 relHome = (uv - 0.5) * PERIOD;
  float flow = fbm2T(uv, 3.0) * 4.2 + length(relHome) * 2.1;
  float ridge = 1.0 - abs(sin(flow * 16.5));
  float sandH = ridge * 0.011;

  float pillow = 0.0;
  float mossH = 0.0;
  if (mask > 0.001) {
    float domeBig = mossPillowDomesT(uv, 19.0);
    float domeMid = mossPillowDomesT(uv + vec2(0.46, 0.46), 43.0);
    float islandRise = smoothstep(thresh, thresh + 0.20, mMacro);
    pillow = domeBig * 0.68 + domeMid * 0.32;
    mossH = (0.025 + islandRise * 0.085 + pillow * 0.085) * mask;
  }

  float h = mix(sandH, mossH, mask);
  vec3 lightDir = normalize(vec3(0.60, 0.84, 0.34));
  float mNear = mossMacroT(uv + lightDir.xz * (0.07 / PERIOD));
  float overhangShadow = smoothstep(thresh - 0.02, thresh + 0.05, mNear) * (1.0 - mask);

  gl_FragColor = vec4(clamp(h / BED_H_SCALE, 0.0, 1.0), mask, pillow, overhangShadow);
}
`;

const BAKE_NORMAL_FRAG = BAKE_COMMON_GLSL + `
uniform sampler2D uBedTex;
uniform vec4 uTune;
uniform float uBakeSize;

void main() {
  vec2 uv = gl_FragCoord.xy / uBakeSize;
  vec4 bed = texture2D(uBedTex, uv);
  float mask = bed.g;
  float pillow = bed.b;
  float relH = clamp((bed.r * BED_H_SCALE) / 0.16, 0.0, 1.0);

  float eps = mix(0.0085, 0.0075, mask);
  float du = eps / PERIOD;
  float hL = texture2D(uBedTex, uv - vec2(du, 0.0)).r * BED_H_SCALE;
  float hR = texture2D(uBedTex, uv + vec2(du, 0.0)).r * BED_H_SCALE;
  float hD = texture2D(uBedTex, uv - vec2(0.0, du)).r * BED_H_SCALE;
  float hU = texture2D(uBedTex, uv + vec2(0.0, du)).r * BED_H_SCALE;
  vec3 n = normalize(vec3(hL - hR, 2.0 * eps, hD - hU));

  if (mask > 0.05) {
    float t1 = noise2T(uv, 320.0) - 0.5;
    float t2 = noise2T(uv, 480.0) - 0.5;
    float t3 = noise2T(uv + vec2(0.11, 0.27), 320.0) - 0.5;
    vec3 pile = vec3(t1 * 0.55 + t2 * 0.38, 0.0, t3 * 0.55 + t2 * 0.38);
    n = normalize(n + pile * (0.72 * mask * uTune.y));
  }

  vec3 lightDir = normalize(vec3(0.60, 0.84, 0.34));
  float creviceAO = smoothstep(0.14, 0.86, pillow) * smoothstep(0.06, 0.62, relH);
  float wrapDiff = clamp((dot(n, lightDir) + 0.32) / 1.32, 0.0, 1.0);
  float velvetFactor = clamp((0.28 + 0.72 * wrapDiff) * creviceAO * uTune.y * 0.5, 0.0, 1.0);

  gl_FragColor = vec4(n * 0.5 + 0.5, velvetFactor);
}
`;

const BAKE_GARDEN_FRAG = BAKE_COMMON_GLSL + `
uniform sampler2D uBedTex;
uniform sampler2D uNormalTex;
uniform vec4 uTune;
uniform float uBakeSize;

void main() {
  vec2 uv = gl_FragCoord.xy / uBakeSize;
  vec4 bed = texture2D(uBedTex, uv);
  vec4 nData = texture2D(uNormalTex, uv);
  float mask = bed.g;
  float pillow = bed.b;
  float overhangShadow = bed.a;
  float relH = clamp((bed.r * BED_H_SCALE) / 0.16, 0.0, 1.0);
  vec3 N = normalize(nData.rgb * 2.0 - 1.0);
  vec3 lightDir = normalize(vec3(0.60, 0.84, 0.34));

  float sandDiff = max(dot(N, lightDir), 0.0);
  float sandSpark = (noise2T(uv, 320.0) - 0.5) * 0.09 + (noise2T(uv, 480.0) - 0.5) * 0.06;
  vec3 sandCol = mix(vec3(0.42, 0.415, 0.395), vec3(0.86, 0.845, 0.81), clamp(0.18 + sandDiff * 0.92, 0.0, 1.0)) + sandSpark;
  sandCol *= (1.0 - overhangShadow * 0.52);

  float tuftA = noise2T(uv, 280.0);
  float tuftB = noise2T(uv, 460.0);
  float fiber = tuftA * 0.58 + tuftB * 0.42;

  float creviceAO = smoothstep(0.14, 0.86, pillow) * smoothstep(0.06, 0.62, relH);
  float mossDiff = max(dot(N, lightDir), 0.0);
  float wrapDiff = clamp((dot(N, lightDir) + 0.32) / 1.32, 0.0, 1.0);

  vec3 mossAbyss = vec3(0.010, 0.026, 0.014);
  vec3 mossDeep  = vec3(0.068, 0.148, 0.075);
  vec3 mossLush  = vec3(0.190, 0.355, 0.112);
  vec3 mossCrown = vec3(0.455, 0.625, 0.210);

  vec3 mossCol = mix(mossAbyss, mossDeep, clamp(creviceAO * 1.18, 0.0, 1.0));
  mossCol = mix(mossCol, mossLush, clamp(wrapDiff * creviceAO * (0.48 + 0.62 * fiber), 0.0, 1.0));
  float fuzzyTips = smoothstep(0.38, 0.86, fiber) * (0.35 + 0.65 * mossDiff) * creviceAO;
  mossCol = mix(mossCol, mossCrown, clamp(fuzzyTips * 0.78 * uTune.y, 0.0, 0.94));

  vec3 col = mix(sandCol, mossCol, mask);
  gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
`;

const BAKE_CAUSTIC_FRAG = `
precision highp float;

uniform float uBakeSize;
const float TAU = 6.2831853;

void main() {
  vec2 uv = gl_FragCoord.xy / uBakeSize;
  vec2 p = uv * TAU * 3.0;
  vec2 w = p;
  w += 0.45 * vec2(sin(w.y * 1.0 + 0.7), cos(w.x * 1.0 - 0.5));
  w += 0.24 * vec2(cos(w.y * 2.0 - 1.1), sin(w.x * 2.0 + 0.9));
  float n1 = clamp(1.0 - abs(sin(w.x) * cos(w.y) + sin(w.x - w.y + 0.6) * 0.48), 0.0, 1.0);
  float n1sq = n1 * n1;
  float net1 = n1sq * n1 * sqrt(n1);

  vec2 p2 = uv * TAU * 4.0 + vec2(1.7, -2.3);
  vec2 w2 = p2 + 0.40 * vec2(sin(p2.y - 0.8), cos(p2.x + 1.2));
  float n2 = clamp(1.0 - abs(sin(w2.x) * cos(w2.y) + cos(w2.x + w2.y - 0.4) * 0.45), 0.0, 1.0);
  float n2sq = n2 * n2;
  float net2 = n2sq * n2 * sqrt(n2);

  gl_FragColor = vec4(net1, net2, 0.0, 1.0);
}
`;

const FRAG_SRC = `
precision highp float;

uniform vec2 uRes;
uniform vec3 uCamPos;
uniform vec3 uCamRight;
uniform vec3 uCamUp;
uniform vec3 uCamFwd;
uniform float uFovTan;
uniform float uTime;
uniform float uReduced;
uniform vec2 uFocus;
uniform vec3 uCursor;       // xy = world xz, z = 1 if active
uniform float uAnySelected;
uniform vec4 uTune;         // x=mossThresh, y=velvetBoost, z=causticStr, w=waterStr
uniform sampler2D uBedTex;
uniform sampler2D uNormalTex;
uniform sampler2D uGardenTex;
uniform sampler2D uCausticTex;

uniform vec4 uStones[6];      // xyz = center, w = 1 white / 0 black
uniform vec4 uStoneState[6];  // x = lift, y = hl, z = tilt, w = sel
uniform vec4 uIdle[3];        // xyz = center, w = signed opacity (>0 white, <0 black)
uniform vec4 uRipples[4];     // xy = xz, z = age seconds (<0 off), w = strength

const float GRID_STEP = 0.48;
const float PERIOD = 6.72;
const float STONE_R = 0.215;
const float STONE_H = 0.092;
const float BED_Y = -0.34;
const float BED_H_SCALE = 0.22;

// Unified surface wave gradient + traveling circular waves from put-down & idle stones
vec3 evalWaveSurface(vec2 p, float t) {
  vec2 grad = vec2(0.0);
  float ripEnergy = 0.0;

  vec2 k1 = vec2(2.6, 1.1);  float ph1 = dot(k1, p) - t * 0.95; grad += k1 * cos(ph1) * 0.011;
  vec2 k2 = vec2(-1.8, 2.5); float ph2 = dot(k2, p) - t * 1.18; grad += k2 * cos(ph2) * 0.009;
  vec2 k3 = vec2(0.9, -3.4); float ph3 = dot(k3, p) - t * 1.42; grad += k3 * cos(ph3) * 0.006;

  if (uReduced < 0.5) {
    for (int i = 0; i < 4; i++) {
      float age = uRipples[i].z;
      if (age >= 0.0 && age < 2.2) {
        vec2 d = p - uRipples[i].xy;
        float tN = age * (1.0 / 2.2);
        float stN = sqrt(max(tN, 0.0001));
        float front = 0.14 + stN * sqrt(stN) * 2.15;
        float r2 = dot(d, d);
        float maxR = front + 0.75;
        if (r2 > maxR * maxR) continue;
        float r = sqrt(r2);
        float dr = r - front;
        if (abs(dr) > 0.75) continue;
        float df = dr / (0.20 + tN * 0.16);
        float oneMinus = 1.0 - tN;
        float env = exp(-df * df) * oneMinus * oneMinus * uRipples[i].w;
        if (env > 0.003) {
          float kw = 24.0;
          float ang = dr * kw;
          float slope = cos(ang) * env * 0.42;
          grad += (d / max(r, 0.001)) * slope;
          ripEnergy += max(-sin(ang), 0.0) * env;
        }
      }
    }
  }
  return vec3(grad.x, grad.y, ripEnergy);
}

// Connected curved optical water-caustic interference web via dual-layer periodic texture
vec2 fluidCausticNets(vec2 p, float t) {
  vec2 uv1 = p * 0.135 + vec2(t * 0.018, -t * 0.014);
  mat2 rot = mat2(0.766, -0.643, 0.643, 0.766);
  vec2 uv2 = (rot * p) * 0.125 + vec2(-t * 0.015, t * 0.021) + vec2(0.37, 0.21);
  float net1 = texture2D(uCausticTex, uv1).r;
  float net2 = texture2D(uCausticTex, uv2).g;
  return vec2(net1, net2);
}

vec3 evalCausticsRGB(vec2 pBed, vec3 lightDir, float t, vec3 w) {
  vec2 pSurf = pBed + lightDir.xz * (0.34 / max(lightDir.y, 0.3));
  vec2 pWarp = pSurf - w.xy * 0.28 * uTune.w;

  vec2 nets = fluidCausticNets(pWarp, t);
  float crossNet = nets.x * nets.y * 0.55;
  float cR = clamp(nets.x * 0.68 + nets.y * 0.52 + crossNet, 0.0, 1.25);
  float cG = clamp(nets.x * 0.62 + nets.y * 0.58 + crossNet, 0.0, 1.25);
  float cB = clamp(nets.x * 0.56 + nets.y * 0.64 + crossNet, 0.0, 1.25);

  vec3 warm = vec3(1.0, 0.965, 0.898);
  vec3 cyan = vec3(0.68, 0.88, 0.85);
  vec3 col = vec3(cR, cG, cB) * mix(cyan, warm, clamp(cG * 1.15, 0.0, 1.0));
  col += warm * w.z * (0.75 + 0.55 * cG) * 1.25;
  return col;
}

vec3 traceBed3D(vec3 pGlass, vec3 refrRd) {
  float tStart = (-0.15 - pGlass.y) / refrRd.y;
  float tEnd   = (BED_Y - 0.02 - pGlass.y) / refrRd.y;
  float dt = (tEnd - tStart) * 0.5;
  float t = tStart;
  float prevDiff = 1.0;

  for (int i = 0; i < 3; i++) {
    vec3 p = pGlass + refrRd * t;
    float surfY = BED_Y + texture2D(uBedTex, p.xz * (1.0 / PERIOD) + 0.5).r * BED_H_SCALE;
    float diff = p.y - surfY;
    if (diff <= 0.0) {
      float frac = prevDiff / max(prevDiff - diff, 0.0001);
      t = (t - dt) + dt * clamp(frac, 0.0, 1.0);
      return pGlass + refrRd * t;
    }
    prevDiff = diff;
    t += dt;
  }
  return pGlass + refrRd * tEnd;
}

vec3 shadeGarden3D(vec3 pBed, vec3 rd, vec3 lightDir, float tAnim, vec3 wSurf) {
  vec2 uv = pBed.xz * (1.0 / PERIOD) + 0.5;
  vec4 bedData = texture2D(uBedTex, uv);
  vec3 col = texture2D(uGardenTex, uv).rgb;
  float bedY = BED_Y + bedData.r * BED_H_SCALE;
  float mask = bedData.g;

  if (mask > 0.01) {
    vec4 nData = texture2D(uNormalTex, uv);
    vec3 N = normalize(nData.rgb * 2.0 - 1.0);
    float ndv = max(dot(N, -rd), 0.0);
    float invNdv = max(1.0 - ndv, 0.0);
    float velvetSheen = invNdv * invNdv * (nData.a * 2.0);
    vec3 mossCrown = vec3(0.455, 0.625, 0.210);
    col = mix(col, mossCrown, clamp(velvetSheen * 0.68, 0.0, 0.94) * mask);
  }

  // Connected luminous optical caustics
  vec3 caust = evalCausticsRGB(pBed.xz, lightDir, tAnim, wSurf);
  float cMask = mix(0.42, 0.24, mask) * uTune.z;
  col = col * (1.0 - 0.16 * uTune.z * (1.0 - mask)) + caust * cMask;
  vec3 bed = vec3(bedY, mask, bedData.b);

  // Stone cast shadows & translucent white-stone lens caustics (faded strictly before half-period wrap)
  vec3 warmCaust = vec3(1.0, 0.965, 0.898);
  vec2 lightProjScale = lightDir.xz * (0.68 / max(lightDir.y, 0.3));
  for (int i = 0; i < 6; i++) {
    vec3 sc = uStones[i].xyz;
    float lift = uStoneState[i].x;
    float dropH = sc.y - bed.x;
    vec2 dp = pBed.xz - (sc.xz - lightProjScale * dropH);
    float shRad = STONE_R * (1.28 + lift * 1.15);
    float d2 = dot(dp, dp);
    if (d2 >= shRad * shRad) continue;
    float stoneVis = 1.0 - smoothstep(1.75, 3.00, length(sc.xz - uFocus));
    if (stoneVis <= 0.001) continue;
    float d = sqrt(d2);
    float sh = smoothstep(shRad, shRad * 0.14, d) * stoneVis;

    if (uStones[i].w > 0.5) {
      float core = smoothstep(STONE_R * 0.78, 0.0, d) * stoneVis;
      col = mix(col, col * 0.58, sh * 0.55);
      if (core > 0.002) {
        vec2 sn = fluidCausticNets(pBed.xz * 1.4 + sc.xz, tAnim * 1.2);
        float shimmer = 0.75 + 0.45 * clamp(sn.x * 0.62 + sn.y * 0.58 + sn.x * sn.y * 0.55, 0.0, 1.25);
        col += warmCaust * core * shimmer * clamp(0.62 - lift * 0.32, 0.18, 0.68) * uTune.z;
      }
    } else {
      col = mix(col, col * 0.28, sh * clamp(0.80 - lift * 0.48, 0.16, 0.80));
    }
  }

  for (int i = 0; i < 3; i++) {
    float op = abs(uIdle[i].w);
    if (op > 0.02) {
      vec3 sc = uIdle[i].xyz;
      float dropH = sc.y - bed.x;
      vec2 dp = pBed.xz - (sc.xz - lightProjScale * dropH);
      float shRad = STONE_R * 1.25;
      float d2 = dot(dp, dp);
      if (d2 >= shRad * shRad) continue;
      float d = sqrt(d2);
      float sh = smoothstep(shRad, STONE_R * 0.18, d) * op;
      if (uIdle[i].w > 0.0) {
        col = mix(col, col * 0.65, sh * 0.48);
        col += warmCaust * smoothstep(STONE_R * 0.72, 0.0, d) * op * 0.45 * uTune.z;
      } else {
        col = mix(col, col * 0.32, sh * 0.72);
      }
    }
  }

  return col;
}

struct StoneHit { float t; vec3 n; float aa; };

StoneHit hitEllipsoid(vec3 ro, vec3 rd, vec3 center, float tilt) {
  StoneHit sh; sh.t = -1.0; sh.n = vec3(0.0, 1.0, 0.0); sh.aa = 0.0;
  vec3 lro = ro - center;
  vec3 lrd = rd;
  bool tilted = abs(tilt) > 0.001;
  float ct = 1.0, st = 0.0;
  if (tilted) {
    ct = cos(tilt);
    st = sin(tilt);
    lro = vec3(ct * lro.x + st * lro.y, -st * lro.x + ct * lro.y, lro.z);
    lrd = vec3(ct * lrd.x + st * lrd.y, -st * lrd.x + ct * lrd.y, lrd.z);
  }
  const vec3 invS = vec3(1.0 / STONE_R, 1.0 / STONE_H, 1.0 / STONE_R);
  vec3 oc = lro * invS, dr = lrd * invS;
  float a = dot(dr, dr), b = dot(oc, dr), c = dot(oc, oc) - 1.0;
  float disc = b * b - a * c;
  if (disc < 0.0) return sh;
  float t = (-b - sqrt(disc)) / a;
  if (t <= 0.001) return sh;
  vec3 lp = lro + lrd * t;
  vec3 ln = normalize(lp * invS * invS);
  sh.t = t;
  sh.n = tilted ? normalize(vec3(ct * ln.x - st * ln.y, st * ln.x + ct * ln.y, ln.z)) : ln;
  sh.aa = smoothstep(0.0, 0.085, disc / max(a, 0.001));
  return sh;
}

void main() {
  vec2 ndc = (gl_FragCoord.xy / uRes) * 2.0 - 1.0;
  float aspect = uRes.x / uRes.y;
  vec3 rd = normalize(uCamFwd + uCamRight * (ndc.x * aspect * uFovTan) + uCamUp * (ndc.y * uFovTan));
  vec3 ro = uCamPos;

  vec3 bgCol     = vec3(0.051, 0.059, 0.055);
  vec3 cyanGlass = vec3(0.659, 0.847, 0.816);
  vec3 warmCaust = vec3(1.0, 0.965, 0.898);
  vec3 lightDir  = normalize(vec3(0.60, 0.84, 0.34));
  float tAnim    = uReduced > 0.5 ? 0.0 : uTime;

  vec3 col = bgCol;
  float tGlass = 1e6;

  if (rd.y < -0.001) {
    tGlass = -ro.y / rd.y;
    vec3 pGlass = ro + rd * tGlass;
    float dFocus = length(pGlass.xz - uFocus);
    float horizon = 1.0 - smoothstep(4.5, 11.4, tGlass);
    float vis = (1.0 - smoothstep(1.9, 3.85, dFocus)) * horizon;
    float curGlow = uCursor.z > 0.5 ? smoothstep(1.3, 0.0, length(pGlass.xz - uCursor.xy)) : 0.0;
    vis = max(vis, curGlow * 0.50 * horizon);

    if (vis > 0.002) {
      vec3 wSurf = evalWaveSurface(pGlass.xz, tAnim);
      vec3 nWater = normalize(vec3(-wSurf.x * 0.42 * uTune.w, 1.0, -wSurf.y * 0.42 * uTune.w));
      vec3 refrRd = normalize(rd + vec3(wSurf.x, -0.14, wSurf.y) * (0.24 * uTune.w));
      vec3 pBed = traceBed3D(pGlass, refrRd);

      vec3 garden = shadeGarden3D(pBed, rd, lightDir, tAnim, wSurf);

      float fresBase = max(1.0 - max(dot(nWater, -rd), 0.0), 0.0);
      float fres2 = fresBase * fresBase;
      float fres = fres2 * fres2;
      float ndh = dot(nWater, normalize(lightDir - rd));
      float wSpec = ndh > 0.85 ? pow(max(ndh, 0.0001), 110.0) : 0.0;
      vec3 glassCol = mix(garden * 0.94, cyanGlass * 0.30, 0.07 + fres * 0.28);
      glassCol += warmCaust * (wSpec * 0.38 + wSurf.z * 0.14) * uTune.w;

      // Laser-etched optical glass grid + bottom-face cyan ghost reflection
      float lineW = 0.0028 + tGlass * 0.00072;
      vec2 pBottom = pGlass.xz + refrRd.xz * (0.048 / max(-refrRd.y, 0.25));
      vec2 gb = abs(fract(pBottom / GRID_STEP + 0.5) - 0.5) * GRID_STEP;
      float gridGhost = 1.0 - smoothstep(lineW * 0.6, lineW * 2.1, min(gb.x, gb.y));
      glassCol = mix(glassCol, cyanGlass, gridGhost * 0.20);

      vec2 g = abs(fract(pGlass.xz / GRID_STEP + 0.5) - 0.5) * GRID_STEP;
      float grid = 1.0 - smoothstep(lineW * 0.45, lineW * 1.45, min(g.x, g.y));
      vec3 lineCol = mix(vec3(0.88, 0.96, 0.95), warmCaust, curGlow * 0.45);
      glassCol = mix(glassCol, lineCol, grid * (0.46 + curGlow * 0.36));

      // Periodic Tianyuan & star points
      vec2 relHome = mod(pGlass.xz + PERIOD * 0.5, PERIOD) - PERIOD * 0.5;
      float star = max(1.0 - smoothstep(0.024, 0.036, length(relHome)),
                       1.0 - smoothstep(0.020, 0.032, length(abs(relHome) - vec2(2.0 * GRID_STEP))));
      glassCol = mix(glassCol, warmCaust, star * 0.85);
      float tyRing = 1.0 - smoothstep(0.005, 0.013, abs(length(relHome) - 0.105));
      glassCol = mix(glassCol, cyanGlass, tyRing * 0.68);

      if (uCursor.z > 0.5) {
        vec2 snap = floor(uCursor.xy / GRID_STEP + 0.5) * GRID_STEP;
        vec2 ds = pGlass.xz - snap;
        float ch = max((1.0 - smoothstep(0.004, 0.010, abs(ds.y))) * step(abs(ds.x), 0.11),
                       (1.0 - smoothstep(0.004, 0.010, abs(ds.x))) * step(abs(ds.y), 0.11));
        glassCol = mix(glassCol, warmCaust, ch * 0.65);
      }

      for (int i = 0; i < 6; i++) {
        float hl = uStoneState[i].y, sel = uStoneState[i].w;
        if (hl > 0.01) {
          vec2 dO = pGlass.xz - uStones[i].xz;
          float ring = 1.0 - smoothstep(0.006, 0.018, abs(length(dO) - mix(STONE_R + 0.048, 0.135, sel)));
          glassCol = mix(glassCol, warmCaust, ring * hl * 0.88);
        }
      }

      glassCol = mix(glassCol, mix(glassCol, bgCol, 0.40), uAnySelected);
      col = mix(bgCol, glassCol, vis);
    }
  } else {
    float glow = smoothstep(0.32, -0.05, rd.y) * 0.048;
    col = bgCol + cyanGlass * glow * 0.42;
  }

  // Translucent optical white glass vs smoked obsidian stones
  if (rd.y < 0.02) {
    float bestT = tGlass;
    vec3 bestCol = col;
    float bestAA = 0.0;

    for (int i = 0; i < 6; i++) {
      StoneHit sh = hitEllipsoid(ro, rd, uStones[i].xyz, uStoneState[i].z);
      if (sh.t > 0.0 && sh.t < bestT) {
        bestT = sh.t;
        vec3 p = ro + rd * sh.t;
        vec3 n = sh.n;
        float diff = max(dot(n, lightDir), 0.0);
        float rim = pow(max(1.0 - max(dot(n, -rd), 0.0), 0.0001), 2.6);
        float spec = pow(max(dot(n, normalize(lightDir - rd)), 0.0001), 96.0);
        float hl = uStoneState[i].y, sel = uStoneState[i].w;
        vec3 sCol;
        if (uStones[i].w > 0.5) {
          vec3 belly = vec3(0.46, 0.56, 0.55);
          vec3 crown = vec3(0.84, 0.88, 0.86);
          float sss = pow(max(dot(-lightDir, rd) * 0.5 + 0.5, 0.0001), 2.0) * 0.10;
          sCol = mix(belly, crown, clamp(0.18 + diff * 0.82, 0.0, 1.0)) + warmCaust * sss;
          sCol += cyanGlass * rim * 0.34 + vec3(1.0) * spec * 0.92;
          sCol = mix(sCol, warmCaust, rim * hl * 0.38);
        } else {
          sCol = mix(vec3(0.022, 0.036, 0.034), vec3(0.14, 0.21, 0.195), diff * 0.48 + rim * 0.55);
          sCol += cyanGlass * spec * 0.92;
          sCol = mix(sCol, warmCaust, rim * hl * 0.62);
        }
        if (uAnySelected > 0.01) sCol = mix(bgCol, sCol, mix(1.0, mix(0.44, 1.04, sel), uAnySelected));
        float visS = 1.0 - smoothstep(1.75, 3.05, length(p.xz - uFocus));
        bestCol = mix(bgCol, sCol, visS);
        bestAA = sh.aa;
      }
    }

    for (int i = 0; i < 3; i++) {
      float op = abs(uIdle[i].w);
      if (op > 0.02) {
        StoneHit sh = hitEllipsoid(ro, rd, uIdle[i].xyz, 0.0);
        if (sh.t > 0.0 && sh.t < bestT) {
          bestT = sh.t;
          vec3 n = sh.n;
          float diff = max(dot(n, lightDir), 0.0);
          float rim = pow(max(1.0 - max(dot(n, -rd), 0.0), 0.0001), 2.6);
          float spec = pow(max(dot(n, normalize(lightDir - rd)), 0.0001), 88.0);
          vec3 sCol = uIdle[i].w > 0.0
            ? mix(vec3(0.46, 0.56, 0.55), vec3(0.84, 0.88, 0.86), 0.18 + diff * 0.82) + cyanGlass * rim * 0.30 + vec3(1.0) * spec * 0.85
            : mix(vec3(0.024, 0.038, 0.036), vec3(0.15, 0.22, 0.20), diff * 0.48 + rim * 0.50) + cyanGlass * spec * 0.85;
          float visS = 1.0 - smoothstep(1.75, 3.05, length((ro + rd * sh.t).xz - uFocus));
          bestCol = mix(bgCol, sCol, visS);
          bestAA = sh.aa * op;
        }
      }
    }

    col = mix(col, bestCol, bestAA);
  }
  gl_FragColor = vec4(col, 1.0);
}
`;

function norm3(v) {
  const l = Math.hypot(v[0], v[1], v[2]) || 1;
  return [v[0] / l, v[1] / l, v[2] / l];
}

function cross3(a, b) {
  return [
    a[1] * b[2] - a[2] * b[1],
    a[2] * b[0] - a[0] * b[2],
    a[0] * b[1] - a[1] * b[0],
  ];
}

function dot3(a, b) {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

function sub3(a, b) {
  return [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
}

function wrapCoord(base, ref) {
  return base + Math.round((ref - base) / PERIOD) * PERIOD;
}

function modPos(n, m) {
  return ((n % m) + m) % m;
}

function createGlassAudio() {
  let ctx = null;
  let enabled = false;

  try {
    enabled = window.localStorage.getItem(SOUND_STORAGE_KEY) === "on";
  } catch {
    enabled = false;
  }

  function ensureCtx() {
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) ctx = new AC();
    }
    if (ctx && ctx.state === "suspended") ctx.resume().catch(() => {});
  }

  return {
    isEnabled: () => enabled,
    toggle() {
      enabled = !enabled;
      try {
        window.localStorage.setItem(SOUND_STORAGE_KEY, enabled ? "on" : "off");
      } catch {
        // Ignore storage errors in private browsing
      }
      if (enabled) this.playPutDown(true);
      return enabled;
    },
    playPutDown(isIdle = false) {
      if (!enabled) return;
      ensureCtx();
      if (!ctx) return;
      const now = ctx.currentTime;
      const bufLen = Math.floor(ctx.sampleRate * 0.036);
      const buf = ctx.createBuffer(1, bufLen, ctx.sampleRate);
      const ch = buf.getChannelData(0);
      for (let i = 0; i < bufLen; i++) {
        ch[i] = (Math.random() * 2 - 1) * Math.exp(-i / (bufLen * 0.14));
      }
      const noise = ctx.createBufferSource();
      noise.buffer = buf;
      const filter = ctx.createBiquadFilter();
      filter.type = "bandpass";
      filter.frequency.value = isIdle ? 2900 : 2500;
      filter.Q.value = 6.0;
      const ng = ctx.createGain();
      ng.gain.setValueAtTime(isIdle ? 0.24 : 0.36, now);
      ng.gain.exponentialRampToValueAtTime(0.001, now + 0.038);
      noise.connect(filter).connect(ng).connect(ctx.destination);
      noise.start(now);

      const osc = ctx.createOscillator();
      osc.type = "sine";
      osc.frequency.setValueAtTime(isIdle ? 1620 : 1420, now);
      osc.frequency.exponentialRampToValueAtTime(1280, now + 0.15);
      const og = ctx.createGain();
      og.gain.setValueAtTime(isIdle ? 0.12 : 0.20, now);
      og.gain.exponentialRampToValueAtTime(0.001, now + 0.16);
      osc.connect(og).connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.17);
    },
    playPickUp() {
      if (!enabled) return;
      ensureCtx();
      if (!ctx) return;
      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      osc.type = "sine";
      osc.frequency.setValueAtTime(620, now);
      osc.frequency.exponentialRampToValueAtTime(920, now + 0.045);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.065, now);
      g.gain.exponentialRampToValueAtTime(0.001, now + 0.05);
      osc.connect(g).connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.055);
    },
  };
}

function fallbackToPlain() {
  document.documentElement.classList.remove("board-live");
}

function initGoBoard() {
  const dataEl = document.getElementById("board-data");
  const canvas = document.getElementById("c");
  const hud = document.getElementById("hud");
  if (!dataEl || !canvas || !hud) {
    fallbackToPlain();
    return;
  }

  let data;
  try {
    data = JSON.parse(dataEl.textContent);
  } catch (err) {
    console.error("Invalid board data:", err);
    fallbackToPlain();
    return;
  }

  const gl = canvas.getContext("webgl", {
    antialias: false,
    alpha: false,
    powerPreference: "high-performance",
  });
  if (!gl) {
    fallbackToPlain();
    return;
  }

  const compile = (type, src) => {
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
      console.error(gl.getShaderInfoLog(s));
      return null;
    }
    return s;
  };

  const linkProg = (fragSrc) => {
    const fs = compile(gl.FRAGMENT_SHADER, fragSrc);
    if (!fs) return null;
    const p = gl.createProgram();
    gl.attachShader(p, vs);
    gl.attachShader(p, fs);
    gl.linkProgram(p);
    gl.deleteShader(fs);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      console.error(gl.getProgramInfoLog(p));
      gl.deleteProgram(p);
      return null;
    }
    return p;
  };

  const vs = compile(gl.VERTEX_SHADER, VERT_SRC);
  if (!vs) {
    fallbackToPlain();
    return;
  }

  const prog = linkProg(FRAG_SRC);
  if (!prog) {
    fallbackToPlain();
    return;
  }

  const quadBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, quadBuf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);

  const createBakeTex = (size, useMipmap) => {
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, size, size, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(
      gl.TEXTURE_2D,
      gl.TEXTURE_MIN_FILTER,
      useMipmap ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR
    );
    return tex;
  };

  const bedTex = createBakeTex(BAKE_SIZE, false);
  const normalTex = createBakeTex(BAKE_SIZE, false);
  const gardenTex = createBakeTex(BAKE_SIZE, true);
  const causticTex = createBakeTex(CAUSTIC_BAKE_SIZE, false);

  const bakeBedProg = linkProg(BAKE_BED_FRAG);
  const bakeNormProg = linkProg(BAKE_NORMAL_FRAG);
  const bakeGardenProg = linkProg(BAKE_GARDEN_FRAG);
  const bakeCausticProg = linkProg(BAKE_CAUSTIC_FRAG);
  if (!bakeBedProg || !bakeNormProg || !bakeGardenProg || !bakeCausticProg) {
    fallbackToPlain();
    return;
  }

  const fbo = gl.createFramebuffer();
  const runBakePass = (passProg, targetTex, size, bindInputs) => {
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, targetTex, 0);
    gl.viewport(0, 0, size, size);
    gl.useProgram(passProg);
    const loc = gl.getAttribLocation(passProg, "aPos");
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const uTuneLoc = gl.getUniformLocation(passProg, "uTune");
    if (uTuneLoc) gl.uniform4f(uTuneLoc, SCENE_TUNE[0], SCENE_TUNE[1], SCENE_TUNE[2], SCENE_TUNE[3]);
    gl.uniform1f(gl.getUniformLocation(passProg, "uBakeSize"), size);
    if (bindInputs) bindInputs(passProg);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  };

  runBakePass(bakeBedProg, bedTex, BAKE_SIZE, null);
  runBakePass(bakeNormProg, normalTex, BAKE_SIZE, (p) => {
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, bedTex);
    gl.uniform1i(gl.getUniformLocation(p, "uBedTex"), 0);
  });
  runBakePass(bakeGardenProg, gardenTex, BAKE_SIZE, (p) => {
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, bedTex);
    gl.uniform1i(gl.getUniformLocation(p, "uBedTex"), 0);
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, normalTex);
    gl.uniform1i(gl.getUniformLocation(p, "uNormalTex"), 1);
  });
  runBakePass(bakeCausticProg, causticTex, CAUSTIC_BAKE_SIZE, null);

  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.deleteFramebuffer(fbo);
  gl.deleteProgram(bakeBedProg);
  gl.deleteProgram(bakeNormProg);
  gl.deleteProgram(bakeGardenProg);
  gl.deleteProgram(bakeCausticProg);
  gl.deleteShader(vs);

  gl.bindTexture(gl.TEXTURE_2D, gardenTex);
  gl.generateMipmap(gl.TEXTURE_2D);

  gl.useProgram(prog);
  const aPos = gl.getAttribLocation(prog, "aPos");
  gl.enableVertexAttribArray(aPos);
  gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, bedTex);
  gl.activeTexture(gl.TEXTURE1);
  gl.bindTexture(gl.TEXTURE_2D, normalTex);
  gl.activeTexture(gl.TEXTURE2);
  gl.bindTexture(gl.TEXTURE_2D, gardenTex);
  gl.activeTexture(gl.TEXTURE3);
  gl.bindTexture(gl.TEXTURE_2D, causticTex);

  const U = {};
  [
    "uRes", "uCamPos", "uCamRight", "uCamUp", "uCamFwd", "uFovTan",
    "uTime", "uReduced", "uFocus", "uCursor", "uAnySelected", "uTune",
    "uBedTex", "uNormalTex", "uGardenTex", "uCausticTex",
    "uStones[0]", "uStoneState[0]", "uIdle[0]", "uRipples[0]",
  ].forEach((k) => {
    U[k.replace("[0]", "")] = gl.getUniformLocation(prog, k);
  });
  gl.uniform1i(U.uBedTex, 0);
  gl.uniform1i(U.uNormalTex, 1);
  gl.uniform1i(U.uGardenTex, 2);
  gl.uniform1i(U.uCausticTex, 3);
  gl.uniform4f(U.uTune, SCENE_TUNE[0], SCENE_TUNE[1], SCENE_TUNE[2], SCENE_TUNE[3]);

  const hudCtx = hud.getContext("2d");
  const panel = document.getElementById("panel");
  const panelSeal = document.getElementById("panel-seal");
  const panelCoord = document.getElementById("panel-coord");
  const panelStatus = document.getElementById("panel-status");
  const panelTitle = document.getElementById("panel-title");
  const panelBody = document.getElementById("panel-body");
  const panelTags = document.getElementById("panel-tags");
  const panelList = document.getElementById("panel-list");
  const panelBack = document.getElementById("panel-back");
  const readerEl = document.getElementById("article-reader");
  const articleDate = document.getElementById("article-date");
  const articleTitle = document.getElementById("article-title");
  const articleBody = document.getElementById("article-body");
  const articleBack = document.getElementById("article-back");
  const hintBar = document.getElementById("hint-bar");
  const brandBtn = document.getElementById("brand-reset");
  const soundBtn = document.getElementById("sound-toggle");
  const plainBtn = document.getElementById("plain-toggle");
  const srStatus = document.getElementById("sr-status");

  const audio = createGlassAudio();
  const stones = data.stones.map((s) => ({
    ...s,
    baseX: s.grid[0] * GRID_STEP,
    baseZ: s.grid[1] * GRID_STEP,
    wx: s.grid[0] * GRID_STEP,
    wz: s.grid[1] * GRID_STEP,
    isWhite: s.color === "white" ? 1.0 : 0.0,
    lift: 0.0,
    hl: 0.0,
    tilt: 0.0,
    sel: 0.0,
  }));

  const idleStones = [];
  let nextIdleWhite = false;
  const ripples = [];
  let lastTriggerEl = null;

  const rmQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

  const state = {
    yaw: 0.58,
    pitch: 0.45,
    dist: 5.2,
    fovTan: Math.tan((39 * Math.PI) / 180 / 2),
    panX: 0,
    panZ: 0,
    targetPanX: 0,
    targetPanZ: 0,
    parallaxX: 0,
    parallaxY: 0,
    targetParX: 0,
    targetParY: 0,
    cursorWorld: [0, 0, 0],
    anySelected: 0,
    hovered: -1,
    selected: -1,
    readingSlug: null,
    dragging: false,
    moved: false,
    hasEverDragged: false,
    dragStartPan: [0, 0],
    pointerDownPos: [0, 0],
    width: 1,
    height: 1,
    dpr: 1,
    renderScale: 1.0,
    camPos: [0, 0, 0],
    camRight: [1, 0, 0],
    camUp: [0, 1, 0],
    camFwd: [0, 0, -1],
    reducedMotion: rmQuery.matches,
    keysDown: new Set(),
    nowSec: 0,
    rafId: 0,
  };

  function syncSoundButton() {
    if (!soundBtn) return;
    const on = audio.isEnabled();
    soundBtn.setAttribute("aria-pressed", String(on));
    soundBtn.textContent = on ? data.ui.soundOn : data.ui.soundOff;
  }

  function syncPlainButton() {
    if (!plainBtn) return;
    const isPlain = !document.documentElement.classList.contains("board-live");
    plainBtn.setAttribute("aria-pressed", String(isPlain));
  }

  function getVisualFocus() {
    const fwdXZ = norm3([state.camFwd[0], 0, state.camFwd[2]]);
    return [state.panX + fwdXZ[0] * 0.45, state.panZ + fwdXZ[2] * 0.45];
  }

  function updateWrappedStones() {
    const [fx, fz] = getVisualFocus();
    for (let i = 0; i < stones.length; i++) {
      if (i === state.selected) continue;
      stones[i].wx = wrapCoord(stones[i].baseX, fx);
      stones[i].wz = wrapCoord(stones[i].baseZ, fz);
    }
  }

  function computeCamera() {
    const cy = Math.cos(state.yaw);
    const sy = Math.sin(state.yaw);
    const cp = Math.cos(state.pitch);
    const sp = Math.sin(state.pitch);
    const baseOffset = [sy * cp * state.dist, sp * state.dist, cy * cp * state.dist];
    const baseFwd = norm3([-baseOffset[0], -baseOffset[1], -baseOffset[2]]);
    const right = norm3(cross3(baseFwd, [0, 1, 0]));
    const up = cross3(right, baseFwd);

    const parScale = state.reducedMotion ? 0 : 0.16;
    const px = state.parallaxX * parScale;
    const py = state.parallaxY * parScale;

    const target = [state.panX, 0, state.panZ];
    state.camPos = [
      target[0] + baseOffset[0] + right[0] * px + up[0] * py,
      target[1] + baseOffset[1] + right[1] * px + up[1] * py,
      target[2] + baseOffset[2] + right[2] * px + up[2] * py,
    ];
    state.camFwd = norm3([
      target[0] - state.camPos[0],
      target[1] - state.camPos[1],
      target[2] - state.camPos[2],
    ]);
    state.camRight = norm3(cross3(state.camFwd, [0, 1, 0]));
    state.camUp = cross3(state.camRight, state.camFwd);
  }

  function screenToRay(clientX, clientY) {
    const ndcX = (clientX / state.width) * 2 - 1;
    const ndcY = 1 - (clientY / state.height) * 2;
    const aspect = state.width / state.height;
    const sx = ndcX * aspect * state.fovTan;
    const sy = ndcY * state.fovTan;
    return {
      ro: state.camPos,
      rd: norm3([
        state.camFwd[0] + state.camRight[0] * sx + state.camUp[0] * sy,
        state.camFwd[1] + state.camRight[1] * sx + state.camUp[1] * sy,
        state.camFwd[2] + state.camRight[2] * sx + state.camUp[2] * sy,
      ]),
    };
  }

  function rayToBoardPlane(clientX, clientY) {
    const { ro, rd } = screenToRay(clientX, clientY);
    if (rd[1] >= -0.02) return null;
    const t = -ro[1] / rd[1];
    if (t <= 0 || t > 30) return null;
    return [ro[0] + rd[0] * t, ro[2] + rd[2] * t];
  }

  function pickStone(clientX, clientY) {
    const { ro, rd } = screenToRay(clientX, clientY);
    let best = -1;
    let bestT = Infinity;
    for (let i = 0; i < stones.length; i++) {
      const s = stones[i];
      const c = [s.wx, STONE_H + s.lift, s.wz];
      const oc = sub3(ro, c);
      const b = dot3(oc, rd);
      const r = STONE_R * 1.32;
      const disc = b * b - (dot3(oc, oc) - r * r);
      if (disc >= 0) {
        const t = -b - Math.sqrt(disc);
        if (t > 0 && t < bestT) {
          bestT = t;
          best = i;
        }
      }
    }
    return best;
  }

  function projectWorld(pt) {
    const rel = sub3(pt, state.camPos);
    const z = dot3(rel, state.camFwd);
    if (z <= 0.1) return null;
    const x = dot3(rel, state.camRight);
    const y = dot3(rel, state.camUp);
    const aspect = state.width / state.height;
    return {
      x: ((x / (z * state.fovTan * aspect)) * 0.5 + 0.5) * state.width,
      y: (0.5 - (y / (z * state.fovTan)) * 0.5) * state.height,
    };
  }

  function addRipple(x, z, strength = 1.0) {
    ripples.push({ x, z, bornAt: state.nowSec, strength });
    if (ripples.length > 4) ripples.shift();
  }

  function dropIdleStoneAt(wx, wz) {
    const gx = Math.round(wx / GRID_STEP);
    const gz = Math.round(wz / GRID_STEP);
    if (
      stones.some(
        (s) => modPos(s.grid[0], PERIOD_CELLS) === modPos(gx, PERIOD_CELLS) &&
               modPos(s.grid[1], PERIOD_CELLS) === modPos(gz, PERIOD_CELLS)
      )
    ) {
      return;
    }
    if (idleStones.some((s) => s.gx === gx && s.gz === gz && s.fadingOutAt === null)) {
      return;
    }

    const active = idleStones.filter((s) => s.fadingOutAt === null);
    if (active.length >= 3) active[0].fadingOutAt = state.nowSec;

    const x = gx * GRID_STEP;
    const z = gz * GRID_STEP;
    idleStones.push({
      gx,
      gz,
      x,
      z,
      isWhite: nextIdleWhite,
      bornAt: state.nowSec,
      fadingOutAt: null,
    });
    nextIdleWhite = !nextIdleWhite;
    if (idleStones.length > 3) idleStones.shift();

    addRipple(x, z, 1.1);
    audio.playPutDown(true);
  }

  function frameSelectedStone(idx) {
    const s = stones[idx];
    const isNarrow = state.width <= 820;
    const rightXZ = norm3([state.camRight[0], 0, state.camRight[2]]);
    const fwdXZ = norm3([state.camFwd[0], 0, state.camFwd[2]]);
    if (isNarrow) {
      state.targetPanX = s.wx - fwdXZ[0] * 0.55;
      state.targetPanZ = s.wz - fwdXZ[2] * 0.55;
    } else {
      state.targetPanX = s.wx + rightXZ[0] * 0.92;
      state.targetPanZ = s.wz + rightXZ[2] * 0.92;
    }
  }

  function pickUpStone(index, triggerEl = null) {
    if (index < 0 || index >= stones.length) {
      setDownStone();
      return;
    }
    if (state.selected === index && !state.readingSlug) {
      setDownStone();
      return;
    }
    if (state.selected >= 0 && state.selected !== index) {
      const prev = stones[state.selected];
      addRipple(prev.wx, prev.wz, 0.85);
    }

    if (state.readingSlug) {
      closeArticle(true);
    }
    if (triggerEl) lastTriggerEl = triggerEl;
    state.selected = index;
    audio.playPickUp();
    frameSelectedStone(index);

    const s = stones[index];
    panelSeal.textContent = s.seal;
    panelCoord.textContent = s.coordLabel;
    if (s.status) {
      panelStatus.textContent = s.status;
      panelStatus.hidden = false;
      panelStatus.classList.toggle("live", s.id === "portal");
    } else {
      panelStatus.hidden = true;
    }

    panelTitle.textContent = s.title;
    panelBody.textContent = s.body;
    if (srStatus) srStatus.textContent = `${s.title}: ${s.body}`;

    panelTags.innerHTML = "";
    if (s.tags && s.tags.length) {
      panelTags.hidden = false;
      for (const tag of s.tags) {
        const span = document.createElement("span");
        span.className = "tag";
        span.textContent = tag;
        panelTags.appendChild(span);
      }
    } else {
      panelTags.hidden = true;
    }

    panelList.innerHTML = "";
    const items = [];
    if (s.isArticles) {
      for (const art of data.articles) {
        items.push({ label: art.title, date: art.date, href: art.url, slug: art.slug });
      }
    }
    if (s.links && s.links.length) {
      for (const ln of s.links) {
        items.push({
          label: ln.label,
          href: ln.href,
          slug: ln.articleSlug || null,
          external: Boolean(ln.external),
        });
      }
    }

    if (items.length) {
      panelList.hidden = false;
      for (const it of items) {
        const li = document.createElement("li");
        const a = document.createElement("a");
        a.href = it.href;
        if (it.external) {
          a.target = "_blank";
          a.rel = "noopener noreferrer";
        }
        a.textContent = it.label;
        if (it.date) {
          const dSpan = document.createElement("span");
          dSpan.className = "article-date";
          dSpan.textContent = it.date;
          a.prepend(dSpan);
        }
        if (it.slug) {
          a.addEventListener("click", (e) => {
            if (e.metaKey || e.ctrlKey || e.shiftKey) return;
            e.preventDefault();
            openArticle(it.slug, true);
          });
        }
        li.appendChild(a);
        panelList.appendChild(li);
      }
    } else {
      panelList.hidden = true;
    }

    panel.classList.remove("reading");
    panel.classList.add("open");
    if (hintBar) hintBar.classList.add("faded");
    panel.focus({ preventScroll: true });
  }

  function openArticle(slug, pushHistory) {
    const art = data.articles.find((a) => a.slug === slug);
    if (!art) return;

    if (state.selected < 0) {
      const notesIdx = stones.findIndex((s) => s.isArticles);
      if (notesIdx >= 0) pickUpStone(notesIdx);
    }

    state.readingSlug = slug;
    articleDate.textContent = art.date;
    articleTitle.textContent = art.title;
    articleBody.innerHTML = art.html;
    panel.classList.add("open", "reading");
    readerEl.scrollTop = 0;
    readerEl.focus({ preventScroll: true });

    const currentUrl = window.location.pathname + window.location.hash;
    if (pushHistory && currentUrl !== art.url) {
      window.history.pushState({ slug }, "", art.url);
    }
  }

  function closeArticle(pushHistory) {
    if (!state.readingSlug) return;
    state.readingSlug = null;
    panel.classList.remove("reading");
    panel.focus({ preventScroll: true });
    const currentUrl = window.location.pathname + window.location.hash;
    if (pushHistory && currentUrl !== data.ui.homePath) {
      window.history.pushState({}, "", data.ui.homePath);
    }
  }

  function setDownStone() {
    if (state.readingSlug) {
      closeArticle(true);
    }
    if (state.selected < 0) return;
    const s = stones[state.selected];
    state.selected = -1;
    addRipple(s.wx, s.wz, 1.25);
    audio.playPutDown(false);
    panel.classList.remove("open", "reading");
    if (lastTriggerEl && typeof lastTriggerEl.focus === "function") {
      lastTriggerEl.focus({ preventScroll: true });
      lastTriggerEl = null;
    }
  }

  let hudDirtyKey = "";
  let cachedHudFontSize = 0;
  const sealWidths = new Array(stones.length).fill(0);

  function applyCanvasScale() {
    const baseGlDpr = Math.min(window.devicePixelRatio || 1, 1.25);
    const glScale = baseGlDpr * state.renderScale;
    const nextW = Math.max(320, Math.floor(state.width * glScale));
    const nextH = Math.max(200, Math.floor(state.height * glScale));
    if (canvas.width !== nextW || canvas.height !== nextH) {
      canvas.width = nextW;
      canvas.height = nextH;
      gl.viewport(0, 0, canvas.width, canvas.height);
    }
  }

  function resize() {
    state.width = window.innerWidth;
    state.height = window.innerHeight;
    state.dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    state.renderScale = 1.0;

    applyCanvasScale();

    hud.width = Math.floor(state.width * state.dpr);
    hud.height = Math.floor(state.height * state.dpr);
    hudCtx.setTransform(state.dpr, 0, 0, state.dpr, 0, 0);
    cachedHudFontSize = 0;
    hudDirtyKey = "";

    state.dist = state.width < 640 ? 6.35 : 5.2;
    computeCamera();
    updateWrappedStones();
  }

  // Pointer interactions
  canvas.addEventListener("pointerdown", (e) => {
    state.dragging = true;
    state.moved = false;
    state.pointerDownPos = [e.clientX, e.clientY];
    state.dragStartPan = [state.targetPanX, state.targetPanZ];
    canvas.setPointerCapture(e.pointerId);
    canvas.classList.add("dragging");
  });

  canvas.addEventListener("pointermove", (e) => {
    state.targetParX = (e.clientX / state.width) * 2 - 1;
    state.targetParY = 1 - (e.clientY / state.height) * 2;
    const pt = rayToBoardPlane(e.clientX, e.clientY);
    if (pt) state.cursorWorld = [pt[0], pt[1], 1];
    else state.cursorWorld[2] = 0;

    if (state.dragging) {
      const distPx = Math.hypot(
        e.clientX - state.pointerDownPos[0],
        e.clientY - state.pointerDownPos[1]
      );
      if (distPx > 4) {
        state.moved = true;
        if (!state.hasEverDragged) {
          state.hasEverDragged = true;
          if (hintBar) hintBar.classList.add("faded");
        }
      }
      if (state.moved) {
        const dx = (e.clientX - state.pointerDownPos[0]) / state.height;
        const dy = (e.clientY - state.pointerDownPos[1]) / state.height;
        const rightXZ = norm3([state.camRight[0], 0, state.camRight[2]]);
        const fwdXZ = norm3([state.camFwd[0], 0, state.camFwd[2]]);
        const scale = state.dist * 0.96;
        state.targetPanX = state.dragStartPan[0] - rightXZ[0] * dx * scale + fwdXZ[0] * dy * scale;
        state.targetPanZ = state.dragStartPan[1] - rightXZ[2] * dx * scale + fwdXZ[2] * dy * scale;
      }
      return;
    }

    const hit = pickStone(e.clientX, e.clientY);
    state.hovered = hit;
    canvas.classList.toggle("pointing", hit >= 0);
  });

  canvas.addEventListener("pointerleave", () => {
    state.cursorWorld[2] = 0;
  });

  canvas.addEventListener("pointerup", (e) => {
    if (!state.dragging) return;
    state.dragging = false;
    canvas.classList.remove("dragging");
    if (!state.moved) {
      const hit = pickStone(e.clientX, e.clientY);
      if (hit >= 0) {
        lastTriggerEl = null;
        pickUpStone(hit);
      } else if (state.selected >= 0) {
        setDownStone();
      } else {
        const pt = rayToBoardPlane(e.clientX, e.clientY);
        if (pt) dropIdleStoneAt(pt[0], pt[1]);
      }
    }
  });

  canvas.addEventListener("pointercancel", () => {
    state.dragging = false;
    canvas.classList.remove("dragging");
  });

  // Keyboard stone navigation (Tab pans to stone, Enter/Click picks up)
  document.querySelectorAll("#stones-nav button[data-stone]").forEach((btn) => {
    btn.addEventListener("focus", () => {
      const idx = stones.findIndex((s) => s.id === btn.dataset.stone);
      if (idx >= 0) {
        state.targetPanX = stones[idx].wx;
        state.targetPanZ = stones[idx].wz;
      }
    });
    btn.addEventListener("click", () => {
      const idx = stones.findIndex((s) => s.id === btn.dataset.stone);
      if (idx >= 0) pickUpStone(idx, btn);
    });
  });

  panelBack?.addEventListener("click", () => setDownStone());
  articleBack?.addEventListener("click", () => closeArticle(true));

  brandBtn?.addEventListener("click", () => {
    setDownStone();
    state.targetPanX = Math.round(state.panX / PERIOD) * PERIOD;
    state.targetPanZ = Math.round(state.panZ / PERIOD) * PERIOD;
  });

  soundBtn?.addEventListener("click", () => {
    audio.toggle();
    syncSoundButton();
  });

  plainBtn?.addEventListener("click", () => {
    const enteringPlain = document.documentElement.classList.contains("board-live");
    if (enteringPlain && state.readingSlug) {
      closeArticle(true);
    }
    document.documentElement.classList.toggle("board-live");
    syncPlainButton();
    if (document.documentElement.classList.contains("board-live")) {
      resize();
      startLoop();
    }
  });

  window.addEventListener("keydown", (e) => {
    if (e.target && /^(INPUT|TEXTAREA)$/.test(e.target.tagName)) return;
    if (e.key === "Escape") {
      if (state.readingSlug) closeArticle(true);
      else if (state.selected >= 0) setDownStone();
      return;
    }
    if (
      document.documentElement.classList.contains("board-live") &&
      !state.readingSlug &&
      ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)
    ) {
      e.preventDefault();
      state.keysDown.add(e.key);
      if (!state.hasEverDragged) {
        state.hasEverDragged = true;
        if (hintBar) hintBar.classList.add("faded");
      }
    }
  });

  window.addEventListener("keyup", (e) => state.keysDown.delete(e.key));

  window.addEventListener("popstate", (e) => {
    if (e.state && e.state.slug) {
      openArticle(e.state.slug, false);
    } else {
      closeArticle(false);
    }
  });

  rmQuery.addEventListener?.("change", (e) => {
    state.reducedMotion = e.matches;
  });

  window.addEventListener("resize", resize);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      if (state.rafId) {
        cancelAnimationFrame(state.rafId);
        state.rafId = 0;
      }
    } else if (document.documentElement.classList.contains("board-live")) {
      startLoop();
    }
  });

  document.documentElement.classList.add("board-js");
  syncSoundButton();
  syncPlainButton();
  resize();

  const stoneBuf = new Float32Array(6 * 4);
  const stateBuf = new Float32Array(6 * 4);
  const idleBuf = new Float32Array(3 * 4);
  const rippleBuf = new Float32Array(4 * 4);

  function drawHud() {
    let liftSig = 0;
    for (let i = 0; i < stones.length; i++) {
      liftSig += Math.round(stones[i].lift * 200) * (i + 1);
    }
    const key = state.readingSlug
      ? `R:${state.readingSlug}`
      : `${state.width}x${state.height}|${Math.round(state.panX * 400)},${Math.round(state.panZ * 400)}|${Math.round(state.parallaxX * 200)},${Math.round(state.parallaxY * 200)}|${state.selected},${state.hovered}|${liftSig}`;
    if (key === hudDirtyKey) return;
    hudDirtyKey = key;

    hudCtx.clearRect(0, 0, state.width, state.height);
    if (state.readingSlug) return;

    const fontSize = state.width < 640 ? 11 : 12.5;
    hudCtx.font = `500 ${fontSize}px "Noto Serif SC", "Songti SC", Georgia, serif`;
    hudCtx.textBaseline = "bottom";
    if (cachedHudFontSize !== fontSize) {
      cachedHudFontSize = fontSize;
      for (let i = 0; i < stones.length; i++) {
        sealWidths[i] = hudCtx.measureText(stones[i].seal).width;
      }
    }

    const [fx, fz] = getVisualFocus();

    for (let i = 0; i < stones.length; i++) {
      const s = stones[i];
      const active = i === state.selected || i === state.hovered;
      if (state.selected >= 0 && !active) continue;

      const d = Math.hypot(s.wx - fx, s.wz - fz);
      const vis = Math.max(0, Math.min(1, 1 - (d - 1.75) / 1.45));
      if (vis < 0.04 && !active) continue;

      const anchor = projectWorld([s.wx, STONE_H * 1.9 + s.lift, s.wz]);
      if (
        !anchor ||
        anchor.x < -60 ||
        anchor.x > state.width + 60 ||
        anchor.y < -40 ||
        anchor.y > state.height + 40
      ) {
        continue;
      }

      const ax = Math.round(anchor.x);
      const ay = Math.round(anchor.y) - 4;
      const elbowX = ax + 18;
      const elbowY = ay - 22;
      const tw = sealWidths[i];
      const endX = elbowX + tw + 14;

      hudCtx.save();
      hudCtx.globalAlpha = (active ? 0.98 : 0.78) * (active ? 1 : vis);

      hudCtx.strokeStyle = active ? "rgba(255, 246, 229, 0.9)" : "rgba(168, 216, 208, 0.58)";
      hudCtx.lineWidth = 1;
      hudCtx.beginPath();
      hudCtx.moveTo(ax, ay);
      hudCtx.lineTo(elbowX, elbowY);
      hudCtx.lineTo(endX, elbowY);
      hudCtx.stroke();

      hudCtx.fillStyle = active ? "#FFF6E5" : "#A8D8D0";
      hudCtx.beginPath();
      hudCtx.arc(ax, ay, 2, 0, Math.PI * 2);
      hudCtx.fill();
      hudCtx.beginPath();
      hudCtx.arc(endX, elbowY, 1.8, 0, Math.PI * 2);
      hudCtx.fill();

      hudCtx.shadowColor = "rgba(8, 12, 10, 0.88)";
      hudCtx.shadowBlur = 6;
      hudCtx.fillStyle = active ? "#FFF6E5" : "#EEF4F1";
      hudCtx.textAlign = "left";
      hudCtx.fillText(s.seal, elbowX + 5, elbowY - 4);
      hudCtx.restore();
    }
  }

  let lastTs = 0;
  let lastRenderTs = 0;
  let frameMsEma = 16.7;
  let lastScaleAdjustTs = 0;

  function frame(ts) {
    state.rafId = 0;
    if (document.hidden || !document.documentElement.classList.contains("board-live")) {
      return;
    }

    const rawDeltaMs = lastTs ? ts - lastTs : 16.7;
    const dt = Math.min(rawDeltaMs / 1000 || 0.016, 0.05);
    lastTs = ts;
    state.nowSec = ts * 0.001;

    // Throttle background WebGL while inline article reader covers the viewport
    if (state.readingSlug && ts - lastRenderTs < 66) {
      drawHud();
      state.rafId = requestAnimationFrame(frame);
      return;
    }
    lastRenderTs = ts;

    // Adaptive resolution scaling: keep interaction responsive on low-end / software GPUs
    if (!state.readingSlug && rawDeltaMs > 4 && rawDeltaMs < 2000) {
      frameMsEma = frameMsEma * 0.82 + rawDeltaMs * 0.18;
      if (ts - lastScaleAdjustTs > 500) {
        if (frameMsEma > 34 && state.renderScale > 0.6) {
          state.renderScale = Math.max(0.6, +(state.renderScale * 0.84).toFixed(2));
          applyCanvasScale();
          lastScaleAdjustTs = ts;
        } else if (frameMsEma < 14 && state.renderScale < 1.0) {
          state.renderScale = Math.min(1.0, +(state.renderScale * 1.12).toFixed(2));
          applyCanvasScale();
          lastScaleAdjustTs = ts;
        }
      }
    }

    if (state.keysDown.size) {
      const rightXZ = norm3([state.camRight[0], 0, state.camRight[2]]);
      const fwdXZ = norm3([state.camFwd[0], 0, state.camFwd[2]]);
      const spd = 2.8 * dt;
      if (state.keysDown.has("ArrowRight")) {
        state.targetPanX += rightXZ[0] * spd;
        state.targetPanZ += rightXZ[2] * spd;
      }
      if (state.keysDown.has("ArrowLeft")) {
        state.targetPanX -= rightXZ[0] * spd;
        state.targetPanZ -= rightXZ[2] * spd;
      }
      if (state.keysDown.has("ArrowUp")) {
        state.targetPanX += fwdXZ[0] * spd;
        state.targetPanZ += fwdXZ[2] * spd;
      }
      if (state.keysDown.has("ArrowDown")) {
        state.targetPanX -= fwdXZ[0] * spd;
        state.targetPanZ -= fwdXZ[2] * spd;
      }
    }

    const ease = state.reducedMotion ? 1.0 : 1.0 - Math.exp(-dt * 8.0);
    state.panX += (state.targetPanX - state.panX) * ease;
    state.panZ += (state.targetPanZ - state.panZ) * ease;
    state.parallaxX += (state.targetParX - state.parallaxX) * (ease * 0.65);
    state.parallaxY += (state.targetParY - state.parallaxY) * (ease * 0.65);
    state.anySelected += ((state.selected >= 0 ? 1 : 0) - state.anySelected) * ease;

    computeCamera();
    updateWrappedStones();

    for (let i = 0; i < stones.length && i < 6; i++) {
      const s = stones[i];
      const isSel = i === state.selected;
      const isHov = i === state.hovered;
      const breathe = isSel && !state.reducedMotion ? Math.sin(state.nowSec * 2.4) * 0.022 : 0;
      const tLift = isSel ? 0.50 + breathe : isHov ? 0.08 : 0.0;
      const tHl = isSel ? 1.0 : isHov ? 0.72 : 0.0;
      const tTilt = isSel ? 0.20 : 0.0;
      const tSel = isSel ? 1.0 : 0.0;

      const sEase = state.reducedMotion ? 1.0 : 1.0 - Math.exp(-dt * (isSel ? 8.2 : 14.0));
      s.lift += (tLift - s.lift) * sEase;
      s.hl += (tHl - s.hl) * sEase;
      s.tilt += (tTilt - s.tilt) * sEase;
      s.sel += (tSel - s.sel) * sEase;

      stoneBuf[i * 4] = s.wx;
      stoneBuf[i * 4 + 1] = STONE_H + s.lift;
      stoneBuf[i * 4 + 2] = s.wz;
      stoneBuf[i * 4 + 3] = s.isWhite;

      stateBuf[i * 4] = s.lift;
      stateBuf[i * 4 + 1] = s.hl;
      stateBuf[i * 4 + 2] = s.tilt;
      stateBuf[i * 4 + 3] = s.sel;
    }

    idleBuf.fill(0);
    for (let i = idleStones.length - 1; i >= 0; i--) {
      const st = idleStones[i];
      const age = state.nowSec - st.bornAt;
      if (st.fadingOutAt === null && age > 7.0) {
        st.fadingOutAt = state.nowSec;
      }
      let op = 1.0;
      if (st.fadingOutAt !== null) {
        op = 1.0 - (state.nowSec - st.fadingOutAt) / 1.1;
        if (op <= 0) {
          idleStones.splice(i, 1);
          continue;
        }
      }
      const drop = state.reducedMotion ? 0 : Math.max(0, 1 - age / 0.16) * 0.28;
      idleBuf[i * 4] = st.x;
      idleBuf[i * 4 + 1] = STONE_H + drop;
      idleBuf[i * 4 + 2] = st.z;
      idleBuf[i * 4 + 3] = (st.isWhite ? 1 : -1) * op;
    }

    rippleBuf.fill(-1);
    for (let i = 0; i < Math.min(ripples.length, 4); i++) {
      const rp = ripples[i];
      rippleBuf[i * 4] = rp.x;
      rippleBuf[i * 4 + 1] = rp.z;
      rippleBuf[i * 4 + 2] = state.nowSec - rp.bornAt;
      rippleBuf[i * 4 + 3] = rp.strength;
    }

    const [fx, fz] = getVisualFocus();
    gl.uniform2f(U.uRes, canvas.width, canvas.height);
    gl.uniform3fv(U.uCamPos, state.camPos);
    gl.uniform3fv(U.uCamRight, state.camRight);
    gl.uniform3fv(U.uCamUp, state.camUp);
    gl.uniform3fv(U.uCamFwd, state.camFwd);
    gl.uniform1f(U.uFovTan, state.fovTan);
    gl.uniform1f(U.uTime, state.nowSec);
    gl.uniform1f(U.uReduced, state.reducedMotion ? 1.0 : 0.0);
    gl.uniform2f(U.uFocus, fx, fz);
    gl.uniform3fv(U.uCursor, state.cursorWorld);
    gl.uniform1f(U.uAnySelected, state.anySelected);
    gl.uniform4fv(U.uStones, stoneBuf);
    gl.uniform4fv(U.uStoneState, stateBuf);
    gl.uniform4fv(U.uIdle, idleBuf);
    gl.uniform4fv(U.uRipples, rippleBuf);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);

    drawHud();
    state.rafId = requestAnimationFrame(frame);
  }

  function startLoop() {
    if (!state.rafId) {
      lastTs = performance.now();
      state.rafId = requestAnimationFrame(frame);
    }
  }

  const initialHashMatch = /^#archive-([\w-]+)$/.exec(window.location.hash);
  if (initialHashMatch) {
    openArticle(initialHashMatch[1], false);
  }

  window.__boardReady = true;
  startLoop();
}

try {
  initGoBoard();
} catch (err) {
  console.error("Failed to initialize Go board:", err);
  fallbackToPlain();
}
