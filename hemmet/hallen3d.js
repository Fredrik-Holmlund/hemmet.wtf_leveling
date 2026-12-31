// ============================================================================
// STATYERNA I 3D: laddas bara när någon väcker dem (hallen.template.html). Byggda ur spelets egna filer,
// packade av prototyp/hallen/statyer/packa_hallen.py till assets/hallen/.
//   kroppar/<ras>-<kön>.glb   delas av alla med samma ras och kön
//   figurer/<id>.json         vilka geosets som syns, kroppens texturer och delarna i fästpunkterna
//   delar/<fil-id>.glb        hjälmar, axlar, vapen, sköldar (delas)
// ============================================================================
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { clone as klona } from "three/addons/utils/SkeletonUtils.js";

const UT = "hallen/statyer/";
const EMOTES = ["EmoteCheer", "EmoteWave", "EmoteFlex", "EmoteSalute", "BattleRoar"];
const lugn = matchMedia("(prefers-reduced-motion: reduce)").matches;
const mobil = matchMedia("(pointer: coarse), (max-width: 760px)").matches;

const loader = new GLTFLoader(), cache = new Map();
// allt hämtas en gång, med ett extra försök om nätet hackar
const minne = (k, f) => { if (!cache.has(k)) cache.set(k, f().catch(() => new Promise((r) => setTimeout(r, 900)).then(f)).catch((e) => { cache.delete(k); throw e; })); return cache.get(k); };
const json = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(u); return r.json(); });
export const textur = (url, upprepa) => minne("t:" + url, () => new THREE.TextureLoader().loadAsync(url).then((t) => {
  t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  if (upprepa) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
}));

// M2-blend: 0 opak, 1 alfanyckel, 2 alfa, 3/4/7 additivt (glöd), 5 mod, 6 mod2x
function material(map, blend, tvåsidig) {
  if (blend === 5 || blend === 6) return new THREE.MeshBasicMaterial({
    map, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending,
    blendSrc: THREE.DstColorFactor, blendDst: blend === 6 ? THREE.SrcColorFactor : THREE.ZeroFactor,
  });
  if (blend >= 3) return new THREE.MeshBasicMaterial({ map, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
  return new THREE.MeshStandardMaterial({
    map, roughness: 0.78, metalness: 0.08, alphaTest: blend === 1 ? 0.5 : 0, transparent: blend === 2,
    side: tvåsidig || blend === 1 ? THREE.DoubleSide : THREE.FrontSide,
  });
}

export async function del(fid, tex) {
  const obj = (await minne("d:" + fid, () => loader.loadAsync(`${UT}delar/${fid}.glb`))).scene.clone(true), jobb = [];
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const { textureType, textureFile, blend = 0, twoSided, alpha = 1 } = o.userData;
    if (alpha < 0.05) { o.visible = false; return; }
    const f = textureType === 2 ? tex : textureType === 0 ? textureFile : null;
    o.material = material(null, blend, twoSided); if (blend >= 2) o.material.opacity = alpha;   // t.ex. skuggan i en huva: ansiktet ska anas
     o.castShadow = blend < 3;
    if (f) jobb.push(textur(`${UT}texturer/${f}.webp`, true).then((t) => { o.material.map = t; o.material.needsUpdate = true; }));
  });
  await Promise.all(jobb);
  return obj;
}

