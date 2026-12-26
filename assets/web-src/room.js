// Digit's room: draws the walls, and each thing in it, as pictures with the right perspective, light
// and shadows. lair.py puts them together on the desktop, so nothing here runs while the room only shows.
// One unit is the height of the character. The front of the room is at z = 0, the back wall at -depth.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { THINGS, Kit } from './things.js';

const BOUNDARY = 0.02; // Room around a picture for smooth edges and light
const BAND = 256; // The most rows of pixels that are drawn at once. A whole screen would need hundreds of MB for a moment

/** What the walls, the floor and the ceiling are made of. */
const STYLES = {
  workshop: { wall: '#4a525e', low: '#353c47', floor: '#3d434d', ceiling: '#2b3038', line: '#20242b', shine: '#79828f', panel: 1.15, light: '#ffe9cf', hazard: true, plates: true },
  station: { wall: '#c3cbd6', low: '#8e98a8', floor: '#727c8b', ceiling: '#a3acba', line: '#5f6978', shine: '#f4f8ff', panel: 1.5, light: '#eef6ff', plates: true },
  arcade: { wall: '#35265c', low: '#241843', floor: '#1d1436', ceiling: '#191130', line: '#120b26', shine: '#6b4fb0', panel: 1.9, light: '#e3ccff', grid: true },
  cozy: { wall: '#b98d68', low: '#7c5438', floor: '#80573a', ceiling: '#d2b594', line: '#5b3a24', shine: '#dcb48c', panel: 0.42, light: '#ffe2b8', wood: true },
};

const smooth = (c, x0, y0, x1, y1, stops) => {
  const gradient = c.createLinearGradient(x0, y0, x1, y1);
  for (const [at, color] of stops) gradient.addColorStop(at, color);
  return gradient;
};

