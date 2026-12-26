// Draws one VRM character on a transparent page. vrm_body.py calls window.digit.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import { VRMAnimationLoaderPlugin, createVRMAnimationClip, VRMLookAtQuaternionProxy } from '@pixiv/three-vrm-animation';
import { Jets } from './jets.js';
import { Power } from './power.js';
import { Scan } from './scan.js';
import { Cloak } from './cloak.js';
import { Keepsake } from './keepsake.js';
import { Weapons } from './weapons.js';
import { Studio } from './studio.js';
import { Mirror } from './mirror.js';
import { Room } from './room.js';
import { Paint } from './paint.js';
import { ChestNumber } from './number.js';
import { Movies } from './movies.js';
import { Lamp } from './lamp.js';
import { SuitUp } from './suit.js';
import { Treads } from './treads.js';

const options = new URLSearchParams(location.search);
let floorMargin = Number(options.get('floor') || 12); // CSS pixels below the feet
const MAX_TEXTURE = Number(options.get('texture') || 512); // The character is small on screen
const FPS = Number(options.get('fps') || 30);
const SLEEP_FPS = 10;
const FIELD_OF_VIEW = 24;
const HEADROOM = 1.18; // Space for hair, raised arms and jumps
const WALK_TURN = 1.1; // Radians to the side while walking
const HOVER_TURN = 0.55;
const THROW_TURN = 1.1;
const MOST_LEAN = 1.25; // Radians, for a character that is thrown
const SCAN_TURN = 0.75;
const WATCH_TURN = 0.6;
const AIM_TURN = { left: 0.95, right: 0.6 }; // The cannon is on the left arm, so it has to show on the other side
const SLASH_TURN = 0.55;
const SLASHES = ['slash', 'chop', 'whirl', 'fence'];
const WALK_STRIDE = 1.15; // Meters covered by one loop of walk.vrma. "build" in a character's effects.json can say otherwise
const PORTAL_DEPTH = 3.2; // How far away the character is when it vanishes, compared to its height
const PORTAL_SILL = 0.08; // How high it steps to get over the portal's rim
const PORTAL_RISE = 0.2; // How high its feet are when it vanishes, because the ground rises toward the horizon
const PORTAL_INSIDE = 0.3; // From this share of the way on, it is behind the rim
const PORTAL_OPENING = 0.97; // The rim moves in waves, so the way through is a little smaller than the ring

// Digit's face names, as VRM expressions every character can have
const MOODS = {
  idle: {}, speaking: {}, thinking: {},
  excited: { happy: 0.8 }, sad: { sad: 1 }, angry: { angry: 1 }, surprised: { surprised: 1 },
  relaxed: { relaxed: 1 }, sleeping: { blink: 1 },
};
const MOOD_ANIMATION = { speaking: 'talk', thinking: 'think', sleeping: 'sleep' };
const MOUTH = ['aa', 'ih', 'ou', 'ee', 'oh'];

const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: options.get('gpu') || 'low-power' });
renderer.setClearColor(0x000000, 0);
document.body.appendChild(renderer.domElement);
const gl = renderer.getContext();
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(FIELD_OF_VIEW, 1, 0.1, 100);
const sun = new THREE.DirectionalLight(0xffffff, Math.PI * 0.65);
sun.position.set(0.6, 1.2, 1.5);
scene.add(sun, new THREE.AmbientLight(0xffffff, Math.PI * 0.28));
const turntable = new THREE.Group(); // Turns the character to face where it walks
turntable.rotation.order = 'ZYX'; // Turns first, then leans to the side
const gaze = new THREE.Object3D();
scene.add(turntable, gaze);

const loader = new GLTFLoader();
loader.register((parser) => new VRMLoaderPlugin(parser));
loader.register((parser) => new VRMAnimationLoaderPlugin(parser));

