// Hall of Fame: rummen. Ett rum i taget, alla i ring runt HEMMETs emblem medan kameran sakta åker varvet runt. Laddas först när någon kliver in.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";
import { bygg, emote, textur, brus, stenTexturer } from "./hallen3d.js";

const MOBLER = "hallen/statyer/mobler/";
const lugn = matchMedia("(prefers-reduced-motion: reduce)").matches;
const mobil = matchMedia("(pointer: coarse), (max-width: 760px)").matches;
const EMOTES = ["EmoteCheer", "EmoteWave", "EmoteFlex", "EmoteSalute", "BattleRoar", "EmoteLaugh", "EmoteApplaud"];

// ---------- möblerna ----------
// Kameran står utanför rummet. Det som hamnar mellan den och scenen löses upp korn för korn.
const undan = (m) => {
  m.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace("void main() {", "varying vec2 vPlan;\nvoid main() {").replace("#include <project_vertex>", "#include <project_vertex>\nvec4 vP = vec4(transformed, 1.);\n#ifdef USE_INSTANCING\nvP = instanceMatrix * vP;\n#endif\nvPlan = (modelMatrix * vP).xz;");
    s.fragmentShader = s.fragmentShader.replace("void main() {", "varying vec2 vPlan;\nvoid main() {\nif (1. - smoothstep(.05, .4, dot(normalize(vPlan), normalize(cameraPosition.xz))) <= fract(52.98 * fract(dot(gl_FragCoord.xy, vec2(.06711, .00584))))) discard;");
  };
  return m;
};
const loader = new GLTFLoader(), modeller = new Map();
function mobel(namn) {
  if (!modeller.has(namn)) modeller.set(namn, loader.loadAsync(`${MOBLER}${namn}.glb`).then(async (g) => {
    const jobb = [];
    g.scene.traverse((o) => {
      if (!o.isMesh) return;
      const { textureFile, blend, alpha = 1 } = o.userData;
      if (alpha < .05 || !textureFile) { o.visible = false; return; }
      jobb.push(textur(`${MOBLER}${textureFile}.webp`, true).then((map) => {
        o.material = undan(new THREE.MeshStandardMaterial({ map, color: 0x565656, roughness: 0.95, side: THREE.DoubleSide, alphaTest: blend === 1 ? 0.45 : 0 }));
        if (blend >= 2) Object.assign(o.material, { transparent: true, opacity: alpha, depthWrite: false, ...(blend > 2 && { blending: THREE.AdditiveBlending, emissive: new THREE.Color(0xffffff), emissiveMap: map }) });
      }));
    });
    await Promise.all(jobb); return g.scene;
  }));
  return modeller.get(namn);
}
const slump = (s) => () => ((s = (s * 16807) % 2147483647) / 2147483647);
const duk = (w, h, rita) => { const c = Object.assign(document.createElement("canvas"), { width: w, height: h }); rita(c.getContext("2d"), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t; };
const sken = (rgb) => duk(128, 128, (g) => { const r = g.createRadialGradient(64, 64, 0, 64, 64, 64); r.addColorStop(0, `rgba(${rgb},.9)`); r.addColorStop(.4, `rgba(${rgb},.3)`); r.addColorStop(1, `rgba(${rgb},0)`); g.fillStyle = r; g.fillRect(0, 0, 128, 128); });

// Flammorna: tungor som stiger, smalnar av och slocknar
function flammor(höjd, antal = mobil ? 26 : 48) {
  const tunga = duk(64, 128, (g) => {
    const r = g.createRadialGradient(32, 92, 2, 32, 80, 60);
    r.addColorStop(0, "rgba(255,240,190,1)"); r.addColorStop(.25, "rgba(255,180,70,.85)"); r.addColorStop(.55, "rgba(255,100,25,.4)"); r.addColorStop(1, "rgba(255,60,10,0)");
    g.fillStyle = r; g.beginPath(); g.moveTo(32, 4); g.bezierCurveTo(52, 50, 62, 80, 58, 100); g.bezierCurveTo(54, 122, 10, 122, 6, 100); g.bezierCurveTo(2, 80, 12, 50, 32, 4); g.fill();
  });
  const grupp = new THREE.Group(), alla = [];
  const nytt = (u) => { const a = Math.random() * 6.283, r = Math.random() * höjd * .2; Object.assign(u, { liv: 0, fart: .5 + Math.random() * .5, x: Math.cos(a) * r, z: Math.sin(a) * r, b: .5 + Math.random() * .6 }); };
  for (let i = 0; i < antal; i++) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tunga, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
    nytt(s.userData); s.userData.liv = Math.random(); grupp.add(s); alla.push(s);
  }
  const glod = new THREE.Sprite(new THREE.SpriteMaterial({ map: sken("255,130,45"), blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false, fog: false }));   // annars skär marken av skenet
  glod.renderOrder = 3; glod.position.y = höjd * .45; glod.scale.setScalar(höjd * 3.4); grupp.add(glod);
  grupp.userData.tick = (dt, t) => {
    for (const s of alla) {
      const u = s.userData; u.liv += dt * u.fart; if (u.liv >= 1) nytt(u);
      const k = u.liv, st = höjd * .6 * u.b * Math.sin(Math.PI * Math.min(1, k * 1.1 + .12));
      s.position.set(u.x * (1 - k * .8) + Math.sin(t * 3 + u.b * 9) * .05, höjd * (.12 + k * .85), u.z * (1 - k * .8));
      s.scale.set(st * .6, st, 1); s.material.opacity = Math.min(1, (1 - k) * 1.5) * .6;
    }
    glod.material.opacity = .5 + Math.sin(t * 6.1) * .06 + Math.sin(t * 11.3) * .04;
  };
  return grupp;
}

// Pulsen: allt ljus i rummet andas lugnt i samma takt, och var nionde sekund slår hjärtat till: två dunsar, den andra störst.
const TAKT = 9, SLAG = [[4, .6], [4.42, 1]];   // [sekund i takten, styrka]
const duns = (t) => lugn ? 0 : SLAG.reduce((v, [när, k]) => { const s = t % TAKT - när; return s < 0 ? v : Math.max(v, k * Math.min(1, s * 14) * Math.exp(-s * 2.1)); }, 0);
const puls = (t) => { if (lugn) return .6; const v = .5 - .5 * Math.cos(t * .8); return .12 + v * v * .5 + duns(t) * 1.5; };

