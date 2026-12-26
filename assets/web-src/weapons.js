// A blade in place of the right hand and a cannon in place of the left one, for characters
// whose effects.json asks for them. The hand folds away, and the weapon slides out of the arm.
import * as THREE from 'three';
import { match } from './paint.js';

const SHELL = '#eef1f5', DARK = '#1b1f27';
const CHANGE_SECONDS = 0.75;
const TRAIL = 14; // Blade positions that the light behind a slash remembers
const smooth = THREE.MathUtils.smoothstep;
/** Shoots a little too far and springs back. */
const spring = (x) => 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2;

class Mount {
  /** A group at the wrist: y runs along the arm, x to the front, z to the inside or outside. */
  constructor(vrm, side) {
    this.hand = vrm.humanoid.getRawBoneNode(`${side}Hand`);
    this.arm = vrm.humanoid.getRawBoneNode(`${side}LowerArm`);
    const wrist = this.hand.getWorldPosition(new THREE.Vector3());
    const along = wrist.clone().sub(this.arm.getWorldPosition(new THREE.Vector3())).normalize();
    const front = new THREE.Vector3(0, 0, 1).addScaledVector(along, -along.z).normalize();
    const turn = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(front, along, front.clone().cross(along)));
    this.group = new THREE.Group();
    this.arm.add(this.group);
    this.group.position.copy(this.arm.worldToLocal(wrist));
    this.group.quaternion.copy(this.arm.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(turn));
    this.group.visible = false;
    this.out = false;
    this.share = 0; // 0 is a hand, 1 is the weapon
  }

  change(delta) {
    this.share = THREE.MathUtils.clamp(this.share + (this.out ? delta : -delta) / CHANGE_SECONDS, 0, 1);
    this.hand.scale.setScalar(Math.max(0.001, 1 - smooth(this.share, 0, 0.38)));
    this.group.visible = this.share > 0.1;
    return this.share;
  }
}

