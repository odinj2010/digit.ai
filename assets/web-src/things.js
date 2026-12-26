// The things in Digit's room, built from simple shapes. One unit is the height of the character.
// Things on the floor stand on y = 0 and look toward +z. Things on a wall have their back at z = 0.
// THINGS has one function for each kind; what else lair.py needs to know about it is in its KINDS.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const PI = Math.PI;

export class Kit {
  /** spec: the colors of the room and its character: { light, dark, energy } as text. */
  constructor(spec) {
    this.spec = spec;
    this.materials = [];
    this.twins = new Map(); // Of materials that only throw a shadow
    const plain = (color, roughness = 0.6, metalness = 0.05, more = {}) => this.keep(new THREE.MeshStandardMaterial({ color, roughness, metalness, ...more }));
    this.plain = plain;
    this.shell = plain(spec.light, 0.42);
    this.dark = plain(spec.dark, 0.5);
    this.steel = plain('#8b95a3', 0.38, 0.35);
    this.iron = plain('#4b535f', 0.5, 0.3);
    this.black = plain('#15181d', 0.45);
    this.wood = plain('#8f6240', 0.7);
    this.darkWood = plain('#5a3a26', 0.7);
    this.brass = plain('#d9a63a', 0.32, 0.45);
    this.rubber = plain('#22262c', 0.9);
    this.paper = plain('#efe9da', 0.9);
    this.red = plain('#cf4338', 0.5);
    this.energy = this.glow(spec.energy);
  }

  keep(material) { this.materials.push(material); return material; }

  /** Shines by itself. */
  glow(color, strength = 1) {
    const bright = new THREE.Color(color).lerp(new THREE.Color('#ffffff'), 0.25).multiplyScalar(strength);
    return this.keep(new THREE.MeshBasicMaterial({ color: bright }));
  }

  hidden(material) {
    if (material.userData.shown) return material;
    if (!this.twins.has(material)) {
      const twin = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false, side: material.side });
      twin.userData.shown = material;
      this.twins.set(material, twin);
    }
    return this.twins.get(material);
  }

  shown(material) { return material.userData.shown || material; }

  build(item) {
    this.item = item;
    this.group = new THREE.Group();
    let seed = item.seed || 1;
    this.random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
    THINGS[item.kind](this, item);
    return this.group;
  }

  add(geometry, material, x = 0, y = 0, z = 0, turn = [0, 0, 0]) {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(x, y, z);
    mesh.rotation.set(...turn);
    if (material.isMeshBasicMaterial) mesh.userData.glows = true;
    (this.into || this.group).add(mesh);
    return mesh;
  }

  /** y is the bottom of the box, z its middle. */
  box(w, h, d, material, x = 0, y = 0, z = 0, round = 0.015, turn) {
    const radius = Math.min(round, w / 2.1, h / 2.1, d / 2.1);
    return this.add(radius > 0.001 ? new RoundedBoxGeometry(w, h, d, 3, radius) : new THREE.BoxGeometry(w, h, d), material, x, y + h / 2, z, turn);
  }

  /** y is the bottom. */
  tube(r0, r1, h, material, x = 0, y = 0, z = 0, turn, sides = 40) { return this.add(new THREE.CylinderGeometry(r1, r0, h, sides), material, x, y + h / 2, z, turn); }

  /** Along z, such as a wheel or a button that looks at the viewer. */
  disc(r, d, material, x, y, z, sides = 40) { return this.add(new THREE.CylinderGeometry(r, r, d, sides), material, x, y, z, [PI / 2, 0, 0]); }

  ball(r, material, x, y, z, squash = 1) { const mesh = this.add(new THREE.SphereGeometry(r, 32, 22), material, x, y, z); mesh.scale.y = squash; return mesh; }

  ring(r, thick, material, x, y, z, turn, arc = 2 * PI) { return this.add(new THREE.TorusGeometry(r, thick, 14, 60, arc), material, x, y, z, turn); }

  /** points: [radius, y] from the bottom up. */
  lathe(points, material, x = 0, y = 0, z = 0) { return this.add(new THREE.LatheGeometry(points.map(([r, h]) => new THREE.Vector2(r, h)), 44), material, x, y, z); }

  /** points: [x, y], as a flat shape of this thickness. */
  plate(points, depth, material, x = 0, y = 0, z = 0, turn, bevel = 0.006) {
    const shape = new THREE.Shape(points.map(([a, b]) => new THREE.Vector2(a, b)));
    return this.add(new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 2 }), material, x, y, z, turn);
  }

  wire(points, thick, material) {
    const way = new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)));
    return this.add(new THREE.TubeGeometry(way, points.length * 12, thick, 8), material);
  }

  /** A picture. draw(context, width, height) paints it. glows: it isn't lit by the lamps. */
  picture(w, h, draw, x, y, z, { glows = false, turn, clear = false, tall = 360 } = {}) {
    const canvas = document.createElement('canvas');
    canvas.height = tall;
    canvas.width = Math.round(tall * w / h);
    draw(canvas.getContext('2d'), canvas.width, canvas.height);
    const map = new THREE.CanvasTexture(canvas);
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = 8;
    const material = this.keep(glows ? new THREE.MeshBasicMaterial({ map, transparent: clear }) : new THREE.MeshStandardMaterial({ map, roughness: 0.75, transparent: clear }));
    return this.add(new THREE.PlaneGeometry(w, h), material, x, y, z, turn);
  }

  /** Light in the air around something that shines. */
  halo(size, color, x, y, z, strength = 0.4) {
    if (!this.haze) {
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = 128;
      const c = canvas.getContext('2d'), g = c.createRadialGradient(64, 64, 0, 64, 64, 64);
      for (const [at, alpha] of [[0, 1], [0.25, 0.5], [0.55, 0.14], [1, 0]]) g.addColorStop(at, `rgba(255,255,255,${alpha})`);
      c.fillStyle = g;
      c.fillRect(0, 0, 128, 128);
      this.haze = new THREE.CanvasTexture(canvas);
    }
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.haze, color, opacity: strength, transparent: true, depthWrite: false }));
    sprite.position.set(x, y, z);
    sprite.scale.setScalar(size);
    (this.into || this.group).add(sprite);
  }

  /** What the thing throws onto the walls and the floor. */
  shine(color, strength, at, reach) { this.group.userData.light = { color, strength, at, reach }; }

  dispose() {
    for (const material of [...this.materials, ...this.twins.values()]) { material.map?.dispose(); material.dispose(); }
    this.haze?.dispose();
  }
}

const FONT = '"Segoe UI", "DejaVu Sans", sans-serif';

