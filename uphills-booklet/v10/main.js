/*
 * Coptic-bound booklet (exposed spine, chain stitch) in plain WebGL 2.
 * The 20 text pages are five folded sheets (one-sheet signatures); each is
 * sewn through its fold and linked to its neighbours by a chain stitch on the
 * open spine. The card covers hang on the thread through a hole near their
 * spine edge. Every leaf turns about its bound edge (x = 0); the vertex
 * shader rolls it over with radius uRb.
 *
 * Book space: the spine runs along +Y at x = 0; pages lie in the XY plane
 * with their printed front facing +Z.
 */
(async () => {
  'use strict';
  const loadingEl = document.getElementById('loading');
  // show failures on screen (phones have no console)
  const fail = (e) => {
    console.error(e);
    if (loadingEl) { loadingEl.classList.remove('done'); loadingEl.textContent = 'Could not show the booklet: ' + (e && e.message ? e.message : e); }
  };
  window.addEventListener('error', (e) => fail(e.error || e.message));
  window.addEventListener('unhandledrejection', (e) => fail(e.reason));
  // phones and tablets get smaller textures and a lighter render
  const MOBILE = Math.min(screen.width, screen.height) < 820 || matchMedia('(pointer: coarse)').matches;

  // Pages are pre-rendered from the PDF: pages/p01.jpg ... p24.jpg, printed
  // double-sided. Leaf k carries page 2k-1 on its front and 2k on its back.
  const PAGE_COUNT = 24;
  const pageSrc = (n) => `../pages/p${String(n).padStart(2, '0')}.jpg`;
  const loadImg = (src) => new Promise((res, rej) => {
    const im = new Image();
    im.onload = () => res(im);
    im.onerror = () => rej(new Error('Failed to load ' + src));
    im.src = src;
  });
  let firstPage;
  try { firstPage = await loadImg(pageSrc(1)); } catch (e) {
    document.getElementById('loading').textContent = 'Could not load the pages.';
    console.error(e);
    return;
  }
  const ASPECT = firstPage.naturalWidth / firstPage.naturalHeight;

  // ---------------------------------------------------------------- config
  const PX = 500;                 // design px per world unit (1 unit = 100 mm)
  const CW = 580;                 // content width of the original page (px)
  const BIND = 10;                // a little paper beyond the print at the fold
  const DW = CW + BIND, DH = Math.round(CW / ASPECT);
  const W = DW / PX, H = DH / PX; // leaf size in world units
  const HX = 0;                   // leaf space starts at the bound edge
  const HOLE_W = 17, HOLE_H = 23; // hole size in design px
  const PITCH = 0.0847;           // 3:1 Wire-O pitch (8.47 mm)
  const HOLES = (() => { const n = Math.floor((H - 0.14) / PITCH) + 1; return n % 2 ? n : n - 1; })();
  const R = 0.044;                // wire ring radius
  const WR = 0.0034;              // wire thickness (radius)
  const LEG = 0.0105;             // half spacing of the double wire
  const BASE_Z = -R * 0.6;        // where the closed stack sits on the ring
  const DROOP = 0.012;            // pages sag slightly away from the wire
  const BEND = 0.12;              // max page curl while turning
  const GROUND_Y = -H / 2 - 0.07;
  const HINGE = 0;                // leaves turn right at the fold
  const RB0 = 0.006;              // roll radius of the front cover at the spine
  const TR = 0.0024;              // thread radius (waxed linen, ~0.5 mm)
  const PAGE_T = 0.0055;          // text paper, a heavy uncoated stock
  const COVER_HOLE = 0.032;       // sewing holes in the boards, from the spine edge
  const STATIONS = 6;
  const STATION_Y = [...Array(STATIONS)].map((_, k) => (-H / 2 + 0.24) + (H - 0.48) * k / (STATIONS - 1));

  const PAPER = '#f2f0ea';

  const stage = document.getElementById('stage');
  const loading = document.getElementById('loading');
  const countEl = document.getElementById('count');
  const prevBtn = document.getElementById('prev');
  const nextBtn = document.getElementById('next');

  // ---------------------------------------------------------------- math
  const V3 = {
    sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
    add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
    scale: (a, s) => [a[0] * s, a[1] * s, a[2] * s],
    dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
    cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
    len: (a) => Math.hypot(a[0], a[1], a[2]),
    norm: (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
  };

  const M4 = {
    ident() { const m = new Float32Array(16); m[0] = m[5] = m[10] = m[15] = 1; return m; },
    mul(a, b) {
      const o = new Float32Array(16);
      for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
        o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
      }
      return o;
    },
    chain(...ms) { return ms.reduce((acc, m) => M4.mul(acc, m)); },
    trans(x, y, z) { const m = M4.ident(); m[12] = x; m[13] = y; m[14] = z; return m; },
    rotX(a) { const c = Math.cos(a), s = Math.sin(a), m = M4.ident(); m[5] = c; m[6] = s; m[9] = -s; m[10] = c; return m; },
    rotY(a) { const c = Math.cos(a), s = Math.sin(a), m = M4.ident(); m[0] = c; m[2] = -s; m[8] = s; m[10] = c; return m; },
    fromQuat([x, y, z, w]) {
      const m = M4.ident();
      m[0] = 1 - 2 * (y * y + z * z); m[1] = 2 * (x * y + z * w); m[2] = 2 * (x * z - y * w);
      m[4] = 2 * (x * y - z * w); m[5] = 1 - 2 * (x * x + z * z); m[6] = 2 * (y * z + x * w);
      m[8] = 2 * (x * z + y * w); m[9] = 2 * (y * z - x * w); m[10] = 1 - 2 * (x * x + y * y);
      return m;
    },
    persp(fovy, asp, n, f) {
      const t = 1 / Math.tan(fovy / 2), m = new Float32Array(16);
      m[0] = t / asp; m[5] = t; m[10] = (f + n) / (n - f); m[11] = -1; m[14] = 2 * f * n / (n - f);
      return m;
    },
    ortho(l, r, b, t, n, f) {
      const m = M4.ident();
      m[0] = 2 / (r - l); m[5] = 2 / (t - b); m[10] = -2 / (f - n);
      m[12] = -(r + l) / (r - l); m[13] = -(t + b) / (t - b); m[14] = -(f + n) / (f - n);
      return m;
    },
    lookAt(e, t, up) {
      const z = V3.norm(V3.sub(e, t)), x = V3.norm(V3.cross(up, z)), y = V3.cross(z, x);
      const m = M4.ident();
      m[0] = x[0]; m[4] = x[1]; m[8] = x[2];
      m[1] = y[0]; m[5] = y[1]; m[9] = y[2];
      m[2] = z[0]; m[6] = z[1]; m[10] = z[2];
      m[12] = -V3.dot(x, e); m[13] = -V3.dot(y, e); m[14] = -V3.dot(z, e);
      return m;
    },
    invert(m) {
      const inv = new Float32Array(16);
      inv[0] = m[5] * m[10] * m[15] - m[5] * m[11] * m[14] - m[9] * m[6] * m[15] + m[9] * m[7] * m[14] + m[13] * m[6] * m[11] - m[13] * m[7] * m[10];
      inv[4] = -m[4] * m[10] * m[15] + m[4] * m[11] * m[14] + m[8] * m[6] * m[15] - m[8] * m[7] * m[14] - m[12] * m[6] * m[11] + m[12] * m[7] * m[10];
      inv[8] = m[4] * m[9] * m[15] - m[4] * m[11] * m[13] - m[8] * m[5] * m[15] + m[8] * m[7] * m[13] + m[12] * m[5] * m[11] - m[12] * m[7] * m[9];
      inv[12] = -m[4] * m[9] * m[14] + m[4] * m[10] * m[13] + m[8] * m[5] * m[14] - m[8] * m[6] * m[13] - m[12] * m[5] * m[10] + m[12] * m[6] * m[9];
      inv[1] = -m[1] * m[10] * m[15] + m[1] * m[11] * m[14] + m[9] * m[2] * m[15] - m[9] * m[3] * m[14] - m[13] * m[2] * m[11] + m[13] * m[3] * m[10];
      inv[5] = m[0] * m[10] * m[15] - m[0] * m[11] * m[14] - m[8] * m[2] * m[15] + m[8] * m[3] * m[14] + m[12] * m[2] * m[11] - m[12] * m[3] * m[10];
      inv[9] = -m[0] * m[9] * m[15] + m[0] * m[11] * m[13] + m[8] * m[1] * m[15] - m[8] * m[3] * m[13] - m[12] * m[1] * m[11] + m[12] * m[3] * m[9];
      inv[13] = m[0] * m[9] * m[14] - m[0] * m[10] * m[13] - m[8] * m[1] * m[14] + m[8] * m[2] * m[13] + m[12] * m[1] * m[10] - m[12] * m[2] * m[9];
      inv[2] = m[1] * m[6] * m[15] - m[1] * m[7] * m[14] - m[5] * m[2] * m[15] + m[5] * m[3] * m[14] + m[13] * m[2] * m[7] - m[13] * m[3] * m[6];
      inv[6] = -m[0] * m[6] * m[15] + m[0] * m[7] * m[14] + m[4] * m[2] * m[15] - m[4] * m[3] * m[14] - m[12] * m[2] * m[7] + m[12] * m[3] * m[6];
      inv[10] = m[0] * m[5] * m[15] - m[0] * m[7] * m[13] - m[4] * m[1] * m[15] + m[4] * m[3] * m[13] + m[12] * m[1] * m[7] - m[12] * m[3] * m[5];
      inv[14] = -m[0] * m[5] * m[14] + m[0] * m[6] * m[13] + m[4] * m[1] * m[14] - m[4] * m[2] * m[13] - m[12] * m[1] * m[6] + m[12] * m[2] * m[5];
      inv[3] = -m[1] * m[6] * m[11] + m[1] * m[7] * m[10] + m[5] * m[2] * m[11] - m[5] * m[3] * m[10] - m[9] * m[2] * m[7] + m[9] * m[3] * m[6];
      inv[7] = m[0] * m[6] * m[11] - m[0] * m[7] * m[10] - m[4] * m[2] * m[11] + m[4] * m[3] * m[10] + m[8] * m[2] * m[7] - m[8] * m[3] * m[6];
      inv[11] = -m[0] * m[5] * m[11] + m[0] * m[7] * m[9] + m[4] * m[1] * m[11] - m[4] * m[3] * m[9] - m[8] * m[1] * m[7] + m[8] * m[3] * m[5];
      inv[15] = m[0] * m[5] * m[10] - m[0] * m[6] * m[9] - m[4] * m[1] * m[10] + m[4] * m[2] * m[9] + m[8] * m[1] * m[6] - m[8] * m[2] * m[5];
      let det = m[0] * inv[0] + m[1] * inv[4] + m[2] * inv[8] + m[3] * inv[12];
      det = det ? 1 / det : 0;
      for (let i = 0; i < 16; i++) inv[i] *= det;
      return inv;
    },
    point(m, p) {
      const x = p[0], y = p[1], z = p[2];
      const w = m[3] * x + m[7] * y + m[11] * z + m[15];
      return [(m[0] * x + m[4] * y + m[8] * z + m[12]) / w, (m[1] * x + m[5] * y + m[9] * z + m[13]) / w, (m[2] * x + m[6] * y + m[10] * z + m[14]) / w];
    },
    dir(m, d) {
      return [m[0] * d[0] + m[4] * d[1] + m[8] * d[2], m[1] * d[0] + m[5] * d[1] + m[9] * d[2], m[2] * d[0] + m[6] * d[1] + m[10] * d[2]];
    },
  };

  const Q = {
    axisAngle(ax, a) { const s = Math.sin(a / 2); const n = V3.norm(ax); return [n[0] * s, n[1] * s, n[2] * s, Math.cos(a / 2)]; },
    mul(a, b) {
      return [
        a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
        a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
        a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
        a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
      ];
    },
    norm(q) { const l = Math.hypot(q[0], q[1], q[2], q[3]) || 1; return q.map((v) => v / l); },
    slerp(a, b, t) {
      let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
      if (d < 0) { b = b.map((v) => -v); d = -d; }
      if (d > 0.9995) return Q.norm(a.map((v, i) => v + (b[i] - v) * t));
      const th = Math.acos(d), s = Math.sin(th);
      const wa = Math.sin((1 - t) * th) / s, wb = Math.sin(t * th) / s;
      return a.map((v, i) => v * wa + b[i] * wb);
    },
  };

  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const easeInOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const easeOut = (t) => 1 - Math.pow(1 - t, 3);

  function rng(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // ---------------------------------------------------------------- GL setup
  const canvas = document.createElement('canvas');
  stage.appendChild(canvas);
  const gl = canvas.getContext('webgl2', { antialias: true, alpha: true, premultipliedAlpha: true });
  if (!gl) {
    loading.textContent = 'This booklet needs WebGL 2.';
    return;
  }
  const aniso = gl.getExtension('EXT_texture_filter_anisotropic');
  // tall enough to stay sharp when zoomed in (the page JPGs are 2400 px tall)
  // phones: 1280 px keeps 24 page textures well inside mobile GPU memory
  const TEX_H = MOBILE ? 1280 : 2400;
  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); fail(new Error('the graphics memory ran out. Reload the page to try again.')); });
  const SCALE = Math.min(TEX_H, gl.getParameter(gl.MAX_TEXTURE_SIZE)) / DH;

  // ---------------------------------------------------------------- shaders
  const VS = `#version 300 es
  precision highp float;
  layout(location=0) in vec3 aPos;
  layout(location=1) in vec3 aNor;
  layout(location=2) in vec2 aUv;
  uniform mat4 uModel, uVP, uLightVP;
  uniform float uBend, uFaceZ, uTheta, uRb, uHinge;
  uniform int uKeepN;           // edge strips keep their own normals
  uniform vec3 uL;
  out vec3 vPos; out vec3 vNor; out vec2 vUv; out vec4 vLight;
  void main() {
    // fold the leaf over at the hinge: clamped strip, arc of radius uRb, flat rest
    float s = aPos.x - uHinge;
    vec3 T = vec3(1.0, 0.0, 0.0), B = vec3(aPos.x, aPos.y, 0.0);
    if (s > 0.0 && uTheta > 1e-4) {
      float Lb = uRb * uTheta, a = min(s / uRb, uTheta);
      T = vec3(cos(a), 0.0, sin(a));
      B = vec3(uHinge + uRb * sin(a), aPos.y, uRb * (1.0 - cos(a))) + T * max(s - Lb, 0.0);
    }
    vec3 Nf = vec3(-T.z, 0.0, T.x);
    float off = aPos.z + uFaceZ;
    vec3 n = aNor.x * T + vec3(0.0, aNor.y, 0.0) + aNor.z * Nf;
    if (uBend != 0.0 && s > 0.0) {
      float u = clamp(aPos.x / ${W.toFixed(5)}, 0.0, 1.0);
      off += uBend * u * u;
      if (uKeepN == 0) n = normalize(Nf - T * (2.0 * uBend * u / ${W.toFixed(5)}));
    }
    vec3 p = B + Nf * off;
    vec4 wp = uModel * vec4(p, 1.0);
    vec3 wn = normalize(mat3(uModel) * n);
    vPos = wp.xyz; vNor = wn; vUv = aUv;
    float side = dot(wn, uL) >= 0.0 ? 1.0 : -1.0;
    vLight = uLightVP * vec4(wp.xyz + wn * side * 0.006, 1.0);
  #ifdef SHADOW
    gl_Position = uLightVP * wp;
  #else
    gl_Position = uVP * wp;
  #endif
  }`;

  const POISSON = `const vec2 PD[16] = vec2[16](
    vec2(-0.94201624,-0.39906216), vec2(0.94558609,-0.76890725), vec2(-0.09418410,-0.92938870), vec2(0.34495938,0.29387760),
    vec2(-0.91588581,0.45771432), vec2(-0.81544232,-0.87912464), vec2(-0.38277543,0.27676845), vec2(0.97484398,0.75648379),
    vec2(0.44323325,-0.97511554), vec2(0.53742981,-0.47373420), vec2(-0.26496911,-0.41893023), vec2(0.79197514,0.19090188),
    vec2(-0.24188840,0.99706507), vec2(-0.81409955,0.91437590), vec2(0.19984126,0.78641367), vec2(0.14383161,-0.14100790));`;

  const FS = `#version 300 es
  precision highp float;
  in vec3 vPos; in vec3 vNor; in vec2 vUv; in vec4 vLight;
  uniform int uMode;            // 0 paper, 1 wire, 2 ground shadow, 3 card edge
  uniform sampler2D uTex, uGrain, uMask;   // uMask: r = hot foil, g = white ink
  uniform vec3 uFoil, uEdgeCol, uThread;
  uniform float uFoilAmt;
  uniform highp sampler2D uShadow;
  uniform vec3 uL, uEye;
  uniform vec2 uGrainRep;
  uniform float uGrainAmt;
  out vec4 frag;
  ${POISSON}
  const float TEXEL = 1.0 / 2048.0;

  float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

  // contact-hardening soft shadow (PCSS-lite)
  float shadow(vec4 lp) {
    vec3 c = lp.xyz / lp.w * 0.5 + 0.5;
    if (c.x < 0.0 || c.x > 1.0 || c.y < 0.0 || c.y > 1.0 || c.z > 1.0) return 1.0;
    float d = c.z - 0.0004;
    float a = hash(gl_FragCoord.xy) * 6.2831853;
    mat2 rot = mat2(cos(a), sin(a), -sin(a), cos(a));
    float sum = 0.0, cnt = 0.0;
    for (int i = 0; i < 16; i++) {
      float z = texture(uShadow, c.xy + rot * PD[i] * (18.0 * TEXEL)).r;
      if (z < d) { sum += z; cnt += 1.0; }
    }
    if (cnt < 0.5) return 1.0;
    float pen = clamp((d - sum / cnt) * 0.30, 1.2 * TEXEL, 34.0 * TEXEL);
    float lit = 0.0;
    for (int i = 0; i < 16; i++) {
      float z = texture(uShadow, c.xy + rot * PD[i] * pen).r;
      lit += z < d ? 0.0 : 1.0;
    }
    return lit / 16.0;
  }

  vec3 studio(vec3 r, float sh) {
    vec3 L = normalize(uL);
    vec3 base = mix(vec3(0.06), vec3(0.46, 0.46, 0.45), smoothstep(-0.4, 0.9, r.y));
    float box = smoothstep(0.88, 0.98, dot(r, L)) * 2.2 * mix(0.25, 1.0, sh);
    float fill = smoothstep(0.80, 0.95, dot(r, normalize(vec3(0.75, 0.35, 0.55)))) * 0.9;
    float strip = smoothstep(0.93, 0.99, dot(r, normalize(vec3(0.0, 0.25, 1.0)))) * 0.6;
    return base + vec3(box + fill + strip);
  }

  vec3 tone(vec3 c) {
    // linear through the midtones, soft shoulder for highlights
    vec3 k = max(c - 0.78, 0.0);
    return min(c, 0.78) + (1.0 - exp(-k * 4.5)) * 0.22;
  }

  void main() {
    vec3 L = normalize(uL);
    vec3 V = normalize(uEye - vPos);
    float fd = gl_FrontFacing ? 1.0 : -1.0;
    vec3 N = normalize(vNor) * fd;
    float sh = shadow(vLight);
    vec3 col;

    if (uMode == 2) {
      float fade = smoothstep(3.4, 1.2, length(vPos.xz));
      frag = vec4(0.0, 0.0, 0.0, (1.0 - sh) * 0.42 * fade);
      return;
    }

    if (uMode == 0 || uMode == 3) {
      vec4 tex = uMode == 3 ? vec4(uEdgeCol, 1.0) : texture(uTex, vUv);
      if (tex.a < 0.5) discard;
      vec2 m = uMode == 3 ? vec2(0.0) : texture(uMask, vUv).rg;
      float foil = m.r * uFoilAmt;
      // paper tooth: bump from a tiling grain texture. Foil is pressed in
      // (debossed, which lights its edges), flattens most of the tooth and
      // carries its own fine crinkle; white ink sits slightly proud.
      float g = texture(uGrain, vUv * uGrainRep).r;
      float crinkle = texture(uGrain, vUv * uGrainRep * 0.37 + 0.31).r;
      float h = g * uGrainAmt * (1.0 - foil * 0.7) - foil * 0.0005 + crinkle * foil * 0.0003 + m.g * 0.0003;
      vec3 dpx = dFdx(vPos), dpy = dFdy(vPos);
      vec3 r1 = cross(dpy, N), r2 = cross(N, dpx);
      float det = dot(dpx, r1) * fd;
      vec3 grad = sign(det) * (dFdx(h) * r1 + dFdy(h) * r2);
      vec3 Nb = normalize(abs(det) * N - grad);
      if (abs(det) < 1e-12) Nb = N;

      float ndl = dot(Nb, L);
      vec3 key = vec3(1.0, 0.972, 0.935) * max(ndl, 0.0) * sh * 0.66;
      vec3 through = vec3(1.0, 0.95, 0.86) * max(-dot(N, L), 0.0) * sh * 0.16;   // light through thin paper
      vec3 amb = mix(vec3(0.36, 0.352, 0.342), vec3(0.47, 0.475, 0.48), Nb.y * 0.5 + 0.5);
      col = tex.rgb * (key + amb + through);
      vec3 hv = normalize(L + V);
      col += pow(max(dot(Nb, hv), 0.0), 14.0) * (0.028 + m.g * 0.05) * sh;

      if (foil > 0.002) {
        // metal: mirror the studio, tinted by the foil colour, plus a tight
        // glint from the key light. It goes bright or dark as the book turns.
        vec3 r = reflect(-V, Nb);
        float ndv = max(dot(Nb, V), 0.0);
        vec3 F = uFoil + (1.0 - uFoil) * pow(1.0 - ndv, 5.0);
        vec3 env = studio(r, sh) * 0.55;
        float glint = pow(max(dot(Nb, hv), 0.0), 90.0) * 5.0 * sh;
        float sheen = pow(max(dot(Nb, hv), 0.0), 6.0) * 0.5 * sh;
        vec3 metal = F * (env + glint + sheen) + uFoil * amb * 0.06;
        col = mix(col, metal, clamp(foil, 0.0, 1.0));
      }
    } else if (uMode == 4) {
      // waxed linen thread: twisted plies, matte with a soft sheen
      float tw = 0.5 + 0.5 * sin(6.2831853 * (vUv.y * 2.0 + vUv.x * 210.0));
      float ndl = max(dot(N, L), 0.0);
      vec3 c = uThread * (0.78 + 0.22 * tw);
      col = c * (vec3(1.0, 0.972, 0.935) * ndl * sh * 0.72 + mix(vec3(0.30), vec3(0.45), N.y * 0.5 + 0.5));
      col += pow(max(dot(N, normalize(L + V)), 0.0), 16.0) * 0.06 * sh * (0.4 + tw);
    } else {
      vec3 r = reflect(-V, N);
      float f = 0.6 + 0.4 * pow(1.0 - max(dot(N, V), 0.0), 5.0);
      col = studio(r, sh) * vec3(0.74, 0.74, 0.75) * f;
      col *= mix(0.55, 1.0, sh);
    }

    col = tone(col);
    col = pow(col, vec3(1.0 / 2.2));
    col += (hash(gl_FragCoord.xy + 7.0) - 0.5) / 255.0;
    frag = vec4(col, 1.0);
  }`;

  const FS_SHADOW = `#version 300 es
  precision highp float;
  in vec2 vUv;
  uniform int uMode;
  uniform sampler2D uTex;
  out vec4 frag;
  void main() {
    if (uMode == 0 && texture(uTex, vUv).a < 0.5) discard;
    frag = vec4(1.0);
  }`;

  function compile(type, src) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }
  function program(vs, fs) {
    const p = gl.createProgram();
    gl.attachShader(p, compile(gl.VERTEX_SHADER, vs));
    gl.attachShader(p, compile(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {};
    const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) {
      const name = gl.getActiveUniform(p, i).name;
      u[name] = gl.getUniformLocation(p, name);
    }
    return { p, u };
  }
  const progMain = program(VS, FS);
  const progShadow = program(VS.replace('precision highp float;', 'precision highp float;\n#define SHADOW'), FS_SHADOW);

  // ---------------------------------------------------------------- geometry
  function makeMesh(pos, nor, uv, idx) {
    const vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    const put = (data, loc, size) => {
      const b = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, b);
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
    };
    put(pos, 0, 3); put(nor, 1, 3); put(uv, 2, 2);
    const ib = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return { vao, count: idx.length, type: idx instanceof Uint32Array ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT };
  }

  function planeMesh(nx, ny) {
    const pos = [], nor = [], uv = [], idx = [];
    for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) {
      const u = i / nx, v = j / ny;
      pos.push(u * W - HX, (v - 0.5) * H, 0);
      nor.push(0, 0, 1);
      uv.push(u, v);
    }
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const a = j * (nx + 1) + i, b = a + 1, c = a + nx + 1, d = c + 1;
      idx.push(a, b, d, a, d, c);
    }
    return makeMesh(new Float32Array(pos), new Float32Array(nor), new Float32Array(uv), new Uint16Array(idx));
  }

  const holeY = [...Array(HOLES)].map((_, k) => (k - (HOLES - 1) / 2) * PITCH);

  // Wire-O: one continuous wire forming a hairpin loop through every hole.
  function wirePoints() {
    const g = 0.2, c = 0.16;
    const A = -Math.PI / 2 + g, B = A + 2 * Math.PI - 2 * g;
    const pts = [];
    const add = (a, y) => pts.push([R * Math.cos(a), y, R * Math.sin(a)]);
    const bez = (p0, p1, p2, p3, n) => {
      for (let i = 1; i <= n; i++) {
        const t = i / n, s = 1 - t;
        const k0 = s * s * s, k1 = 3 * s * s * t, k2 = 3 * s * t * t, k3 = t * t * t;
        add(k0 * p0[0] + k1 * p1[0] + k2 * p2[0] + k3 * p3[0], k0 * p0[1] + k1 * p1[1] + k2 * p2[1] + k3 * p3[1]);
      }
    };
    const arc = (a0, a1, y, n, skipFirst) => {
      for (let i = skipFirst ? 1 : 0; i <= n; i++) add(lerp(a0, a1, i / n), y);
    };
    let prevTop = null;
    holeY.forEach((yk, k) => {
      const y1 = yk - LEG, y2 = yk + LEG;
      if (prevTop !== null) bez([A + c, prevTop], [A + c - c * 1.4, prevTop], [A + c - c * 1.4, y1], [A + c, y1], 14);
      arc(A + c, B, y1, 96, k > 0);
      bez([B, y1], [B + c * 1.4, y1], [B + c * 1.4, y2], [B, y2], 14);
      arc(B, A + c, y2, 96, true);
      prevTop = y2;
    });
    return pts;
  }

  function tubeMesh(pts, radius, radial) {
    const n = pts.length;
    const pos = new Float32Array(n * radial * 3), nor = new Float32Array(n * radial * 3), uv = new Float32Array(n * radial * 2);
    let N = null, len = 0;
    for (let i = 0; i < n; i++) {
      const T = V3.norm(V3.sub(pts[Math.min(n - 1, i + 1)], pts[Math.max(0, i - 1)]));
      if (!N) {
        const ref = Math.abs(T[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0];
        N = V3.norm(V3.cross(ref, T));
      } else {
        N = V3.norm(V3.sub(N, V3.scale(T, V3.dot(N, T))));
      }
      const Bv = V3.cross(T, N);
      if (i > 0) len += V3.len(V3.sub(pts[i], pts[i - 1]));
      for (let j = 0; j < radial; j++) {
        uv[(i * radial + j) * 2] = len; uv[(i * radial + j) * 2 + 1] = j / radial;
        const a = (j / radial) * Math.PI * 2;
        const d = V3.add(V3.scale(N, Math.cos(a)), V3.scale(Bv, Math.sin(a)));
        const o = (i * radial + j) * 3;
        pos[o] = pts[i][0] + d[0] * radius; pos[o + 1] = pts[i][1] + d[1] * radius; pos[o + 2] = pts[i][2] + d[2] * radius;
        nor[o] = d[0]; nor[o + 1] = d[1]; nor[o + 2] = d[2];
      }
    }
    const idx = new Uint32Array((n - 1) * radial * 6);
    let k = 0;
    for (let i = 0; i < n - 1; i++) for (let j = 0; j < radial; j++) {
      const a = i * radial + j, b = i * radial + ((j + 1) % radial), c = a + radial, d = b + radial;
      idx[k++] = a; idx[k++] = c; idx[k++] = b; idx[k++] = b; idx[k++] = c; idx[k++] = d;
    }
    return makeMesh(pos, nor, uv, idx);
  }

  const leafMesh = planeMesh(220, 4);   // fine in x so the fold is smooth

  // the four cut edges of a card cover (thickness t, centred on z = 0)
  function edgeMesh(t, nx) {
    const pos = [], nor = [], uv = [], idx = [];
    const x0 = -HX, x1 = W - HX, y0 = -H / 2, y1 = H / 2, z0 = -t / 2, z1 = t / 2;
    const strip = (pts, n) => {
      // pts: list of [x, y] along the edge; extrude in z
      const b = pos.length / 3;
      pts.forEach(([x, y]) => {
        pos.push(x, y, z0, x, y, z1);
        nor.push(...n, ...n);
        uv.push(0, 0, 0, 0);
      });
      for (let i = 0; i < pts.length - 1; i++) {
        const a = b + i * 2;
        idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3);
      }
    };
    const along = (ya) => [...Array(nx + 1)].map((_, i) => [lerp(x0, x1, i / nx), ya]);
    strip(along(y0), [0, -1, 0]);
    strip(along(y1), [0, 1, 0]);
    strip([[x1, y0], [x1, y1]], [1, 0, 0]);
    strip([[x0, y0], [x0, y1]], [-1, 0, 0]);
    return makeMesh(new Float32Array(pos), new Float32Array(nor), new Float32Array(uv), new Uint16Array(idx));
  }
  const CARD_T = 0.0065;          // ~0.65 mm card (slightly exaggerated so it reads)
  const cardEdgeMesh = edgeMesh(CARD_T, 220);
  const pageEdgeMesh = edgeMesh(PAGE_T * 0.9, 220);   // heavy text stock shows its edges too
  const groundMesh = makeMesh(
    new Float32Array([-8, 0, -8, 8, 0, -8, 8, 0, 8, -8, 0, 8]),
    new Float32Array([0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0]),
    new Float32Array(8),
    new Uint16Array([0, 2, 1, 0, 3, 2]),
  );

  // ---------------------------------------------------------------- shadow map
  const SHADOW_SIZE = 2048;       // the shader's TEXEL assumes this size
  const shadowTex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, shadowTex);
  gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SHADOW_SIZE, SHADOW_SIZE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const shadowFbo = gl.createFramebuffer();
  gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFbo);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadowTex, 0);
  gl.drawBuffers([gl.NONE]);
  gl.readBuffer(gl.NONE);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);

  const LIGHT = V3.norm([-0.5, 0.62, 0.78]);
  const lightVP = M4.mul(M4.ortho(-2.6, 2.6, -2.6, 2.6, 0.5, 12.5), M4.lookAt(V3.scale(LIGHT, 6.5), [0, 0, 0], [0, 1, 0]));

  // ---------------------------------------------------------------- textures
  function uploadCanvas(c, srgb, repeat) {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.texImage2D(gl.TEXTURE_2D, 0, srgb ? gl.SRGB8_ALPHA8 : gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, c);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    const wrap = repeat ? gl.REPEAT : gl.CLAMP_TO_EDGE;
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, wrap);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, wrap);
    if (aniso) gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(8, gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
    return t;
  }

  // iOS Safari caps total canvas memory and frees it late: shrink every
  // scratch canvas to 0x0 as soon as it has been used
  const freeCanvas = (c) => { if (c) { c.width = 0; c.height = 0; } };
  function uploadTemp(c, srgb) { const t = uploadCanvas(c, srgb); freeCanvas(c); return t; }

  function noiseCanvas(w, h, rand, amp) {
    const c = document.createElement('canvas');
    c.width = w; c.height = h;
    const x = c.getContext('2d');
    const img = x.createImageData(w, h);
    for (let i = 0; i < w * h; i++) {
      const v = 128 + (rand() - 0.5) * amp;
      img.data[i * 4] = img.data[i * 4 + 1] = img.data[i * 4 + 2] = v;
      img.data[i * 4 + 3] = 255;
    }
    x.putImageData(img, 0, 0);
    return c;
  }

  // tiling height map for the paper tooth (box-blurred so it wraps cleanly)
  function grainCanvas() {
    const n = 256, rand = rng(7);
    const raw = new Float32Array(n * n).map(() => rand());
    const out = new Float32Array(n * n);
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      let s = 0;
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) s += raw[((y + dy + n) % n) * n + ((x + dx + n) % n)];
      out[y * n + x] = s / 9 * 0.7 + raw[y * n + x] * 0.3;
    }
    const c = document.createElement('canvas');
    c.width = c.height = n;
    const x = c.getContext('2d');
    const img = x.createImageData(n, n);
    for (let i = 0; i < n * n; i++) {
      const v = clamp((out[i] - 0.5) * 2.4 + 0.5, 0, 1) * 255;
      img.data[i * 4] = img.data[i * 4 + 1] = img.data[i * 4 + 2] = v;
      img.data[i * 4 + 3] = 255;
    }
    x.putImageData(img, 0, 0);
    return c;
  }

  function makeCanvas() {
    const c = document.createElement('canvas');
    c.width = Math.round(DW * SCALE);
    c.height = Math.round(DH * SCALE);
    const x = c.getContext('2d');
    x.scale(SCALE, SCALE);
    return [c, x];
  }

  // uncoated stock: cloudy formation, fine tooth, a few fibres
  function paperize(x, seed, strength) {
    const rand = rng(seed);
    x.save();
    x.globalCompositeOperation = 'soft-light';
    x.imageSmoothingEnabled = true;
    x.globalAlpha = 0.28 * strength;
    x.drawImage(noiseCanvas(30, 74, rand, 60), 0, 0, DW, DH);
    x.globalAlpha = 0.35 * strength;
    x.drawImage(noiseCanvas(120, 296, rand, 50), 0, 0, DW, DH);
    x.globalAlpha = 0.5 * strength;
    const pat = x.createPattern(noiseCanvas(256, 256, rand, 46), 'repeat');
    pat.setTransform(new DOMMatrix([1 / SCALE, 0, 0, 1 / SCALE, 0, 0]));
    x.fillStyle = pat;
    x.fillRect(0, 0, DW, DH);
    x.restore();

    x.save();
    x.lineCap = 'round';
    for (let i = 0; i < 700; i++) {
      const px = rand() * DW, py = rand() * DH, len = 3 + rand() * 11, a = rand() * Math.PI * 2;
      const bend = (rand() - 0.5) * 4;
      x.strokeStyle = rand() < 0.6 ? 'rgba(120,108,90,0.06)' : 'rgba(255,255,255,0.18)';
      x.lineWidth = 0.25 + rand() * 0.35;
      x.beginPath();
      x.moveTo(px, py);
      x.quadraticCurveTo(px + Math.cos(a) * len / 2 - Math.sin(a) * bend, py + Math.sin(a) * len / 2 + Math.cos(a) * bend, px + Math.cos(a) * len, py + Math.sin(a) * len);
      x.stroke();
    }
    x.restore();
  }

  // sewing holes in the boards (the thread covers most of each)
  function punchHoles(x) {
    x.save();
    x.fillStyle = 'rgba(28,22,18,0.6)';
    for (const yk of STATION_Y) {
      x.beginPath();
      x.arc(COVER_HOLE * PX, DH / 2 - yk * PX, 2.6, 0, Math.PI * 2);
      x.fill();
    }
    x.restore();
  }

  // ---------------------------------------------------------------- leaves
  // Back sides are stored mirrored so they read correctly from behind.
  function placePage(x, img, back) {
    x.save();
    if (back) { x.translate(DW, 0); x.scale(-1, 1); } else x.translate(BIND, 0);
    x.drawImage(img, 0, 0, CW, DH);
    x.restore();
  }

  // the printed page is multiplied into the stock, so the paper colour and
  // tooth show through; the other side shows faintly through thin paper
  // a few sheets of blank stock are made once and reused for every side
  const stockCache = new Map();
  function stock(seed, grain, color = PAPER) {
    const key = (seed % 4) + ':' + grain + ':' + color;
    if (!stockCache.has(key)) {
      const [c, x] = makeCanvas();
      x.fillStyle = color;
      x.fillRect(0, 0, DW, DH);
      paperize(x, 11 + (seed % 4), grain);
      stockCache.set(key, c);
    }
    return stockCache.get(key);
  }

  function sideCanvas(own, ownBack, through, throughBack, throughA, seed, grain, color) {
    const [c, x] = makeCanvas();
    x.drawImage(stock(seed, grain, color), 0, 0, DW, DH);
    x.globalCompositeOperation = 'multiply';
    if (through) { x.globalAlpha = throughA; placePage(x, through, throughBack); x.globalAlpha = 1; }
    if (own) placePage(x, own, ownBack);
    x.globalCompositeOperation = 'source-over';
    if (color) punchHoles(x);     // only the boards are pierced; text pages are sewn through the fold
    return c;
  }

  // ---------------------------------------------------------------- cover finishes
  // Type on the covers is lifted out of the page as a coverage mask. On the
  // front it becomes hot foil (the ink is knocked out and the shader draws
  // metal); on the back it can become opaque white ink on dark card.
  const CARD = '#efece4';          // white board (also the inside of the dyed duplex boards)
  const CARDS = { white: CARD, olive: '#5e6a4c', brown: '#4a3a2d' };
  const EDGES = { white: CARD, olive: '#a3a78f', brown: '#9d8f7d' };
  const WHITE_INK = [244, 240, 231];
  const FOILS = { gold: [0.92, 0.66, 0.24], silver: [0.9, 0.91, 0.93] };

  // coverage mask from a page: cov(lum, u, v) gives 0..1 per pixel
  function pageMask(img, rgb, cov) {
    const c = document.createElement('canvas');
    c.width = img.naturalWidth; c.height = img.naturalHeight;
    const x = c.getContext('2d', { willReadFrequently: true });
    x.drawImage(img, 0, 0);
    const d = x.getImageData(0, 0, c.width, c.height), p = d.data;
    for (let i = 0; i < c.width * c.height; i++) {
      const o = i * 4;
      const lum = 0.299 * p[o] + 0.587 * p[o + 1] + 0.114 * p[o + 2];
      const a = cov(lum, (i % c.width) / c.width, ((i / c.width) | 0) / c.height);
      p[o] = rgb[0]; p[o + 1] = rgb[1]; p[o + 2] = rgb[2]; p[o + 3] = a * 255;
    }
    x.putImageData(d, 0, 0);
    return c;
  }
  // dark type on a light page; optionally only outside a rectangle
  const typeCov = (outside) => (lum, u, v) => (outside && inRect(outside, u, v) ? 0 : clamp((236 - lum) / 140, 0, 1));
  const textMask = (img, rgb) => pageMask(img, rgb, typeCov(null));
  const inRect = (r, u, v) => u >= r[0] && u <= r[2] && v >= r[1] && v <= r[3];
  // the photo on the front cover (fractions of the page), from p01
  const PHOTO = [40 / 900, 40 / 2400, 860 / 900, 746 / 2400];
  const PHOTO_IN = [44 / 900, 44 / 2400, 856 / 900, 742 / 2400];   // inset, so the photo's edge is not foiled

  // the page with its masked areas painted out (no ink there)
  function knockOut(img, masks) {
    const c = document.createElement('canvas');
    c.width = img.naturalWidth; c.height = img.naturalHeight;
    const x = c.getContext('2d');
    x.drawImage(img, 0, 0);
    for (const mask of masks) {
      const w = document.createElement('canvas');
      w.width = c.width; w.height = c.height;
      const wx = w.getContext('2d');
      wx.drawImage(mask, 0, 0);
      wx.globalCompositeOperation = 'source-in';
      wx.fillStyle = '#fff';
      wx.fillRect(0, 0, w.width, w.height);
      x.drawImage(w, 0, 0);
      freeCanvas(w);
    }
    return c;
  }
  function maskTexture(masks, back) {
    const [c, x] = makeCanvas();
    x.fillStyle = '#000';
    x.fillRect(0, 0, DW, DH);
    x.globalCompositeOperation = 'lighter';
    for (const m of masks) placePage(x, m, back);
    return uploadTemp(c, false);
  }
  const zeroMask = (() => {
    const c = document.createElement('canvas');
    c.width = c.height = 1;
    const x = c.getContext('2d');
    x.fillStyle = '#000'; x.fillRect(0, 0, 1, 1);
    return uploadCanvas(c, false);
  })();

  // fixed finish (the option panel is gone): brown board, silver foil on the
  // type and on the photo's highlights, white base under the photo, white ink
  // on the back cover, flax-coloured linen thread
  const finish = { card: 'brown', foil: 'silver', text: 'foil', photo: 'base', photofoil: 'on', back: 'white' };
  const THREAD = '#a8875a';     // waxed linen, natural flax: reads on the cream folds and the brown board
  const PAPER_EDGE = '#e7e2d7';

  const LEAF_COUNT = PAGE_COUNT / 2;
  const leaves = [...Array(LEAF_COUNT)].map((_, i) => {
    const cover = i === 0 || i === LEAF_COUNT - 1;
    return { i, cover, thick: cover ? CARD_T : PAGE_T, front: 2 * i + 1, back: 2 * i + 2, t: 0, anim: null, dir: 1, bendDir: 1, bend: 0, model: null, maskFront: zeroMask, maskBack: zeroMask, edge: cover ? CARD : PAPER_EDGE };
  });
  {
    let below = 0;
    for (let i = leaves.length - 1; i >= 0; i--) { leaves[i].zR = BASE_Z + below + leaves[i].thick / 2; below += leaves[i].thick; }
  }

  // ---------------------------------------------------------------- sewing
  function fillet(pts, rf, n = 8) {
    const out = [pts[0]];
    for (let i = 1; i < pts.length - 1; i++) {
      const a = pts[i - 1], b = pts[i], c = pts[i + 1];
      const r1 = Math.min(rf, V3.len(V3.sub(a, b)) * 0.45), r2 = Math.min(rf, V3.len(V3.sub(c, b)) * 0.45);
      const p0 = V3.add(b, V3.scale(V3.norm(V3.sub(a, b)), r1)), p2 = V3.add(b, V3.scale(V3.norm(V3.sub(c, b)), r2));
      for (let k = 0; k <= n; k++) {
        const t = k / n, s = 1 - t;
        out.push(V3.add(V3.add(V3.scale(p0, s * s), V3.scale(b, 2 * s * t)), V3.scale(p2, t * t)));
      }
    }
    out.push(pts[pts.length - 1]);
    return out;
  }
  // smooth curve through control points (centripetal enough for short loops)
  function spline(pts, n = 10) {
    const out = [];
    const P = (i) => pts[clamp(i, 0, pts.length - 1)];
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = P(i - 1), p1 = P(i), p2 = P(i + 1), p3 = P(i + 2);
      for (let k = i ? 1 : 0; k <= n; k++) {
        const t = k / n, t2 = t * t, t3 = t2 * t;
        out.push([0, 1, 2].map((c) => 0.5 * ((2 * p1[c]) + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2 + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3)));
      }
    }
    return out;
  }

  // Along the spine, from the front cover down: the front board, five
  // one-sheet signatures (leaves 1+2, 3+4, ... 9+10) and the back board.
  const FOLD_X = PAGE_T * 0.8;    // how far a fold bulges out of the spine
  const units = [{ z: leaves[0].zR, x: 0 }];
  for (let k = 1; k < LEAF_COUNT - 1; k += 2) units.push({ z: (leaves[k].zR + leaves[k + 1].zR) / 2, x: -FOLD_X });
  units.push({ z: leaves[LEAF_COUNT - 1].zR, x: 0 });

  // the folds of the five sheets, seen on the open spine
  const foldMesh = (() => {
    const pos = [], nor = [], idx = [];
    const n = 14, a = PAGE_T / 2;
    for (const u of units.slice(1, -1)) {
      const b = pos.length / 3;
      for (let i = 0; i <= n; i++) {
        const f = -Math.PI / 2 + Math.PI * i / n, c = Math.cos(f), s = Math.sin(f);
        const nn = V3.norm([-c / FOLD_X, 0, s / a]);
        for (const y of [-H / 2, H / 2]) { pos.push(-FOLD_X * c, y, u.z + a * s); nor.push(...nn); }
      }
      for (let i = 0; i < n; i++) { const o = b + i * 2; idx.push(o, o + 2, o + 1, o + 1, o + 2, o + 3); }
    }
    return makeMesh(new Float32Array(pos), new Float32Array(nor), new Float32Array(pos.length / 3 * 2), new Uint16Array(idx));
  })();

  // Chain stitch: at every station each unit sends out a loop that reaches
  // back over the gap and tucks under the loop of the unit above, so the
  // loops lock into a chain running across the spine.
  const chainMeshes = (() => {
    const e = TR * 2.3, meshes = [];
    const ux = (u) => u.x - TR * 0.9;
    for (const ys of STATION_Y) {
      for (let k = 1; k < units.length; k++) {
        const u = units[k], p = units[k - 1], dz = p.z - u.z;
        const xk = ux(u), xp = ux(p), xm = Math.min(xk, xp) - TR * 0.9;
        const pts = [
          [u.x + TR * 0.4, ys - e * 0.8, u.z],
          [xk, ys - e, u.z + dz * 0.08],
          [xm, ys - e * 1.05, u.z + dz * 0.5],
          [xp - TR * 0.35, ys - e * 0.45, p.z + dz * 0.12],
          [xp - TR * 0.35, ys + e * 0.45, p.z + dz * 0.12],
          [xm, ys + e * 1.05, u.z + dz * 0.5],
          [xk, ys + e, u.z + dz * 0.08],
          [u.x + TR * 0.4, ys + e * 0.8, u.z],
        ];
        meshes.push(tubeMesh(spline(pts, 8), TR, 8));
      }
    }
    return meshes;
  })();

  // on each board: from the hole over the outside to the spine edge, round
  // the edge and back to the hole on the inside (board space, so the thread
  // turns with the board)
  const coverThread = (() => {
    const zf = CARD_T / 2 + TR * 0.75, xe = -TR * 0.8;
    return STATION_Y.map((y) => tubeMesh(fillet([[COVER_HOLE, y, 0], [COVER_HOLE, y, zf], [xe, y, zf], [xe, y, -zf], [COVER_HOLE, y, -zf], [COVER_HOLE, y, 0]], TR * 1.4), TR, 8));
  })();

  // blank paper until a leaf's pages have loaded
  const blank = uploadCanvas(sideCanvas(null, false, null, false, 0, 3, 1), true);
  leaves.forEach((lf) => { lf.texFront = blank; lf.texBack = blank; });

  // decoded page images are dropped as soon as their leaf is built
  const pageImgs = [...Array(PAGE_COUNT)].map((_, i) => (i === 0 ? Promise.resolve(firstPage) : loadImg(pageSrc(i + 1))));
  firstPage = null;
  const idle = () => new Promise((r) => (window.requestIdleCallback ? requestIdleCallback(r, { timeout: 120 }) : setTimeout(r, 16)));

  async function buildLeaf(lf) {
    let f = null, b = null;
    try { [f, b] = await Promise.all([pageImgs[lf.front - 1], pageImgs[lf.back - 1]]); } catch (e) { console.warn(e); }
    pageImgs[lf.front - 1] = pageImgs[lf.back - 1] = null;
    if (!lf.cover) {
      lf.texFront = uploadTemp(sideCanvas(f, false, b, true, 0.03, 11 + lf.i * 2, 1), true);
      await idle();
      lf.texBack = uploadTemp(sideCanvas(b, true, f, false, 0.03, 12 + lf.i * 2, 1), true);
      return;
    }
    // covers are opaque duplex board: coloured outside, white inside, no
    // show-through and a little more tooth
    const g = 1.25;
    if (lf.i === 0) {
      lf.texBack = uploadTemp(sideCanvas(b, true, null, false, 0, 12, g, CARD), true);
      if (f) {
        await idle();
        const textM = pageMask(f, [255, 0, 0], typeCov(PHOTO));
        await idle();
        // the lightest parts of the photo: the ring and the bright village inside it
        const photoM = pageMask(f, [255, 0, 0], (lum, u, v) => (inRect(PHOTO_IN, u, v) ? clamp((lum - 146) / 30, 0, 1) : 0));
        await idle();
        buildFront(f, [textM, photoM]);
        freeCanvas(textM); freeCanvas(photoM);
      }
    } else {
      lf.texFront = uploadTemp(sideCanvas(f, false, null, false, 0, 33, g, CARD), true);
      if (b) {
        await idle();
        const whiteM = textMask(b, WHITE_INK), greenM = textMask(b, [0, 255, 0]);
        buildBack(whiteM, greenM);
        freeCanvas(whiteM); freeCanvas(greenM);
      }
    }
  }

  function buildFront(f, outs) {
    const card = CARDS[finish.card];
    const [c, x] = makeCanvas();
    x.drawImage(stock(11, 1.25, card), 0, 0, DW, DH);
    // white underprint below the photo so it keeps its colour on dark board
    x.fillStyle = 'rgba(244,242,236,0.97)';
    x.fillRect(BIND + PHOTO[0] * CW, PHOTO[1] * DH, (PHOTO[2] - PHOTO[0]) * CW, (PHOTO[3] - PHOTO[1]) * DH);
    x.globalCompositeOperation = 'multiply';
    const ko = knockOut(f, outs);
    placePage(x, ko, false);
    freeCanvas(ko);
    x.globalCompositeOperation = 'source-over';
    punchHoles(x);
    const fl = leaves[0];
    fl.texFront = uploadTemp(c, true);
    fl.maskFront = maskTexture(outs, false);
    fl.edge = EDGES[finish.card];
  }

  function buildBack(whiteM, greenM) {
    const bl = leaves[leaves.length - 1];
    const [c, x] = makeCanvas();
    x.drawImage(stock(12, 1.25, CARDS[finish.card]), 0, 0, DW, DH);
    x.globalAlpha = 0.94;
    placePage(x, whiteM, true);
    x.globalAlpha = 1;
    punchHoles(x);
    bl.texBack = uploadTemp(c, true);
    bl.maskBack = maskTexture([greenM], true);
    bl.edge = EDGES[finish.card];
  }

  const hexRgb = (h) => [1, 3, 5].map((i) => Math.pow(parseInt(h.slice(i, i + 2), 16) / 255, 2.2));
  const grainTex = uploadCanvas(grainCanvas(), false, true);

  // ---------------------------------------------------------------- scene state
  // Rotation: grab and spin with momentum; on release the book coasts to a
  // stop and stays where it was left. Turning a page, or double-clicking the
  // background, eases it back to the resting pose. While resting the book
  // leans slightly toward the pointer.
  // Closed, the book stands like the Stripe Press books: turned so the
  // fore-edge shows on the right, top leaning back, top edge rising to the
  // right; open, it faces the viewer squarely for reading.
  const REST_PITCH = 0.04;
  const restYaw = () => {
    const n = flippedCount();
    return n === 0 ? -0.45 : n === leaves.length ? 0.45 : 0;
  };
  const restTilt = () => {
    const n = flippedCount();
    return n === 0 || n === leaves.length ? -0.19 : 0;
  };
  const restRoll = () => {
    const n = flippedCount();
    return n === 0 ? 0.045 : n === leaves.length ? -0.045 : 0;
  };
  const rot = { yaw: -0.45, pitch: REST_PITCH - 0.19, roll: 0.045, vy: 0, vp: 0, turns: 0, free: false };
  const hover = { x: 0, y: 0, sx: 0, sy: 0, on: false };
  let rotQ = [0, 0, 0, 1];
  let view = M4.ident(), proj = M4.ident(), vp = M4.ident(), eye = [0, 0, 0];

  const SPAN = W - HINGE;
  // keep whatever is showing (cover, spread or back) centred
  function bookMatrix() {
    const first = leaves[0].t, last = leaves[leaves.length - 1].t;
    const c = lerp(lerp(W / 2, HINGE, first), HINGE - SPAN / 2, last);
    return M4.chain(M4.fromQuat(rotQ), M4.trans(-c, 0, 0));
  }

  // Leaves are stiff and all turn about one hinge line through the middle of
  // the spine (x = 0, z = Z_MID). A turned leaf lands at its mirror height,
  // so the left stack is the right stack upside down: both halves of an open
  // book lie flat, every fore-edge lines up, and the book closed on its back
  // is the same object as the closed front, turned over.
  const Z_MID = (leaves[0].zR + CARD_T / 2 + leaves[leaves.length - 1].zR - CARD_T / 2) / 2;
  function leafMatrix(lf, book) {
    const a = Math.PI * lf.t;
    lf.theta = 0;
    lf.rb = 1;
    const m = M4.chain(book, M4.trans(0, 0, Z_MID), M4.rotY(-a), M4.trans(0, 0, lf.zR - Z_MID));
    lf.pickModel = m;
    return m;
  }
  function leafUniforms(prog, lf) {
    gl.uniform1f(prog.u.uTheta, lf ? lf.theta : 0);
    gl.uniform1f(prog.u.uRb, lf ? lf.rb : 1);
  }

  function flipTo(lf, to) {
    const dist = Math.abs(to - lf.t);
    if (dist < 1e-4) { lf.t = to; lf.anim = null; return; }
    const mid = lf.t > 0.02 && lf.t < 0.98;
    lf.anim = { from: lf.t, to, start: performance.now(), dur: 380 + 820 * dist, ease: mid ? easeOut : easeInOut };
    lf.dir = Math.sign(to - lf.t);
  }

  // riffle the whole stack over to one side
  function flipAll(to) {
    const order = to === 1 ? leaves : [...leaves].reverse();
    let k = 0;
    for (const lf of order) {
      if (targetOf(lf) === to) continue;
      flipTo(lf, to);
      if (lf.anim) { lf.anim.start += k * 55; lf.anim.dur = 700; }
      k++;
    }
    updateUi();
  }

  const targetOf = (lf) => (lf.anim ? lf.anim.to : Math.round(lf.t));
  const flippedCount = () => leaves.filter((l) => targetOf(l) === 1).length;
  const isOpen = () => { const n = flippedCount(); return n > 0 && n < leaves.length; };

  function next() {
    const lf = leaves.find((l) => targetOf(l) === 0);
    if (lf) flipTo(lf, 1);
    updateUi();
  }
  function prev() {
    const lf = [...leaves].reverse().find((l) => targetOf(l) === 1);
    if (lf) flipTo(lf, 0);
    updateUi();
  }
  function updateUi() {
    const n = flippedCount();
    const pp = (v) => String(v).padStart(2, '0');
    countEl.textContent = n === 0 ? 'Cover' : n === leaves.length ? 'Back' : `${pp(2 * n - 1)}–${pp(2 * n)}`;
    prevBtn.disabled = n === 0;
    nextBtn.disabled = n === leaves.length;
  }

  // ---------------------------------------------------------------- camera
  let cw = 1, ch = 1;
  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    cw = window.innerWidth; ch = window.innerHeight;
    canvas.width = Math.round(cw * dpr);
    canvas.height = Math.round(ch * dpr);
    const asp = cw / ch;
    cam.asp = asp;
    proj = M4.persp(cam.fov, asp, 0.02, 60);
    clampPan();
    updateCamera(1);
  }

  // Zoom: the camera dollies in along its view line and pans in the plane
  // through the book. Zooming keeps the point under the cursor in place.
  const cam = { fov: 26 * Math.PI / 180, el: 6 * Math.PI / 180, asp: 1, d: 1, z: 1, tz: 1, px: 0, py: 0, tpx: 0, tpy: 0 };
  const ZMAX = 5;
  const halfH = (z) => (cam.d / z) * Math.tan(cam.fov / 2);
  function clampPan() {
    const f = 1 - 1 / cam.tz;
    cam.tpx = clamp(cam.tpx, -(W + 0.05) * f, (W + 0.05) * f);
    cam.tpy = clamp(cam.tpy, -(H / 2) * f, (H / 2) * f);
  }
  // nx, ny in -1..1 (screen, y up)
  function zoomAt(nx, ny, factor) {
    const z0 = cam.tz, z1 = clamp(z0 * factor, 1, ZMAX);
    if (z1 === z0) return;
    const hh = halfH(z0), hw = hh * cam.asp;
    const P = [cam.tpx + nx * hw, cam.tpy + ny * hh];
    cam.tpx = P[0] - (P[0] - cam.tpx) * (z0 / z1);
    cam.tpy = P[1] - (P[1] - cam.tpy) * (z0 / z1);
    cam.tz = z1;
    clampPan();
    updateZoomUi();
  }
  function panBy(dxPx, dyPx) {
    const s = (2 * halfH(cam.tz)) / ch;
    cam.tpx -= dxPx * s;
    cam.tpy += dyPx * s;
    clampPan();
  }
  function resetZoom() { cam.tz = 1; cam.tpx = cam.tpy = 0; updateZoomUi(); }
  // Fit the book to the screen. On a phone held upright the closed book fills
  // most of the width (like the Stripe Press books on mobile) and the camera
  // pulls back as the book opens so the whole spread fits.
  function fitDist() {
    const k = 2 * Math.tan(cam.fov / 2), asp = cam.asp, portrait = asp < 0.8;
    const open = leaves[0].t * (1 - leaves[leaves.length - 1].t);
    const wide = lerp(W + 0.12, 2 * W + 0.15, open);
    return Math.max(H * (portrait ? 1.5 : 1.27) / k, wide * (portrait ? 1.18 : 1.25) / (k * asp));
  }
  function updateCamera(a) {
    cam.d = fitDist();
    cam.z = lerp(cam.z, cam.tz, a); cam.px = lerp(cam.px, cam.tpx, a); cam.py = lerp(cam.py, cam.tpy, a);
    const ce = Math.cos(cam.el), se = Math.sin(cam.el), dist = cam.d / cam.z;
    const lift = cam.asp < 0.8 ? 0.1 : 0;   // upright phone: sit a little higher, clear of the controls
    const target = [cam.px, -0.04 - lift + cam.py * ce, -cam.py * se];
    eye = [target[0], target[1] + dist * se, target[2] + dist * ce];
    view = M4.lookAt(eye, target, [0, 1, 0]);
    vp = M4.mul(proj, view);
  }
  const zoomEl = document.getElementById('zoomlevel');
  function updateZoomUi() {
    if (zoomEl) zoomEl.textContent = Math.round(cam.tz * 100) + '%';
    document.body.classList.toggle('zoomed', cam.tz > 1.25);
  }

  window.addEventListener('resize', resize);
  resize();

  function screenRay(px, py) {
    const inv = M4.invert(vp);
    const nx = (px / cw) * 2 - 1, ny = 1 - (py / ch) * 2;
    const a = M4.point(inv, [nx, ny, -1]), b = M4.point(inv, [nx, ny, 1]);
    return { o: a, d: V3.norm(V3.sub(b, a)) };
  }
  function toScreen(p) {
    const c = M4.point(vp, p);
    return [(c[0] * 0.5 + 0.5) * cw, (0.5 - c[1] * 0.5) * ch];
  }

  // ray vs. curled leaf: z = bend * ((x + HX) / W)^2 in leaf space
  function pick(px, py) {
    const ray = screenRay(px, py);
    let best = null;
    for (const lf of leaves) {
      if (!lf.model) continue;
      const inv = M4.invert(lf.pickModel);
      const o = M4.point(inv, ray.o), d = M4.dir(inv, ray.d);
      const k = lf.bend / (W * W), X0 = o[0] + HX;
      const a2 = k * d[0] * d[0], a1 = 2 * k * X0 * d[0] - d[2], a0 = k * X0 * X0 - o[2];
      const ts = [];
      if (Math.abs(a2) < 1e-9) { if (Math.abs(a1) > 1e-12) ts.push(-a0 / a1); } else {
        const disc = a1 * a1 - 4 * a2 * a0;
        if (disc >= 0) { const s = Math.sqrt(disc); ts.push((-a1 - s) / (2 * a2), (-a1 + s) / (2 * a2)); }
      }
      for (const t of ts.filter((v) => v > 0).sort((p, q) => p - q)) {
        const x = o[0] + d[0] * t, y = o[1] + d[1] * t;
        const u = (x + HX) / W;
        if (u < 0 || u > 1 || Math.abs(y) > H / 2) continue;
        const wp = M4.point(lf.pickModel, [x, y, o[2] + d[2] * t]);
        const dist = V3.len(V3.sub(wp, ray.o));
        if (!best || dist < best.dist) best = { leaf: lf, u, dist };
        break;
      }
    }
    return best;
  }

  // ---------------------------------------------------------------- input
  let drag = null;
  let lastTap = 0;

  const ROT_K = 0.0062;
  function rotateBy(dx, dy) {
    rot.yaw += dx * ROT_K;
    rot.pitch = clamp(rot.pitch + dy * ROT_K * 0.6, -0.45, 0.45);
  }
  function settleNear(yaw) {
    rot.free = false;
    rot.turns = Math.round((yaw - restYaw()) / (Math.PI * 2));
  }
  // Turning a page (cover / spread / back) brings the book back to the
  // resting pose for that state; otherwise it stays where it was left.
  let lastState = -1;
  function stepRotation(dt) {
    const state = flippedCount();
    if (state !== lastState) {
      if (lastState !== -1 && rot.free) settleNear(rot.yaw);
      lastState = state;
    }
    if (rot.free && (!drag || drag.type !== 'rotate')) {
      // let go: coast on the fling, then stay put
      const f = Math.exp(-dt * 3.2);
      rot.vy *= f; rot.vp *= f;
      rot.yaw += rot.vy * dt;
      rot.pitch = clamp(rot.pitch + rot.vp * dt, -0.45, 0.45);
    } else if (!drag || drag.type !== 'rotate') {
      // under-damped spring (slight overshoot), sub-stepped for stability
      const K = 34, C = 7.2;
      hover.sx = lerp(hover.sx, hover.on && !drag ? hover.x : 0, 1 - Math.exp(-dt * 4));
      hover.sy = lerp(hover.sy, hover.on && !drag ? hover.y : 0, 1 - Math.exp(-dt * 4));
      const lean = 1 / cam.z;   // hold still while zoomed in
      const ty = restYaw() + rot.turns * Math.PI * 2 + hover.sx * 0.14 * lean, tp = REST_PITCH + restTilt() * lean + hover.sy * 0.09 * lean;
      const n = 4, h = dt / n;
      for (let i = 0; i < n; i++) {
        rot.vy += (-K * (rot.yaw - ty) - C * rot.vy) * h;
        rot.vp += (-K * (rot.pitch - tp) - C * rot.vp) * h;
        rot.yaw += rot.vy * h;
        rot.pitch += rot.vp * h;
      }
    }
    if (!rot.free) rot.roll = lerp(rot.roll, restRoll() / cam.z, 1 - Math.exp(-dt * 5));
    rotQ = Q.mul(Q.axisAngle([0, 0, 1], rot.roll), Q.mul(Q.axisAngle([1, 0, 0], rot.pitch), Q.axisAngle([0, 1, 0], rot.yaw)));
  }
  function release(vy, vp) {
    rot.vy = clamp(vy, -40, 40);
    rot.vp = clamp(vp, -20, 20);
    rot.free = true;
  }

  // touch pointers currently down, for two-finger pinch zoom
  const touches = new Map();
  const pinchState = () => {
    const [a, b] = [...touches.values()];
    return { d: Math.hypot(a.x - b.x, a.y - b.y), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
  };
  const zoomed = () => cam.tz > 1.25;   // below this, dragging still spins the book

  canvas.addEventListener('pointerdown', (e) => {
    canvas.setPointerCapture(e.pointerId);
    if (e.pointerType === 'touch') touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (touches.size === 2) {
      // second finger: abandon whatever the first one started and pinch
      if (drag && drag.type === 'page') flipTo(drag.leaf, Math.round(drag.leaf.t));
      if (drag && drag.type === 'rotate') release(0, 0);
      drag = { type: 'pinch', ...pinchState(), moved: true };
      return;
    }
    if (touches.size > 2) return;
    const hit = pick(e.clientX, e.clientY);
    const base = { x0: e.clientX, y0: e.clientY, lx: e.clientX, ly: e.clientY, lt: performance.now(), moved: false, hit };
    if (zoomed()) {
      // zoomed in: dragging moves around the page, a tap still turns it
      drag = { ...base, type: 'pan' };
    } else if (hit && isOpen() && hit.u > 0.5) {
      const book = bookMatrix();
      const a = toScreen(M4.point(book, [SPAN, 0, 0])), b = toScreen(M4.point(book, [-SPAN, 0, 0]));
      const axis = [b[0] - a[0], b[1] - a[1]];
      const len = Math.max(140, Math.hypot(axis[0], axis[1]));
      drag = { ...base, type: 'page', leaf: hit.leaf, t0: hit.leaf.t, axis: [axis[0] / len, axis[1] / len], len, v: 0 };
    } else {
      drag = { ...base, type: 'rotate', vy: 0, vp: 0 };
      rot.vy = rot.vp = 0;
    }
    canvas.classList.add('dragging');
  });

  canvas.addEventListener('pointermove', (e) => {
    if (touches.has(e.pointerId)) touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (!drag) return;
    if (drag.type === 'pinch') {
      if (touches.size < 2) return;
      const s = pinchState();
      panBy(s.mx - drag.mx, s.my - drag.my);
      if (drag.d > 0) zoomAt((s.mx / cw) * 2 - 1, 1 - (s.my / ch) * 2, s.d / drag.d);
      Object.assign(drag, s);
      return;
    }
    const now = performance.now(), dt = Math.max(1, now - drag.lt);
    if (!drag.moved && Math.hypot(e.clientX - drag.x0, e.clientY - drag.y0) > 5) drag.moved = true;
    const ddx = e.clientX - drag.lx, ddy = e.clientY - drag.ly;
    if (drag.moved) {
      if (drag.type === 'page') {
        const lf = drag.leaf;
        const along = (e.clientX - drag.x0) * drag.axis[0] + (e.clientY - drag.y0) * drag.axis[1];
        const t = clamp(drag.t0 + along / drag.len, 0, 1);
        const dtv = (t - lf.t) / dt;
        drag.v = lerp(drag.v, dtv, 0.35);
        if (Math.abs(dtv) > 1e-5) lf.dir = Math.sign(dtv);
        lf.anim = null;
        lf.t = t;
      } else if (drag.type === 'pan') {
        panBy(ddx, ddy);
      } else {
        rotateBy(ddx, ddy);
        drag.vy = lerp(drag.vy, ddx * ROT_K / (dt / 1000), 0.5);
        drag.vp = lerp(drag.vp, ddy * ROT_K / (dt / 1000), 0.5);
      }
    }
    drag.lx = e.clientX; drag.ly = e.clientY; drag.lt = now;
  });

  function endDrag(e) {
    if (e && e.pointerId !== undefined) touches.delete(e.pointerId);
    if (!drag) return;
    if (drag.type === 'pinch') { if (touches.size === 0) { drag = null; canvas.classList.remove('dragging'); } return; }
    const d = drag;
    drag = null;
    canvas.classList.remove('dragging');
    if (d.type === 'rotate') {
      const stale = performance.now() - d.lt > 80;
      release(stale ? 0 : d.vy, stale ? 0 : d.vp);
    }
    if (!d.moved) {
      if (d.hit) {
        const lf = d.hit.leaf;
        flipTo(lf, targetOf(lf) === 1 ? 0 : 1);
      } else {
        const now = performance.now();
        if (now - lastTap < 320) { settleNear(rot.yaw); resetZoom(); }
        lastTap = now;
      }
    } else if (d.type === 'page') {
      const lf = d.leaf;
      const proj = lf.t + d.v * 180;
      flipTo(lf, proj > 0.5 ? 1 : 0);
    }
    updateUi();
  }
  canvas.addEventListener('pointerup', endDrag);
  canvas.addEventListener('pointercancel', endDrag);
  canvas.addEventListener('dblclick', (e) => {
    if (!pick(e.clientX, e.clientY)) { settleNear(rot.yaw); resetZoom(); }
  });
  // clicking "Cover / 03–04 / Back" goes back to the very start
  function home() {
    if (flippedCount() > 0) flipAll(0);
    settleNear(rot.yaw);
    resetZoom();
  }
  countEl.addEventListener('click', home);

  // Trackpad pinch arrives as a wheel event with ctrlKey set; a mouse wheel
  // sends large whole-number steps. Both zoom toward the cursor. A two-finger
  // trackpad scroll pans while zoomed in.
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    const nx = (e.clientX / cw) * 2 - 1, ny = 1 - (e.clientY / ch) * 2;
    const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? ch : 1;
    const dx = e.deltaX * unit, dy = e.deltaY * unit;
    const mouseWheel = e.deltaMode !== 0 || (dx === 0 && Math.abs(dy) >= 40 && Number.isInteger(dy));
    if (e.ctrlKey) zoomAt(nx, ny, Math.exp(-clamp(dy, -50, 50) * 0.012));
    else if (mouseWheel) zoomAt(nx, ny, Math.exp(-clamp(dy, -200, 200) * 0.0022));
    else if (zoomed()) panBy(-dx, -dy);
  }, { passive: false });
  // Safari trackpad pinch
  let gestureScale = 1;
  canvas.addEventListener('gesturestart', (e) => { e.preventDefault(); gestureScale = 1; });
  canvas.addEventListener('gesturechange', (e) => {
    e.preventDefault();
    zoomAt((e.clientX / cw) * 2 - 1, 1 - (e.clientY / ch) * 2, e.scale / gestureScale);
    gestureScale = e.scale;
  });
  document.getElementById('zoomin').addEventListener('click', () => zoomAt(0, 0, 1.6));
  document.getElementById('zoomout').addEventListener('click', () => zoomAt(0, 0, 1 / 1.6));
  zoomEl.addEventListener('click', resetZoom);
  canvas.addEventListener('pointermove', (e) => {
    hover.on = e.pointerType === 'mouse';
    hover.x = clamp((e.clientX / cw) * 2 - 1, -1, 1);
    hover.y = clamp((e.clientY / ch) * 2 - 1, -1, 1);
    if (drag) return;
    const hit = pick(e.clientX, e.clientY);
    canvas.style.cursor = zoomed() ? 'move' : hit && isOpen() && hit.u > 0.5 ? 'pointer' : 'grab';
  });

  canvas.addEventListener('pointerleave', () => { hover.on = false; });

  window.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowRight' || e.key === ' ') { e.preventDefault(); next(); }
    if (e.key === 'ArrowLeft') { e.preventDefault(); prev(); }
    if (e.key === '+' || e.key === '=') zoomAt(0, 0, 1.4);
    if (e.key === '-' || e.key === '_') zoomAt(0, 0, 1 / 1.4);
    if (e.key === '0' || e.key === 'Escape') resetZoom();
  });
  nextBtn.addEventListener('click', next);
  prevBtn.addEventListener('click', prev);

  // ---------------------------------------------------------------- render
  function setCommon(prog) {
    gl.useProgram(prog.p);
    gl.uniformMatrix4fv(prog.u.uVP, false, vp);
    gl.uniformMatrix4fv(prog.u.uLightVP, false, lightVP);
    gl.uniform3fv(prog.u.uL, LIGHT);
    if (prog.u.uEye) gl.uniform3fv(prog.u.uEye, eye);
    gl.uniform1i(prog.u.uTex, 0);
    if (prog.u.uGrain) gl.uniform1i(prog.u.uGrain, 1);
    if (prog.u.uShadow) gl.uniform1i(prog.u.uShadow, 2);
    if (prog.u.uGrainRep) gl.uniform2f(prog.u.uGrainRep, W * 2.6, H * 2.6);
    gl.uniform1f(prog.u.uHinge, HINGE);
    leafUniforms(prog, null);
    if (prog.u.uMask) gl.uniform1i(prog.u.uMask, 3);
    if (prog.u.uFoil) {
      gl.uniform3fv(prog.u.uFoil, FOILS[finish.foil] || FOILS.gold);
      gl.uniform1f(prog.u.uFoilAmt, 1);
    }
    if (prog.u.uFaceZ) gl.uniform1f(prog.u.uFaceZ, 0);
    if (prog.u.uKeepN) gl.uniform1i(prog.u.uKeepN, 0);
  }
  function setMask(tex) { gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, tex); }
  function draw(prog, mesh, model, mode, bend, tex) {
    gl.uniformMatrix4fv(prog.u.uModel, false, model);
    gl.uniform1i(prog.u.uMode, mode);
    gl.uniform1f(prog.u.uBend, bend);
    if (tex) { gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); }
    gl.bindVertexArray(mesh.vao);
    gl.drawElements(gl.TRIANGLES, mesh.count, mesh.type, 0);
  }

  const groundModel = M4.trans(0, GROUND_Y, 0);
  let lastT = performance.now();

  function frame(now) {
    const dt = Math.min(0.05, (now - lastT) / 1000);
    lastT = now;

    // animation
    for (const lf of leaves) {
      if (lf.anim) {
        const k = clamp((now - lf.anim.start) / lf.anim.dur, 0, 1);
        lf.t = lerp(lf.anim.from, lf.anim.to, lf.anim.ease(k));
        if (k >= 1) { lf.t = lf.anim.to; lf.anim = null; }
      }
      lf.bendDir = lerp(lf.bendDir, lf.dir, 1 - Math.exp(-dt * 10));
      lf.bend = -lf.bendDir * BEND * (lf.cover ? 0.22 : 1) * Math.sin(Math.PI * lf.t);   // board barely flexes
    }
    stepRotation(dt);
    updateCamera(1 - Math.exp(-dt * 12));

    const book = bookMatrix();
    for (const lf of leaves) lf.model = leafMatrix(lf, book);

    // shadow pass
    gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFbo);
    gl.viewport(0, 0, SHADOW_SIZE, SHADOW_SIZE);
    gl.enable(gl.DEPTH_TEST);
    gl.depthMask(true);
    gl.disable(gl.BLEND);
    gl.disable(gl.CULL_FACE);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    setCommon(progShadow);
    for (const lf of leaves) { leafUniforms(progShadow, lf); draw(progShadow, leafMesh, lf.model, 0, lf.bend, lf.texFront); }
    leafUniforms(progShadow, null);
    for (const m of chainMeshes) draw(progShadow, m, book, 1, 0, null);
    for (const lf of [leaves[0], leaves[leaves.length - 1]]) {
      leafUniforms(progShadow, lf);
      for (const m of coverThread) draw(progShadow, m, lf.model, 1, lf.bend, null);
    }
    leafUniforms(progShadow, null);

    // main pass
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    setCommon(progMain);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, grainTex);
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, shadowTex);

    gl.enable(gl.CULL_FACE);
    for (const lf of leaves) {
      leafUniforms(progMain, lf);
      const fz = lf.cover ? lf.thick / 2 : 0;
      gl.uniform1f(progMain.u.uGrainAmt, lf.cover ? 0.0012 : 0.0008);
      gl.cullFace(gl.BACK);
      gl.uniform1f(progMain.u.uFaceZ, fz);
      setMask(lf.maskFront);
      draw(progMain, leafMesh, lf.model, 0, lf.bend, lf.texFront);
      gl.cullFace(gl.FRONT);
      gl.uniform1f(progMain.u.uFaceZ, -fz);
      setMask(lf.maskBack);
      draw(progMain, leafMesh, lf.model, 0, lf.bend, lf.texBack);
    }
    gl.uniform1f(progMain.u.uFaceZ, 0);
    gl.disable(gl.CULL_FACE);
    gl.uniform1i(progMain.u.uKeepN, 1);
    for (const lf of leaves) {
      leafUniforms(progMain, lf);
      gl.uniform3fv(progMain.u.uEdgeCol, hexRgb(lf.edge));
      draw(progMain, lf.cover ? cardEdgeMesh : pageEdgeMesh, lf.model, 3, lf.bend, null);
    }
    leafUniforms(progMain, null);
    setMask(zeroMask);
    gl.uniform3fv(progMain.u.uEdgeCol, hexRgb(PAPER_EDGE));
    draw(progMain, foldMesh, book, 3, 0, null);
    gl.uniform3fv(progMain.u.uThread, hexRgb(THREAD));
    for (const m of chainMeshes) draw(progMain, m, book, 4, 0, null);
    for (const lf of [leaves[0], leaves[leaves.length - 1]]) {
      leafUniforms(progMain, lf);
      for (const m of coverThread) draw(progMain, m, lf.model, 4, lf.bend, null);
    }
    leafUniforms(progMain, null);
    gl.uniform1i(progMain.u.uKeepN, 0);

    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.depthMask(false);
    draw(progMain, groundMesh, groundModel, 2, 0, null);
    gl.depthMask(true);
    gl.disable(gl.BLEND);

    requestAnimationFrame(frame);
  }

  // ---------------------------------------------------------------- boot
  try { await buildLeaf(leaves[0]); } catch (e) { fail(e); return; }
  updateUi();
  loading.classList.add('done');
  requestAnimationFrame((t) => { lastT = t; frame(t); });
  // exposed for debugging in the console
  window.booklet = { home, isOpen, next, prev, leaves, rot, finish, flipAll, cam, zoomAt, resetZoom };
  for (const lf of leaves.slice(1)) { await idle(); await buildLeaf(lf); }
  // every texture is on the GPU now: let go of the blank stock canvases
  for (const c of stockCache.values()) freeCanvas(c);
  stockCache.clear();
  window.booklet.ready = true;

})();