// Emblemet: mörk sten där bara kanterna och sprickorna lyser. Ljuset ritas ur samma SVG som formen.
let former = null;
async function emblem(höjd) {
  former ||= new SVGLoader().loadAsync("hallen/statyer/sigill.svg").then(({ paths }) => {
    const B = 512, H = 548, k = B / 856, d = paths.map((p) => new Path2D(p.userData.node.getAttribute("d"))), b1 = brus(5, 21), b2 = brus(13, 22);
    const kanter = (g, p, max, steg, alfa) => { g.lineJoin = "round"; g.globalCompositeOperation = "lighter"; for (let w = max; w > 2; w *= steg) { g.lineWidth = w; g.strokeStyle = `rgba(255,255,255,${alfa})`; g.stroke(p); } };
    const delar = paths.map((p, i) => {
      const djup = i ? 104 : 76, g = new THREE.ExtrudeGeometry(SVGLoader.createShapes(p), { depth: djup, bevelEnabled: true, bevelThickness: 4, bevelSize: 3, bevelOffset: -3, bevelSegments: 1, curveSegments: 4 });
      g.translate(-428, -457.8, -djup / 2).rotateX(Math.PI).scale(1 / 915, 1 / 915, 1 / 915);
      // rött: avstånd till kanten, grönt: sprickor
      const map = duk(B, H, (c) => {
        c.fillRect(0, 0, B, H); c.save(); c.scale(k, k); c.clip(d[i], "evenodd"); kanter(c, d[i], 74, .8, .1); c.restore();
        const m = c.getImageData(0, 0, B, H), q = m.data;
        for (let j = 0; j < B * H; j++) { const x = (j % B) / B, y = ((j / B) | 0) / H, l = Math.abs(b1(x, y) * .7 + b2(x, y) * .3 - .5); q[j * 4 + 1] = 255 * Math.max(0, 1 - l / .012); }
        c.putImageData(m, 0, 0);
      });
      map.colorSpace = THREE.NoColorSpace; map.anisotropy = 4; return { g, map, halv: (djup / 2 + 4) / 915 };
    });
    // skenet utanför kanten, ritat med marginal
    const M = 190, gloria = duk(B, Math.round(B * (916 + 2 * M) / (856 + 2 * M)), (c, w) => { const q = w / (856 + 2 * M); c.fillRect(0, 0, w, 999); c.scale(q, q); c.translate(M, M); d.forEach((p) => kanter(c, p, 300, .86, .022)); });
    return { delar, gloria, gb: (856 + 2 * M) / 915, gh: (916 + 2 * M) / 915 };
  }).catch((e) => { former = null; throw e; });
  const { delar, gloria, gb, gh } = await former, grupp = new THREE.Group(), tid = { value: 0 }, slag = { value: .6 }, tand = { value: 1 };
  delar.forEach(({ g, map, halv }, i) => grupp.add(new THREE.Mesh(g, new THREE.ShaderMaterial({
    uniforms: { map: { value: map }, tid, slag, tand, halv: { value: halv }, ton: { value: new THREE.Color(...(i ? [1, .66, .24] : [1, .5, .11])) } },
    vertexShader: "varying vec3 vP, vN, vV; void main() { vP = position; vN = normal; vec4 m = modelMatrix * vec4(position, 1.); vV = normalize((vec4(cameraPosition - m.xyz, 0.) * modelMatrix).xyz); gl_Position = projectionMatrix * viewMatrix * m; }",
    fragmentShader: `uniform sampler2D map; uniform float tid, slag, halv, tand; uniform vec3 ton; varying vec3 vP, vN, vV;
      void main() {
        vec2 u = vec2(vP.x * 915. / 856. + .5, vP.y * .9995 + .5), m = texture2D(map, u).rg;
        float platt = step(.8, abs(vN.z)), sida = pow(abs(vP.z) / halv, 7.);
        float kant = mix(sida * .85, smoothstep(.12, 1., m.r), platt), rand = pow(1. - abs(dot(normalize(vN), normalize(vV))), 2.);
        float vag = .5 + .5 * sin(length(vP.xy) * 13. - tid * 1.9);   // ljuset rinner utåt genom sprickorna
        vec3 c = vec3(.016, .013, .015) + ton * .03 * max(0., vN.y * .5 + .5);
        c += ton * kant * kant * (.16 + slag * 1.15) + vec3(1., .9, .72) * pow(kant, 5.) * (.22 + slag * .75);
        c += ton * rand * (.03 + slag * .22) + mix(ton, vec3(1.), .35) * m.g * platt * (.05 + slag * vag * .75);
        gl_FragColor = vec4(c * tand, 1.);
        #include <colorspace_fragment>
      }`,
  }))));
  // skenet i tre lager genom djupet, så att det håller även när emblemet vänder sidan till
  const skal = [-.03, 0, .03].map((z) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(gb, gh), new THREE.MeshBasicMaterial({ map: gloria, color: 0xff9a30, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, side: THREE.DoubleSide, fog: false, toneMapped: false })); m.position.z = z; grupp.add(m); return m.material; });
  grupp.scale.setScalar(höjd);
  grupp.userData.lys = (t, p, ljus) => { tid.value = t; slag.value = p; tand.value = ljus; skal.forEach((m) => { m.opacity = (.05 + p * .3) * ljus; }); };
  return grupp;
}

// Punkter som driver: gnistor uppåt eller snö neråt
function drev({ antal, färg, storlek, bredd, höjd, fart, glöd }) {
  const n = mobil ? antal >> 1 : antal, p = new Float32Array(n * 3), v = new Float32Array(n);
  for (let i = 0; i < n; i++) { p[i * 3] = (Math.random() - .5) * bredd; p[i * 3 + 1] = Math.random() * höjd; p[i * 3 + 2] = (Math.random() - .5) * bredd; v[i] = fart * (.5 + Math.random()); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3));
  const o = new THREE.Points(g, new THREE.PointsMaterial({ color: färg, size: storlek, map: sken("255,255,255"), transparent: true, depthWrite: false, blending: glöd ? THREE.AdditiveBlending : THREE.NormalBlending, fog: !glöd }));
  o.frustumCulled = false;
  o.userData.tick = (dt, t) => {
    for (let i = 0; i < n; i++) {
      p[i * 3 + 1] += v[i] * dt; p[i * 3] += Math.sin(t * .7 + i) * dt * .25;
      if (p[i * 3 + 1] > höjd) p[i * 3 + 1] = 0; else if (p[i * 3 + 1] < 0) p[i * 3 + 1] = höjd;
    }
    g.attributes.position.needsUpdate = true;
  };
  return o;
}

// Klippblock och stalagmiter: en form som bucklas med brus
function klippa(rnd, spetsig) {
  const g = spetsig ? new THREE.ConeGeometry(1, 3.4, 9, 7) : new THREE.IcosahedronGeometry(1, 3), p = g.attributes.position, b = brus(7, 1 + ((rnd() * 40) | 0)), v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i); const a = Math.atan2(v.z, v.x) / 6.283 + .5, k = .7 + b(a, v.y * .23 + .5) * .65;
    p.setXYZ(i, v.x * k, v.y * (spetsig ? 1 : k * .9), v.z * k);
  }
  g.computeVertexNormals(); return g;
}

// ---------- rummen ----------
// Allt ligger i mörker. mark: textur, ton, rutstorlek. scen: tonen på den runda scenen i mitten.
const TOMT = 0x04070f;   // samma som sidans bakgrund
const RUM = {
  elden: { mark: ["mark-gras", 0x2c3630, 3], scen: 0x5b6070, hemi: [0x7186c0, 0x10141a, .5], nyckel: [0xf1efff, 2.1], motljus: [0x6f8dff, 1.3] },
  raid: { mark: ["sten", 0x2c2524, 3.2], scen: 0x5c4c48, hemi: [0xb9a6a8, 0x34150c, .5], nyckel: [0xfff0e6, 2.2], motljus: [0xff4a1c, 1.5], gnistor: true, sprickor: true },
  verkstad: { mark: ["mark-sten", 0x302b27, 2], scen: 0x6b5d50, hemi: [0xe6d3bd, 0x1d1510, .45], nyckel: [0xfff1de, 2.1], motljus: [0xff9a4a, 1.2] },
  skatt: { mark: ["mark-sten", 0x2b2a33, 2], scen: 0x5a5568, hemi: [0xcdbfe8, 0x16121f, .5], nyckel: [0xfff3e4, 2.1], motljus: [0xa35cff, 1.6], gnistor: true },
  slag: { mark: ["snö", 0x39465c, 6], scen: 0x5a6476, hemi: [0xa9c2ea, 0x26303f, .5], nyckel: [0xf3f4ff, 2.0], motljus: [0x8db8ff, 1.5], snö: true },
  vagen: { mark: ["mark-gras", 0x3d4430, 3], scen: 0x685c4e, hemi: [0xe8d3cf, 0x25291f, .5], nyckel: [0xfff0da, 2.1], motljus: [0xffa25a, 1.5] },
};