/** Text as large as fits. */
function words(c, text, x, y, widest, size, weight = 800) {
  do c.font = `${weight} ${size}px ${FONT}`; while (c.measureText(text).width > widest && (size *= 0.94) > 6);
  c.textAlign = 'center';
  c.textBaseline = 'middle';
  c.fillText(text, x, y);
}

function neon(c, color, draw) {
  c.strokeStyle = c.fillStyle = color;
  c.shadowColor = color;
  for (const blur of [38, 18, 8]) { c.shadowBlur = blur; draw(); }
  c.shadowBlur = 5;
  c.strokeStyle = c.fillStyle = '#ffffff';
  c.globalAlpha = 0.85;
  draw();
  c.globalAlpha = 1;
}

const BOOKS = ['#b5483e', '#d2a03c', '#4a7d5c', '#3f6aa8', '#7c528f', '#c9c2b0', '#2f7f8c', '#a8623a', '#59616e', '#8c2f45'];
function books(kit, count, width, x, y, z, titles = []) {
  let at = x;
  for (let i = 0; i < count && at < x + width - 0.02; i++) {
    const thick = 0.024 + 0.022 * kit.random(), tall = 0.15 + 0.06 * kit.random(), lean = i === count - 1 && at < x + width - 0.08 ? -0.22 : 0;
    const color = BOOKS[Math.floor(kit.random() * BOOKS.length)];
    kit.box(thick, tall, 0.13, kit.plain(color, 0.7), at + thick / 2 + (lean ? 0.025 : 0), y, z, 0.004, [0, 0, -lean]);
    if (!lean) {
      kit.box(thick * 1.02, 0.008, 0.132, kit.brass, at + thick / 2, y + tall * 0.82, z, 0);
      if (titles[i]) kit.picture(thick * 0.8, tall * 0.62, (c, w, h) => { c.translate(w / 2, h / 2); c.rotate(PI / 2); c.fillStyle = '#fff6df'; words(c, titles[i].slice(0, 26), 0, 0, h * 0.96, w * 0.72, 600); }, at + thick / 2, y + tall * 0.44, z + 0.067, { clear: true, tall: 256 });
    }
    at += thick + 0.003;
  }
}

/** Something on a base with a little plate that says what it is for. */
function stand(kit, note, tall = 0.62) {
  kit.box(0.36, 0.05, 0.36, kit.dark, 0, 0, 0, 0.012);
  kit.box(0.28, tall - 0.1, 0.28, kit.shell, 0, 0.05, 0, 0.02);
  kit.box(0.36, 0.05, 0.36, kit.dark, 0, tall - 0.05, 0, 0.012);
  kit.box(0.3, 0.012, 0.012, kit.energy, 0, tall - 0.08, 0.142, 0);
  if (note) kit.picture(0.25, 0.13, (c, w, h) => {
    c.fillStyle = '#e2b552'; c.fillRect(0, 0, w, h);
    c.strokeStyle = '#7d5a17'; c.lineWidth = 8; c.strokeRect(12, 12, w - 24, h - 24);
    c.fillStyle = '#3c2a08';
    const parts = note.split(' '), half = Math.ceil(parts.length / 2);
    if (parts.length > 2) { words(c, parts.slice(0, half).join(' '), w / 2, h * 0.34, w * 0.84, h * 0.3); words(c, parts.slice(half).join(' '), w / 2, h * 0.68, w * 0.84, h * 0.3); } else words(c, note, w / 2, h / 2, w * 0.84, h * 0.36);
  }, 0, tall * 0.52, 0.143, { tall: 200 });
  return tall;
}

function poster(kit, w, h, draw) {
  kit.box(w + 0.05, h + 0.05, 0.03, kit.black, 0, -h / 2 - 0.025, 0.015, 0.008);
  kit.picture(w, h, draw, 0, 0, 0.032, { tall: 480 });
}

function screenLines(c, w, h) {
  c.fillStyle = 'rgba(0,0,0,0.18)';
  for (let y = 0; y < h; y += 6) c.fillRect(0, y, w, 2.4);
}