let vrm = null, mixer = null, actions = {}, current = null, height = 1.6, loadNumber = 0;
const thrown = { lean: 0, push: 0, now: 0 }; // now: the lean that shows, because it follows softly
let mood = 'idle', talking = false, walking = 0, walkSpeed = 0, held = false, falling = null, hovering = null, scanning = 0, oneShot = null;
let jets = null, power = null, scan = null, cloak = null, weapons = null, paint = null, chestNumber = null, movies = null, suit = null, lamp = null, treads = null; // Only for characters that have these effects
let stride = WALK_STRIDE;
let places = {}; // Where this body wears and holds things, if not where the first one does. See "places" in GEMINI.md
let seated = false; // Sits with the "rest" animation instead of standing
let gateway = null; // The portal's size: { width, height }, compared to the space above the floor line
let flyingPose; // The animation for a fast flight, if the character has one
let through = null; // While it goes through a portal: { phase, seconds, share }. share runs from 0 to 1
let studio = null; // Poses and pictures. See studio.js
let filming = false; // While a clip is made, each picture of it moves the clock
let room = null; // Digit's lair, while pictures of it are made
let back = { size: 1, lean: 0 }; // How far back in its lair the character is. See standBack()
let keepsake = null; // A medal or a plaster after a battle
let watching = null, typeSpeed = null; // While the user types: which way to look, and how fast to type along
let mirror = null; // Copies the mouse with the whole body. See mirror.js
let dance = null; // While it dances to music: { name, beats, period, at }. See danceTo()
let aim = null, slashSide = 0; // Where the cannon points on the page, and which way the blade cuts
let cloaked = null; // While it hides: 'gone' or 'outline'. In 'outline' it keeps perfectly still
let cursor = null, solid = false, lastTime = performance.now(), nextBlink = 2, blinkTime = -1, clock = 0;
let frames = 0, mouth = { name: 'aa', until: 0 };

const report = (event, detail = {}) => console.log('DIGIT:' + JSON.stringify({ event, ...detail }));

function frame() {
  const w = innerWidth, h = innerHeight;
  if (!w || !h) return;
  // Tiny characters are drawn twice as large, because they lose too much detail otherwise
  renderer.setPixelRatio(devicePixelRatio * (h - floorMargin < 150 ? 2 : 1));
  renderer.setSize(w, h);
  // The camera sits at floor height, so toes that point at the viewer stay on the
  // floor line. Only the upper half of its view, plus the margin below, is drawn.
  const aboveFloor = h - floorMargin;
  camera.aspect = w / (2 * aboveFloor);
  camera.setViewOffset(w, 2 * aboveFloor, 0, 0, w, h);
  camera.position.set(0, 0, height * HEADROOM / Math.tan(THREE.MathUtils.degToRad(FIELD_OF_VIEW / 2)));
  camera.updateProjectionMatrix();
}

/** Shrinks textures before they reach the graphics card. */
async function shrinkTextures(root) {
  const sources = new Set();
  root.traverse((object) => {
    for (const material of [object.material].flat()) {
      if (!material) continue;
      const values = [...Object.values(material), ...Object.values(material.uniforms || {}).map((u) => u.value)];
      for (const value of values) if (value?.isTexture && value.image?.width) sources.add(value.source);
    }
  });
  let before = 0, after = 0;
  for (const source of sources) {
    const image = source.data;
    const scale = Math.min(1, MAX_TEXTURE / Math.max(image.width, image.height));
    before += image.width * image.height * 4 * 4 / 3;
    if (scale < 1) {
      source.data = await createImageBitmap(image, {
        resizeWidth: Math.max(1, Math.round(image.width * scale)), resizeHeight: Math.max(1, Math.round(image.height * scale)),
        resizeQuality: 'high', premultiplyAlpha: 'none', colorSpaceConversion: 'none',
      });
      source.needsUpdate = true;
      image.close?.();
    }
    after += source.data.width * source.data.height * 4 * 4 / 3;
  }
  return { textures: sources.size, textureMBBefore: Math.round(before / 1e6), textureMB: Math.round(after / 1e6) };
}

function removeCharacter() {
  if (!vrm) return;
  mixer.stopAllAction();
  jets?.dispose();
  scan?.dispose();
  cloak?.dispose();
  keepsake?.dispose();
  keepsake = null;
  weapons?.dispose();
  studio?.dispose();
  movies?.dispose();
  lamp?.dispose();
  suit?.dispose();
  suit = null;
  studio = movies = lamp = treads = null;
  filming = false;
  paint = chestNumber = mirror = null;
  jets = power = scan = cloak = weapons = cloaked = aim = dance = null;
  turntable.remove(vrm.scene);
  VRMUtils.deepDispose(vrm.scene);
  vrm = mixer = current = oneShot = null;
  actions = {};
}