export async function bygg(id) {
  const r = await minne("f:" + id, () => json(`${UT}figurer/${id}.json`));
  const [g, info] = await Promise.all([
    minne("k:" + r.kropp, () => loader.loadAsync(`${UT}kroppar/${r.kropp}.glb`)),
    minne("i:" + r.kropp, () => json(`${UT}kroppar/${r.kropp}.json`)),
  ]);
  const kropp = klona(g.scene), syns = new Set(r.geosets), mantel = r.fäst.find((f) => f.slot === 15), tex = {}, jobb = [];
  await Promise.all(Object.entries(r.tex).map(async ([typ, fil]) => { tex[typ] = await textur(`${UT}figurer/${fil}`); }));
  if (mantel) tex[2] = await textur(`${UT}texturer/${mantel.textur}.webp`, true);
  kropp.traverse((o) => {
    if (!o.isMesh) return;
    const ex = o.userData;
    o.frustumCulled = false;   // skinnade meshar har fel gränslåda
    if (!syns.has(ex.geoset)) { o.visible = false; return; }
    const map = ex.typ === 0 ? null : tex[ex.typ];
    if (!map && ex.typ !== 0) { o.visible = false; return; }
    o.material = material(map, ex.blend, ex["tvåsidig"]);
    if (ex.typ === 0 && ex.fil) jobb.push(textur(`${UT}texturer/${ex.fil}.webp`, true).then((t) => { o.material.map = t; o.material.needsUpdate = true; }));
    o.castShadow = ex.blend < 3; o.receiveShadow = true;
  });
  let skinnad; kropp.traverse((o) => { if (o.isSkinnedMesh && !skinnad) skinnad = o; });
  const ben = skinnad.skeleton.bones;
  await Promise.all([...jobb, ...r.fäst.filter((f) => f.modell).map(async (f) => {
    const p = info["fäst"][String(f.punkt)];
    if (!p || !ben[p.ben]) return;
    try {
      const obj = await del(f.modell, f.textur);
      obj.position.set(p.pos[0] - p.pivot[0], p.pos[1] - p.pivot[1], p.pos[2] - p.pivot[2]);
      obj.scale.multiplyScalar(p.skala || 1); if (p.vrid) obj.quaternion.premultiply(new THREE.Quaternion(...p.vrid));   // spelets egen storlek och vinkel per ras och kön
      ben[p.ben].add(obj);
    } catch (e) { console.warn(`staty ${id}: del ${f.modell} saknas`, e); }
  })]);
  kropp.rotation.y = -Math.PI / 2;   // WoW-modeller tittar längs x
  const figur = new THREE.Group(); figur.add(kropp);
  const mixer = new THREE.AnimationMixer(kropp), A = Object.fromEntries(g.animations.map((a) => [a.name, a]));
  figur.userData = { kropp, mixer, A };
  if (A.Stand) mixer.clipAction(A.Stand).play();
  return figur;
}

export function emote(f, namn = EMOTES[(Math.random() * EMOTES.length) | 0]) {
  const { mixer, A } = f.userData;
  if (!A[namn] || !A.Stand || f.userData.spelar) return;
  const s = mixer.clipAction(A.Stand), e = mixer.clipAction(A[namn]);
  e.reset().setLoop(THREE.LoopOnce, 1); e.clampWhenFinished = true; e.fadeIn(0.25).play(); s.fadeOut(0.25);
  f.userData.spelar = true;
  setTimeout(() => { s.reset().fadeIn(0.4).play(); e.fadeOut(0.4); f.userData.spelar = false; }, Math.max(200, (A[namn].duration - 0.35) * 1000));
}

// ---------- scenen ----------
function grund(el, fov) {
  const r = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  r.setPixelRatio(Math.min(devicePixelRatio, mobil ? 1.5 : 2));
  r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.2;
  r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
  el.append(r.domElement);
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(fov, 1, 0.05, 60);
  scene.add(new THREE.HemisphereLight(0xf3dfba, 0x2a2420, 1.5));
  // lägerelden: ett varmt sken nedifrån och framifrån som lyfter ansikten och socklarnas framsida
  const eld = new THREE.PointLight(0xffb478, 7, 9, 1.6); eld.position.set(-0.6, 0.9, 3.4); scene.add(eld);
  const rim = new THREE.DirectionalLight(0x3aa9c4, 1.6); rim.position.set(-4, 3, -6); scene.add(rim);
  const key = new THREE.DirectionalLight(0xffe6bd, 3.1); key.position.set(2.5, 7, 5); key.castShadow = true;
  key.shadow.mapSize.setScalar(mobil ? 1024 : 2048); Object.assign(key.shadow.camera, { left: -5, right: 5, top: 5, bottom: -2, near: 1, far: 20 });
  key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02; scene.add(key);
  const ctl = new OrbitControls(cam, r.domElement);
  ctl.enableZoom = ctl.enablePan = false; ctl.enableDamping = true; ctl.rotateSpeed = 0.6;
  r.domElement.style.touchAction = "pan-y";   // svep uppåt ska scrolla sidan, inte vrida statyn
  return { r, scene, cam, ctl };
}