/** kind: "wall", "floor" or "ceiling". wide and tall are in units. */
function surface(kind, wide, tall, look, energy) {
  const scale = Math.min(190, 2000 / Math.max(wide, tall));
  const canvas = document.createElement('canvas');
  const w = canvas.width = Math.round(wide * scale), h = canvas.height = Math.round(tall * scale);
  const c = canvas.getContext('2d', { willReadFrequently: true }); // Without the graphics chip, whose memory is Digit's own
  let seed = Math.round(wide * 97 + tall * 31) || 1;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  c.fillStyle = look[kind];
  c.fillRect(0, 0, w, h);
  const groove = (x0, y0, x1, y1) => {
    for (const [shift, color, thick] of [[0, look.line, 2.4], [1.8, look.shine + '55', 1.2]]) {
      c.strokeStyle = color;
      c.lineWidth = thick;
      c.beginPath();
      c.moveTo(x0 + (x0 === x1 ? shift : 0), y0 + (y0 === y1 ? shift : 0));
      c.lineTo(x1 + (x0 === x1 ? shift : 0), y1 + (y0 === y1 ? shift : 0));
      c.stroke();
    }
  };
  const step = look.panel * scale;
  if (kind === 'wall') {
    const skirt = h - 0.62 * scale; // The lower part of the wall
    for (let x = (w / 2) % step - step, n = 0; x < w; x += step, n++) { // Each panel a little different
      c.fillStyle = random() < 0.5 ? `rgba(255,255,255,${0.05 * random()})` : `rgba(0,0,0,${0.09 * random()})`;
      c.fillRect(x, 0, step, h);
    }
    c.fillStyle = look.low;
    c.fillRect(0, skirt, w, h - skirt);
    for (let x = (w / 2) % step; x < w; x += step) groove(x, 0, x, look.wood ? skirt : h);
    if (!look.wood) groove(0, h * 0.3, w, h * 0.3);
    if (look.wood) for (let x = (w / 2) % (step * 1.6); x < w; x += step * 1.6) groove(x, skirt, x, h);
    if (look.plates) for (let x = (w / 2) % step; x < w; x += step) for (const y of [0.3 * h - 9, 0.3 * h + 11, skirt - 10]) for (const side of [-9, 11]) {
      c.fillStyle = look.line;
      c.beginPath(); c.arc(x + side, y, 2.4, 0, 7); c.fill();
      c.fillStyle = look.shine + '99';
      c.beginPath(); c.arc(x + side - 0.6, y - 0.7, 1.1, 0, 7); c.fill();
    }
    const band = 0.055 * scale;
    if (look.hazard) {
      c.save();
      c.beginPath(); c.rect(0, skirt - band / 2, w, band); c.clip();
      c.fillStyle = '#d8a52a'; c.fillRect(0, skirt - band, w, band * 2);
      c.fillStyle = '#20232a';
      for (let x = -band; x < w + band; x += band * 2) { c.beginPath(); c.moveTo(x, skirt + band); c.lineTo(x + band, skirt + band); c.lineTo(x + band * 3, skirt - band); c.lineTo(x + band * 2, skirt - band); c.fill(); }
      c.restore();
    } else if (look.wood) {
      c.fillStyle = look.line; c.fillRect(0, skirt - band / 2, w, band);
      c.fillStyle = look.shine; c.fillRect(0, skirt - band / 2, w, band * 0.3);
    } else {
      c.shadowColor = energy; c.shadowBlur = 0.16 * scale;
      c.fillStyle = energy;
      for (let i = 0; i < 2; i++) c.fillRect(-10, skirt - band * 0.22, w + 20, band * 0.44);
      c.shadowBlur = 0;
    }
    c.fillStyle = smooth(c, 0, h - 0.09 * scale, 0, h, [[0, look.shine], [0.12, look.low], [1, look.line]]); // The strip along the floor
    c.fillRect(0, h - 0.09 * scale, w, 0.09 * scale);
    // It gets darker toward the corners
    c.fillStyle = smooth(c, 0, 0, 0, h, [[0, 'rgba(0,0,0,0.5)'], [0.16, 'rgba(0,0,0,0.12)'], [0.4, 'rgba(0,0,0,0)'], [0.86, 'rgba(0,0,0,0.05)'], [1, 'rgba(0,0,0,0.45)']]);
    c.fillRect(0, 0, w, h);
  } else if (kind === 'floor') {
    if (look.wood) {
      const board = 0.24 * scale;
      for (let x = 0, n = 0; x < w; x += board, n++) {
        for (let y = -random() * 2 * scale; y < h;) {
          const long = (1.4 + random()) * scale;
          c.fillStyle = `rgba(${random() < 0.5 ? '255,214,170' : '40,16,4'},${0.16 * random()})`;
          c.fillRect(x, y, board, long);
          groove(x, y, x + board, y);
          y += long;
        }
        groove(x, 0, x, h);
      }
    } else {
      for (let x = (w / 2) % step; x < w + step; x += step) for (let y = h; y > -step; y -= step) {
        c.fillStyle = random() < 0.5 ? `rgba(255,255,255,${0.05 * random()})` : `rgba(0,0,0,${0.12 * random()})`;
        c.fillRect(x - step, y - step, step, step);
        if (look.plates && random() < 0.3) { // A plate with a pattern to grip
          c.strokeStyle = look.shine + '2e'; c.lineWidth = 2;
          for (let i = 0.06; i < 1; i += 0.1) for (let j = 0.06; j < 1; j += 0.1) {
            const px = x - step + i * step, py = y - step + j * step, long = 0.025 * step, flip = Math.round((i + j) * 10) % 2 ? 1 : -1;
            c.beginPath(); c.moveTo(px - long, py - long * flip); c.lineTo(px + long, py + long * flip); c.stroke();
          }
        }
      }
      for (let x = (w / 2) % step; x < w; x += step) groove(x, 0, x, h);
      for (let y = h; y > 0; y -= step) groove(0, y, w, y);
      if (look.grid) {
        c.strokeStyle = energy; c.shadowColor = energy; c.shadowBlur = 12; c.lineWidth = 2.6; c.globalAlpha = 0.75;
        for (let x = (w / 2) % (step / 2); x < w; x += step / 2) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, h); c.stroke(); }
        for (let y = h; y > 0; y -= step / 2) { c.beginPath(); c.moveTo(0, y); c.lineTo(w, y); c.stroke(); }
        c.globalAlpha = 1; c.shadowBlur = 0;
      }
    }
    c.fillStyle = smooth(c, 0, 0, 0, h, [[0, 'rgba(0,0,0,0.5)'], [0.14, 'rgba(0,0,0,0.12)'], [0.35, 'rgba(0,0,0,0)']]);
    c.fillRect(0, 0, w, h);
  } else {
    for (let x = (w / 2) % step; x < w; x += step) groove(x, 0, x, h);
  }
  const sides = 0.5 * scale; // The corners at the left and right
  for (const [from, to] of [[0, sides], [w, w - sides]]) {
    c.fillStyle = smooth(c, from, 0, to, 0, [[0, 'rgba(0,0,0,0.42)'], [0.3, 'rgba(0,0,0,0.14)'], [1, 'rgba(0,0,0,0)']]);
    c.fillRect(Math.min(from, to), 0, sides, h);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  texture.onUpdate = () => { canvas.width = canvas.height = 0; }; // The graphics chip has its own copy now
  return texture;
}

export class Room {
  /** spec: see Lair.describe() in lair.py. Its lengths are in units, except for pixels. */
  constructor(renderer, spec) {
    this.renderer = renderer;
    this.update(spec);
  }