async function load(characterUrl, animationUrls, effects = {}, numberUrl = null) {
  const number = ++loadNumber;
  let next;
  try {
    const gltf = await loader.loadAsync(characterUrl);
    next = gltf.userData.vrm;
    if (!next?.humanoid) throw new Error('This file has no VRM character in it.');
    VRMUtils.removeUnnecessaryVertices(gltf.scene);
    VRMUtils.combineSkeletons(gltf.scene);
    VRMUtils.rotateVRM0(next); // Older characters face the other way
  } catch (error) {
    const unreadable = error instanceof SyntaxError || error instanceof RangeError;
    report('error', { message: unreadable ? "This file isn't a VRM character." : String(error.message || error) });
    return;
  }
  let digits = null;
  if (numberUrl) digits = await loader.loadAsync(numberUrl).catch((error) => report('warning', { message: `The number was skipped: ${error.message || error}` }));
  const savings = await shrinkTextures(next.scene);
  if (number !== loadNumber) return VRMUtils.deepDispose(next.scene); // A newer choice replaced this one

  removeCharacter();
  vrm = next;
  vrm.scene.traverse((object) => { object.frustumCulled = false; });
  vrm.scene.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(vrm.scene);
  height = box.max.y;
  if (vrm.lookAt) {
    vrm.lookAt.target = gaze;
    const proxy = new VRMLookAtQuaternionProxy(vrm.lookAt);
    proxy.name = 'lookAtQuaternionProxy';
    vrm.scene.add(proxy);
  }
  turntable.add(vrm.scene);
  turntable.rotation.y = 0;
  gateway = effects.portal ? { width: effects.portal.front ?? effects.portal.width, height: effects.portal.height } : null;
  flyingPose = effects.movies?.giant?.rise;
  stride = effects.build?.stride > 0 ? effects.build.stride : WALK_STRIDE;
  places = effects.places || {};
  if (effects.power) power = new Power(vrm, effects.power);
  if (effects.cloak) cloak = new Cloak(renderer.domElement, effects.cloak);
  if (effects.scan) {
    scan = new Scan(vrm, effects.scan, height);
    scene.add(scan.mesh);
  }
  if (effects.weapons) {
    weapons = new Weapons(vrm, effects.weapons, height);
    scene.add(weapons.trail);
  }
  if (effects.jets) {
    jets = new Jets(vrm, effects.jets, height);
    scene.add(jets.group);
  }
  studio = new Studio(vrm, effects, height, scene);
  mirror = new Mirror(vrm);
  treads = Treads.find(vrm);
  try {
    if (effects.colors) paint = new Paint(vrm, effects.colors);
    if (digits) chestNumber = new ChestNumber(vrm, effects.number, digits.scene);
    dress(effects);
  } catch (error) {
    report('warning', { message: `Colors or number: ${error.message || error}` }); // It still works without them
  }
  if (effects.lamp) {
    lamp = new Lamp(vrm, effects.lamp, height);
    lamp.energy = effects.colors?.parts.energy.color;
  }
  if (effects.movies) {
    movies = new Movies(vrm, effects.movies, height, effects.places);
    movies.energy = effects.colors?.parts.energy.color || movies.energy;
  }
  renderer.compile(scene, camera); // So the first effect doesn't stutter
  mixer = new THREE.AnimationMixer(vrm.scene);
  mixer.addEventListener('finished', ({ action }) => { if (action === actions[oneShot]) oneShot = null; }); // Not one that is fading out
  for (const [name, url] of Object.entries(animationUrls)) {
    try {
      const animation = (await loader.loadAsync(url)).userData.vrmAnimations?.[0];
      if (!animation) throw new Error('it has no VRM animation in it');
      if (number !== loadNumber) return;
      actions[name] = mixer.clipAction(createVRMAnimationClip(animation, vrm));
    } catch (error) {
      report('warning', { message: `${name}.vrma was skipped: ${error.message || error}` });
    }
  }
  frame();
  report('loaded', {
    name: vrm.meta.name || vrm.meta.title || '', version: vrm.meta.metaVersion, animations: Object.fromEntries(Object.entries(actions).map(([key, action]) => [key, action.getClip().duration])),
    expressions: Object.keys(vrm.expressionManager?.expressionMap || {}), height: +height.toFixed(2), ...savings,
  });
}