// ---------- stenen: målas i webbläsaren, så att socklarna inte kostar någon nedladdning ----------
const TILE = 1.2;   // så många meter täcker en bricka
export function brus(P, frö) {   // värdebrus som går ihop i kanterna (P rutor per bricka)
  const v = new Float32Array(P * P); let s = frö * 7919 + 1;
  for (let i = 0; i < v.length; i++) { s = (s * 16807) % 2147483647; v[i] = s / 2147483647; }
  const mjuk = (t) => t * t * (3 - 2 * t);
  return (x, y) => {
    const a = x * P, b = y * P, i = Math.floor(a), j = Math.floor(b), u = mjuk(a - i), w = mjuk(b - j);
    const g = (m, n) => v[((n % P) + P) % P * P + ((m % P) + P) % P];
    return (g(i, j) * (1 - u) + g(i + 1, j) * u) * (1 - w) + (g(i, j + 1) * (1 - u) + g(i + 1, j + 1) * u) * w;
  };
}
let stenar = null;
export function stenTexturer() {
  if (stenar) return stenar;
  const N = mobil ? 256 : 512, lager = [brus(4, 1), brus(9, 2), brus(22, 3), brus(64, 4)], spricka = brus(5, 5), spricka2 = brus(13, 6), ton = brus(3, 7);
  const duk = () => Object.assign(document.createElement("canvas"), { width: N, height: N });
  const färg = duk(), höjd = duk(), cf = färg.getContext("2d"), ch = höjd.getContext("2d"), f = cf.createImageData(N, N), h = ch.createImageData(N, N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const u = x / N, v = y / N, k = (y * N + x) * 4;
    const grov = lager[0](u, v) * .5 + lager[1](u, v) * .3 + lager[2](u, v) * .2, korn = lager[3](u, v);
    // en spricka är där bruset korsar sitt mittvärde: tunna, slingrande linjer, bara på sina ställen
    const lin = Math.abs(spricka(u, v) * .7 + spricka2(u, v) * .3 - .5), djup = Math.max(0, 1 - lin / .012) * (lager[0](v, u) > .5 ? 1 : 0);
    const ljus = (.4 + grov * .95 + (korn - .5) * .3) * (1 - djup * .6), varm = ton(u, v);
    f.data[k] = (74 + varm * 16) * ljus; f.data[k + 1] = (76 + varm * 8) * ljus; f.data[k + 2] = (84 - varm * 8) * ljus; f.data[k + 3] = 255;
    h.data[k] = h.data[k + 1] = h.data[k + 2] = Math.max(0, Math.min(255, (grov * .75 + korn * .25 - djup * .5) * 255)); h.data[k + 3] = 255;
  }
  cf.putImageData(f, 0, 0); ch.putImageData(h, 0, 0);
  const t = (d, srgb) => { const x = new THREE.CanvasTexture(d); x.wrapS = x.wrapT = THREE.RepeatWrapping; x.anisotropy = 4; if (srgb) x.colorSpace = THREE.SRGBColorSpace; return x; };
  return (stenar = { map: t(färg, true), bumpMap: t(höjd) });
}

