// Boot jets for characters whose effects.json asks for them.
import * as THREE from 'three';

const VERTEX = 'varying vec2 at; void main() { at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }';
const NOISE = `
  uniform float time, power, seed; uniform vec3 core, middle, edge; varying vec2 at;
  float hash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
  }`;
// "along" runs from the boot (0) to the tip (1). "cut" is where the ground stops the flame.
const FLAME = NOISE + `
  uniform float cut;
  void main() {
    float along = 1.0 - at.y, across = abs(at.x - 0.5) * 2.0;
    float wild = noise(vec2(at.x * 5.0 + seed, along * 5.0 - time * 14.0)) * 0.6 + noise(vec2(at.x * 11.0, along * 9.0 - time * 23.0 + seed)) * 0.4;
    float width = mix(0.5, 0.95, smoothstep(0.0, 0.25, along)) * (1.0 - pow(along, 1.6)) + 0.06;
    float body = 1.0 - smoothstep(width * 0.35, width, across + (wild - 0.5) * 0.55 * along);
    float heat = body * (1.0 - along * 0.55) * (0.75 + 0.5 * wild);
    heat *= 1.0 - smoothstep(cut - 0.03, cut, along);
    vec3 color = mix(edge, middle, smoothstep(0.15, 0.5, heat)); color = mix(color, core, smoothstep(0.55, 0.95, heat));
    float alpha = clamp(heat * 1.35, 0.0, 1.0) * power;
    gl_FragColor = vec4(color * alpha, alpha);
  }`;
const SPLASH = NOISE + `
  void main() {
    vec2 p = vec2((at.x - 0.5) * 2.0, at.y);
    float wild = noise(vec2(p.x * 7.0 - sign(p.x) * time * 12.0, p.y * 4.0 + seed));
    float heat = (1.0 - smoothstep(0.1, 1.0, abs(p.x) + wild * 0.35)) * (1.0 - smoothstep(0.05, 0.75, p.y + abs(p.x) * 0.3 + wild * 0.2));
    vec3 color = mix(edge, middle, smoothstep(0.1, 0.45, heat)); color = mix(color, core, smoothstep(0.6, 1.0, heat));
    float alpha = clamp(heat * 1.4, 0.0, 1.0) * power;
    gl_FragColor = vec4(color * alpha, alpha);
  }`;

export class Jets {
  constructor(vrm, options, height) {
    this.length = options.length * height;
    this.width = options.width * height;
    this.power = this.push = 0; // push: 0 to 1, for longer flames
    this.group = new THREE.Group();
    const colors = (options.colors || ['#ffffff', '#ffd23f', '#ff5a1f']).map((c) => new THREE.Color(c).convertLinearToSRGB());
    const material = (fragmentShader, seed) => new THREE.ShaderMaterial({
      vertexShader: VERTEX, fragmentShader, transparent: true, depthWrite: false, side: THREE.DoubleSide,
      // The page's pixels are already multiplied by their opacity
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      uniforms: { time: { value: 0 }, power: { value: 0 }, seed: { value: seed }, cut: { value: 1 },
        core: { value: colors[0] }, middle: { value: colors[1] }, edge: { value: colors[2] } },
    });
    const plane = new THREE.PlaneGeometry(1, 1);
    this.boots = ['leftFoot', 'rightFoot'].map((name, i) => {
      const bone = vrm.humanoid.getRawBoneNode(name);
      const flame = new THREE.Mesh(plane, material(FLAME, i * 7.3));
      const splash = new THREE.Mesh(plane, material(SPLASH, i * 3.1));
      this.group.add(flame, splash);
      return { bone, flame, splash, sole: bone.getWorldPosition(new THREE.Vector3()).y };
    });
    this.group.traverse((object) => { object.frustumCulled = false; object.renderOrder = 10; });
  }

  paint(options) {
    this.group.traverse((object) => {
      if (object.material) ['core', 'middle', 'edge'].forEach((name, i) => object.material.uniforms[name].value.set(options.colors[i]).convertLinearToSRGB());
    });
  }

  /** altitude: how far the ground is below the character's standing height, or null when not falling. */
  update(delta, clock, altitude) {
    const falling = altitude !== null;
    this.power += ((falling ? 1 : 0) - this.power) * Math.min(1, delta * (falling ? 14 : 10));
    this.group.visible = this.power > 0.02;
    if (!this.group.visible) return;
    const ground = -(altitude || 0);
    const at = new THREE.Vector3();
    for (const boot of this.boots) {
      this.group.worldToLocal(boot.bone.getWorldPosition(at)); // The group leans with the character
      const top = at.y - boot.sole * 0.75; // A little inside the boot
      const length = this.length * (0.9 + 0.1 * Math.sin(clock * 31 + at.x * 40)) * (0.4 + 0.6 * this.power) * (1 + 0.5 * this.push);
      const reach = Math.max(0, top - ground);
      boot.flame.position.set(at.x, top - length / 2, at.z + 0.02);
      boot.flame.scale.set(this.width, length, 1);
      const touch = Math.min(1, Math.max(0, 1 - reach / length) * 2.5);
      const splashHeight = this.width * 0.7;
      boot.splash.position.set(at.x, ground + splashHeight / 2, at.z + 0.03);
      boot.splash.scale.set(this.width * 3.2, splashHeight, 1);
      boot.splash.visible = touch > 0;
      for (const mesh of [boot.flame, boot.splash]) {
        mesh.material.uniforms.time.value = clock;
        mesh.material.uniforms.power.value = this.power * (mesh === boot.splash ? touch : 1);
      }
      boot.flame.material.uniforms.cut.value = Math.min(1.03, reach / length);
    }
  }

  dispose() {
    this.group.removeFromParent();
    this.group.traverse((object) => { object.material?.dispose(); object.geometry?.dispose(); });
  }
}