/** Puts on the colors and the number in these effects, also while the character moves. piece by piece: see suit.js. */
function dress(effects, byPiece) {
  chestNumber?.set(effects.number.text);
  if (!paint) return;
  movies?.release();
  if (byPiece) {
    suit?.dispose();
    suit = new SuitUp(vrm, effects.colors, effects.colors.parts.energy.color);
  }
  paint.apply(effects.colors.parts);
  jets?.paint(effects.jets);
  scan?.paint(effects.scan);
  cloak?.paint(effects.cloak);
  weapons?.paint(effects.weapons, effects.colors.parts);
  if (movies) movies.energy = effects.colors.parts.energy.color;
  if (lamp) lamp.energy = effects.colors.parts.energy.color;
  if (effects.portal) studio?.paint(effects.portal);
}

function wantedAnimation() {
  let wanted;
  if (held) wanted = 'held';
  else if (studio.pose) wanted = studio.pose.animation;
  else if (cloaked) wanted = 'idle';
  else if (through) wanted = through.phase === 'gone' ? 'idle' : 'walk';
  else if (SLASHES.includes(oneShot) && (falling === null || hovering !== null)) wanted = oneShot; // Also in the air
  else if (oneShot?.startsWith('fistbump')) wanted = oneShot; // Also in the air
  else if (thrown.push > 0.15 && actions[flyingPose]) wanted = flyingPose;
  else if (hovering !== null && actions.hover) wanted = 'hover';
  else if (falling !== null) wanted = actions.fall ? 'fall' : 'held';
  else if (mood === 'sleeping') wanted = oneShot === 'powerdown' ? oneShot : 'sleep';
  else if (scanning && actions.scan) wanted = 'scan';
  else if (dance && !oneShot && !walking && actions[dance.name]) wanted = dance.name; // The mouth can move meanwhile
  else if (weapons && !oneShot && !walking && !talking && mood !== 'thinking' && (aim || weapons.isOut('blade'))) wanted = aim ? 'aim' : 'guard';
  else if (typeSpeed !== null && actions.type && !oneShot && !walking && !talking) wanted = 'type';
  else wanted = oneShot || (walking ? 'walk' : seated && actions.rest ? 'rest' : talking ? 'talk' : MOOD_ANIMATION[mood]); // The mouth also moves while it sits
  return actions[wanted] ? wanted : 'idle';
}

function updateAnimation() {
  const name = wantedAnimation();
  const action = actions[name];
  if (!action) return;
  const isNew = action !== current;
  if (isNew) {
    action.reset().setLoop(name === oneShot || studio.pose && !studio.pose.loop ? THREE.LoopOnce : THREE.LoopRepeat).play();
    action.clampWhenFinished = true;
    if (current) action.crossFadeFrom(current, name === 'rest' || current === actions.rest ? 0.7 : 0.3, false);
    if (current === actions.walk) current.timeScale = 0; // The window has stopped, so the feet do too
    current = action;
  }
  if (dance && name === dance.name) keepTime(action, isNew);
  // Steps match the ground covered, so the feet don't slide
  if (name === 'type') action.timeScale += (typeSpeed - action.timeScale) * 0.35; // The hands wait when the user does
  if (name !== 'walk') return;
  const loop = action.getClip().duration;
  // Two steps into a portal and two out of it, however far that is. A small one to turn around.
  action.timeScale = through ? loop / through.seconds * (through.phase === 'turn' ? 0.25 : 1) : walkSpeed * loop / (stride * height / 1.6);
}

/** Keeps the beats of a dance on the beats of the music, by dancing a little faster or slower. */
function keepTime(action, isNew) {
  if (isNew) action.time = 0;
  const behind = behindMusic(action);
  if (isNew) action.time = THREE.MathUtils.euclideanModulo(behind, action.getClip().duration);
  action.timeScale = action.getClip().duration / (dance.beats * dance.period) * (1 + THREE.MathUtils.clamp(isNew ? 0 : behind * 2, -0.5, 0.5));
}

/** In seconds of the animation. */
function behindMusic(action) {
  const length = action.getClip().duration;
  const behind = (performance.now() / 1000 - dance.at) / (dance.beats * dance.period) * length - action.time;
  return behind - Math.round(behind / length) * length;
}

