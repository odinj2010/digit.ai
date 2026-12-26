// What the robot's movie moments need on its body: red eyes, green code on the face screen, and a
// glowing palm. movies.py decides when. Only for characters whose effects.json has "movies".
import * as THREE from 'three';
import { Garden } from './plant.js';

const RAIN = `
  uniform float time, power; uniform vec3 color; uniform vec4 area; varying vec3 at;
  float hash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); }
  void main() {
    vec2 p = (at.xy - area.xy) / area.zw; // 0 to 1 over the screen
    vec2 cells = vec2(COLUMNS, ROWS), cell = floor(p * cells), inside = fract(p * cells);
    float luck = hash(vec2(cell.x, 3.0)), speed = 5.0 + 7.0 * luck;
    // Each column has a bright head that runs down, and a tail that fades above it
    float behind = mod(cell.y - (ROWS + 9.0) * luck * 7.0 + time * speed, ROWS + 9.0);
    float light = behind < 1.0 ? 1.0 : exp(-(behind - 1.0) * 0.24) * 0.8;
    // A sign of 3 by 4 dots, which changes now and then
    vec2 dots = floor(inside * vec2(4.0, 5.0));
    float sign = step(0.42, hash(cell * 7.0 + dots * 3.1 + floor(time * (1.0 + 3.0 * luck) + luck * 9.0) * 1.7));
    sign *= step(dots.x, 2.5) * step(dots.y, 3.5);
    float shine = sign * light;
    vec3 shade = mix(color, vec3(0.85, 1.0, 0.9), behind < 1.0 ? 0.75 : 0.0);
    float veil = 0.5; // Darkens the screen behind the code
    float alpha = clamp(max(shine, veil), 0.0, 1.0) * power;
    gl_FragColor = vec4(shade * shine * power, alpha);
  }`.replaceAll('COLUMNS', '15.0').replaceAll('ROWS', '13.0');

const GLOW = `
  uniform float power, time; uniform vec3 color; varying vec2 at;
  void main() {
    float far = length(at - 0.5) * 2.0, strong = min(1.0, power);
    float light = exp(-far * far * 26.0 / max(0.2, power)) * 1.5 + exp(-pow((far - 0.34 * power) * 15.0, 2.0)) * 0.5 + exp(-far * 5.5) * 0.7;
    light *= strong * (0.9 + 0.1 * sin(time * 47.0)) * (1.0 - smoothstep(0.8, 1.0, far));
    gl_FragColor = vec4(mix(color, vec3(1.0), clamp(light - 0.45, 0.0, 1.0)) * min(1.0, light), min(1.0, light));
  }`;

// Where it goes, in the rest pose, as parts of the character's height
const PLACES = {
  palm: { bone: 'rightHand', at: [-0.375, 0.57, 0.0], size: 0.4, turn: [0, 0, 0] },
};

export class Movies {
  /** places: where this body has them, if not where the first one does. */
  constructor(vrm, options, height, places = {}) {
    this.vrm = vrm;
    this.energy = '#63ecff'; // viewer.js keeps it up to date
    this.height = height;
    this.faces = new Set();
    let screen = null;
    vrm.scene.traverse((object) => {
      for (const material of [object.material].flat()) {
        if (material?.name.startsWith(options.face || 'Face') && material.emissive) this.faces.add(material);
        if (material?.name.startsWith(options.screen || 'PixelGrid') && object.isMesh) screen = object;
      }
    });
    this.faces = [...this.faces];
    this.normal = null; // The colors of the face, while it has another one
    this.red = new THREE.Color(options.eyes || '#ff0a0a');
    this.green = new THREE.Color(options.code || '#2fff6a');
    this.tint = { color: this.red, share: 0, goal: 0 };
    this.time = 0;
    this.power = this.wanted = 0;
    this.rain = screen && this.makeRain(screen);
    this.palm = null;
    this.garden = new Garden(vrm, height, places);
    this.charge = this.shining = 0; // What the palm should have, and has
    // Counted from the bones while the character still stands in its rest pose
    this.spots = {};
    for (const where of Object.keys(PLACES)) {
      const { bone: name, at, size, turn } = { ...PLACES[where], ...places[where] };
      const bone = vrm.humanoid.getRawBoneNode(name) || vrm.scene;
      const place = new THREE.Matrix4().compose(new THREE.Vector3(...at).multiplyScalar(height), new THREE.Quaternion().setFromEuler(new THREE.Euler(...turn)), new THREE.Vector3().setScalar(size * height));
      this.spots[where] = { bone, place: place.premultiply(bone.matrixWorld.clone().invert()) };
    }
  }

