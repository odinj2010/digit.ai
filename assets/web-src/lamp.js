// The lamp in the robot's chest. lamp.py turns it on and off. Only for characters whose effects.json has "lamp".
import * as THREE from 'three';

const LIGHT = `
  uniform float power, time; uniform vec3 color; varying vec2 at;
  void main() {
    float far = length(at - 0.5) * 2.0;
    float light = (exp(-far * far * 30.0) * 1.7 + exp(-far * 5.0) * 0.8) * power * (0.94 + 0.06 * sin(time * 5.0)) * (1.0 - smoothstep(0.75, 1.0, far));
    gl_FragColor = vec4(mix(color, vec3(1.0), clamp(light - 0.6, 0.0, 1.0)) * min(1.0, light), min(1.0, light));
  }`;

export class Lamp {
  /** at: its place in the rest pose, and size: how far it glows, as parts of the character's height. */
  constructor(vrm, { bone: name = 'chest', at = [0, 0.6, 0.13], size = 0.3, color = '#ffd48a' }, height) {
    this.warm = new THREE.Color(color);
    this.energy = null; // Digit's own color, which tints it a little
    this.power = this.wanted = this.time = 0;
    this.light = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({
      vertexShader: 'varying vec2 at; void main() { at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }', fragmentShader: LIGHT,
      uniforms: { time: { value: 0 }, power: { value: 0 }, color: { value: new THREE.Color() } }, transparent: true, depthWrite: false, depthTest: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, // As in jets.js
    }));
    const bone = vrm.humanoid.getRawBoneNode(name) || vrm.scene;
    this.light.position.set(...at).multiplyScalar(height).applyMatrix4(bone.matrixWorld.clone().invert());
    this.light.scale.setScalar(size * height);
    this.light.frustumCulled = this.light.visible = false;
    this.light.renderOrder = 13;
    bone.add(this.light);
  }

  turn(on) { this.wanted = on ? 1 : 0; }

  /** After the character has moved. */
  update(delta) {
    this.power += THREE.MathUtils.clamp(this.wanted - this.power, -delta * 2.5, delta * 2);
    this.light.visible = this.power > 0.01;
    if (!this.light.visible) return;
    this.time += delta;
    const { uniforms } = this.light.material;
    uniforms.power.value = this.power;
    uniforms.time.value = this.time;
    uniforms.color.value.copy(this.warm);
    if (this.energy) uniforms.color.value.lerp(new THREE.Color(this.energy), 0.12);
    uniforms.color.value.convertLinearToSRGB();
    this.light.quaternion.copy(this.light.parent.getWorldQuaternion(new THREE.Quaternion()).invert()); // Faces the viewer
  }

  dispose() {
    this.light.removeFromParent();
    this.light.geometry.dispose();
    this.light.material.dispose();
  }
}