function updateFace(delta) {
  const face = vrm.expressionManager;
  if (!face) return;
  const wears = studio.pose ? studio.pose.face || 'content' : mood;
  const target = MOODS[wears] ? { ...MOODS[wears] } : { [wears]: 1 };
  if (studio.pose?.still) blinkTime = -1; // No picture with closed eyes
  else if (mood !== 'sleeping') {
    nextBlink -= delta;
    if (nextBlink < 0) { blinkTime = 0; nextBlink = 2 + Math.random() * 4; }
    if (blinkTime >= 0) {
      blinkTime += delta;
      if (blinkTime > 0.2) blinkTime = -1;
    }
  }
  if ((talking || mood === 'speaking') && !studio.pose) {
    if (clock > mouth.until) mouth = { name: MOUTH[Math.floor(Math.random() * MOUTH.length)], until: clock + 0.08 + Math.random() * 0.1 };
    target[mouth.name] = 0.7;
  }
  const names = new Set([...MOUTH, ...Object.values(MOODS).flatMap(Object.keys), ...Object.keys(face.customExpressionMap)]);
  for (const name of names) {
    const now = face.getValue(name);
    if (now === null) continue;
    const speed = MOUTH.includes(name) ? 25 : 10;
    face.setValue(name, now + ((target[name] || 0) - now) * Math.min(1, delta * speed));
  }
  if (blinkTime >= 0) face.setValue('blink', Math.sin(Math.PI * blinkTime / 0.2));
}

/** How much of a step shows right now, from -1 (left) to 1 (right). The window moves by this,
 *  so Digit never slides while its legs do something else. */
function walkShare() {
  if (!actions.walk) return walking;
  if (current !== actions.walk) return 0;
  const turned = 1 - Math.abs(leftToTurn()) / WALK_TURN; // 0 when it still faces the viewer
  return walking * current.getEffectiveWeight() * Math.min(1, Math.max(0, turned * 1.3));
}

/** How far the character still turns, the short way round. In its lair it can walk straight away from the viewer. */
function leftToTurn() {
  const left = wantedFacing() - turntable.rotation.y;
  return left - Math.round(left / (2 * Math.PI)) * 2 * Math.PI;
}

/** Which way the character turns, in radians. */
function wantedFacing() {
  if (held || cloaked) return 0;
  if (studio.pose) return studio.pose.turn || 0;
  if (through) return through.phase === 'turn' || through.phase === 'in' ? Math.PI : 0;
  if (aim && !walking) {
    const across = aim.x - innerWidth / 2, far = Math.hypot(across, aim.y - innerHeight * 0.4) || 1;
    return across < 0 ? across / far * AIM_TURN.left : across / far * AIM_TURN.right;
  }
  if (SLASHES.includes(oneShot) && !walking) return slashSide * SLASH_TURN;
  if (thrown.push > 0.15) return hovering * THROW_TURN;
  if (hovering !== null) return hovering * HOVER_TURN;
  if (falling !== null) return 0;
  if (mood === 'sleeping') return 0.75;
  if (watching !== null && !walking && !scanning) return watching * WATCH_TURN;
  return scanning ? scanning * SCAN_TURN : walking * (WALK_TURN + back.lean);
}

/** Moves the character away from the viewer and back, and fades it where it enters the portal. */
function updateThrough(delta) {
  let way = 0; // 0 in front of the portal, 1 where it vanishes
  if (through && gateway) {
    through.share = Math.min(1, through.share + delta / through.seconds);
    const { phase, share } = through;
    way = { turn: 0, in: share, gone: 1, out: 1 - share }[phase];
    if (phase === 'gone') turntable.rotation.y = 0;
  }
  // First a step over the rim, then away from the viewer. The camera is at floor height, so only the rise lifts the feet
  const { smoothstep } = THREE.MathUtils;
  const rise = PORTAL_SILL * smoothstep(way, 0, PORTAL_INSIDE) + (PORTAL_RISE - PORTAL_SILL) * smoothstep(way, PORTAL_INSIDE, 1);
  turntable.position.set(0, rise * height, -(way ** 1.5) * PORTAL_DEPTH * height);
  if (weapons) turntable.position.x = weapons.push();
  studio.update(delta, clock, turntable, weapons);
  lean(delta);
  const { style } = renderer.domElement;
  turntable.visible = way < 1;
  style.opacity = Math.max(0.01, 1 - smoothstep(way, 0.82, 1)); // At 0, the browser stops showing it and can take a second to start again
  if (way > PORTAL_INSIDE) {
    style.filter = `brightness(${1 - 0.8 * smoothstep(way, PORTAL_INSIDE, 1)})`; // The dark swallows it
    style.maskImage = opening();
  } else if (style.maskImage) style.filter = style.maskImage = ''; // Not always, because the cloak has a filter too
}