// En scen med en eller flera figurer. Returnerar { vinka(i), stang() }. Kastar om WebGL eller en staty saknas.
export async function scen(el, ids, PLATS, { fov = 30, vrid = 0.45, vid = () => {} } = {}) {
  const figurer = await Promise.all(ids.map(bygg));
  const S = grund(el, fov), stänger = new AbortController();
  if (vrid < 3) { S.ctl.minAzimuthAngle = -vrid; S.ctl.maxAzimuthAngle = vrid; }
  S.ctl.minPolarAngle = 1.1; S.ctl.maxPolarAngle = 1.52;
  const träff = PLATS.map(() => { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.55, 2.4, 8), new THREE.MeshBasicMaterial({ visible: false })); S.scene.add(m); return m; });
  figurer.forEach((f) => S.scene.add(f));

  // höga hjälmar och vingar ska få plats: mät varje figur i stället för att gissa
  const lång = figurer.map((f) => { f.updateMatrixWorld(true); return Math.max(2.3, new THREE.Box3().setFromObject(f).max.y); });
  const topp = Math.max(...PLATS.map((p, i) => p.h + lång[i])), ytter = Math.max(...PLATS.map((p) => Math.abs(p.x)));
  function ram() {
    const w = el.clientWidth, h = el.clientHeight; if (!w || !h) return;
    S.r.setSize(w, h, false); S.cam.aspect = w / h; S.cam.updateProjectionMatrix();
    const a = w / h, sprid = Math.max(0.4, Math.min(1, a / 1.7)), fv = THREE.MathUtils.degToRad(fov) / 2;
    PLATS.forEach((p, i) => {
      const x = p.x * sprid;
      träff[i].position.set(x, p.h + 1.2, p.z);
      figurer[i].position.set(x, p.h, p.z); figurer[i].rotation.y = -Math.atan2(x, 9) * 0.9;
    });
    const höjd = topp + 0.15, d = Math.max((ytter * sprid + 0.95) / (Math.tan(fv) * a), höjd / 2 / Math.tan(fv)) + 0.1;
    S.cam.position.set(0, höjd * 0.55, d); S.ctl.target.set(0, höjd * 0.47, -0.2); S.ctl.update();
  }
  ram();
  const ro = new ResizeObserver(ram); ro.observe(el);
  let syns = true; const io = new IntersectionObserver(([e]) => { syns = e.isIntersecting; }); io.observe(el);

  const ray = new THREE.Raycaster(), v = new THREE.Vector2(); let ner = null;
  const vem = (e) => {
    const b = S.r.domElement.getBoundingClientRect();
    v.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1); ray.setFromCamera(v, S.cam);
    const h = ray.intersectObjects(träff)[0]; return h ? träff.indexOf(h.object) : -1;
  };
  S.r.domElement.addEventListener("pointerdown", (e) => { ner = [e.clientX, e.clientY]; }, { signal: stänger.signal });
  S.r.domElement.addEventListener("pointerup", (e) => {
    if (!ner || Math.hypot(e.clientX - ner[0], e.clientY - ner[1]) > 6) return;
    const i = vem(e); if (i >= 0) { emote(figurer[i]); vid(i); }
  }, { signal: stänger.signal });

  const klocka = new THREE.Clock();
  S.r.setAnimationLoop(() => {
    const dt = Math.min(0.1, klocka.getDelta());
    if (!syns || document.hidden) return;
    figurer.forEach((f) => f.userData.mixer.update(dt)); S.ctl.update(); S.r.render(S.scene, S.cam);
  });
  if (!lugn) figurer.forEach((f, i) => setTimeout(() => emote(f, EMOTES[i % EMOTES.length]), 300 + i * 380));
  return {
    vinka: (i) => figurer[i] && emote(figurer[i]),
    bild: () => { figurer.forEach((f) => f.userData.mixer.update(0.3)); S.r.render(S.scene, S.cam); return S.r.info.render; },   // för test
    stang() { stänger.abort(); ro.disconnect(); io.disconnect(); S.r.setAnimationLoop(null); S.ctl.dispose(); S.r.dispose(); S.r.domElement.remove(); },
  };
}