const SCEN = .32;    // scenens höjd: alla står på den
let kant = 12;      // platt mark hit ut, sedan stiger den mot horisonten
const markhöjd = (x, z) => Math.min(2.4, Math.max(0, Math.hypot(x, z) - kant) * .15);

// Vinklarna räknas från mitten: 0 är där kameran börjar, PI är rakt fram. ytter = yttersta ringen med folk, D = scenens kant.
// Möblerna börjar vid U, i mörkret strax utanför scenen.
async function möblera(scene, namn, ytter, D, ticks) {
  kant = D + 1.5;
  const R = RUM[namn], rnd = slump(namn.length * 991 + 7), lägg = (o) => { scene.add(o); if (o.userData.tick) ticks.push(o.userData.tick); return o; };
  scene.fog = new THREE.Fog(TOMT, 20, 60); scene.userData.mörk = 0;   // 1 = rummet är släckt, bara den valda syns
  scene.add(new THREE.HemisphereLight(...R.hemi));
  const nyckel = new THREE.DirectionalLight(...R.nyckel); nyckel.position.set(4, 9, 9); nyckel.castShadow = true;
  nyckel.shadow.mapSize.setScalar(mobil ? 1024 : 2048); const s = ytter + 2.5; Object.assign(nyckel.shadow.camera, { left: -s, right: s, top: s, bottom: -s, near: 1, far: 44 });
  nyckel.shadow.bias = -.0005; nyckel.shadow.normalBias = .03; scene.add(nyckel);
  const mot = new THREE.DirectionalLight(...R.motljus); scene.add(mot);
  // ljuset följer kameran, så att den man tittar på alltid är belyst framifrån
  scene.userData.följ = (az) => { nyckel.position.set(Math.sin(az + .45) * 13, 10, Math.cos(az + .45) * 13); mot.position.set(Math.sin(az + 2.6) * 11, 5, Math.cos(az + 2.6) * 11); if (sig) sig.rotation.y = sväng; for (const f of lågor) f.visible = f.position.x * Math.sin(az) + f.position.z * Math.cos(az) < f.position.length() * .2; };
  let sig = null, sväng = -.7; const lågor = [], SH = D * .84, SY = SCEN + .35 + SH / 2;   // emblemet växer med scenen
  const ljus = new THREE.PointLight(0xffa040, 0, D * 2.6, 1.35); ljus.position.set(0, SCEN + 1.5, 0); scene.add(ljus);

  const tona = (från) => { const t = duk(256, 256, (g) => { const r = g.createRadialGradient(128, 128, 128 * från, 128, 128, 127); r.addColorStop(0, "#fff"); r.addColorStop(1, "#000"); g.fillStyle = r; g.fillRect(0, 0, 256, 256); }); t.channel = 1; return t; };
  const yta = (radie, map, rut, extra = {}) => {
    const g = new THREE.RingGeometry(.01, radie, 72, 44), p = g.attributes.position, uv = g.attributes.uv; g.rotateX(-Math.PI / 2);
    const uv1 = new Float32Array(p.count * 2);
    for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i); p.setY(i, markhöjd(x, z)); uv.setXY(i, x / rut, z / rut); uv1[i * 2] = x / radie / 2 + .5; uv1[i * 2 + 1] = z / radie / 2 + .5; }
    g.setAttribute("uv1", new THREE.BufferAttribute(uv1, 2)); g.computeVertexNormals();
    const m = lägg(new THREE.Mesh(g, new THREE.MeshStandardMaterial({ roughness: .95, alphaMap: tona(.3), transparent: true, ...(map.isTexture ? { map } : map), ...extra }))); m.receiveShadow = true; return m;
  };
  const [mt, mton, mrut] = R.mark;
  if (mt === "sten") yta(60, stenTexturer(), mrut, { color: mton, bumpScale: 5 });
  else if (mt === "snö") { const b = brus(24, 3), c = brus(6, 5); const t = duk(256, 256, (g) => { const d = g.createImageData(256, 256); for (let i = 0; i < 65536; i++) { const x = (i % 256) / 256, y = (i >> 8) / 256, v = 178 + c(x, y) * 34 + b(x, y) * 22; d.data.set([v * .92, v * .97, v * 1.06, 255], i * 4); } g.putImageData(d, 0, 0); }); t.wrapS = t.wrapT = THREE.RepeatWrapping; yta(60, t, mrut, { color: mton }); }
  else yta(60, await textur(`${MOBLER}${mt}.webp`, true), mrut, { color: mton });
  // scenen: en låg, rund stenskiva med en guldring runt alla
  const golv = (await textur(`${MOBLER}mark-sten.webp`, true)).clone(); golv.repeat.setScalar(1 / 2.6); golv.needsUpdate = true;
  const skiva = new THREE.CircleGeometry(D, 96), sp = skiva.attributes.position; for (let i = 0; i < sp.count; i++) skiva.attributes.uv.setXY(i, sp.getX(i), sp.getY(i));
  const topp = lägg(new THREE.Mesh(skiva.rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ map: golv, color: R.scen, roughness: .9 }))); topp.position.y = SCEN; topp.receiveShadow = true;
  lägg(new THREE.Mesh(new THREE.CylinderGeometry(D, D + .12, SCEN, 96, 1, true), new THREE.MeshStandardMaterial({ color: 0x1b1815, roughness: .9 }))).position.y = SCEN / 2;
  const ring = lägg(new THREE.Mesh(new THREE.RingGeometry(ytter + .95, ytter + 1.13, 128).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xb98a2e }))); ring.position.y = SCEN + .012;
  const pöl = lägg(new THREE.Mesh(new THREE.CircleGeometry(ytter * 1.05, 48).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: sken("255,150,50"), blending: THREE.AdditiveBlending, transparent: true, depthWrite: false }))); pöl.position.y = SCEN + .02;
  if (R.sprickor) {
    const b1 = brus(5, 11), b2 = brus(14, 12), t = duk(512, 512, (g) => { const d = g.createImageData(512, 512); for (let i = 0; i < 262144; i++) { const x = (i % 512) / 512, y = (i >> 9) / 512, l = Math.abs(b1(x, y) * .75 + b2(x, y) * .25 - .5), k = Math.max(0, 1 - l / .016), h = Math.max(0, 1 - l / .07) * .35; d.data.set([255 * Math.min(1, k + h), 120 * k * k + 40 * h, 30 * k * k * k, 255], i * 4); } g.putImageData(d, 0, 0); });
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    const m = yta(34, t, 11, { blending: THREE.AdditiveBlending, transparent: true, depthWrite: false }); m.material.dispose();
    m.material = new THREE.MeshBasicMaterial({ map: t, alphaMap: tona(.3), blending: THREE.AdditiveBlending, transparent: true, depthWrite: false }); m.position.y = .02;
    ticks.push((dt, u) => { m.material.color.setScalar(.12 + puls(u) * .5); });
  }

  const vänd = (o, x, z) => { o.traverse((m) => { if (m.isMesh) { m.receiveShadow = true; m.castShadow = Math.hypot(x, z) < ytter + 3; } }); return lägg(o); };
  const ställ = async (n, x, z, skala, vrid = 0, y = markhöjd(x, z)) => { const o = (await mobel(n)).clone(); o.position.set(x, y, z); o.scale.setScalar(skala); o.rotation.y = vrid; o.userData = { låg: Math.hypot(x, z) < D && Math.hypot(x, z)> 1.8 }; return vänd(o, x, z); };
  // saker på var sin vinkel och radie, vända mot mitten: [namn, vinkel, radie, skala, extra vridning, höjd]
  const runt = (l) => Promise.all(l.map(([n, a, r, sk = 1, v = 0, dy = 0]) => { const x = Math.sin(a) * r, z = Math.cos(a) * r; return ställ(n, x, z, sk, a + Math.PI / 2 + v, markhöjd(x, z) + dy); }));
  const varv = (n, från = 0) => Array.from({ length: n }, (_, i) => från + i / n * Math.PI * 2);
  // en krans av natur hela varvet runt, ritad i ett svep per modell
  const krans = async (namnen, antal, r0, r1, s0, s1, sjunk = 0, färg) => {
    antal = Math.round(antal); const per = new Map(), h = new THREE.Object3D();
    for (let i = 0; i < antal; i++) {
      const a = (i + rnd() * .8) / antal * 6.283, r = r0 + rnd() * (r1 - r0), n = namnen[(rnd() * namnen.length) | 0];
      h.position.set(Math.sin(a) * r, markhöjd(Math.sin(a) * r, Math.cos(a) * r) - sjunk, Math.cos(a) * r); h.rotation.y = rnd() * 6.28; h.scale.setScalar(s0 + rnd() * (s1 - s0)); h.updateMatrix();
      (per.get(n) || per.set(n, []).get(n)).push(h.matrix.clone());
    }
    await Promise.all([...per].map(async ([n, M]) => { const g = await mobel(n); g.updateMatrixWorld(true); g.traverse((m) => { if (!m.isMesh || !m.visible) return; const o = new THREE.InstancedMesh(m.geometry, m.material, M.length); M.forEach((x, i) => o.setMatrixAt(i, x.clone().multiply(m.matrixWorld))); o.frustumCulled = false; o.receiveShadow = false; lägg(o); }); }));
  };
  const fanor = (v, r = U + .6, sk = .8) => runt(v.map((a) => ["fana", a, r, sk]));
  // tänd sak: möbel med en liten låga på
  const tända = (n, l, sk, topp, låga) => Promise.all(l.map(async ([a, r]) => { const [o] = await runt([[n, a, r, sk]]); const f = flammor(låga, 9); f.position.copy(o.position); f.position.y += topp * sk; lågor.push(lägg(f)); }));
  const U = D + 1.5, PI = Math.PI;
  const jobb = [], TRÄD = ["trad1", "trad2", "trad3", "trad4"], BUSKE = ["buske1", "buske2", "buske3", "buske4"], GRÄS = ["gras1", "gras2", "gras3"], tät = mobil ? .5 : 1;
  if (namn === "elden") jobb.push(fanor(varv(6, .52)), tända("fackla", varv(6).map((a) => [a, U + .2]), 1.05, 1.95, .45),
    runt([["talt", PI - .27, U + 4.2, .8, .25], ["talt", PI + .78, U + 4.4, .8, -.3], ["talt", 1.32, U + 4.2, .8], ["talt", -.25, U + 4.6, .8, .2], ["talt", -1.35, U + 4.2, .8, -.2],
      ["olfat", PI + .25, U + 2, .62], ["tunna", PI + .02, U + 1.3, .8], ["tunna", PI + .1, U + 1.9, .7], ["hoskrinda", PI - .72, U + 1.4, 1.5], ["hoskrinda", PI - .8, U + 2.1, 1.3, .7], ["lada", 1.02, U + 1.4, .7, .4], ["lada", .95, U + 2.2, .6, 1.2], ["tunna", .3, U + 1.5, .8], ["hoskrinda", -.85, U + 1.6, 1.5], ["olfat", -1.02, U + 2.6, .55], ["stock", 2, U + 7, .26, 1.4], ["vagn", .55, U + 3.4, .75, .9]]),
    krans(TRÄD, 24, U + 10, U + 19, .24, .36), krans(["gran"], 26, U + 7, U + 20, .3, .46), krans(BUSKE, 34 * tät, U + 5, U + 8, .4, .75), krans(GRÄS, 340 * tät, D + .9, U + 8, .8, 1.3));
  if (namn === "slag") jobb.push(fanor(varv(8, .39), U + .8, .85), tända("fackla", varv(8).map((a) => [a, U + .3]), 1.1, 1.95, .48),
    runt([...varv(9, .2).filter((_, i) => i % 3 !== 2).map((a) => ["snomur", a, U + 2.4, .95]), ["kanon", PI + .42, U + 2.2, .34, PI], ["kulor", PI + .22, U + 1.5, .62], ["ballista", PI - .5, U + 3, .36, PI], ["kanon", .75, U + 2.2, .34, PI], ["kulor", .98, U + 1.6, .62], ["ballista", -.95, U + 3, .36, PI], ["kulor", -.7, U + 1.6, .55],
      ["vintersten2", PI - .15, U + 21, .75], ["vintersten2", PI + .75, U + 17, .55], ["vintersten2", 1.1, U + 19, .7], ["vintersten2", -.3, U + 22, .8], ["vintersten2", -1.6, U + 17, .6]]),
    krans(["vintergran2"], 30, U + 6, U + 12, .42, .64, .2), krans(["vintergran1"], 40, U + 12, U + 28, .2, .3, .4), krans(["vintersten1"], 13, U + 4.5, U + 9, .16, .3, .1));
  if (namn === "vagen") jobb.push(fanor([PI + .1, .9, -1.1]),
    runt([["skylt", PI - .32, U + .8, .9], ["skyltarm", PI - .32, U + .8, .9, .25], ["skyltarm", PI - .32, U + .8, .9, PI - .3, .75], ["vagn", PI + .5, U + 3, .8, 1.1], ["hoskrinda", PI + .3, U + 1.2, 1.6], ["hoskrinda", PI + .36, U + 2.1, 1.3, .8], ["tunna", PI + .74, U + 1.2, .8], ["lada", PI + .82, U + 1.8, .7, .5],
      ["motessten", 1.75, U + 3.2, .46, .2], ["lykta", PI - .75, U + .6, .85, PI / 2], ["lykta", .45, U + .6, .85, PI / 2], ["lykta", -1.55, U + .6, .85, PI / 2], ["talt", -.35, U + 4.4, .8, .3], ["tunna", -.1, U + 1.5, .8], ["hoskrinda", -.72, U + 1.8, 1.5, .4], ["stock", .95, U + 7, .28, 1.3], ...varv(12, .13).filter((_, i) => i % 4 !== 1).map((a) => ["stangsel", a, U + 4, 1, PI / 2])]),
    krans(TRÄD, 17, U + 11, U + 24, .24, .38), krans(BUSKE, 26 * tät, U + 5, U + 10, .35, .7), krans([...GRÄS, "gras4", "gras5"], 480 * tät, D + .9, U + 11, .9, 1.5));
  const sten = undan(new THREE.MeshStandardMaterial({ ...stenTexturer(), roughness: .92, bumpScale: 5 }));
  if (namn === "raid") {
    sten.color.set(0x453733);
    // klipporna: några få former, ritade många gånger
    const former = [0, 1, 2].map(() => [klippa(rnd, false), klippa(rnd, true)]);
    const sätt = (n, r0, r1, spets, s0, s1) => former.forEach((f, k) => { const m = new THREE.InstancedMesh(f[+spets], sten, Math.ceil(n / 3)), h = new THREE.Object3D(); for (let i = 0; i < m.count; i++) { const a = (i * 3 + k + rnd() * .7) / (m.count * 3) * 6.283, r = r0 + rnd() * (r1 - r0), q = s0 + rnd() * (s1 - s0), x = Math.sin(a) * r, z = Math.cos(a) * r; h.position.set(x, markhöjd(x, z) + (spets ? q * 1.2 : 0), z); h.scale.set(q, q * (1 + rnd() * .7), q); h.rotation.y = rnd() * 6; h.updateMatrix(); m.setMatrixAt(i, h.matrix); } m.frustumCulled = false; m.receiveShadow = true; lägg(m); });
    sätt(27, U + 11, U + 16, false, 3.6, 6.4); sätt(33, U + 6.5, U + 11, true, .9, 2.2); sätt(24, U + 3.4, U + 6, false, .4, 1);
    // draken sover inte längre, men den ligger kvar på sitt guld
    const z = -(U + 6.4), y = markhöjd(0, z) + 1, del = (n, dx = 0, dy = 0, dz = 0, k = .33) => ställ(n, dx, z + dz, k, -PI / 2, y + dy);
    jobb.push(del("drake-kropp"), del("drake-vanster"), del("drake-vanster").then((o) => { o.scale.z *= -1; }), del("drake-skalle", 0, .1, 5.7, .36), fanor([PI - .62, PI + .62, .62, -.62, PI / 2, -PI / 2]),
      tända("jarnfat", [PI - .85, PI + .85, .3, -.3, 1.25, -1.25].map((a) => [a, U + 1]), .55, .9, .9),
      runt([["guldhog", PI - .3, U + 1.4, .8], ["guldhog", PI + .33, U + 1.7, .95, 2], ["guldhog", PI + .05, U + 3, 1.1, 1], ["kista", PI - .44, U + 1.2, .8, .3], ["kista", PI + .2, U + 1, .8, -.3], ["guldhog", .02, U + 2.2, 1, 3], ["kista", .12, U + 1.2, .8, .2],
        ...[-.02, .06, .13, 0, .1].map((d, i) => ["drakagg", 2.05 + d, U + 1.2 + (i % 3) * .8, .9 + (i % 2) * .3, i]), ...[-.05, .04, .1, 0].map((d, i) => ["drakagg", -.95 + d, U + 1.3 + (i % 3) * .8, .9 + (i % 2) * .3, i]),
        ...[2.75, 1.75, .85, -1.75, -2, -.8, 2.35].map((a, i) => ["benhog", a, U + .6 + (i % 3) * .9, 2 + (i % 2) * .8, i]), ...varv(5, .4).map((a, i) => ["benhog", a, U + .1, 1.3, i])]));
  }
  if (namn === "verkstad" || namn === "skatt") {
    // rund stensal: murad vägg och pelare. Verkstaden har ässjan, skattkammaren guldet
    const r = D + 3.8, mur = duk(1024, 512, (g) => { g.fillStyle = "#17110d"; g.fillRect(0, 0, 1024, 512); for (let y = 0; y < 8; y++) for (let x = -1; x < 9; x++) { const v = 58 + rnd() * 34, bx = x * 128 + (y % 2) * 64 + 3, by = y * 64 + 3; g.fillStyle = `rgb(${v * 1.14},${v},${v * .84})`; g.beginPath(); g.roundRect(bx, by, 122, 58, 7); g.fill(); g.fillStyle = "rgba(255,230,190,.08)"; g.fillRect(bx + 4, by + 2, 114, 4); g.fillStyle = "rgba(0,0,0,.22)"; g.fillRect(bx + 4, by + 50, 114, 7); for (let k = 0; k < 24; k++) { g.fillStyle = `rgba(0,0,0,${rnd() * .16})`; g.fillRect(bx + rnd() * 112, by + rnd() * 50, 3 + rnd() * 9, 2 + rnd() * 5); } } });
    mur.wrapS = mur.wrapT = THREE.RepeatWrapping; mur.repeat.set(Math.round(r * 1.05), 2.6); mur.anisotropy = 4;
    const v = lägg(new THREE.Mesh(new THREE.CylinderGeometry(r, r, 12, 72, 1, true), new THREE.MeshStandardMaterial({ color: 0x46413d, map: mur, bumpMap: mur, bumpScale: 6, side: THREE.BackSide, roughness: .95 }))); v.position.y = 6; v.receiveShadow = true;
    sten.color.set(0x5b4c40);
    for (const a of varv(14, PI / 14)) { const g = new THREE.Group(); for (const [w, h, y] of [[1.5, .5, .25], [1.25, .3, .65], [1, 7, 4.2], [1.35, .4, 7.8]]) { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), sten); m.position.y = y; m.castShadow = m.receiveShadow = true; g.add(m); } g.position.set(Math.sin(a) * (r - .6), markhöjd(0, r) - .1, Math.cos(a) * (r - .6)); g.rotation.y = a; lägg(g); }
    const smide = namn === "verkstad", ug = new THREE.PointLight(smide ? 0xff7a24 : 0xffc35a, 30, 9, 1.6); ug.position.set(0, 2.2, -(r - 3.6)); lägg(ug);
    const steg = PI * 2 / 14, v14 = (i) => PI + i * steg;   // fjorton nischer mellan pelarna, ässjan i den mittersta
    if (!smide) jobb.push(tända("fackla", [-3, -1, 1, 3, 5, 7].map((i) => [v14(i + .5), r - 1.6]), 1.1, 1.95, .45), fanor([-2, 2, 6, -5].map(v14), r - .7, .95),
      runt([["guldhog", v14(0), r - 2.4, 1.3], ["guldhog", v14(.5), r - 2, 1, 2], ["guldhog", v14(-.5), r - 2, 1, 1], ["kista", v14(.25), r - 3.3, .9, .2], ["kista", v14(-.3), r - 3.2, .9, -.3],
        ...[-6, -4, -3, -1, 1, 3, 4].map((i) => ["rustning2", v14(i), r - 1.4, 1.15]), ...[-2, 2, 5, 6, -5].map((i) => ["vapenstall", v14(i), r - 1.2, 1.05]),
        ...[-3.5, 3.5, 6.6, -1.5, 1.5].map((i, n) => ["guldhog", v14(i), r - 1.7, .7 + (n % 2) * .2, n]), ...[-4.5, 2.5, 4.5, 7].map((i, n) => ["kista", v14(i), r - 1.7, .85, n * .3 - .4])]));
    else jobb.push(tända("fackla", [-3, -1, 1, 3, 5, 7].map((i) => [v14(i + .5) , r - 1.6]), 1.1, 1.95, .45), fanor([-2, 2, 6, -5].map(v14), r - .7, .95),
      runt([["assja", v14(0), r - 2.2, 1.1], ["balg", v14(-.6), r - 1.9, .2, .5], ["stad", v14(.55), r - 2.6, 1, .6], ["slipsten", v14(-1), r - 1.9, .95], ["tunna", v14(.82), r - 1.4, .8], ["tunna", v14(1.12), r - 1.5, .72], ["lada", v14(1.4), r - 1.6, .7, .4],
        ["vapenstall", v14(-2), r - 1.2, 1.05], ["rustning2", v14(-2.4), r - 1.4, 1.15], ["rustning2", v14(-1.6), r - 1.4, 1.15], ["vapenstall", v14(2), r - 1.2, 1.05], ["rustning2", v14(2.4), r - 1.4, 1.15],
        ["bokhylla", v14(-3), r - 1.2, .62], ["bokhylla", v14(3), r - 1.2, .62], ["bokhylla", v14(-4), r - 1.2, .62], ["kittel", v14(4), r - 2.6, .3], ["kittel", v14(-6), r - 2.6, .3], ["tunna", v14(4.6), r - 1.4, .8], ["tunna", v14(-5.4), r - 1.4, .75],
        ["vapenstall", v14(5), r - 1.2, 1.05], ["vapenstall", v14(-5), r - 1.2, 1.05], ["rustning2", v14(5.4), r - 1.4, 1.15], ["rustning2", v14(6.3), r - 1.4, 1.15], ["lada", v14(7), r - 1.6, .9, .2], ["lada", v14(7.4), r - 1.7, .7, 1], ["lada", v14(6.6), r - 1.6, .6, 2]]));
  }
  // emblemet snurrar sakta, och varje slag går ut i golvet, ringen och ljuset på alla runt om
  jobb.push(emblem(SH).then((o) => {
    sig = lägg(o); sig.position.y = SY;
    const g = new THREE.Sprite(new THREE.SpriteMaterial({ map: sken("255,140,40"), blending: THREE.AdditiveBlending, depthWrite: false, fog: false })); g.scale.setScalar(SH * 2.3); g.position.y = SY; g.renderOrder = -1; lägg(g);
    // ljusvågorna: en över golvet och en rakt ut i luften för varje duns
    const vågkarta = duk(512, 512, (c) => { const q = c.createRadialGradient(256, 256, 150, 256, 256, 254); [[0, 0], [.62, .14], [.9, 1], [.94, .75], [1, 0]].forEach(([x, a]) => q.addColorStop(x, `rgba(255,170,70,${a})`)); c.fillStyle = q; c.fillRect(0, 0, 512, 512); });
    const vågor = SLAG.flatMap(([när, k]) => [0, 1].map((luft) => {
      const m = lägg(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.MeshBasicMaterial({ map: vågkarta, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, fog: false, opacity: 0 })));
      if (luft) { m.position.y = SY; m.renderOrder = -1; m.onBeforeRender = (_, __, kam) => m.quaternion.copy(kam.quaternion); } else { m.rotation.x = -Math.PI / 2; m.position.y = SCEN + .03; }
      return { m, när, k, luft };
    }));
    ticks.push((dt, t) => {
      const slår = duns(t); sig.scale.setScalar(SH * (1 + slår * .085));
      vågor.forEach(({ m, när, k, luft }) => { const s = (t % TAKT - när) / (luft ? 1.1 : 1.7), på = !lugn && s > 0 && s < 1; m.visible = på && scene.userData.mörk < .5; if (på) { const ut = 1 - (1 - s) ** 2.2; m.scale.setScalar(luft ? SH * (.45 + ut * .75) : 1 + ut * D * 1.25); m.material.opacity = (1 - s) ** 1.6 * k * (luft ? .3 : .95); } });
      const p = puls(t), tänt = 1 - scene.userData.mörk; o.userData.lys(t, p, tänt); g.material.opacity = (.03 + p * .15) * tänt; pöl.material.opacity = (.06 + p * .34) * tänt; ljus.intensity = (6 + p * D * 5) * tänt; ring.material.color.setRGB(.09 + p * .24, .05 + p * .14, .008 + p * .025);
      if (!lugn) { sväng += dt * .2; sig.position.y = g.position.y = SY + Math.sin(t * .8) * .1; }
    });
  }));
  lägg(drev({ antal: 70, färg: 0xffb850, storlek: .08, bredd: D * .9, höjd: SH + 2, fart: .35, glöd: true }));
  if (R.gnistor) lägg(drev({ antal: 120, färg: 0xffa24a, storlek: .1, bredd: 28, höjd: 8, fart: 1, glöd: true }));
  if (R.snö) lägg(drev({ antal: 900, färg: 0xffffff, storlek: .13, bredd: 40, höjd: 14, fart: -1.1 }));
  await Promise.all(jobb.map((j) => j.catch((e) => console.warn("möbel saknas", e))));
}