/** Leans into the direction of a throw, around the middle of the body. The jets lean with it. */
function lean(delta) {
  const wanted = THREE.MathUtils.clamp(held ? 0 : -thrown.lean, -MOST_LEAN, MOST_LEAN);
  thrown.now += (wanted - thrown.now) * Math.min(1, delta * 9);
  if (Math.abs(thrown.now) < 0.002) thrown.now = 0;
  turntable.rotation.z = thrown.now;
  // Lying down, it and its flames are longer than the window is wide, so it gets a little smaller and moves ahead
  const share = Math.abs(thrown.now) / MOST_LEAN, size = 1 - 0.18 * share, ahead = 0.14 * height * share;
  turntable.scale.setScalar(size);
  const x = (size * height / 2 - ahead) * Math.sin(thrown.now), y = height / 2 * (1 - size * Math.cos(thrown.now)) + ahead * Math.cos(thrown.now);
  turntable.position.x += x;
  turntable.position.y += y;
  if (!jets) return;
  jets.group.rotation.z = thrown.now;
  jets.group.scale.setScalar(size);
  jets.group.position.set(x, y, 0);
  jets.push = thrown.push;
}

/** Hides what reaches over the portal's rim, which is in front of the character now. See Portal in portal.py. */
function opening() {
  const tall = innerHeight - floorMargin, half = gateway.height / 2 * tall;
  const size = `${gateway.width / 2 * tall * PORTAL_OPENING}px ${half * PORTAL_OPENING}px`;
  return `radial-gradient(${size} at 50% ${tall - half}px, #000 97%, transparent)`;
}

function updateGaze() {
  const pixel = height * HEADROOM / (innerHeight - floorMargin);
  if (through) gaze.position.set(0, height * 0.9, wantedFacing() ? -20 : 5);
  else if (studio.pose) gaze.position.set(0, height * 0.6, 5);
  else if (aim) gaze.position.set((aim.x - innerWidth / 2) * pixel, (innerHeight - floorMargin - aim.y) * pixel, 2);
  else if (mood === 'thinking') gaze.position.set(1.5, height * 1.8, 2);
  else if (watching !== null && !walking) gaze.position.set(watching * 2.5, height * 1.4, 2);
  else if (cursor && !walking) gaze.position.set((cursor.x - innerWidth / 2) * pixel, (innerHeight - floorMargin - cursor.y) * pixel, 2);
  else gaze.position.set(walking * 5, height * 0.9, 2);
}

