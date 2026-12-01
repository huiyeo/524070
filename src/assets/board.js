const GRID_STEP = 0.48;
const STONE_R = 0.215;
const STONE_H = 0.092;

const VERT_SRC = `
attribute vec2 aPos;
varying vec2 vUv;
void main() {
  vUv = aPos * 0.5 + 0.5;
  gl_Position = vec4(aPos, 0.0, 1.0);
}
`;

const FRAG_SRC = `
precision highp float;

varying vec2 vUv;

uniform vec2 uRes;
uniform vec3 uCamPos;
uniform vec3 uCamRight;
uniform vec3 uCamUp;
uniform vec3 uCamFwd;
uniform float uFovTan;
uniform float uTime;

// 6 stones: xyz = world center, w = color (1.0 white, 0.0 black)
uniform vec4 uStones[6];
// per-stone state: x = lift, y = highlight (hover/selected)
uniform vec2 uStoneState[6];

const float GRID_STEP = 0.48;
const float STONE_R = 0.215;
const float STONE_H = 0.092;

float bayer4(vec2 p) {
  vec2 c = mod(floor(p), 4.0);
  float x = c.x;
  float y = c.y;
  if (y < 0.5) {
    if (x < 0.5) return 0.0 / 16.0;
    if (x < 1.5) return 8.0 / 16.0;
    if (x < 2.5) return 2.0 / 16.0;
    return 10.0 / 16.0;
  } else if (y < 1.5) {
    if (x < 0.5) return 12.0 / 16.0;
    if (x < 1.5) return 4.0 / 16.0;
    if (x < 2.5) return 14.0 / 16.0;
    return 6.0 / 16.0;
  } else if (y < 2.5) {
    if (x < 0.5) return 3.0 / 16.0;
    if (x < 1.5) return 11.0 / 16.0;
    if (x < 2.5) return 1.0 / 16.0;
    return 9.0 / 16.0;
  } else {
    if (x < 0.5) return 15.0 / 16.0;
    if (x < 1.5) return 7.0 / 16.0;
    if (x < 2.5) return 13.0 / 16.0;
    return 5.0 / 16.0;
  }
}

float sdRoundBox(vec3 p, vec3 b, float r) {
  vec3 q = abs(p) - b;
  return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0) - r;
}

float sdBoard(vec3 p) {
  // Main thick wooden goban slab, top at y = 0.0
  float slab = sdRoundBox(p - vec3(0.0, -0.22, 0.0), vec3(2.38, 0.19, 2.38), 0.03);
  // Subtle lower stepped plinth / feet
  vec3 fp = vec3(abs(p.x) - 1.72, p.y + 0.54, abs(p.z) - 1.72);
  float feet = sdRoundBox(fp, vec3(0.24, 0.15, 0.24), 0.03);
  return min(slab, feet);
}

float sdStoneAt(vec3 p, vec3 c) {
  vec3 q = p - c;
  vec3 s = vec3(STONE_R, STONE_H, STONE_R);
  return (length(q / s) - 1.0) * STONE_H;
}

// Returns vec2(distance, matId): 1.0 = board, 10..15 = stones 0..5
vec2 mapScene(vec3 p) {
  float d = sdBoard(p);
  float m = 1.0;
  for (int i = 0; i < 6; i++) {
    float ds = sdStoneAt(p, uStones[i].xyz);
    if (ds < d) {
      d = ds;
      m = 10.0 + float(i);
    }
  }
  return vec2(d, m);
}

vec3 calcNormal(vec3 p) {
  vec2 e = vec2(0.0025, -0.0025);
  return normalize(
    e.xyy * mapScene(p + e.xyy).x +
    e.yyx * mapScene(p + e.yyx).x +
    e.yxy * mapScene(p + e.yxy).x +
    e.xxx * mapScene(p + e.xxx).x
  );
}

float calcSoftShadow(vec3 ro, vec3 rd) {
  float res = 1.0;
  float t = 0.03;
  for (int i = 0; i < 20; i++) {
    float h = mapScene(ro + rd * t).x;
    res = min(res, 10.0 * h / t);
    t += clamp(h, 0.03, 0.22);
    if (res < 0.02 || t > 5.0) break;
  }
  return clamp(res, 0.0, 1.0);
}

void main() {
  vec2 ndc = (gl_FragCoord.xy / uRes) * 2.0 - 1.0;
  float aspect = uRes.x / uRes.y;
  vec3 rd = normalize(
    uCamFwd +
    uCamRight * (ndc.x * aspect * uFovTan) +
    uCamUp * (ndc.y * uFovTan)
  );
  vec3 ro = uCamPos;

  // Raymarch
  float t = 0.0;
  float mat = 0.0;
  bool hit = false;
  for (int i = 0; i < 72; i++) {
    vec3 p = ro + rd * t;
    vec2 res = mapScene(p);
    if (res.x < 0.002) {
      mat = res.y;
      hit = true;
      break;
    }
    t += res.x;
    if (t > 24.0) break;
  }

  vec3 inkCol = vec3(0.055, 0.051, 0.047);      // #0e0d0c pine-soot ink
  vec3 paperCol = vec3(0.925, 0.898, 0.835);    // #ece5d5 warm rice paper
  vec3 cinnabarCol = vec3(0.82, 0.30, 0.20);    // #d14d33 cinnabar seal red

  float threshold = bayer4(gl_FragCoord.xy);

  if (!hit) {
    // Subtle dark ink void with faint atmospheric paper stipple near horizon
    float radial = length(ndc * vec2(aspect * 0.55, 0.75));
    float aura = smoothstep(1.35, 0.15, radial) * 0.055;
    float on = step(threshold, aura);
    vec3 bg = mix(inkCol, mix(inkCol, paperCol, 0.28), on);
    gl_FragColor = vec4(bg, 1.0);
    return;
  }

  vec3 p = ro + rd * t;
  vec3 n = calcNormal(p);
  vec3 lightDir = normalize(vec3(0.55, 0.92, 0.42));
  vec3 rimDir = normalize(vec3(-0.6, 0.45, -0.65));

  float diff = max(dot(n, lightDir), 0.0);
  float rim = pow(1.0 - max(dot(n, -rd), 0.0), 2.6);
  vec3 halfVec = normalize(lightDir - rd);
  float spec = pow(max(dot(n, halfVec), 0.0), 36.0);
  float sh = calcSoftShadow(p + n * 0.01, lightDir);

  float luma = 0.0;
  float redAccent = 0.0;

  if (mat < 5.0) {
    // Go board
    bool isTop = (n.y > 0.75 && p.y > -0.04);
    if (isTop) {
      // Subtle wood grain along Z
      float grain = sin(p.x * 26.0 + sin(p.z * 3.0) * 1.4) * 0.018;
      luma = 0.15 + diff * sh * 0.13 + grain;

      // 9x9 grid lines (-4..4 * GRID_STEP = -1.92..1.92)
      float limit = 4.0 * GRID_STEP + 0.018;
      if (abs(p.x) <= limit && abs(p.z) <= limit) {
        vec2 g = abs(fract(p.xz / GRID_STEP + 0.5) - 0.5) * GRID_STEP;
        float line = 1.0 - smoothstep(0.008, 0.018, min(g.x, g.y));
        luma = mix(luma, 0.68 + diff * 0.15, line * 0.92);

        // Outer frame slightly thicker
        float border = 1.0 - smoothstep(0.014, 0.026, abs(max(abs(p.x), abs(p.z)) - 4.0 * GRID_STEP));
        luma = mix(luma, 0.82, border * 0.9);

        // 5 Star points (Tianyuan + 4 corners at +-2)
        float star = 0.0;
        star = max(star, 1.0 - smoothstep(0.036, 0.052, length(p.xz)));
        star = max(star, 1.0 - smoothstep(0.036, 0.052, length(abs(p.xz) - vec2(2.0 * GRID_STEP))));
        luma = mix(luma, 0.92, star);
      }

      // Outer decorative carved edge near slab perimeter
      float edgeLine = 1.0 - smoothstep(0.012, 0.025, abs(max(abs(p.x), abs(p.z)) - 2.26));
      luma = mix(luma, 0.45, edgeLine * 0.6);

      // Soft contact shadow & cinnabar ring beneath each stone
      for (int i = 0; i < 6; i++) {
        vec2 d2 = p.xz - uStones[i].xz;
        float dist2 = length(d2);
        float lift = uStoneState[i].x;
        float hl = uStoneState[i].y;
        float ao = smoothstep(STONE_R * 1.15 + lift * 0.4, 0.0, dist2) * (0.28 - lift * 0.45);
        luma -= max(ao, 0.0);

        if (hl > 0.01) {
          float ringR = STONE_R + 0.06 + sin(uTime * 3.0) * 0.008;
          float ring = 1.0 - smoothstep(0.012, 0.032, abs(dist2 - ringR));
          redAccent = max(redAccent, ring * hl);
        }
      }
    } else {
      // Board sides & feet
      float sideDiff = max(dot(n, lightDir), 0.0) * 0.22 + max(dot(n, rimDir), 0.0) * 0.08;
      luma = 0.08 + sideDiff + rim * 0.14;
    }
  } else {
    // Stone 0..5
    int idx = int(mat - 10.0 + 0.5);
    float isWhite = 0.0;
    float hl = 0.0;
    for (int i = 0; i < 6; i++) {
      if (i == idx) {
        isWhite = uStones[i].w;
        hl = uStoneState[i].y;
      }
    }

    if (isWhite > 0.5) {
      // White shell stone (蛤碁石 / 羊脂玉白)
      luma = 0.44 + diff * (0.42 * sh + 0.14) + spec * 0.45 + rim * 0.12;
      redAccent = rim * hl * 0.65;
    } else {
      // Black Yunzi stone (黑云子 — obsidian with sharp rim & glossy specular)
      luma = 0.02 + diff * 0.10 + spec * 0.88 + rim * (0.48 + hl * 0.25);
      redAccent = rim * hl * 0.85;
    }
  }

  luma = clamp(luma, 0.0, 1.0);
  redAccent = clamp(redAccent, 0.0, 1.0);

  // Ordered Bayer 4x4 dithering into Ink / Rice-Paper / Cinnabar
  float paperMask = step(threshold, luma);
  vec3 col = mix(inkCol, paperCol, paperMask);

  if (redAccent > 0.02) {
    float redMask = step(threshold, redAccent * 1.15);
    col = mix(col, cinnabarCol, redMask);
  }

  gl_FragColor = vec4(col, 1.0);
}
`;

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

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