// Ringar runt emblemet. De första i listan får platserna närmast kamerans startläge.
function platser(n) {
  const får = (r) => Math.floor(Math.PI * 2 * r / 2.5), R = [Math.max(6.4, Math.min(7.4, n * 2.7 / 6.283))];   // gott om luft mellan alla
  while (R.reduce((a, r) => a + får(r), 0) < n) { R[0] = 6.8; R.push(R.at(-1) + 2.6); }
  const summa = R.reduce((a, b) => a + b, 0), ut = []; let kvar = n;
  R.forEach((r, k) => { const antal = k === R.length - 1 ? kvar : Math.round(n * r / summa); kvar -= antal; for (let i = 0; i < antal; i++) { const a = Math.atan2(Math.sin((i + (k % 2) * .5) / antal * 6.283), Math.cos((i + (k % 2) * .5) / antal * 6.283)); const q = r + Math.sin(i * 2.4 + k) * .28; ut.push({ a, r: q, x: Math.sin(a) * q, z: Math.cos(a) * q }); } });
  return ut.sort((p, q) => Math.abs(p.a) - Math.abs(q.a) || q.r - p.r);
}

// ---------- hallen: en renderare, rummen byts i den ----------
export function hall(el, { välj = () => {}, laddar = () => {}, huvud = () => 0 } = {}) {
  const r = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  r.setPixelRatio(Math.min(devicePixelRatio, mobil ? 1.5 : 2));
  r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.15; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
  el.append(r.domElement);
  const skyltar = Object.assign(document.createElement("div"), { className: "skyltar" }); el.append(skyltar);
  const cam = new THREE.PerspectiveCamera(38, 1, .1, 260);
  r.domElement.style.touchAction = "pan-y";   // svep uppåt ska scrolla sidan
  r.setClearColor(TOMT);
  let nu = null, omg = 0, över = -1, stängd = false, smal = false;

  // Kameran: en punkt på en cirkel runt målet. "vill" är dit den ska, "är" glider efter.
  const är = { az: 0, el: .2, avst: 9, mål: new THREE.Vector3(0, 1.3, 0) }, vill = { ...är, mål: är.mål.clone() }, runtom = (a) => Math.atan2(Math.sin(a), Math.cos(a));
  let fart = 0, vila = 0;
  // hela scenen och hela emblemet ska få plats: backa tills de gör det. På mobilen får ringens sidor sticka ut.
  const hem = () => {
    const el = smal ? .3 : .27, tv = Math.tan(cam.fov * Math.PI / 360), th = tv * cam.aspect * (smal ? 1.22 : .97), c = Math.cos(el), s = Math.sin(el), tak = 1 - 2 * (huvud() + 14) / el0(); let d = nu.S, y = 0;
    const plats = (z, h) => { const dy = h - y; return (dy * c - z * s) / ((d - z * c - dy * s) * tv); };
    // scenens framkant ställs vid bildens nederkant, sedan backar kameran tills emblemet går fritt från rubriken
    do { d += .25; let a = -nu.S, b = nu.S; for (let k = 0; k < 24; k++) { y = (a + b) / 2; plats(nu.S, 0) > -.88 ? a = y : b = y; } } while (d < 110 && !(plats(0, nu.S * .84 + .75) < tak && nu.S < (d + y * s) * th));
    y -= Math.max(0, tak - plats(0, nu.S * .84 + .75)) * .42 * d * tv;   // luft över: mitt i bilden
    nu.D = d; vill.el = el; vill.avst = d; vill.mål.set(0, y, 0);
  };
  // Den valda ensam i mörkret, hela figuren i bild. På mobilen högre upp, så att siffrorna får plats under.
  const nära = (i) => {
    const p = nu.P[i], lång = Math.max(1.5, nu.höjd?.[i] ?? 2.2), y = nu.figurer[i]?.position.y ?? 0, tv = Math.tan(cam.fov * Math.PI / 360), d = lång / (2 * tv * (smal ? .38 : .6));
    vill.az = är.az + runtom(p.a - är.az); vill.el = .05; vill.avst = d; vill.mål.set(p.x, y + lång * .5 - d * tv * (smal ? .24 : .09), p.z);
  };
  let vridning = 0; const el0 = () => el.clientHeight || 1;
  // Rummet släcks och tänds. När det är mörkt göms allt utom figuren.
  function släck(dt) {
    const u = nu.scene.userData, f = nu.scene.fog, mål = nu.vald >= 0 ? 1 : 0; u.mörk += (mål - u.mörk) * (1 - Math.exp(-dt * (lugn ? 30 : mål ? 6 : 3))); if (Math.abs(mål - u.mörk) < .01) u.mörk = mål;
    const k = 1 - u.mörk; f.near = är.avst + .9 + nu.S * .35 * k; f.far = är.avst + 1.6 + (nu.S + 10.4) * k * k;
    if (mål && u.mörk > .85) nu.scene.children.forEach((o) => { if (!o.isLight && o !== nu.figurer[nu.vald]) o.visible = false; });
  }
  const hoppa = () => { Object.assign(är, { az: vill.az, el: vill.el, avst: vill.avst }); är.mål.copy(vill.mål); };
  function åk(dt) {
    vila = Math.max(0, vila - dt);
    const snurra = !lugn && nu.vald < 0 && !drar && !vila; fart += ((snurra ? (över >= 0 ? .008 : .06) : 0) - fart) * Math.min(1, dt * 1.6); vill.az += fart * dt;
    const k = 1 - Math.exp(-dt * (lugn ? 30 : 3.6)); är.az += (vill.az - är.az) * k; är.el += (vill.el - är.el) * k; är.avst += (vill.avst - är.avst) * k; är.mål.lerp(vill.mål, k);
    cam.position.set(är.mål.x + Math.sin(är.az) * Math.cos(är.el) * är.avst, är.mål.y + Math.sin(är.el) * är.avst, är.mål.z + Math.cos(är.az) * Math.cos(är.el) * är.avst); cam.lookAt(är.mål);
    nu.scene.userData.följ?.(är.az); släck(dt);
    // alla vänder sig mot den som tittar, men inte exakt lika mycket
    const sväng = 1 - Math.exp(-dt * 2.5);
    nu.figurer.forEach((f, i) => { if (f) f.rotation.y += runtom(Math.atan2(cam.position.x - f.position.x, cam.position.z - f.position.z) + (i === nu.vald ? vridning : f.userData.sned) - f.rotation.y) * sväng; });
  }
  function mått() { const w = el.clientWidth, h = el.clientHeight; if (!w || !h) return; r.setSize(w, h, false); cam.aspect = w / h; smal = w / h < 1; cam.fov = smal ? 44 : 32; cam.updateProjectionMatrix(); if (nu) { nu.vald >= 0 ? nära(nu.vald) : hem(); } }
  const ro = new ResizeObserver(mått); ro.observe(el);

  function städa(x) {
    if (!x) return;
    x.scene.traverse((o) => { if (o.isSkinnedMesh) o.skeleton?.dispose(); if ((o.isMesh || o.isPoints || o.isSprite) && o.material) for (const m of [o.material].flat()) { if (mobil) m.map?.dispose(); m.dispose?.(); } });
    x.figurer.forEach((f) => f?.userData.mixer?.stopAllAction()); skyltar.replaceChildren();
  }

  // folk: [{ id, namn, klass, rad, staty, bild }]
  async function gå(namn, folk) {
    const min = ++omg, P = platser(folk.length), ytter = Math.max(...P.map((p) => p.r)), S = ytter + 2.1;
    const x = { scene: new THREE.Scene(), P, S, D: S, figurer: [], träff: [], ticks: [], vald: -1 };
    laddar(0, folk.length);
    await möblera(x.scene, namn, ytter, S, x.ticks);
    if (min !== omg || stängd) return;
    städa(nu); nu = x; över = -1; drar = false; fart = 0; vill.az = 0; hem(); hoppa();
    x.skylt = folk.map((f, i) => { const s = document.createElement("div"); s.className = `skylt c-${f.klass}`; s.innerHTML = `<b></b><span></span>`; s.firstChild.textContent = f.namn; s.lastChild.innerHTML = f.rad; skyltar.append(s); return s; });
    let klara = 0, nästa = 0;
    const arbetare = async () => {
      while (nästa < folk.length && min === omg && !stängd) {
        const i = nästa++, f = folk[i], p = P[i]; let fig = null;
        try { if (f.staty) fig = await bygg(f.id); } catch (e) { console.warn(e); }
        if (min !== omg || stängd) return;
        if (!fig) {   // utan 3D-figur: bilden från Blizzard står på plats i stället
          fig = new THREE.Group(); fig.userData = {};
          if (f.bild) await new THREE.TextureLoader().loadAsync(f.bild).then((t) => { t.colorSpace = THREE.SRGBColorSpace; const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, alphaTest: .05 })); s.scale.set(2.3 * t.image.width / t.image.height, 2.3, 1); s.center.set(.5, 0); fig.add(s); }).catch(() => {});
          if (min !== omg) return;
        }
        fig.position.set(p.x, SCEN, p.z); fig.userData.sned = ((i * 37) % 11 - 5) * .07; fig.rotation.y = Math.atan2(cam.position.x - p.x, cam.position.z - p.z);
        x.scene.add(fig); x.figurer[i] = fig; fig.updateMatrixWorld(true);
        x.höjd ??= []; x.höjd[i] = fig.userData.kropp ? Math.min(3.1, new THREE.Box3().setFromObject(fig).max.y - fig.position.y) : 2.3;
        const m = new THREE.Mesh(new THREE.CylinderGeometry(.55, .55, x.höjd[i], 8), new THREE.MeshBasicMaterial({ visible: false })); m.position.set(p.x, fig.position.y + x.höjd[i] / 2, p.z); m.userData.i = i; x.scene.add(m); x.träff.push(m);
        laddar(++klara, folk.length);
        if (!lugn && fig.userData.A) setTimeout(() => min === omg && emote(fig, EMOTES[i % EMOTES.length]), 500 + Math.random() * 900);
      }
    };
    await Promise.all(Array.from({ length: mobil ? 2 : 4 }, arbetare));
  }

  const strå = new THREE.Raycaster(), v2 = new THREE.Vector2(), v3 = new THREE.Vector3(); let ner = null;
  const vem = (e) => { if (!nu) return -1; const b = r.domElement.getBoundingClientRect(); v2.set((e.clientX - b.left) / b.width * 2 - 1, -(e.clientY - b.top) / b.height * 2 + 1); strå.setFromCamera(v2, cam); return strå.intersectObjects(nu.träff)[0]?.object.userData.i ?? -1; };
  const duken = r.domElement; let drar = false, sist = [0, 0];
  duken.addEventListener("pointermove", (e) => {
    if (drar) { const dx = e.clientX - sist[0], dy = e.clientY - sist[1]; sist = [e.clientX, e.clientY]; if (nu?.vald >= 0) vridning += dx * .011; else { vill.az -= dx * .0055; if (e.pointerType === "mouse") vill.el = Math.min(.55, Math.max(.06, vill.el + dy * .002)); } return; }
    if (e.pointerType === "mouse") { över = nu?.vald >= 0 ? -1 : vem(e); duken.style.cursor = över >= 0 ? "pointer" : "grab"; }
  });
  duken.addEventListener("pointerleave", () => { över = -1; });
  duken.addEventListener("pointerdown", (e) => { ner = [e.clientX, e.clientY]; sist = [...ner]; drar = true; duken.setPointerCapture(e.pointerId); });
  const släpp = () => { drar = false; vila = 3; };
  duken.addEventListener("pointercancel", () => { släpp(); ner = null; });
  duken.addEventListener("pointerup", (e) => { släpp(); if (!ner || Math.hypot(e.clientX - ner[0], e.clientY - ner[1]) > 6) return; if (nu?.vald >= 0) { if (Math.abs(e.clientX - el.getBoundingClientRect().left - el.clientWidth / 2) > el.clientWidth * .16) fokus(-1); return; } const i = vem(e); if (i >= 0) fokus(i); });
  function fokus(i) {
    if (!nu) return; nu.vald = i; över = -1;
    vridning = 0; if (i >= 0) nära(i); else { nu.scene.children.forEach((o) => { o.visible = true; }); hem(); vila = 1.2; }
    // den som står mellan kameran och den valda kliver åt sidan så länge
    const p = nu.P[i], skym = (x, z) => { if (!p) return false; const l = (x - p.x) * Math.sin(p.a) + (z - p.z) * Math.cos(p.a), t = (x - p.x) * Math.cos(p.a) - (z - p.z) * Math.sin(p.a); return l > .3 && Math.abs(t - .4) < 2.1; };
    nu.figurer.forEach((f, j) => { if (f) f.visible = j === i || !skym(f.position.x, f.position.z); });
    if (i >= 0) nu.scene.children.forEach((o) => { if (o.userData.låg) o.visible = !skym(o.position.x, o.position.z); });
    if (i >= 0 && nu.figurer[i]?.userData.A) emote(nu.figurer[i]); välj(i);
  }

  // Skyltarna: den man pekar på vinner, sedan de närmaste. De som skulle krocka göms, och de bortom emblemet får vara i fred.
  function skyltning() {
    const w = el.clientWidth, h = el.clientHeight, tagna = [], långt = nu.P.map((p, i) => Math.hypot(p.x - cam.position.x, p.z - cam.position.z) - (nu.skylt[i].classList.contains("syns") ? .8 : 0));
    const ordning = nu.skylt.map((s, i) => i).sort((a, b) => (b === över) - (a === över) || långt[a] - långt[b]);
    for (const i of ordning) {
      const s = nu.skylt[i], f = nu.figurer[i]; let syns = !!f && nu.vald < 0 && (i === över || långt[i] < nu.D - .2) && tagna.length < (smal ? 4 : 9);
      if (syns) {
        v3.set(f.position.x, f.position.y + nu.höjd[i] + .16, f.position.z).project(cam);
        s.b ??= s.offsetWidth; s.h ??= s.offsetHeight;
        const X = (v3.x * .5 + .5) * w, Y = (-v3.y * .5 + .5) * h - 22, ruta = [X - s.b / 2 - 3, Y - s.h, X + s.b / 2 + 3, Y];
        syns = v3.z < 1 && ruta[0] > 2 && ruta[2] < w - 2 && ruta[1] > 2 && !tagna.some((t) => t[0] < ruta[2] && t[2] > ruta[0] && t[1] < ruta[3] && t[3] > ruta[1]);
        if (syns) { tagna.push(ruta); s.style.transform = `translate(${(X - s.b / 2).toFixed(1)}px,${(Y - s.h).toFixed(1)}px)`; }
      }
      s.classList.toggle("syns", syns); s.classList.toggle("pekad", i === över);
    }
  }

  let synlig = true, tid = 0, bildnr = 0, nästaEmote = 5; const io = new IntersectionObserver(([e]) => { synlig = e.isIntersecting; }); io.observe(el);
  const klocka = new THREE.Clock();
  r.setAnimationLoop(() => {
    const dt = Math.min(.1, klocka.getDelta()); if (!nu || !synlig || document.hidden) return;
    tid += dt; nu.ticks.forEach((f) => f(dt, tid)); nu.figurer.forEach((f) => f?.userData.mixer?.update(dt));
    åk(dt);
    // då och då gör någon av de närmaste något
    if (!lugn && nu.vald < 0 && (nästaEmote -= dt) < 0) { nästaEmote = 2.5 + Math.random() * 3; const n = nu.figurer.map((f, i) => i).filter((i) => nu.figurer[i]?.userData.A && nu.figurer[i].position.distanceTo(cam.position) < nu.D); if (n.length) emote(nu.figurer[n[(Math.random() * n.length) | 0]], EMOTES[(Math.random() * EMOTES.length) | 0]); }
    if (mobil) r.shadowMap.autoUpdate = bildnr++ % 3 === 0;
    r.render(nu.scene, cam); skyltning();
  });
  mått();
  return { gå, fokus, info: () => r.info.render, vrid: (a) => { vill.az = a; hoppa(); vila = 30; }, stang() { stängd = true; ro.disconnect(); io.disconnect(); r.setAnimationLoop(null); städa(nu); r.dispose(); r.domElement.remove(); skyltar.remove(); } };
}