/** step: seconds that pass, for a clip. Otherwise as many as really did. */
function render(step) {
  if (filming && !step?.seconds) return;
  const now = performance.now();
  const delta = step?.seconds || Math.min(0.1, (now - lastTime) / 1000);
  lastTime = now;
  clock += delta;
  cloak?.update(delta, cloaked);
  if (vrm && cloaked !== 'outline') {
    turntable.rotation.y += leftToTurn() * Math.min(1, delta * 8);
    updateThrough(delta);
    updateAnimation();
    mixer.update(delta);
    updateFace(delta);
    updateGaze();
    mirror.pose(delta);
    if (weapons) {
      const pixel = height * HEADROOM / (innerHeight - floorMargin);
      if (aim) weapons.target = new THREE.Vector3((aim.x - innerWidth / 2) * pixel, (innerHeight - floorMargin - aim.y) * pixel, 0);
      weapons.pose(delta, clock);
    }
    const driven = treads && !held && falling === null && !through ? Math.abs(walkShare()) * walkSpeed / Math.sin(WALK_TURN) : 0; // Meters per second along the treads
    treads?.pose(delta, driven);
    movies?.pose(delta, actions, current);
    movies?.release();
    vrm.update(delta);
    treads?.update(delta, driven * delta, held ? 'held' : falling !== null || studio.lift > 0.005 ? 'air' : 'ground');
    movies?.update(delta);
    lamp?.update(delta);
    if (suit?.update(delta)) {
      suit.dispose();
      suit = null;
    }
    weapons?.update(delta, clock, SLASHES.includes(oneShot) && current === actions[oneShot] && current.time > 0.08);
    jets?.update(delta, clock, held ? null : studio.lift > 0.005 ? studio.lift * height : falling);
    scan?.update(delta, clock, held || falling !== null || mood === 'sleeping' ? 0 : scanning);
    power?.update(delta, mood === 'sleeping');
  }
  renderer.render(scene, camera);
  frames++;
  // Is the character under the mouse, or only empty space?
  solid = false;
  if (cursor && through?.phase !== 'gone' && cloaked !== 'gone' && cursor.x >= 0 && cursor.y >= 0 && cursor.x < innerWidth && cursor.y < innerHeight) {
    // Small characters are hard to hit, so pixels around the mouse count too
    const ratio = renderer.getPixelRatio();
    const near = Math.round(Math.max(0, 12 * (1 - (innerHeight - floorMargin) / 200)) * ratio);
    const side = 2 * near + 1, pixels = new Uint8Array(4 * side * side);
    gl.readPixels(Math.floor(cursor.x * ratio) - near, Math.floor((innerHeight - 1 - cursor.y) * ratio) - near, side, side, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
    for (let i = 3; i < pixels.length && !solid; i += 4) solid = pixels[i] > 40;
  }
}

function loop() {
  requestAnimationFrame(render);
  const isStill = mood === 'sleeping' && !held && falling === null && !power?.isChanging && oneShot !== 'powerdown';
  setTimeout(loop, 1000 / (isStill ? SLEEP_FPS : FPS));
}

window.digit = {
  load,
  /** effects: the character's own, with other colors or another number. See colors.py. */
  dress(effects, byPiece) { if (vrm) dress(effects, byPiece); },
  /** One of MOODS, or an extra expression that this character has. */
  setMood(name) { mood = MOODS[name] || vrm?.expressionManager?.getExpression(name) ? name : 'idle'; },
  /** Moves the mouth and hands, with the face that the mood gives. */
  setTalking(value) { talking = value; },
  /** direction: -1 left, 0 standing, 1 right. pixelsPerSecond: how fast the window moves. */
  setWalking(direction, pixelsPerSecond) {
    walking = direction;
    walkSpeed = pixelsPerSecond * height * HEADROOM / (innerHeight - floorMargin);
  },
  setHeld(value) { held = value; },
  setSeated(value) { seated = value; },
  /** phase: 'turn', 'in', 'gone' or 'out', or null for the normal place. */
  goThrough(phase, seconds) { through = phase && { phase, seconds, share: 0 }; },
  /** 'medal', 'plaster' or null. See keepsake.js. */
  setKeepsake(kind) {
    if ((keepsake?.kind || null) === kind) return;
    keepsake?.dispose();
    keepsake = kind && vrm ? new Keepsake(vrm, height, kind, places[kind]) : null;
  },
  /** Where on the page the glowing palm is. */
  palm() {
    const at = movies?.palmPlace()?.project(camera);
    return at ? [(at.x + 1) / 2 * innerWidth, (1 - at.y) / 2 * innerHeight] : null;
  },
  /** "palm" with 0 to 2, "eyes" or "code" with true or false, "plant" with "head", "hands" or false, "plantLook" or "can". See movies.js and plant.js. */
  setMovie(name, on) { movies?.set(name, on); },
  setLamp(on) { lamp?.turn(on); },
  /** Far back in its lair the character looks smaller, and its feet stay where they are. lean: how much more it
   *  turns away from the viewer while it walks, in radians. lift: pixels above the floor, for a jump. */
  standBack(size, lean, lift) {
    back = { size, lean };
    const { style } = renderer.domElement;
    style.transformOrigin = `50% ${innerHeight - floorMargin}px`;
    style.transform = size < 1 || lift ? `translateY(${-lift}px) scale(${size})` : '';
  },
  /** Digit's room, drawn as pictures. See room.js and lair_room.py. spec: what is in it, or null when it isn't needed. */
  setRoom(spec) {
    if (!spec) { room?.clear(); room = null; } else if (room) room.update(spec); else room = new Room(renderer, spec);
  },
  drawShell(ratio) { return room?.drawShell(ratio); },
  drawThing(id, ratio) { return room?.drawThing(id, ratio); },
  /** 'gone', 'outline' or null. See cloak.js. */
  setCloak(state) { if (state) oneShot = null; cloaked = state; },
  /** pixels: how far below the character the ground is, or null once it has landed.
   *  hover: null while falling, or the direction it hovers in: -1, 0 or 1. */
  /** After a throw. lean: radians to the right. push: how hard the jets burn, 0 to 1. */
  setThrown(lean, push) { thrown.lean = lean; thrown.push = push; },
  setFalling(pixels, hover) {
    falling = pixels === null ? null : pixels * height * HEADROOM / (innerHeight - floorMargin);
    hovering = hover;
  },
  /** direction of the scanning beam: -1 left, 1 right, 0 off. */
  setScanning(direction) { scanning = direction; },
  /** While the user types: -1 looks left, 1 right, 0 up, null at the mouse. */
  setWatching(direction) { watching = direction; },
  /** Types along in the air at this speed. 0 holds the hands still, null stops. */
  typeAlong(speed) { typeSpeed = speed; },
  /** Dances this animation, which has so many beats, until danceTo(null). period: seconds per beat of the
   *  music. wait: seconds until a beat on which the animation begins, which can be in the past. */
  danceTo(name, beats, period, wait) { dance = name ? { name, beats, period, at: performance.now() / 1000 + wait } : null; },
  /** Strikes a pose until the next call. pose: { animation, face, turn, blade, cannon, jets, portal }, or null to end it. */
  strike(pose) { if (studio && !(pose && !actions[pose.animation])) { studio.strike(pose, weapons); if (pose && current === actions[pose.animation]) current.reset(); } },
  /** A picture of the character alone, as a data address. look: the background, or null for none. */
  shoot(look, tall) { return studio?.shoot(renderer, scene, look, tall); },
  /** The next picture of a clip. The character moves by this many seconds, however long the picture takes. */
  film(look, tall, seconds) {
    if (!studio) return null;
    filming = true;
    render({ seconds });
    return studio.shoot(renderer, scene, look, tall);
  },
  /** After the last picture. */
  endShoot() { filming = false; lastTime = performance.now(); studio?.end(); },
  /** 'blade' or 'cannon', out or not. See weapons.js. */
  setWeapon(name, out) { weapons?.set(name, out); if (name === 'cannon' && !out) aim = null; },
  /** Points the cannon at a place on the page, which may be outside of it. No place lowers it. */
  aimAt(x, y) { aim = weapons && x !== undefined && x !== null ? { x, y } : null; if (weapons && !aim) weapons.target = null; },
  /** Gathers energy at the muzzle for this many seconds. 0 stops. */
  chargeUp(seconds) { if (weapons) { weapons.charging = seconds ? 1 / seconds : 0; if (!seconds) weapons.charge = 0; } },
  /** The recoil and the flash. Returns where on the page the shot begins. */
  fire(power) {
    if (!weapons) return null;
    const at = weapons.fire(power).project(camera);
    return [(at.x + 1) / 2 * innerWidth, (1 - at.y) / 2 * innerHeight];
  },
  /** side: -1 left, 1 right, 0 to the viewer. */
  slash(name, side) { if (actions[name]) { slashSide = side; oneShot = name; current === actions[name] && current.reset(); } },
  /** Copies the mouse: x to the right and y up, from -1 to 1. Nothing ends it. */
  mirror(x, y) { if (mirror) mirror.goal = x === undefined || x === null ? null : { x, y }; },
  setFloorMargin(pixels) { floorMargin = pixels; frame(); },
  /** Starts it again if it has just ended, or it would never report its end. */
  play(name) { if (actions[name]) { oneShot = name; if (current === actions[name] && !current.isRunning()) current.reset(); } },
  /** Mouse position inside the page. Returns whether the character is under it, and walkShare(). */
  pointer(x, y) {
    const floor = innerHeight - floorMargin; // Where it would be if the character were as large as usual
    cursor = { x: innerWidth / 2 + (x - innerWidth / 2) / back.size, y: floor + (y - floor) / back.size };
    return [solid, vrm ? walkShare() : 0];
  },
  /** For tests: how many seconds the dance is behind the music, or null. */
  behind() { return dance && current === actions[dance.name] ? behindMusic(current) : null; },
  stats() {
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    return JSON.stringify({ frames, seconds: performance.now() / 1000, calls: renderer.info.render.calls, triangles: renderer.info.render.triangles,
      textures: renderer.info.memory.textures, gpu: info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : 'unknown',
      heapMB: Math.round((performance.memory?.usedJSHeapSize || 0) / 1e6), animation: wantedAnimation(), mood });
  },
};
addEventListener('resize', frame);
frame();
loop();
report('ready');
