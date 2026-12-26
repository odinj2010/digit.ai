// The colors the user picks, for characters whose effects.json has "colors". The body is colored by a
// small palette picture with one row per part. Each part's rows are repainted, so shadows and shine stay.
// colors.py has already put the chosen color into the jets, the portal and the other effects.
import * as THREE from 'three';

const PALETTES = ['map', 'shadeMultiplyTexture', 'emissiveMap'];
const channels = (hex) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));

/** The color of something that matches a part of the body, such as the blade and the cannon. */
export const match = (original, part) => (!part || part.color === part.normal ? original : part.color);

export class Paint {
  constructor(vrm, options) {
    this.materials = {};
    vrm.scene.traverse((object) => { for (const material of [object.material].flat()) if (material?.name) (this.materials[material.name.replace(/ \(.*/, '')] ||= new Set()).add(material); });
    this.rows = options.palette.rows;
    this.pictures = [];
    const add = (texture, repaint) => {
      if (!texture) return;
      const known = this.pictures.find((picture) => picture.textures[0].source === texture.source);
      if (known) return void known.textures.push(texture);
      const original = texture.source.data, canvas = document.createElement('canvas');
      canvas.width = original.width;
      canvas.height = original.height;
      const pen = canvas.getContext('2d', { willReadFrequently: true });
      pen.drawImage(original, 0, 0);
      this.pictures.push({ textures: [texture], original, canvas, pen, pixels: pen.getImageData(0, 0, canvas.width, canvas.height), repaint });
    };
    for (const material of this.find(options.palette.material)) for (const name of PALETTES) add(material[name], (data, wide, tall, colors) => this.paintRows(data, wide, tall, colors));
    for (const material of this.find(options.sparks)) for (const name of PALETTES) add(material[name], (data, wide, tall, colors) => this.paintSparks(data, colors));

    // The face changes its color with some feelings, so those have to know its normal one
    this.face = [...this.find(options.face)];
    this.feelings = [];
    for (const expression of vrm.expressionManager?.expressions || []) {
      for (const bind of expression.binds || expression._binds || []) {
        const state = bind._state?.color;
        if (state?.propertyName === 'emissive' && this.face.includes(bind.material)) this.feelings.push({ state, goal: bind.targetValue.clone() });
      }
    }
    this.normalFace = this.face[0]?.emissive.clone();
  }

  find(name) { return this.materials[name] || new Set(); }

  /** colors: { light, dark, energy }, each { color, normal, rows }, and energy with its shades. */
  apply(colors) {
    this.colors = colors;
    for (const { textures, original, canvas, pen, pixels, repaint } of this.pictures) {
      const data = new Uint8ClampedArray(pixels.data);
      const isNew = repaint(data, canvas.width, canvas.height, colors);
      if (isNew) pen.putImageData(new ImageData(data, canvas.width, canvas.height), 0, 0);
      textures[0].source.data = isNew ? canvas : original;
      textures[0].source.needsUpdate = true;
      for (const texture of textures) texture.needsUpdate = true;
    }
    const { energy } = colors;
    if (!this.normalFace) return;
    const glow = energy.color === energy.normal ? this.normalFace : new THREE.Color(energy.color);
    for (const material of this.face) material.emissive.copy(glow);
    for (const { state, goal } of this.feelings) {
      state.initialValue.copy(glow);
      for (const part of ['r', 'g', 'b']) state.deltaValue[part] = goal[part] - glow[part]; // sub() doesn't go below 0
    }
  }

  paintRows(data, wide, tall, colors) {
    let isNew = false;
    for (const part of Object.values(colors)) {
      if (part.color === part.normal) continue;
      isNew = true;
      const chosen = channels(part.color), normal = channels(part.normal);
      for (const row of part.rows) {
        for (let i = Math.round(row * tall / this.rows) * wide * 4; i < Math.round((row + 1) * tall / this.rows) * wide * 4; i += 4) {
          const light = Math.max(data[i], data[i + 1], data[i + 2]) / 255;
          // What glows is painted by its brightness, and the rest keeps its shading
          for (let j = 0; j < 3; j++) data[i + j] = part === colors.energy ? chosen[j] * light : data[i + j] * chosen[j] / normal[j];
        }
      }
    }
    return isNew;
  }

  /** The energy arcs: white in the middle, then the energy color, then its deeper shade. */
  paintSparks(data, { energy }) {
    if (energy.color === energy.normal) return false;
    const [core, middle, edge] = energy.shades.map(channels), [, normalMiddle, normalEdge] = energy.normalShades.map(channels);
    for (let i = 0; i < data.length; i += 4) {
      const light = Math.max(data[i], data[i + 1], data[i + 2]);
      if (!light) continue;
      const pale = data[i] / light; // Red tells how pale it is, because the normal color is blue
      const m = normalMiddle[0] / 255, e = normalEdge[0] / 255;
      const toCore = THREE.MathUtils.clamp((pale - m) / (1 - m), 0, 1), toEdge = THREE.MathUtils.clamp((m - pale) / (m - e), 0, 1);
      for (let j = 0; j < 3; j++) data[i + j] = (middle[j] + (core[j] - middle[j]) * toCore + (edge[j] - middle[j]) * toEdge) * light / 255;
    }
    return true;
  }
}
