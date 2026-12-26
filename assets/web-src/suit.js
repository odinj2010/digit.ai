// The suit-up: new colors run over the body piece by piece, from the feet and the hands up to the head.
// The old look is a second body with the old colors. Each piece moves from that one to the real one.
import * as THREE from 'three';

const SECONDS = 2.1;
const FLASH = 0.16; // Seconds that a new piece shines
const PIECES = 4; // In each bone, one above the other
const PALETTES = ['map', 'shadeMultiplyTexture', 'emissiveMap'];
// When each bone gets its new colors. The rest follows with the chest
const ORDER = [[/Toes|Foot$/, 0], [/Hand$|Thumb|Index|Middle|Ring|Little/, 0.12], [/LowerLeg$/, 0.16], [/LowerArm$/, 0.28], [/UpperLeg$/, 0.34], [/UpperArm$/, 0.42], [/^hips$/, 0.48], [/^spine$/, 0.56], [/hest$|Shoulder$/, 0.64], [/^neck$/, 0.76], [/^head$|Eye$|jaw/, 0.82]];

/** A copy of a palette as it looks now. */
function still(texture) {
  const picture = texture.source.data, canvas = document.createElement('canvas');
  canvas.width = picture.width;
  canvas.height = picture.height;
  canvas.getContext('2d').drawImage(picture, 0, 0);
  const copy = texture.clone();
  copy.source = new THREE.Source(canvas);
  copy.needsUpdate = true;
  return copy;
}

export class SuitUp {
  /** Has to be made before the new colors are put on. */
  constructor(vrm, options, color) {
    this.time = 0;
    this.bodies = [];
    const bones = new Map(Object.entries(vrm.humanoid.humanBones).map(([name, { node }]) => [node, name]));
    vrm.scene.updateMatrixWorld(true);
    const meshes = [];
    vrm.scene.traverse((object) => { if (object.isSkinnedMesh && !Array.isArray(object.material) && object.material.name.startsWith(options.palette.material)) meshes.push(object); });
    for (const mesh of meshes) this.bodies.push(this.split(mesh, bones, color));
  }

  split(mesh, bones, color) {
    const { index, attributes: { position, skinIndex, skinWeight } } = mesh.geometry;
    const ranks = mesh.skeleton.bones.map((bone) => {
      for (let node = bone; node; node = node.parent) if (bones.has(node)) return ORDER.find(([words]) => words.test(bones.get(node)))?.[1] ?? 0.64;
      return 0.64;
    });
    // The strongest bone of each point, and how high the point is among the others of that bone
    const count = position.count, bone = new Uint16Array(count), low = new Map(), high = new Map();
    for (let i = 0; i < count; i++) {
      let best = 0;
      for (let j = 1; j < 4; j++) if (skinWeight.getComponent(i, j) > skinWeight.getComponent(i, best)) best = j;
      const b = bone[i] = skinIndex.getComponent(i, best), y = position.getY(i);
      low.set(b, Math.min(low.get(b) ?? Infinity, y));
      high.set(b, Math.max(high.get(b) ?? -Infinity, y));
    }
    const steps = [...new Set(ranks)].flatMap((rank) => Array.from({ length: PIECES }, (_, i) => rank + i * 0.16 / PIECES)).sort((a, b) => a - b);
    const places = new Map(steps.map((step, i) => [step, i]));
    const piles = steps.map(() => []);
    for (let i = 0; i < index.count; i += 3) {
      const point = index.getX(i), b = bone[point], tall = high.get(b) - low.get(b) || 1;
      const piece = Math.min(PIECES - 1, Math.floor((position.getY(point) - low.get(b)) / tall * PIECES));
      piles[places.get(ranks[b] + piece * 0.16 / PIECES)].push(index.getX(i), index.getX(i + 1), index.getX(i + 2));
    }
    const sorted = new THREE.BufferAttribute(new Uint32Array(index.count), 1), ends = [];
    let at = 0;
    for (const pile of piles) {
      sorted.array.set(pile, at);
      ends.push(at += pile.length);
    }
    const body = (material) => {
      const geometry = new THREE.BufferGeometry();
      for (const [name, attribute] of Object.entries(mesh.geometry.attributes)) geometry.setAttribute(name, attribute);
      geometry.setIndex(sorted);
      const copy = new THREE.SkinnedMesh(geometry, material);
      copy.bind(mesh.skeleton, mesh.bindMatrix);
      copy.position.copy(mesh.position);
      copy.quaternion.copy(mesh.quaternion);
      copy.scale.copy(mesh.scale);
      copy.frustumCulled = false;
      mesh.parent.add(copy);
      return copy;
    };
    const paint = mesh.material.clone(), textures = [];
    for (const name of PALETTES) if (paint[name]) textures.push(paint[name] = still(paint[name]));
    const old = body(paint);
    const shine = body(new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.75, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4 }));
    mesh.geometry.setIndex(sorted);
    return { mesh, index, old, shine, textures, ends, steps };
  }

  /** Returns true once the whole body has its new colors. */
  update(delta) {
    this.time += delta;
    const share = this.time / SECONDS, before = (this.time - FLASH) / SECONDS;
    for (const { mesh, old, shine, ends, steps, index } of this.bodies) {
      const end = (part) => ends[steps.findLastIndex((step) => step <= part)] ?? 0;
      const now = end(share), past = end(before);
      mesh.geometry.setDrawRange(0, now);
      old.geometry.setDrawRange(now, index.count - now);
      shine.geometry.setDrawRange(past, now - past);
      old.visible = now < index.count;
      shine.visible = now > past;
    }
    return before >= 1;
  }

  dispose() {
    for (const { mesh, index, old, shine, textures } of this.bodies) {
      mesh.geometry.setIndex(index);
      mesh.geometry.setDrawRange(0, Infinity);
      for (const copy of [old, shine]) {
        copy.removeFromParent();
        copy.geometry.index = null; // The points still belong to the real body
        for (const name of Object.keys(copy.geometry.attributes)) copy.geometry.deleteAttribute(name);
        copy.geometry.dispose();
        copy.material.dispose();
      }
      for (const texture of textures) texture.dispose();
    }
    this.bodies = [];
  }
}