export const THINGS = {
  /** Where Digit sleeps: a plate with a ring, and a back with the plug. */
  dock(kit) {
    kit.tube(0.44, 0.4, 0.07, kit.dark);
    kit.tube(0.37, 0.36, 0.03, kit.shell, 0, 0.07);
    kit.ring(0.33, 0.012, kit.energy, 0, 0.101, 0, [PI / 2, 0, 0]);
    kit.ring(0.2, 0.008, kit.energy, 0, 0.101, 0, [PI / 2, 0, 0]);
    kit.box(0.42, 1.12, 0.12, kit.shell, 0, 0.05, -0.36, 0.05);
    kit.box(0.3, 0.92, 0.03, kit.dark, 0, 0.15, -0.295, 0.012);
    for (let i = 0; i < 5; i++) kit.box(0.2, 0.05, 0.02, i < 4 ? kit.energy : kit.iron, 0, 0.3 + i * 0.12, -0.278, 0.008);
    kit.plate([[-0.03, 0.09], [0.035, 0.09], [0.012, 0.02], [0.045, 0.02], [-0.03, -0.09], [-0.005, -0.01], [-0.045, -0.01]], 0.01, kit.energy, 0, 0.99, -0.285);
    for (const side of [-1, 1]) {
      kit.ring(0.3, 0.025, kit.iron, side * 0.16, 0.42, -0.3, [PI / 2, 0, side > 0 ? -0.35 : PI + 0.35 - PI / 2.4], PI / 2.4);
      kit.box(0.03, 0.8, 0.03, kit.energy, side * 0.215, 0.22, -0.32, 0.01);
    }
    kit.wire([[0.2, 0.12, -0.42], [0.42, 0.03, -0.42], [0.6, 0.02, -0.3], [0.8, 0.02, -0.45]], 0.016, kit.rubber);
    kit.halo(1.3, kit.spec.energy, 0, 0.55, -0.24, 0.24);
    kit.shine(kit.spec.energy, 1.5, [0, 0.5, 0.15], 3.2);
  },

  bench(kit) {
    kit.box(1.5, 0.07, 0.55, kit.wood, 0, 0.58, 0, 0.012);
    for (const x of [-0.68, 0.68]) for (const z of [-0.21, 0.21]) kit.box(0.07, 0.58, 0.07, kit.iron, x, 0, z, 0.008);
    kit.box(1.36, 0.04, 0.46, kit.iron, 0, 0.14, 0, 0.008);
    kit.box(0.42, 0.34, 0.44, kit.red, 0.44, 0.2, 0, 0.015); // Drawers
    for (let i = 0; i < 3; i++) { kit.box(0.37, 0.09, 0.02, kit.plain('#a93229', 0.5), 0.44, 0.215 + i * 0.105, 0.22, 0.006); kit.box(0.16, 0.014, 0.02, kit.steel, 0.44, 0.265 + i * 0.105, 0.237, 0.005); }
    kit.box(0.3, 0.2, 0.3, kit.plain('#6b7a55'), -0.45, 0.18, 0, 0.01);
    kit.box(0.2, 0.16, 0.24, kit.wood, -0.12, 0.18, 0.02, 0.008);
    // A screen with a drawing of a gear
    kit.box(0.05, 0.12, 0.05, kit.black, 0.42, 0.65, -0.12);
    kit.box(0.46, 0.32, 0.04, kit.black, 0.42, 0.74, -0.12, 0.014, [-0.06, 0, 0]);
    kit.picture(0.42, 0.28, (c, w, h) => {
      c.fillStyle = '#071521'; c.fillRect(0, 0, w, h);
      c.strokeStyle = kit.spec.energy; c.lineWidth = 5; c.shadowColor = kit.spec.energy; c.shadowBlur = 14;
      c.beginPath();
      for (let i = 0; i <= 96; i++) { const a = i / 96 * 2 * PI, r = h * (i % 12 < 6 ? 0.36 : 0.29); c.lineTo(w * 0.36 + Math.cos(a) * r, h / 2 + Math.sin(a) * r); }
      c.stroke(); c.beginPath(); c.arc(w * 0.36, h / 2, h * 0.12, 0, 7); c.stroke();
      c.lineWidth = 4; for (let i = 0; i < 6; i++) { c.beginPath(); c.moveTo(w * 0.68, h * (0.2 + i * 0.12)); c.lineTo(w * (0.78 + 0.16 * kit.random()), h * (0.2 + i * 0.12)); c.stroke(); }
      screenLines(c, w, h);
    }, 0.42, 0.9, -0.092, { glows: true, turn: [-0.06, 0, 0] });
    // A vise, a wrench, a screwdriver, nuts and a mug
    kit.box(0.2, 0.05, 0.12, kit.plain('#3a6ea8', 0.45), -0.56, 0.65, 0.12); kit.box(0.05, 0.1, 0.12, kit.steel, -0.63, 0.69, 0.12); kit.box(0.05, 0.1, 0.12, kit.steel, -0.52, 0.69, 0.12);
    kit.add(new THREE.CylinderGeometry(0.011, 0.011, 0.16), kit.steel, -0.44, 0.73, 0.12, [0, 0, PI / 2]);
    kit.box(0.26, 0.016, 0.03, kit.steel, -0.12, 0.652, 0.13, 0.006, [0, 0.4, 0]); kit.ring(0.028, 0.012, kit.steel, -0.245, 0.662, 0.185, [PI / 2, 0, 0], 5);
    kit.add(new THREE.CylinderGeometry(0.016, 0.02, 0.09), kit.red, 0.1, 0.667, 0.16, [0, 0.3, PI / 2]); kit.add(new THREE.CylinderGeometry(0.006, 0.006, 0.12), kit.steel, 0.2, 0.667, 0.13, [0, 0.3, PI / 2]);
    for (let i = 0; i < 4; i++) kit.tube(0.018, 0.018, 0.013, kit.brass, -0.02 + 0.06 * kit.random(), 0.65, 0.02 + 0.1 * kit.random(), [0, 0, 0], 6);
    kit.tube(0.04, 0.045, 0.1, kit.shell, -0.33, 0.65, -0.06); kit.ring(0.028, 0.008, kit.shell, -0.285, 0.7, -0.06);
    // A robot arm being repaired
    kit.box(0.12, 0.05, 0.12, kit.dark, -0.08, 0.65, -0.12); kit.box(0.045, 0.24, 0.05, kit.shell, -0.08, 0.69, -0.12, 0.018, [0, 0, 0.25]); kit.ball(0.034, kit.energy, -0.112, 0.93, -0.12); kit.box(0.2, 0.045, 0.05, kit.shell, -0.02, 0.93, -0.12, 0.018, [0, 0, 0.2]);
    kit.box(0.05, 0.012, 0.016, kit.dark, 0.1, 0.985, -0.105); kit.box(0.05, 0.012, 0.016, kit.dark, 0.1, 0.955, -0.105);
    kit.shine(kit.spec.energy, 0.35, [0.42, 0.9, 0.2], 1.8);
  },

  /** Holds the books that Digit has read: item.books are their titles. */
  shelf(kit, item) {
    const w = 0.86, h = 1.28, d = 0.26, side = kit.spec.robot ? kit.iron : kit.darkWood, board = kit.spec.robot ? kit.steel : kit.wood;
    for (const x of [-w / 2, w / 2]) kit.box(0.045, h, d, side, x, 0, 0, 0.008);
    kit.box(w, h - 0.04, 0.02, side, 0, 0.02, -d / 2 + 0.01, 0);
    for (let i = 0; i < 5; i++) kit.box(w, 0.032, d, board, 0, 0.03 + i * 0.302, 0, 0.005);
    const read = item.books || [];
    books(kit, 9, 0.5, -0.39, 0.062 + 3 * 0.302, 0.02, read);
    books(kit, 7, 0.34, 0.04, 0.062 + 2 * 0.302, 0.02, read.slice(9));
    books(kit, 5, 0.24, -0.38, 0.062, 0.02, read.slice(16));
    kit.ball(0.075, kit.plain('#3f7fb0', 0.4), 0.26, 0.062 + 3 * 0.302 + 0.115, 0.02); // A globe
    kit.ring(0.088, 0.006, kit.brass, 0.26, 0.062 + 3 * 0.302 + 0.115, 0.02, [0, 0, 0.4], PI * 1.1); kit.tube(0.05, 0.03, 0.02, kit.brass, 0.26, 0.062 + 3 * 0.302, 0.02);
    kit.lathe([[0.035, 0], [0.06, 0.04], [0.065, 0.1], [0.035, 0.15], [0.03, 0.17]], kit.plain('#c8713d', 0.35), -0.24, 0.062 + 2 * 0.302, 0.02);
    kit.box(0.12, 0.09, 0.12, kit.plain('#d8b13f'), -0.08, 0.062 + 2 * 0.302, 0.02, 0.008);
    // A box of spare parts, and a small robot on a shelf
    kit.box(0.36, 0.14, 0.18, kit.plain('#4c6a86', 0.7), -0.18, 0.062 + 0.302, 0.01, 0.01); for (let i = 0; i < 6; i++) kit.ring(0.03, 0.012, i % 2 ? kit.steel : kit.brass, -0.31 + i * 0.052, 0.062 + 0.302 + 0.15, 0.03 * (i % 3) - 0.02, [0.4 * i, i, 0]);
    kit.box(0.08, 0.09, 0.06, kit.shell, 0.24, 0.062 + 0.302 + 0.05, 0.03, 0.018); kit.box(0.09, 0.065, 0.065, kit.shell, 0.24, 0.062 + 0.302 + 0.145, 0.03, 0.02); kit.box(0.066, 0.036, 0.01, kit.black, 0.24, 0.062 + 0.302 + 0.158, 0.062, 0.004);
    for (const s of [-1, 1]) { kit.ball(0.009, kit.energy, 0.24 + s * 0.017, 0.062 + 0.302 + 0.177, 0.069); kit.box(0.024, 0.055, 0.03, kit.dark, 0.24 + s * 0.022, 0.062 + 0.302, 0.03, 0.006); }
    kit.box(0.4, 0.15, 0.18, kit.wood, 0.18, 0.062, 0.02, 0.008); kit.box(0.1, 0.02, 0.01, kit.black, 0.18, 0.062 + 0.09, 0.112, 0);
  },

  lamp(kit) {
    kit.tube(0.17, 0.15, 0.03, kit.dark);
    kit.tube(0.014, 0.014, 1.12, kit.steel, 0, 0.03);
    kit.lathe([[0.2, 0], [0.13, 0.24]], kit.keep(new THREE.MeshBasicMaterial({ color: '#ffd79a', side: THREE.DoubleSide })), 0, 1.06);
    kit.ring(0.2, 0.007, kit.brass, 0, 1.06, 0, [PI / 2, 0, 0]); kit.ring(0.13, 0.007, kit.brass, 0, 1.3, 0, [PI / 2, 0, 0]);
    kit.halo(1.5, '#ffc877', 0, 1.16, 0.1, 0.42);
    kit.shine('#ffbe73', 3.2, [0, 1.12, 0.2], 4.5);
  },

  crates(kit) {
    const crate = (size, x, y, z, turn) => {
      const into = kit.into = new THREE.Group();
      into.position.set(x, y, z); into.rotation.y = turn;
      kit.group.add(into);
      kit.box(size * 0.94, size * 0.94, size * 0.94, kit.wood, 0, size * 0.03, 0, 0.004);
      for (const a of [-1, 1]) for (const b of [-1, 1]) { kit.box(size * 0.12, size, size * 0.12, kit.darkWood, a * size * 0.45, 0, b * size * 0.45, 0.004); kit.box(size, size * 0.12, size * 0.12, kit.darkWood, 0, a > 0 ? size * 0.88 : 0, b * size * 0.45, 0.004); kit.box(size * 0.12, size * 0.12, size, kit.darkWood, b * size * 0.45, a > 0 ? size * 0.88 : 0, 0, 0.004); }
      kit.box(size * 1.12, size * 0.1, 0.012, kit.darkWood, 0, size * 0.45, size * 0.475, 0, [0, 0, PI / 4]);
      kit.into = null;
    };
    crate(0.42, -0.2, 0, 0, 0.12); crate(0.36, 0.24, 0, 0.05, -0.2); crate(0.32, -0.14, 0.42, 0, -0.25);
    kit.box(0.14, 0.03, 0.14, kit.steel, 0.24, 0.36, 0.05); kit.ring(0.05, 0.02, kit.brass, 0.27, 0.41, 0.06, [PI / 2.3, 0, 0]);
  },

  rug(kit) {
    const { energy, dark, light } = kit.spec;
    kit.tube(0.92, 0.92, 0.012, kit.plain(dark, 0.95), 0, 0, 0, undefined, 72);
    kit.picture(1.8, 1.8, (c, w) => {
      const ring = (r, color) => { c.fillStyle = color; c.beginPath(); c.arc(w / 2, w / 2, r * w / 2, 0, 7); c.fill(); };
      ring(0.99, kit.spec.robot ? dark : '#7a2f2b'); ring(0.92, kit.spec.robot ? energy : '#e0b362'); ring(0.88, kit.spec.robot ? dark : '#7a2f2b'); ring(0.62, kit.spec.robot ? light : '#d9c4a0'); ring(0.56, kit.spec.robot ? dark : '#7a2f2b');
      c.translate(w / 2, w / 2);
      for (let i = 0; i < 24; i++) { c.rotate(PI / 12); c.fillStyle = i % 2 ? (kit.spec.robot ? energy : '#e0b362') : light; c.fillRect(-w * 0.012, -w * 0.41, w * 0.024, w * 0.07); }
      if (kit.spec.robot) { c.fillStyle = energy; words(c, kit.spec.number || '05', 0, w * 0.01, w * 0.4, w * 0.24, 900); }
    }, 0, 0.0135, 0, { turn: [-PI / 2, 0, 0], clear: true, tall: 640 });
  },

  beanbag(kit) {
    const cloth = kit.plain(kit.item.color || '#d2553f', 0.92);
    // One smooth drop, slumped to the back, with seams. Several balls on top of each other look like something else
    kit.lathe([[0, 0], [0.36, 0], [0.43, 0.06], [0.435, 0.14], [0.4, 0.25], [0.32, 0.37], [0.22, 0.47], [0.12, 0.53], [0.05, 0.55], [0, 0.555]], cloth);
    kit.box(0.07, 0.05, 0.03, kit.plain('#f2ead8', 0.9), 0, 0.545, 0);
  },

  bed(kit) {
    kit.box(1.5, 0.16, 0.72, kit.darkWood, 0, 0.08, 0, 0.015); for (const x of [-0.7, 0.7]) for (const z of [-0.3, 0.3]) kit.box(0.08, 0.12, 0.08, kit.darkWood, x, 0, z);
    kit.box(1.44, 0.14, 0.68, kit.paper, 0, 0.22, 0, 0.05); kit.box(1.0, 0.13, 0.72, kit.plain('#4d74a3', 0.95), 0.22, 0.27, 0, 0.05); kit.box(0.14, 0.135, 0.725, kit.plain('#e8dfc8', 0.95), -0.26, 0.27, 0, 0.05);
    kit.box(0.3, 0.1, 0.5, kit.paper, -0.55, 0.34, 0, 0.05); kit.box(0.07, 0.62, 0.74, kit.darkWood, -0.76, 0, 0, 0.02); kit.box(0.07, 0.4, 0.74, kit.darkWood, 0.76, 0, 0, 0.02);
  },

  speaker(kit) {
    kit.box(0.46, 0.98, 0.34, kit.black, 0, 0, 0, 0.025);
    kit.box(0.42, 0.94, 0.01, kit.dark, 0, 0.02, 0.17, 0.004);
    for (const [r, y] of [[0.155, 0.3], [0.095, 0.62], [0.045, 0.82]]) {
      kit.disc(r, 0.02, kit.iron, 0, y, 0.178); kit.ring(r, 0.012, kit.energy, 0, y, 0.188);
      kit.add(new THREE.ConeGeometry(r * 0.84, r * 0.3, 40, 1, true), kit.keep(new THREE.MeshStandardMaterial({ color: '#2a2f37', roughness: 0.7, side: THREE.DoubleSide })), 0, y, 0.192, [-PI / 2, 0, 0]); kit.ball(r * 0.3, kit.steel, 0, y, 0.19);
    }
    kit.shine(kit.spec.energy, 0.5, [0, 0.5, 0.5], 2);
  },

  server(kit) {
    kit.box(0.6, 1.36, 0.5, kit.black, 0, 0.03, 0, 0.02);
    for (const x of [-0.25, 0.25]) kit.tube(0.03, 0.03, 0.03, kit.iron, x, 0, 0.18);
    const colors = [kit.energy, kit.glow('#69ff8e'), kit.glow('#ffb13d'), kit.glow('#ff5a4d')];
    for (let i = 0; i < 9; i++) {
      const y = 0.09 + i * 0.14;
      kit.box(0.53, 0.12, 0.02, i % 4 === 3 ? kit.iron : kit.dark, 0, y, 0.252, 0.005);
      for (let j = 0; j < 7; j++) if (kit.random() < 0.8) kit.box(0.016, 0.016, 0.008, colors[Math.floor(kit.random() ** 2 * 4)], -0.22 + j * 0.034, y + 0.072, 0.264, 0);
      for (let j = 0; j < 4; j++) kit.box(0.17, 0.009, 0.006, kit.black, 0.14, y + 0.026 + j * 0.02, 0.263, 0);
      kit.box(0.14, 0.014, 0.012, i % 3 ? kit.steel : kit.energy, -0.16, y + 0.03, 0.264, 0);
    }
    kit.halo(0.9, kit.spec.energy, -0.1, 0.75, 0.3, 0.16);
    kit.shine(kit.spec.energy, 0.7, [-0.1, 0.7, 0.55], 2.2);
  },

  arcade(kit) {
    const side = kit.plain('#5a2f9a', 0.5), outline = [[-0.3, 0], [0.3, 0], [0.3, 0.52], [0.36, 0.6], [0.34, 0.66], [0.12, 0.78], [0.06, 1.14], [0.26, 1.26], [0.26, 1.42], [-0.3, 1.42]];
    for (const x of [-0.31, 0.27]) kit.plate(outline.map(([a, b]) => [-a, b]), 0.04, side, x, 0, 0, [0, PI / 2, 0]);
    kit.box(0.55, 1.4, 0.3, kit.black, 0, 0, -0.14, 0.004); kit.box(0.55, 0.52, 0.5, kit.black, 0, 0, 0.03, 0.004);
    kit.box(0.55, 0.05, 0.28, kit.dark, 0, 0.6, 0.2, 0.01, [0.35, 0, 0]);
    kit.picture(0.5, 0.42, (c, w, h) => {
      c.fillStyle = '#0a0620'; c.fillRect(0, 0, w, h);
      const px = h / 24, dot = (x, y, color, pw = 1, ph = 1) => { c.fillStyle = color; c.fillRect(x * px, y * px, px * pw, px * ph); };
      const bug = ['01010', '11111', '10101', '11111', '10001'];
      for (let n = 0; n < 8; n++) bug.forEach((line, y) => [...line].forEach((on, x) => on === '1' && dot(2 + (n % 4) * 6.4 + x, 4 + Math.floor(n / 4) * 7 + y, n < 4 ? '#ff5fa8' : '#7dff8a')));
      dot(12, 21, kit.spec.energy, 5, 1.4); dot(13.8, 19.8, kit.spec.energy, 1.4, 1.4); dot(14.1, 16.4, '#fff', 0.8, 2);
      c.fillStyle = '#ffe066'; words(c, '1UP  0' + (kit.spec.number || '05') + '00', w / 2, h * 0.07, w * 0.8, h * 0.1);
      screenLines(c, w, h);
    }, 0, 0.98, 0.075, { glows: true, turn: [-0.16, 0, 0] });
    kit.picture(0.54, 0.15, (c, w, h) => { c.fillStyle = '#1a0b3a'; c.fillRect(0, 0, w, h); neon(c, '#ff5fa8', () => words(c, 'BUG BLASTER', w / 2, h * 0.52, w * 0.9, h * 0.56, 900)); }, 0, 1.34, 0.262, { glows: true, tall: 150 });
    kit.tube(0.008, 0.008, 0.08, kit.steel, -0.13, 0.64, 0.2); kit.ball(0.026, kit.red, -0.13, 0.735, 0.2);
    for (const [i, color] of ['#ffe066', '#7dff8a', '#63ecff'].entries()) kit.tube(0.02, 0.02, 0.02, kit.glow(color), 0.02 + i * 0.065, 0.645, 0.21, [0.35, 0, 0]);
    kit.box(0.2, 0.2, 0.02, kit.iron, 0, 0.16, 0.28, 0.006); for (const x of [-0.04, 0.04]) kit.box(0.012, 0.045, 0.01, kit.glow('#ff7a3d'), x, 0.25, 0.293, 0);
    kit.halo(1.0, '#c06bff', 0, 1.08, 0.3, 0.22); kit.shine('#c06bff', 1.1, [0, 1.0, 0.55], 2.6);
  },

  tv(kit) {
    kit.box(0.56, 0.26, 0.36, kit.darkWood, 0, 0, 0, 0.015); kit.box(0.58, 0.46, 0.38, kit.plain('#b9693a', 0.55), 0, 0.26, 0, 0.04); kit.box(0.4, 0.37, 0.02, kit.black, -0.06, 0.305, 0.186, 0.03);
    kit.picture(0.35, 0.32, (c, w, h) => {
      const bars = ['#e8e8e8', '#e6dc3c', '#3cdce6', '#3ce65a', '#e63cdc', '#e6463c', '#3c50e6']; bars.forEach((color, i) => { c.fillStyle = color; c.fillRect(i * w / 7, 0, w / 7 + 1, h); });
      c.fillStyle = '#10141c'; c.fillRect(0, h * 0.68, w, h * 0.32); c.fillStyle = '#fff'; words(c, 'PLEASE STAND BY', w / 2, h * 0.84, w * 0.86, h * 0.13); screenLines(c, w, h);
    }, -0.06, 0.49, 0.198, { glows: true });
    for (const y of [0.62, 0.52]) kit.disc(0.032, 0.03, kit.steel, 0.215, y, 0.195); for (let i = 0; i < 4; i++) kit.box(0.08, 0.008, 0.01, kit.black, 0.215, 0.34 + i * 0.03, 0.19, 0);
    for (const s of [-1, 1]) { kit.add(new THREE.CylinderGeometry(0.005, 0.005, 0.34), kit.steel, s * 0.08, 0.87, -0.04, [0, 0, -s * 0.45]); kit.ball(0.012, kit.steel, s * 0.155, 1.02, -0.04); }
    kit.shine('#b9d7ff', 0.7, [-0.05, 0.5, 0.5], 2);
  },

  duck(kit) {
    const yellow = kit.plain('#ffd02e', 0.35), k = 1.25;
    kit.ball(0.2 * k, yellow, 0, 0.15 * k, 0, 0.74); kit.ball(0.12 * k, yellow, 0.11 * k, 0.37 * k, 0.02);
    kit.add(new THREE.ConeGeometry(0.09 * k, 0.17 * k, 24), yellow, -0.2 * k, 0.24 * k, 0, [0, 0, 0.9]);
    kit.ball(0.055 * k, kit.plain('#ff8427', 0.4), 0.235 * k, 0.35 * k, 0.04, 0.45);
    kit.ball(0.017 * k, kit.black, 0.175 * k, 0.415 * k, 0.115 * k); kit.ball(0.1 * k, yellow, -0.02, 0.18 * k, 0.15 * k, 0.6);
  },

  cone(kit) {
    const orange = kit.plain('#ff6f24', 0.55);
    kit.box(0.4, 0.035, 0.4, orange, 0, 0, 0, 0.012); kit.tube(0.15, 0.03, 0.5, orange, 0, 0.035); kit.tube(0.114, 0.085, 0.12, kit.paper, 0, 0.18); kit.tube(0.069, 0.052, 0.07, kit.paper, 0, 0.36);
  },

  rocket(kit) {
    kit.tube(0.24, 0.22, 0.05, kit.dark);
    kit.lathe([[0.1, 0], [0.15, 0.08], [0.17, 0.3], [0.15, 0.55], [0.09, 0.76], [0, 0.92]], kit.plain('#f0f2f5', 0.35), 0, 0.2);
    kit.lathe([[0.107, 0.72], [0.09, 0.765], [0.005, 0.93]], kit.red, 0, 0.2); kit.lathe([[0.176, 0.22], [0.178, 0.27], [0.176, 0.3]], kit.red, 0, 0.2);
    for (let i = 0; i < 4; i++) { const into = kit.into = new THREE.Group(); into.rotation.y = PI / 4 + i * PI / 2; kit.group.add(into); kit.plate([[0.12, 0.42], [0.31, 0.14], [0.31, 0.02], [0.13, 0.2]], 0.02, kit.red, 0, 0.03, -0.01); kit.into = null; }
    kit.disc(0.066, 0.03, kit.steel, 0, 0.64, 0.158); kit.disc(0.048, 0.034, kit.energy, 0, 0.64, 0.16); kit.tube(0.05, 0.085, 0.09, kit.iron, 0, 0.12);
  },

  telescope(kit) {
    for (let i = 0; i < 3; i++) { const a = i * 2 * PI / 3 + 0.5; kit.wire([[0, 0.7, 0], [Math.cos(a) * 0.14, 0.35, Math.sin(a) * 0.14], [Math.cos(a) * 0.28, 0, Math.sin(a) * 0.28]], 0.016, kit.wood); }
    kit.ball(0.045, kit.brass, 0, 0.72, 0); const lean = [0, 0.5, -PI / 2 + 0.6];
    kit.add(new THREE.CylinderGeometry(0.075, 0.066, 0.56, 32), kit.shell, 0.06, 0.82, 0, lean); kit.add(new THREE.CylinderGeometry(0.083, 0.083, 0.05, 32), kit.brass, 0.265, 0.96, -0.11, lean); kit.add(new THREE.CylinderGeometry(0.032, 0.036, 0.16, 24), kit.brass, -0.2, 0.64, 0.14, lean);
  },

  pedestal(kit) { // For the plant, which plant.py draws
    kit.lathe([[0, 0], [0.17, 0], [0.17, 0.03], [0.11, 0.07], [0.085, 0.16], [0.085, 0.3], [0.12, 0.37], [0.17, 0.4], [0.17, 0.43], [0, 0.43]], kit.spec.robot ? kit.shell : kit.wood);
    kit.ring(0.087, 0.008, kit.energy, 0, 0.24, 0, [PI / 2, 0, 0]);
    kit.shine('#fff0c0', 1.0, [0, 0.95, 0.25], 1.6);
  },

  // --- Trophies. item.note is on the plate ---

  battletrophy(kit, item) { // A bug behind glass
    const y = stand(kit, item.note);
    kit.tube(0.13, 0.12, 0.03, kit.iron, 0, y); const bug = kit.plain('#57c93f', 0.35);
    kit.ball(0.075, bug, 0, y + 0.12, 0, 0.85); kit.ball(0.048, bug, 0, y + 0.13, 0.07); for (const s of [-1, 1]) { kit.ball(0.017, kit.paper, s * 0.024, y + 0.15, 0.108); kit.ball(0.008, kit.black, s * 0.024, y + 0.15, 0.123); for (let i = 0; i < 3; i++) kit.wire([[s * 0.05, y + 0.12, -0.03 + i * 0.03], [s * 0.1, y + 0.14, -0.03 + i * 0.035], [s * 0.115, y + 0.035, -0.03 + i * 0.04]], 0.006, kit.black); }
    kit.add(new THREE.CapsuleGeometry(0.13, 0.17, 12, 36), kit.keep(new THREE.MeshStandardMaterial({ color: '#cfeeff', transparent: true, opacity: 0.2, roughness: 0.05, depthWrite: false })), 0, y + 0.16, 0);
  },

  chesstrophy(kit, item) {
    const y = stand(kit, item.note);
    kit.lathe([[0, 0], [0.1, 0], [0.105, 0.03], [0.08, 0.05], [0.085, 0.07], [0.045, 0.1], [0.036, 0.24], [0.07, 0.26], [0.045, 0.28], [0.06, 0.38], [0.066, 0.4], [0.02, 0.43], [0, 0.43]], kit.brass, 0, y);
    kit.box(0.022, 0.09, 0.02, kit.brass, 0, y + 0.42, 0, 0.004); kit.box(0.065, 0.022, 0.02, kit.brass, 0, y + 0.46, 0, 0.004);
  },

  cup(kit, item) {
    const y = stand(kit, item.note);
    kit.tube(0.08, 0.07, 0.04, kit.darkWood, 0, y); kit.lathe([[0.05, 0.04], [0.02, 0.07], [0.02, 0.13], [0.06, 0.17], [0.105, 0.26], [0.11, 0.36], [0.1, 0.36], [0.09, 0.27], [0, 0.18]], kit.keep(new THREE.MeshStandardMaterial({ color: '#d9a63a', roughness: 0.3, metalness: 0.4, side: THREE.DoubleSide })), 0, y);
    for (const s of [-1, 1]) kit.ring(0.055, 0.011, kit.brass, s * 0.115, y + 0.27, 0, [0, 0, 0]);
  },

  d20(kit, item) {
    const y = stand(kit, item.note);
    kit.add(new THREE.IcosahedronGeometry(0.16), kit.keep(new THREE.MeshStandardMaterial({ color: '#8a2be0', roughness: 0.25, flatShading: true })), 0, y + 0.15, 0, [0.35, 0.3, 0.1]);
    kit.picture(0.13, 0.11, (c, w, h) => { c.fillStyle = '#ffe9a8'; words(c, '20', w / 2, h / 2, w, h * 0.9, 900); }, 0, y + 0.17, 0.158, { clear: true, turn: [-0.1, 0, 0] });
  },

  disc(kit, item) { // A golden record of the favorite song
    const y = stand(kit, item.note);
    kit.box(0.06, 0.05, 0.08, kit.dark, 0, y); kit.disc(0.19, 0.014, kit.brass, 0, y + 0.22, 0); for (const r of [0.17, 0.145, 0.12, 0.095]) kit.ring(r, 0.0022, kit.darkWood, 0, y + 0.22, 0.008); kit.disc(0.06, 0.02, kit.energy, 0, y + 0.22, 0); kit.disc(0.012, 0.026, kit.black, 0, y + 0.22, 0);
  },

  // --- On the back wall ---

  number(kit) { // Digit's number in neon
    kit.box(0.92, 0.6, 0.04, kit.black, 0, -0.3, 0.02, 0.03); kit.box(0.96, 0.64, 0.02, kit.steel, 0, -0.32, 0.01, 0.03);
    kit.picture(0.88, 0.56, (c, w, h) => { c.fillStyle = '#0c1016'; c.fillRect(0, 0, w, h); c.lineWidth = 5; c.lineJoin = 'round'; neon(c, kit.spec.energy, () => { c.font = `900 ${h * 0.78}px ${FONT}`; c.textAlign = 'center'; c.textBaseline = 'middle'; c.strokeText(kit.spec.number || '05', w / 2, h * 0.54); }); }, 0, 0, 0.042, { glows: true, tall: 420 });
    kit.halo(1.7, kit.spec.energy, 0, 0, 0.12, 0.3); kit.shine(kit.spec.energy, 1.7, [0, 0, 0.5], 3.4);
  },

  sign(kit, item) { // Words in neon
    const text = item.text || 'HOME SWEET 127.0.0.1', color = item.color || '#ff5fa8';
    kit.box(1.5, 0.3, 0.02, kit.black, 0, -0.15, 0.01, 0.02);
    kit.picture(1.46, 0.27, (c, w, h) => { c.fillStyle = '#0c0d14'; c.fillRect(0, 0, w, h); neon(c, color, () => words(c, text, w / 2, h * 0.53, w * 0.92, h * 0.58, 700)); }, 0, 0, 0.022, { glows: true, tall: 260 });
    kit.halo(1.9, color, 0, 0, 0.1, 0.2); kit.shine(color, 0.9, [0, 0, 0.45], 2.6);
  },

  window(kit) { // Space outside, whatever the weather
    kit.ring(0.5, 0.055, kit.spec.robot ? kit.steel : kit.wood, 0, 0, 0.03); kit.ring(0.445, 0.02, kit.dark, 0, 0, 0.05);
    if (kit.spec.robot) for (let i = 0; i < 12; i++) kit.disc(0.014, 0.02, kit.iron, Math.cos(i * PI / 6) * 0.5, Math.sin(i * PI / 6) * 0.5, 0.085);
    kit.picture(0.94, 0.94, (c, w) => {
      c.beginPath(); c.arc(w / 2, w / 2, w * 0.49, 0, 7); c.clip();
      c.fillStyle = smooth(c, w); c.fillRect(0, 0, w, w);
      for (let i = 0; i < 190; i++) { c.fillStyle = `rgba(255,255,255,${0.25 + 0.75 * kit.random()})`; c.beginPath(); c.arc(kit.random() * w, kit.random() * w, w * (0.0012 + 0.0032 * kit.random() ** 3), 0, 7); c.fill(); }
      const px = w * 0.64, py = w * 0.62, r = w * 0.21, ball = c.createRadialGradient(px - r * 0.45, py - r * 0.5, r * 0.1, px, py, r);
      ball.addColorStop(0, '#ffd9a0'); ball.addColorStop(0.55, '#d9824a'); ball.addColorStop(1, '#4a1f2c'); c.save(); c.shadowColor = '#ff9d5c'; c.shadowBlur = w * 0.05; c.fillStyle = ball; c.beginPath(); c.arc(px, py, r, 0, 7); c.fill(); c.restore();
      c.save(); c.translate(px, py); c.rotate(-0.35); c.scale(1, 0.26); for (const [far, alpha] of [[1.75, 0.65], [1.55, 0.9], [1.38, 0.5]]) { c.strokeStyle = `rgba(255,226,186,${alpha})`; c.lineWidth = r * 0.12; c.beginPath(); c.arc(0, 0, r * far, -0.25, PI + 0.25); c.stroke(); } c.restore();
      c.fillStyle = 'rgba(255,255,255,0.07)'; c.beginPath(); c.moveTo(w * 0.12, 0); c.lineTo(w * 0.36, 0); c.lineTo(w * 0.08, w); c.lineTo(-w * 0.16, w); c.fill();
    }, 0, 0, 0.012, { glows: true, clear: true, tall: 560 });
    kit.shine('#8fb4ff', 0.9, [0, 0, 0.4], 2.6);
    function smooth(c, w) { const g = c.createLinearGradient(0, 0, w, w); g.addColorStop(0, '#0a1030'); g.addColorStop(0.5, '#1b1550'); g.addColorStop(1, '#3a1650'); return g; }
  },

  planetposter(kit) {
    poster(kit, 0.52, 0.74, (c, w, h) => {
      const sky = c.createLinearGradient(0, 0, 0, h); sky.addColorStop(0, '#1c2f5c'); sky.addColorStop(0.62, '#e0714f'); sky.addColorStop(1, '#f6c667'); c.fillStyle = sky; c.fillRect(0, 0, w, h);
      c.fillStyle = '#fbe6b8'; c.beginPath(); c.arc(w * 0.68, h * 0.3, w * 0.17, 0, 7); c.fill();
      for (const [y, color] of [[0.62, '#a63d40'], [0.7, '#6d2b45'], [0.78, '#3a1c3d']]) { c.fillStyle = color; c.beginPath(); c.moveTo(0, h); for (let x = 0; x <= 12; x++) c.lineTo(x / 12 * w, h * (y - 0.07 * Math.abs(Math.sin(x * 1.7 + y * 20)))); c.lineTo(w, h); c.fill(); }
      c.fillStyle = '#fbe6b8'; words(c, 'VISIT MARS', w / 2, h * 0.87, w * 0.86, h * 0.1, 900); words(c, 'robots stay free', w / 2, h * 0.945, w * 0.7, h * 0.045, 600);
    });
  },

  eyeposter(kit) { // Digit's own face
    poster(kit, 0.6, 0.6, (c, w, h) => {
      c.fillStyle = kit.spec.light; c.fillRect(0, 0, w, h); c.fillStyle = '#14171c'; c.beginPath(); c.roundRect(w * 0.1, h * 0.17, w * 0.8, h * 0.5, w * 0.16); c.fill();
      c.fillStyle = kit.spec.energy; c.shadowColor = kit.spec.energy; c.shadowBlur = 22; for (const x of [0.33, 0.67]) { c.beginPath(); c.ellipse(w * x, h * 0.4, w * 0.065, h * 0.1, 0, 0, 7); c.fill(); }
      c.shadowBlur = 0; c.fillStyle = kit.spec.dark; words(c, 'OBEY? NAH.', w / 2, h * 0.83, w * 0.8, h * 0.13, 900);
    });
  },

  plansposter(kit) { // A blueprint of itself
    poster(kit, 0.74, 0.54, (c, w, h) => {
      c.fillStyle = '#1d4f8f'; c.fillRect(0, 0, w, h); c.strokeStyle = 'rgba(255,255,255,0.16)'; c.lineWidth = 1.5; for (let x = 0; x < w; x += h / 14) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, h); c.stroke(); } for (let y = 0; y < h; y += h / 14) { c.beginPath(); c.moveTo(0, y); c.lineTo(w, y); c.stroke(); }
      c.strokeStyle = '#eaf4ff'; c.lineWidth = 4; const box = (x, y, a, b, r) => { c.beginPath(); c.roundRect(w * x, h * y, w * a, h * b, h * r); c.stroke(); };
      box(0.2, 0.1, 0.22, 0.24, 0.07); box(0.225, 0.15, 0.17, 0.12, 0.04); box(0.23, 0.38, 0.16, 0.26, 0.04); box(0.15, 0.4, 0.055, 0.25, 0.03); box(0.415, 0.4, 0.055, 0.25, 0.03); box(0.24, 0.67, 0.055, 0.23, 0.02); box(0.325, 0.67, 0.055, 0.23, 0.02);
      c.lineWidth = 2.5; for (const [y, x] of [[0.2, 0.42], [0.5, 0.47], [0.8, 0.38]]) { c.beginPath(); c.moveTo(w * x, h * y); c.lineTo(w * 0.6, h * y); c.stroke(); }
      c.fillStyle = '#eaf4ff'; words(c, 'BIG BRAIN', w * 0.77, h * 0.2, w * 0.3, h * 0.08); words(c, 'BLADE + CANNON', w * 0.78, h * 0.5, w * 0.33, h * 0.08); words(c, 'ROCKET BOOTS', w * 0.77, h * 0.8, w * 0.32, h * 0.08);
    });
  },

  lights(kit) { // A string of little lamps
    const colors = ['#ff5f5f', '#ffd35c', '#6dff8f', kit.spec.energy, '#ff7ddb'].map((c) => [c, kit.glow(c)]), wide = 2.6, point = (t) => [(t - 0.5) * wide, -0.16 * Math.abs(Math.sin(t * PI * 3)), 0.03];
    kit.wire(Array.from({ length: 31 }, (_, i) => point(i / 30)), 0.006, kit.black);
    for (let i = 0; i < 19; i++) { const [x, y] = point((i + 0.5) / 19), [color, glow] = colors[i % 5]; kit.ball(0.026, glow, x, y - 0.035, 0.035, 1.35); kit.halo(0.2, color, x, y - 0.035, 0.05, 0.55); }
    kit.shine('#ffd9a8', 0.8, [0, -0.1, 0.5], 2.6);
  },

  sword(kit, item) { // From the desktop RPG
    kit.plate([[-0.2, 0.26], [0.2, 0.26], [0.2, 0], [0, -0.3], [-0.2, 0]], 0.03, kit.plain('#7c2a2a', 0.5), 0, 0, 0.005); kit.plate([[-0.16, 0.22], [0.16, 0.22], [0.16, 0.01], [0, -0.24], [-0.16, 0.01]], 0.01, kit.brass, 0, 0, 0.04);
    for (const s of [-1, 1]) { const into = kit.into = new THREE.Group(); into.rotation.z = s * 0.75; into.position.z = 0.07; kit.group.add(into); kit.plate([[-0.03, -0.26], [0.03, -0.26], [0.03, 0.34], [0, 0.42], [-0.03, 0.34]], 0.012, kit.steel); kit.box(0.17, 0.03, 0.03, kit.brass, 0, -0.29, 0.006); kit.box(0.03, 0.12, 0.028, kit.darkWood, 0, -0.41, 0.006); kit.ball(0.024, kit.brass, 0, -0.42, 0.006); kit.into = null; }
    if (item.note) kit.picture(0.5, 0.09, (c, w, h) => { c.fillStyle = '#e2b552'; c.fillRect(0, 0, w, h); c.fillStyle = '#3c2a08'; words(c, item.note, w / 2, h * 0.54, w * 0.92, h * 0.6); }, 0, -0.46, 0.03, { tall: 110 });
  },

  // --- From the ceiling ---

  discoball(kit) {
    kit.tube(0.006, 0.006, 1.0, kit.steel, 0, -1.0, 0); const ball = new THREE.SphereGeometry(0.17, 22, 14).toNonIndexed(); ball.computeVertexNormals();
    const shades = [], spots = ball.attributes.position; for (let i = 0; i < spots.count; i += 6) { const b = 0.45 + 0.75 * kit.random(), tint = new THREE.Color().setHSL(kit.random(), 0.35, 0.72); for (let j = 0; j < 6; j++) shades.push(tint.r * b, tint.g * b, tint.b * b); }
    ball.setAttribute('color', new THREE.Float32BufferAttribute(shades, 3)); kit.add(ball, kit.keep(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.25, flatShading: true })), 0, -1.15, 0);
    kit.tube(0.03, 0.03, 0.03, kit.steel, 0, -1.0, 0); kit.halo(0.7, '#ffffff', 0, -1.13, 0.1, 0.22);
  },
};