  update(spec) {
    this.clear();
    const { width, height, depth, eye, far, left, right, top, bottom, energy } = this.spec = spec;
    const look = STYLES[spec.style] || STYLES.workshop;
    const scene = this.scene = new THREE.Scene();
    this.kit = new Kit(spec);
    // Looks straight at the back wall from in front of the middle, so all upright lines stay upright
    this.camera = new THREE.PerspectiveCamera();
    this.camera.position.set(0, eye, far);

    // The walls
    this.shell = new THREE.Group();
    const wall = (kind, wide, tall, place, turn) => {
      const mesh = new THREE.Mesh(new THREE.PlaneGeometry(wide, tall, 1, 1), new THREE.MeshStandardMaterial({ map: surface(kind, wide, tall, look, energy), roughness: kind === 'floor' ? 0.55 : 0.85, metalness: 0.05 }));
      mesh.position.set(...place);
      mesh.rotation.set(...turn);
      mesh.receiveShadow = true;
      this.shell.add(mesh);
    };
    const out = 1.2; // The room goes on a little toward the viewer
    wall('wall', width, height, [0, height / 2, -depth], [0, 0, 0]);
    wall('wall', depth + out, height, [-width / 2, height / 2, (out - depth) / 2], [0, Math.PI / 2, 0]);
    wall('wall', depth + out, height, [width / 2, height / 2, (out - depth) / 2], [0, -Math.PI / 2, 0]);
    wall('floor', width, depth + out, [0, 0, (out - depth) / 2], [-Math.PI / 2, 0, 0]);
    wall('ceiling', width, depth + out, [0, height, (out - depth) / 2], [Math.PI / 2, 0, 0]);
    // Beams and lamps under the ceiling
    const lamps = Math.max(1, Math.round(width / 4));
    const beam = new THREE.MeshStandardMaterial({ color: look.low, roughness: 0.7 });
    const bulb = new THREE.MeshBasicMaterial({ color: look.light });
    for (let i = 0; i < lamps; i++) {
      const x = width * ((i + 0.5) / lamps - 0.5);
      const box = new THREE.Mesh(new RoundedBoxGeometry(1.1, 0.07, 0.3, 2, 0.02), beam);
      box.position.set(x, height - 0.05, -depth * 0.62);
      const tube = new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.03, 0.2), bulb);
      tube.position.set(x, height - 0.095, -depth * 0.62);
      this.shell.add(box, tube);
    }
    scene.add(this.shell);

    // Light: soft from everywhere, one lamp that throws the shadows, and the glow of the things themselves
    scene.add(new THREE.HemisphereLight(0xffffff, look.floor, 1.9 * (spec.brightness ?? 1)));
    const sun = new THREE.DirectionalLight(look.light, 3.0 * (spec.brightness ?? 1));
    sun.position.set(-width * 0.18, height * 1.5, depth * 0.9);
    sun.target.position.set(0, 0, -depth * 0.55);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.radius = 5;
    sun.shadow.bias = -0.0008;
    sun.shadow.normalBias = 0.012;
    Object.assign(sun.shadow.camera, { left: -width / 2 - 0.5, right: width / 2 + 0.5, top: height * 0.8 + depth / 2, bottom: -height * 0.6 - depth / 2, near: 0.1, far: height * 3 + depth * 3 });
    // Things that stand in the lamp's way outside of the room don't count
    scene.add(sun, sun.target);

    this.things = new Map();
    let lights = 0;
    for (const item of spec.things) {
      if (!THINGS[item.kind]) continue;
      const group = this.kit.build(item);
      group.position.set(item.x, item.y, item.z);
      group.rotation.y = item.turn || 0;
      group.scale.setScalar(item.size || 1);
      group.traverse((part) => {
        if (!part.isMesh) return;
        part.castShadow = !part.userData.glows && !part.material.transparent;
        part.receiveShadow = part.castShadow;
      });
      scene.add(group);
      this.things.set(item.id, group);
      if (group.userData.light && lights < 7) { // More would make every picture slow
        const { color, strength, at, reach } = group.userData.light;
        const light = new THREE.PointLight(color, strength, reach || 5, 1.6);
        light.position.set(...at);
        light.distance *= item.size || 1;
        light.intensity *= (item.size || 1) ** 2;
        group.add(light);
        lights++;
      }
    }
    scene.updateMatrixWorld(true);
    this.box = { left, right, top, bottom };
  }

  /** Only the part of the view between these, in pixels from the left and top of the screen. */
  look(left, top, right, bottom) {
    const { far, eye, pixels, middle, floor } = this.spec;
    const near = 0.1, scale = near / far;
    // The front of the room is as large as the screen, and floor is where its ground begins
    const x = (value) => (value - middle) / pixels * scale, y = (value) => ((floor - value) / pixels - eye) * scale;
    this.camera.projectionMatrix.makePerspective(x(left), x(right), y(top), y(bottom), near, 60);
    this.camera.projectionMatrixInverse.copy(this.camera.projectionMatrix).invert();
    this.camera.updateMatrixWorld();
  }

  /** The part of the view between these, in pixels of the screen, drawn band by band. Returns a data address. */
  picture(left, top, right, bottom, ratio, type) {
    const { renderer } = this;
    const wide = Math.round((right - left) * ratio), tall = Math.round((bottom - top) * ratio), most = Math.min(BAND, tall);
    const target = new THREE.WebGLRenderTarget(wide, most, { samples: 4, colorSpace: THREE.SRGBColorSpace, internalFormat: 'RGBA8' });
    target.isXRRenderTarget = true; // As in studio.js
    const { enabled, type: kind, autoUpdate } = renderer.shadowMap;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    const pixels = new Uint8Array(wide * most * 4), row = wide * 4, high = (bottom - top) / tall;
    const image = new ImageData(wide, tall), { data } = image;
    for (let first = 0; first < tall; first += most) {
      this.look(left, top + first * high, right, top + (first + most) * high);
      renderer.setRenderTarget(target);
      renderer.clear();
      renderer.render(this.scene, this.camera);
      renderer.shadowMap.autoUpdate = false; // The shadows are the same for all bands
      renderer.readRenderTargetPixels(target, 0, 0, wide, most, pixels);
      for (let y = first; y < Math.min(tall, first + most); y++) {
        const from = (first + most - 1 - y) * row;
        data.set(pixels.subarray(from, from + row), y * row);
      }
    }
    renderer.setRenderTarget(null);
    Object.assign(renderer.shadowMap, { enabled, type: kind, autoUpdate });
    target.dispose();
    if (type === 'image/png') for (let i = 0; i < data.length; i += 4) { // The colors are multiplied by their opacity
      const alpha = data[i + 3];
      if (alpha && alpha < 255) for (let j = i; j < i + 3; j++) data[j] = Math.min(255, data[j] * 255 / alpha);
    }
    const canvas = document.createElement('canvas');
    canvas.width = wide;
    canvas.height = tall;
    canvas.getContext('2d', { willReadFrequently: true }).putImageData(image, 0, 0);
    const url = canvas.toDataURL(type, 0.93);
    canvas.width = canvas.height = 0;
    return url;
  }

  /** What doesn't get drawn still throws its shadow. */
  show(shell, id) {
    this.shell.visible = shell;
    for (const [name, group] of this.things) group.traverse((part) => {
      if (part.isSprite) part.visible = shell; // Light on the walls. In the picture of a thing it would shine twice
      if (!part.isMesh) return;
      part.material = name === id ? this.kit.shown(part.material) : this.kit.hidden(part.material);
    });
  }

  /** The empty room with the light and the shadows of everything in it. */
  drawShell(ratio) {
    const { left, right, top, bottom } = this.box;
    this.show(true, null);
    return this.picture(left, top, right, bottom, ratio, 'image/jpeg');
  }

  /** One thing alone. Returns its picture and where it belongs: [left, top, width, height] in pixels of the screen. */
  drawThing(id, ratio) {
    const group = this.things.get(id);
    if (!group) return null;
    this.show(false, id);
    const box = new THREE.Box3();
    group.traverse((part) => { if (part.isMesh) box.expandByObject(part); });
    const { far, eye, pixels, middle, floor } = this.spec, sides = [Infinity, Infinity, -Infinity, -Infinity];
    for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
      const size = far / (far - z), px = middle + x * size * pixels, py = floor - (eye + (y - eye) * size) * pixels;
      sides[0] = Math.min(sides[0], px); sides[1] = Math.min(sides[1], py);
      sides[2] = Math.max(sides[2], px); sides[3] = Math.max(sides[3], py);
    }
    const room = BOUNDARY * pixels;
    const left = Math.floor(sides[0] - room), top = Math.floor(sides[1] - room), wide = Math.ceil(sides[2] + room) - left, tall = Math.ceil(sides[3] + room) - top;
    return { box: [left, top, wide, tall], url: this.picture(left, top, left + wide, top + tall, ratio, 'image/png') };
  }

  clear() {
    this.scene?.traverse((part) => {
      part.geometry?.dispose();
      part.shadow?.dispose();
      for (const material of [part.material].flat()) if (material) { material.map?.dispose(); material.dispose(); }
    });
    this.kit?.dispose();
    this.scene = null;
  }
}
