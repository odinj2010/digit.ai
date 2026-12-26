// A scanning beam from the eyes, for characters whose effects.json asks for one.
import * as THREE from 'three';

const VERTEX = 'varying vec2 at; void main() { at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }';
const BEAM = `
  uniform float time, power; uniform vec3 color; varying vec2 at;
  void main() {
    vec2 p = vec2(at.x, at.y - 0.5);
    float far = length(p), angle = atan(p.y, p.x), sweep = 0.3 * sin(time * 2.6);
    float side = abs(angle - sweep) / 0.17;
    float fan = 1.0 - smoothstep(0.85, 1.0, side);
    float edge = smoothstep(0.6, 0.95, side) * fan;
    float rings = 0.5 + 0.5 * sin(far * 70.0 - time * 16.0);
    float fade = smoothstep(0.03, 0.09, far) * (1.0 - smoothstep(0.45, 0.98, far));
    float light = (fan * (0.2 + 0.22 * rings) + edge * 0.5) * fade * power;
    gl_FragColor = vec4(color * light, light);
  }`;

export class Scan {
  constructor(vrm, options, height) {
    this.head = vrm.humanoid.getRawBoneNode('head');
    this.up = options.up * height;
    this.power = 0;
    const size = options.length * height;
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({
      vertexShader: VERTEX, fragmentShader: BEAM, transparent: true, depthWrite: false, depthTest: false, side: THREE.DoubleSide,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      uniforms: { time: { value: 0 }, power: { value: 0 }, color: { value: new THREE.Color(options.color || '#63ecff').convertLinearToSRGB() } },
    }));
    this.size = size;
    this.direction = 1;
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 11;
  }

  paint(options) { this.mesh.material.uniforms.color.value.set(options.color).convertLinearToSRGB(); }

  /** direction: -1 left, 1 right, 0 off. */
  update(delta, clock, direction) {
    this.power += ((direction ? 1 : 0) - this.power) * Math.min(1, delta * 6);
    this.mesh.visible = this.power > 0.02;
    if (!this.mesh.visible) return;
    if (direction) this.direction = direction;
    const at = this.head.getWorldPosition(new THREE.Vector3());
    this.mesh.scale.set(this.size * this.direction, this.size, 1);
    this.mesh.position.set(at.x + this.direction * this.size / 2, at.y + this.up, at.z);
    this.mesh.material.uniforms.time.value = clock;
    this.mesh.material.uniforms.power.value = this.power;
  }

  dispose() {
    this.mesh.removeFromParent();
    this.mesh.material.dispose();
    this.mesh.geometry.dispose();
  }
}