export class Weapons {
  constructor(vrm, options, height) {
    this.vrm = vrm;
    this.height = height;
    this.color = new THREE.Color(options.color || '#63ecff');
    this.things = [];
    const h = this.size = height * (options.size || 1); // A body with thicker arms needs larger ones
    const shell = this.shell = this.keep(new THREE.MeshStandardMaterial({ color: SHELL, roughness: 0.4, metalness: 0.1 }));
    const dark = this.dark = this.keep(new THREE.MeshStandardMaterial({ color: DARK, roughness: 0.5, metalness: 0.3 }));
    this.steel = this.keep(new THREE.MeshStandardMaterial({ color: '#c9d6e2', roughness: 0.25, metalness: 0.35, emissive: this.color, emissiveIntensity: 0.12 }));
    this.glow = this.keep(new THREE.MeshBasicMaterial({ color: this.color }));
    this.core = this.keep(new THREE.MeshBasicMaterial({ color: this.color }));
    const part = (geometry, material, parent, y = 0) => {
      const mesh = new THREE.Mesh(this.keep(geometry), material);
      mesh.frustumCulled = false;
      mesh.position.y = y * h;
      parent.add(mesh);
      return mesh;
    };
    const tube = (top, bottom, long, open = false) => new THREE.CylinderGeometry(top * h, bottom * h, long * h, 24, 1, open);
    const ring = (radius, thick) => new THREE.TorusGeometry(radius * h, thick * h, 10, 28).rotateX(Math.PI / 2);

    // The blade: a glowing edge around steel
    this.blade = new Mount(vrm, 'right');
    this.collar = new THREE.Group();
    this.edge = new THREE.Group();
    this.blade.group.add(this.collar, this.edge);
    part(tube(0.032, 0.042, 0.05), dark, this.collar, 0.0);
    part(ring(0.037, 0.0065), this.glow, this.collar, 0.012);
    part(tube(0.016, 0.03, 0.03), shell, this.collar, 0.035);
    const long = (options.blade || 0.34) * h;
    const outline = (wide, from, to) => {
      const s = new THREE.Shape(); // Straight back, curved cutting side, slanted tip
      s.moveTo(-wide * 0.55, from);
      s.lineTo(-wide * 0.62, to * 0.72);
      s.quadraticCurveTo(-wide * 0.5, to * 0.9, wide * 0.35, to);
      s.quadraticCurveTo(wide * 0.85, to * 0.6, wide * 0.6, from);
      return s;
    };
    const plate = (shape, thick) => new THREE.ExtrudeGeometry(shape, { depth: thick, bevelEnabled: true, bevelSize: thick * 0.4, bevelThickness: thick * 0.4, bevelSegments: 1, curveSegments: 10 }).translate(0, 0, -thick / 2);
    part(plate(outline(0.05 * h, 0, long), 0.005 * h), this.glow, this.edge, 0.045);
    part(plate(outline(0.027 * h, 0, long * 0.9), 0.015 * h), this.steel, this.edge, 0.045);
    this.long = long + 0.045 * h;

    // The cannon: a barrel around the arm
    this.cannon = new Mount(vrm, 'left');
    this.barrel = new THREE.Group();
    this.cannon.group.add(this.barrel);
    part(tube(0.058, 0.044, 0.05), dark, this.barrel, -0.075);
    part(tube(0.062, 0.06, 0.1), shell, this.barrel, -0.005);
    part(ring(0.0615, 0.006), this.glow, this.barrel, 0.012);
    part(tube(0.05, 0.057, 0.045), dark, this.barrel, 0.066);
    part(ring(0.046, 0.011), shell, this.barrel, 0.09);
    this.fins = new THREE.Group();
    this.barrel.add(this.fins);
    for (let i = 0; i < 3; i++) {
      const fin = part(new THREE.BoxGeometry(0.018 * h, 0.07 * h, 0.014 * h), dark, this.fins, -0.005);
      fin.position.applyAxisAngle(new THREE.Vector3(0, 1, 0), 0);
      fin.position.x = Math.cos(i * 2.094) * 0.064 * h;
      fin.position.z = Math.sin(i * 2.094) * 0.064 * h;
      fin.rotation.y = -i * 2.094;
    }
    part(new THREE.CircleGeometry(0.041 * h, 24).rotateX(-Math.PI / 2), this.core, this.barrel, 0.092);
    this.muzzle = new THREE.Object3D();
    this.muzzle.position.y = 0.12 * h;
    this.barrel.add(this.muzzle);
    this.flash = part(new THREE.SphereGeometry(0.05 * h, 20, 14), this.keep(new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, depthWrite: false })), this.muzzle);
    this.halo = part(new THREE.SphereGeometry(0.05 * h, 20, 14), this.keep(new THREE.MeshBasicMaterial({ color: this.color, transparent: true, opacity: 0.4, depthWrite: false })), this.muzzle);

    // The light that a slash leaves behind
    const trail = this.keep(new THREE.BufferGeometry());
    this.places = new Float32Array(TRAIL * 6);
    this.strengths = new Float32Array(TRAIL * 2);
    trail.setAttribute('position', new THREE.BufferAttribute(this.places, 3));
    trail.setAttribute('strength', new THREE.BufferAttribute(this.strengths, 1));
    trail.setIndex(Array.from({ length: TRAIL - 1 }, (_, i) => [2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 1, 2 * i + 3, 2 * i + 2]).flat());
    this.trail = new THREE.Mesh(trail, this.keep(new THREE.ShaderMaterial({
      vertexShader: 'attribute float strength; varying float light; void main() { light = strength; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'uniform vec3 color; varying float light; void main() { float a = light * light * 0.85; gl_FragColor = vec4(mix(color, vec3(1.0), a * 0.7) * a, a); }',
      uniforms: { color: { value: this.color.clone().convertLinearToSRGB() } }, transparent: true, depthWrite: false, side: THREE.DoubleSide,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    })));
    this.trail.frustumCulled = false;
    this.trail.renderOrder = 12;
    this.past = [];

    this.target = null; // Where the cannon points: a place in the scene
    this.aimed = 0; // How far the arm is up, from 0 to 1
    this.direction = new THREE.Vector3(1, 0, 0);
    this.charge = 0;
    this.charging = 0; // Charge per second
    this.kick = 0;
    this.flashing = 0;
  }

  /** colors: what the user picked for the parts of the body, which the arms match. See paint.js. */
  paint(options, colors) {
    this.color.set(options.color);
    for (const material of [this.glow, this.core, this.halo.material]) material.color.copy(this.color);
    this.steel.emissive.copy(this.color);
    this.trail.material.uniforms.color.value.copy(this.color).convertLinearToSRGB();
    this.shell.color.set(match(SHELL, colors.light));
    this.dark.color.set(match(DARK, colors.dark));
  }

  keep(thing) { this.things.push(thing); return thing; }

  isOut(name) { return this[name].out; }

  set(name, out) {
    this[name].out = out;
    if (name === 'cannon' && !out) this.target = null, this.charging = this.charge = 0;
  }

  fire(power) {
    this.kick = Math.min(1.6, 0.6 + 0.4 * power);
    this.flashing = Math.min(1.8, 0.7 + 0.35 * power);
    this.charge = this.charging = 0;
    return this.muzzle.getWorldPosition(new THREE.Vector3());
  }

  /** Turns the arm to the target. Runs after the animation, before the character is updated. */
  pose(delta, clock) {
    this.kick *= Math.exp(-delta * 7);
    const goal = this.target && this.cannon.share > 0.3 ? 1 : 0;
    this.aimed += (goal - this.aimed) * Math.min(1, delta * 11);
    if (this.aimed < 0.01) return;
    const upper = this.vrm.humanoid.getNormalizedBoneNode('leftUpperArm'), lower = this.vrm.humanoid.getNormalizedBoneNode('leftLowerArm');
    if (this.target) {
      const from = upper.getWorldPosition(new THREE.Vector3()), to = this.target.clone().sub(from);
      to.z = 0;
      const far = Math.max(0.001, to.length());
      to.divideScalar(far).setZ(0.3).normalize(); // A little towards the viewer, so the muzzle shows
      this.direction.lerp(to, Math.min(1, delta * 14)).normalize();
    }
    const way = this.direction.clone();
    way.y += this.kick * 0.55;
    if (this.charge > 0.05) way.y += Math.sin(clock * 61) * 0.02 * this.charge, way.x += Math.sin(clock * 47) * 0.02 * this.charge;
    way.normalize();
    const parent = upper.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
    const rest = lower.position.clone().normalize();
    const wanted = new THREE.Quaternion().setFromUnitVectors(rest, way.applyQuaternion(parent));
    upper.quaternion.slerp(wanted, this.aimed);
    lower.quaternion.slerp(new THREE.Quaternion(), this.aimed);
  }

  /** How far the recoil pushes the body back, sideways. */
  push() { return -Math.sign(this.direction.x || 1) * this.kick * 0.035 * this.height * this.aimed; }

  /** The rest, once the character has its new pose. slashing: whether the blade cuts right now. */
  update(delta, clock, slashing) {
    const b = this.blade.change(delta), c = this.cannon.change(delta);
    this.collar.scale.setScalar(Math.max(0.001, spring(smooth(b, 0.15, 0.5))));
    this.edge.scale.set(Math.max(0.001, smooth(b, 0.35, 0.6)), Math.max(0.001, spring(smooth(b, 0.4, 1))), Math.max(0.001, smooth(b, 0.35, 0.6)));
    const newly = b < 1 && b > 0.4 ? 1 - b : 0; // Bright while it forms
    this.steel.emissiveIntensity = 0.12 + newly * 1.6 + (slashing ? 0.35 : 0);

    const slide = spring(smooth(c, 0.12, 0.75));
    this.barrel.scale.set(Math.max(0.001, 0.35 + 0.65 * slide), Math.max(0.001, slide), Math.max(0.001, 0.35 + 0.65 * slide));
    this.barrel.position.y = -0.08 * this.size * (1 - slide) - this.kick * 0.03 * this.size;
    this.barrel.rotation.y = (1 - smooth(c, 0.2, 1)) * -Math.PI * 1.5;
    this.fins.rotation.y += delta * (this.charge * 22 + this.kick * 12);
    this.charge = Math.min(1, this.charge + this.charging * delta);
    this.flashing = Math.max(0, this.flashing - delta * 6);
    const ball = this.charge ? 0.35 + this.charge * (0.95 + 0.12 * Math.sin(clock * 40)) : 0;
    this.flash.scale.setScalar(Math.max(0.001, ball * 0.75 + this.flashing * 1.1));
    this.flash.material.opacity = Math.min(1, ball + this.flashing);
    this.halo.scale.setScalar(Math.max(0.001, ball * 1.3 + this.flashing * 2));
    this.core.color.copy(this.color).multiplyScalar(0.75 + 0.25 * Math.sin(clock * 5) + this.charge + this.flashing);

    this.edge.updateWorldMatrix(true, false);
    const tip = this.edge.localToWorld(new THREE.Vector3(0, this.long, 0)), low = this.edge.localToWorld(new THREE.Vector3(0, this.long * 0.3, 0));
    this.past.unshift([low, tip, slashing && b === 1 ? 1 : 0]);
    this.past.length = Math.min(this.past.length, TRAIL);
    for (let i = 0; i < TRAIL; i++) {
      const [from, to, light] = this.past[Math.min(i, this.past.length - 1)];
      from.toArray(this.places, 6 * i);
      to.toArray(this.places, 6 * i + 3);
      this.strengths[2 * i] = 0;
      this.strengths[2 * i + 1] = light * (1 - i / (TRAIL - 1));
    }
    this.trail.geometry.attributes.position.needsUpdate = this.trail.geometry.attributes.strength.needsUpdate = true;
    this.trail.visible = this.past.some((p) => p[2]);
  }

  dispose() {
    this.trail.removeFromParent();
    this.blade.group.removeFromParent();
    this.cannon.group.removeFromParent();
    for (const thing of this.things) thing.dispose();
  }
}