  makePalm() {
    const palm = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({
      vertexShader: 'varying vec2 at; void main() { at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }', fragmentShader: GLOW,
      uniforms: { time: { value: 0 }, power: { value: 0 }, color: { value: new THREE.Color() } }, transparent: true, depthWrite: false, depthTest: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    }));
    const { bone, place } = this.spots.palm;
    place.decompose(palm.position, palm.quaternion, palm.scale);
    palm.frustumCulled = false;
    palm.renderOrder = 14;
    bone.add(palm);
    return palm;
  }

  palmPlace() { return this.palm?.getWorldPosition(new THREE.Vector3()); }

  /** The code runs over a copy of the face's screen, a little in front of the eyes. */
  makeRain(screen) {
    const bone = this.vrm.humanoid.getRawBoneNode('head');
    const geometry = new THREE.BufferGeometry();
    const points = screen.geometry.attributes.position.clone(), normals = screen.geometry.attributes.normal;
    const place = new THREE.Matrix4().copy(bone.matrixWorld).invert().multiply(screen.matrixWorld);
    const at = new THREE.Vector3(), out = new THREE.Vector3();
    for (let i = 0; i < points.count; i++) {
      out.fromBufferAttribute(normals, i).normalize();
      at.fromBufferAttribute(points, i).addScaledVector(out, 0.007 * this.height).applyMatrix4(place);
      points.setXYZ(i, at.x, at.y, at.z);
    }
    geometry.setAttribute('position', points);
    geometry.setIndex(screen.geometry.index);
    geometry.computeBoundingBox();
    const { min, max } = geometry.boundingBox;
    const mesh = new THREE.Mesh(geometry, new THREE.ShaderMaterial({
      vertexShader: 'varying vec3 at; void main() { at = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }', fragmentShader: RAIN,
      uniforms: { time: { value: 0 }, power: { value: 0 }, color: { value: this.green.clone().convertLinearToSRGB() }, area: { value: new THREE.Vector4(min.x, min.y, max.x - min.x, max.y - min.y) } },
      transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, // As in jets.js
    }));
    mesh.frustumCulled = mesh.visible = false;
    mesh.renderOrder = 5;
    bone.add(mesh);
    return mesh;
  }

  /** name: "eyes" or "code" with on, or "plant", "plantLook" and "can", see plant.js. */
  set(name, on) {
    if (name === 'eyes') Object.assign(this.tint, { color: this.red, goal: on ? 1 : 0 });
    if (name === 'code') {
      this.wanted = on ? 1 : 0;
      if (this.tint.color === this.green || !this.tint.goal) Object.assign(this.tint, { color: this.green, goal: on ? 1 : 0 });
    }
    if (name === 'plant') this.garden.put(on);
    if (name === 'plantLook') this.garden.dress(on);
    if (name === 'can') this.garden.pour(on);
    if (name === 'palm') { // 0 is dark, 1 is full of energy, and 2 a flash
      this.palm ||= this.makePalm();
      if (on > 1) this.shining = on;
      this.charge = Math.min(1, on);
    }
  }

  /** After the animation, before the character is updated. */
  pose(delta, actions, current) { this.garden.pose(delta, actions, current); }

  /** Gives the face its own color back, before the character moves or gets other colors. */
  release() {
    if (this.normal) this.faces.forEach((material, i) => material.emissive.copy(this.normal[i]));
    this.normal = null;
  }

  /** After the character has moved, because its feelings also color the face. */
  update(delta) {
    this.time += delta;
    const { tint } = this;
    tint.share += THREE.MathUtils.clamp(tint.goal - tint.share, -delta * 2.5, delta * 2.5);
    if (tint.share > 0) {
      const light = tint.color === this.red ? 1 - tint.share * (0.12 + 0.12 * Math.sin(this.time * 4)) : 1; // Red eyes glow in waves
      this.normal = this.faces.map((material) => material.emissive.clone());
      for (const material of this.faces) material.emissive.lerp(tint.color, tint.share).multiplyScalar(light);
    }
    if (this.rain) {
      this.power += THREE.MathUtils.clamp(this.wanted - this.power, -delta * 2, delta * 2);
      this.rain.visible = this.power > 0.01;
      this.rain.material.uniforms.power.value = this.power;
      this.rain.material.uniforms.time.value = this.time;
    }
    if (this.palm) {
      this.shining += THREE.MathUtils.clamp(this.charge - this.shining, -delta * 4, delta * 1.6);
      this.palm.visible = this.shining > 0.01;
      const { uniforms } = this.palm.material;
      uniforms.power.value = this.shining;
      uniforms.time.value = this.time;
      uniforms.color.value.set(this.energy).convertLinearToSRGB();
      this.palm.quaternion.copy(this.palm.parent.getWorldQuaternion(new THREE.Quaternion()).invert()); // Faces the viewer
    }
    this.garden.update(delta, this.time);
  }

  dispose() {
    this.release();
    this.garden.dispose();
    for (const each of [this.rain, this.palm]) {
      each?.removeFromParent();
      each?.traverse((object) => { object.geometry?.dispose(); object.material?.dispose(); });
    }
  }
}