function initGoBoard() {
  const dataEl = document.getElementById("board-data");
  const canvas = document.getElementById("c");
  const hud = document.getElementById("hud");
  if (!dataEl || !canvas || !hud) return;

  const data = JSON.parse(dataEl.textContent);
  const gl = canvas.getContext("webgl", { antialias: false, alpha: false, powerPreference: "high-performance" });
  if (!gl) {
    document.documentElement.classList.remove("tablero-vivo");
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

  const vs = compile(gl.VERTEX_SHADER, VERT_SRC);
  const fs = compile(gl.FRAGMENT_SHADER, FRAG_SRC);
  if (!vs || !fs) {
    document.documentElement.classList.remove("tablero-vivo");
    return;
  }

  const prog = gl.createProgram();
  gl.attachShader(prog, vs);
  gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    document.documentElement.classList.remove("tablero-vivo");
    return;
  }
  gl.useProgram(prog);

  const buf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const aPos = gl.getAttribLocation(prog, "aPos");
  gl.enableVertexAttribArray(aPos);
  gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

  const loc = {
    uRes: gl.getUniformLocation(prog, "uRes"),
    uCamPos: gl.getUniformLocation(prog, "uCamPos"),
    uCamRight: gl.getUniformLocation(prog, "uCamRight"),
    uCamUp: gl.getUniformLocation(prog, "uCamUp"),
    uCamFwd: gl.getUniformLocation(prog, "uCamFwd"),
    uFovTan: gl.getUniformLocation(prog, "uFovTan"),
    uTime: gl.getUniformLocation(prog, "uTime"),
    uStones: gl.getUniformLocation(prog, "uStones[0]"),
    uStoneState: gl.getUniformLocation(prog, "uStoneState[0]"),
  };

  const hudCtx = hud.getContext("2d");
  const rotulo = document.getElementById("rotulo");
  const rotuloSeal = document.getElementById("rotulo-seal");
  const rotuloCoord = document.getElementById("rotulo-coord");
  const rotuloStatus = document.getElementById("rotulo-status");
  const rotuloTitle = document.getElementById("rotulo-title");
  const rotuloBody = document.getElementById("rotulo-body");
  const rotuloTags = document.getElementById("rotulo-tags");
  const rotuloList = document.getElementById("rotulo-list");
  const rotuloBack = document.getElementById("rotulo-back");
  const articuloEl = document.getElementById("articulo");
  const articuloDate = document.getElementById("articulo-date");
  const articuloTitle = document.getElementById("articulo-title");
  const articuloBody = document.getElementById("articulo-body");
  const articuloBack = document.getElementById("articulo-back");
  const hintBar = document.getElementById("hint-bar");
  const brandBtn = document.getElementById("brand-reset");
  const plainBtn = document.getElementById("plain-toggle");
  const srStatus = document.getElementById("sr-status");

  const stones = data.stones.map((s) => ({
    ...s,
    x: s.grid[0] * GRID_STEP,
    z: s.grid[1] * GRID_STEP,
    isWhite: s.color === "white" ? 1.0 : 0.0,
    lift: 0.0,
    hl: 0.0,
  }));

  const state = {
    yaw: 0.58,
    pitch: 0.72,
    targetYaw: 0.58,
    targetPitch: 0.72,
    dist: 6.4,
    targetDist: 6.4,
    offsetX: 0.0,
    targetOffsetX: 0.0,
    hovered: -1,
    selected: -1,
    readingSlug: null,
    dragging: false,
    moved: false,
    lastX: 0,
    lastY: 0,
    width: 1,
    height: 1,
    dpr: 1,
    pixelScale: 3,
    fovTan: Math.tan((38 * Math.PI) / 180 / 2),
    camPos: [0, 0, 0],
    camRight: [1, 0, 0],
    camUp: [0, 1, 0],
    camFwd: [0, 0, -1],
  };

  function resize() {
    state.width = window.innerWidth;
    state.height = window.innerHeight;
    state.dpr = Math.min(window.devicePixelRatio || 1, 2);
    state.pixelScale = state.width < 640 ? 2.6 : 3.2;

    canvas.width = Math.max(160, Math.floor(state.width / state.pixelScale));
    canvas.height = Math.max(120, Math.floor(state.height / state.pixelScale));
    gl.viewport(0, 0, canvas.width, canvas.height);

    hud.width = Math.floor(state.width * state.dpr);
    hud.height = Math.floor(state.height * state.dpr);
    hudCtx.setTransform(state.dpr, 0, 0, state.dpr, 0, 0);

    state.targetDist = state.width < 640 ? 7.6 : 6.35;
    updateCameraOffset();
  }

  function updateCameraOffset() {
    if (state.selected >= 0 && state.width > 820) {
      state.targetOffsetX = 1.05;
    } else {
      state.targetOffsetX = 0.0;
    }
  }

  function computeCamera() {
    const cy = Math.cos(state.yaw);
    const sy = Math.sin(state.yaw);
    const cp = Math.cos(state.pitch);
    const sp = Math.sin(state.pitch);

    const baseCam = [
      sy * cp * state.dist,
      sp * state.dist,
      cy * cp * state.dist,
    ];
    const baseFwd = norm3([-baseCam[0], -baseCam[1], -baseCam[2]]);
    const right = norm3(cross3(baseFwd, [0, 1, 0]));
    const up = cross3(right, baseFwd);

    // Shift both camera and target along right vector to frame board nicely beside panel
    const shift = state.offsetX;
    state.camPos = [
      baseCam[0] + right[0] * shift,
      baseCam[1] + right[1] * shift,
      baseCam[2] + right[2] * shift,
    ];
    state.camFwd = baseFwd;
    state.camRight = right;
    state.camUp = up;
  }

  function screenToRay(clientX, clientY) {
    const ndcX = (clientX / state.width) * 2 - 1;
    const ndcY = 1 - (clientY / state.height) * 2;
    const aspect = state.width / state.height;
    const sx = ndcX * aspect * state.fovTan;
    const sy = ndcY * state.fovTan;
    const rd = norm3([
      state.camFwd[0] + state.camRight[0] * sx + state.camUp[0] * sy,
      state.camFwd[1] + state.camRight[1] * sx + state.camUp[1] * sy,
      state.camFwd[2] + state.camRight[2] * sx + state.camUp[2] * sy,
    ]);
    return { ro: state.camPos, rd };
  }

  function pickStone(clientX, clientY) {
    const { ro, rd } = screenToRay(clientX, clientY);
    let bestIdx = -1;
    let bestT = Infinity;

    for (let i = 0; i < stones.length; i++) {
      const s = stones[i];
      const center = [s.x, STONE_H + s.lift, s.z];
      const oc = sub3(ro, center);
      const b = dot3(oc, rd);
      const rPick = STONE_R * 1.28;
      const c = dot3(oc, oc) - rPick * rPick;
      const disc = b * b - c;
      if (disc >= 0) {
        const t = -b - Math.sqrt(disc);
        if (t > 0 && t < bestT) {
          bestT = t;
          bestIdx = i;
        }
      }
    }
    return bestIdx;
  }

  function projectWorld(pt) {
    const rel = sub3(pt, state.camPos);
    const z = dot3(rel, state.camFwd);
    if (z <= 0.1) return null;
    const x = dot3(rel, state.camRight);
    const y = dot3(rel, state.camUp);
    const aspect = state.width / state.height;
    const ndcX = x / (z * state.fovTan * aspect);
    const ndcY = y / (z * state.fovTan);
    return {
      x: (ndcX * 0.5 + 0.5) * state.width,
      y: (0.5 - ndcY * 0.5) * state.height,
    };
  }

  function selectStone(index) {
    if (index < 0 || index >= stones.length) {
      closePanel();
      return;
    }
    if (state.selected === index && !state.readingSlug) {
      closePanel();
      return;
    }

    state.selected = index;
    state.readingSlug = null;
    rotulo.classList.remove("leyendo");
    rotulo.classList.add("abierto");
    updateCameraOffset();

    const s = stones[index];
    rotuloSeal.textContent = s.seal;
    rotuloCoord.textContent = s.coordLabel;
    if (s.status) {
      rotuloStatus.textContent = s.status;
      rotuloStatus.hidden = false;
      rotuloStatus.classList.toggle("live", s.id === "portal");
    } else {
      rotuloStatus.hidden = true;
    }

    rotuloTitle.textContent = s.title;
    rotuloBody.textContent = s.body;
    if (srStatus) srStatus.textContent = `${s.title}: ${s.body}`;

    rotuloTags.innerHTML = "";
    if (s.tags && s.tags.length) {
      rotuloTags.hidden = false;
      for (const tag of s.tags) {
        const span = document.createElement("span");
        span.className = "tag";
        span.textContent = tag;
        rotuloTags.appendChild(span);
      }
    } else {
      rotuloTags.hidden = true;
    }

    rotuloList.innerHTML = "";
    const items = [];
    if (s.isArticles) {
      for (const art of data.articles) {
        items.push({
          label: art.title,
          date: art.date,
          href: art.url,
          slug: art.slug,
        });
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
      rotuloList.hidden = false;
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
        rotuloList.appendChild(li);
      }
    } else {
      rotuloList.hidden = true;
    }

    if (hintBar) hintBar.textContent = data.ui.backHint;
  }

  function openArticle(slug, pushHistory) {
    const art = data.articles.find((a) => a.slug === slug);
    if (!art) return;

    if (state.selected < 0) {
      const notesIdx = stones.findIndex((s) => s.isArticles);
      if (notesIdx >= 0) selectStone(notesIdx);
    }

    state.readingSlug = slug;
    articuloDate.textContent = art.date;
    articuloTitle.textContent = art.title;
    articuloBody.innerHTML = art.html;
    rotulo.classList.add("abierto", "leyendo");
    articuloEl.scrollTop = 0;

    if (pushHistory && window.location.pathname !== art.url) {
      window.history.pushState({ slug }, "", art.url);
    }
  }

  function closeArticle(pushHistory) {
    if (!state.readingSlug) return;
    state.readingSlug = null;
    rotulo.classList.remove("leyendo");
    if (pushHistory && window.location.pathname !== data.ui.homePath) {
      window.history.pushState({}, "", data.ui.homePath);
    }
  }

  function closePanel() {
    if (state.readingSlug) {
      closeArticle(true);
    }
    state.selected = -1;
    rotulo.classList.remove("abierto", "leyendo");
    updateCameraOffset();
    if (hintBar) hintBar.textContent = data.ui.dragHint;
  }

  // Pointer interactions
  canvas.addEventListener("pointerdown", (e) => {
    state.dragging = true;
    state.moved = false;
    state.lastX = e.clientX;
    state.lastY = e.clientY;
    canvas.setPointerCapture(e.pointerId);
    canvas.classList.add("dragging");
  });

  canvas.addEventListener("pointermove", (e) => {
    if (state.dragging) {
      const dx = e.clientX - state.lastX;
      const dy = e.clientY - state.lastY;
      if (Math.hypot(dx, dy) > 3) state.moved = true;
      state.targetYaw -= dx * 0.0075;
      state.targetPitch = clamp(state.targetPitch + dy * 0.006, 0.32, 1.28);
      state.lastX = e.clientX;
      state.lastY = e.clientY;
      return;
    }
    const hit = pickStone(e.clientX, e.clientY);
    state.hovered = hit;
    canvas.classList.toggle("pointing", hit >= 0);
  });

  canvas.addEventListener("pointerup", (e) => {
    if (!state.dragging) return;
    state.dragging = false;
    canvas.classList.remove("dragging");
    if (!state.moved) {
      const hit = pickStone(e.clientX, e.clientY);
      if (hit >= 0) {
        selectStone(hit);
      } else if (state.selected >= 0) {
        closePanel();
      }
    }
  });

  canvas.addEventListener("pointercancel", () => {
    state.dragging = false;
    canvas.classList.remove("dragging");
  });

  // Keyboard stone buttons
  document.querySelectorAll("#piezas button[data-pieza]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = stones.findIndex((s) => s.id === btn.dataset.pieza);
      if (idx >= 0) selectStone(idx);
    });
  });

  rotuloBack?.addEventListener("click", () => closePanel());
  articuloBack?.addEventListener("click", () => closeArticle(true));
  brandBtn?.addEventListener("click", () => {
    closePanel();
    state.targetYaw = 0.58;
    state.targetPitch = 0.72;
  });

  plainBtn?.addEventListener("click", () => {
    document.documentElement.classList.toggle("tablero-vivo");
  });

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (state.readingSlug) closeArticle(true);
      else if (state.selected >= 0) closePanel();
    }
  });

  window.addEventListener("popstate", (e) => {
    if (e.state && e.state.slug) {
      openArticle(e.state.slug, false);
    } else {
      closeArticle(false);
    }
  });

  window.addEventListener("resize", resize);
  resize();

  const stoneUniformData = new Float32Array(6 * 4);
  const stateUniformData = new Float32Array(6 * 2);
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function drawHud() {
    hudCtx.clearRect(0, 0, state.width, state.height);
    if (state.readingSlug) return;

    const fontSize = state.width < 640 ? 11 : 12;
    hudCtx.font = `500 ${fontSize}px "Noto Serif SC", "Songti SC", Georgia, serif`;
    hudCtx.textAlign = "center";
    hudCtx.textBaseline = "bottom";

    for (let i = 0; i < stones.length; i++) {
      const s = stones[i];
      const active = i === state.selected || i === state.hovered;
      if (state.selected >= 0 && !active) continue;

      const pos = projectWorld([s.x, STONE_H * 2.1 + s.lift + 0.14, s.z]);
      if (!pos) continue;

      const label = s.seal;
      const padX = 7;
      const boxH = 20;
      const tw = hudCtx.measureText(label).width;
      const boxW = tw + padX * 2;
      const bx = Math.round(pos.x - boxW / 2);
      const by = Math.round(pos.y - boxH);

      hudCtx.save();
      hudCtx.globalAlpha = active ? 0.96 : 0.62;
      hudCtx.fillStyle = active ? "rgba(14, 13, 12, 0.9)" : "rgba(14, 13, 12, 0.62)";
      hudCtx.fillRect(bx, by, boxW, boxH);

      hudCtx.strokeStyle = active ? "#e05a3f" : "rgba(236, 229, 213, 0.28)";
      hudCtx.lineWidth = 1;
      hudCtx.strokeRect(bx + 0.5, by + 0.5, boxW - 1, boxH - 1);

      hudCtx.fillStyle = active ? "#ece5d5" : "rgba(236, 229, 213, 0.82)";
      hudCtx.fillText(label, Math.round(pos.x), Math.round(pos.y - 4));
      hudCtx.restore();
    }
  }

  let lastTs = 0;
  function frame(ts) {
    const dt = Math.min((ts - lastTs) / 1000 || 0.016, 0.05);
    lastTs = ts;

    // Gentle idle drift when untouched
    if (!state.dragging && state.selected < 0 && !reducedMotion) {
      state.targetYaw += dt * 0.045;
    }

    const ease = reducedMotion ? 1.0 : 1.0 - Math.exp(-dt * 8.5);
    state.yaw += (state.targetYaw - state.yaw) * ease;
    state.pitch += (state.targetPitch - state.pitch) * ease;
    state.dist += (state.targetDist - state.dist) * ease;
    state.offsetX += (state.targetOffsetX - state.offsetX) * ease;

    computeCamera();

    for (let i = 0; i < stones.length; i++) {
      const s = stones[i];
      const targetLift = i === state.selected ? 0.23 : i === state.hovered ? 0.09 : 0.0;
      const targetHl = i === state.selected ? 1.0 : i === state.hovered ? 0.72 : 0.0;
      s.lift += (targetLift - s.lift) * ease;
      s.hl += (targetHl - s.hl) * ease;

      stoneUniformData[i * 4 + 0] = s.x;
      stoneUniformData[i * 4 + 1] = STONE_H + s.lift;
      stoneUniformData[i * 4 + 2] = s.z;
      stoneUniformData[i * 4 + 3] = s.isWhite;

      stateUniformData[i * 2 + 0] = s.lift;
      stateUniformData[i * 2 + 1] = s.hl;
    }

    gl.uniform2f(loc.uRes, canvas.width, canvas.height);
    gl.uniform3fv(loc.uCamPos, state.camPos);
    gl.uniform3fv(loc.uCamRight, state.camRight);
    gl.uniform3fv(loc.uCamUp, state.camUp);
    gl.uniform3fv(loc.uCamFwd, state.camFwd);
    gl.uniform1f(loc.uFovTan, state.fovTan);
    gl.uniform1f(loc.uTime, ts * 0.001);
    gl.uniform4fv(loc.uStones, stoneUniformData);
    gl.uniform2fv(loc.uStoneState, stateUniformData);

    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    drawHud();

    requestAnimationFrame(frame);
  }

  requestAnimationFrame(frame);
}

initGoBoard();
