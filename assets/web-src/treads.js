// Treads that really roll, for bodies whose .vrm file has bones for wheels and cleats. A wheel's bone says
// its radius ("wheel"), and a cleat's its place on the belt ("cleat"), in the order in which it travels.
import * as THREE from 'three';

const HELD_SPEED = 1.1; // How fast they run in the air when somebody picks it up, in meters per second
const SPIN_DOWN = 1.4; // How quickly they stop when they lose the ground
const LEAN = 0.05; // How far the body tips when it starts and stops, in radians per meter per second squared
const MOST_LEAN = 0.16;

class Tread {
  constructor(foot, nodes) {
    this.foot = foot;
    this.wheels = nodes.filter((node) => node.userData.wheel);
    this.cleats = nodes.filter((node) => node.userData.cleat !== undefined).sort((a, b) => a.userData.cleat - b.userData.cleat);
    this.rest = this.cleats.map((node) => ({ at: node.position.clone(), turned: node.quaternion.clone() }));
    this.gap = this.rest.reduce((sum, { at }, i) => sum + at.distanceTo(this.rest[(i + 1) % this.rest.length].at), 0) / (this.rest.length || 1);
    this.way = this.speed = 0;
    this.last = null;
  }

  /** The place of the foot on the ground, and which way it points. */
  look() {
    const at = this.foot.getWorldPosition(new THREE.Vector3()), front = new THREE.Vector3(0, 0, 1).applyQuaternion(this.foot.getWorldQuaternion(new THREE.Quaternion()));
    return { at, front: front.setY(0).normalize() };
  }

  roll(meters) {
    this.way += meters;
    for (const wheel of this.wheels) wheel.rotation.x = this.way / wheel.userData.wheel % (2 * Math.PI);
    // All cleats look the same, so each one only has to go as far as the next one's place
    const steps = this.way / this.gap, share = steps - Math.floor(steps);
    this.cleats.forEach((cleat, i) => {
      const from = this.rest[i], to = this.rest[(i + 1) % this.rest.length];
      cleat.position.lerpVectors(from.at, to.at, share);
      cleat.quaternion.slerpQuaternions(from.turned, to.turned, share);
    });
  }
}

export class Treads {
  /** The treads of this body, or null if it has none. */
  static find(vrm) {
    const sides = ['left', 'right'].map((side) => {
      const foot = vrm.humanoid.getRawBoneNode(`${side}Foot`), nodes = [];
      foot?.traverse((node) => { if (node.userData.wheel || node.userData.cleat !== undefined) nodes.push(node); });
      return nodes.length ? new Tread(foot, nodes) : null;
    }).filter(Boolean);
    return sides.length ? new Treads(vrm, sides) : null;
  }

  constructor(vrm, sides) {
    this.sides = sides;
    this.spine = vrm.humanoid.getNormalizedBoneNode('spine');
    this.speed = this.tip = this.tipping = this.time = 0;
  }

  /** The body tips back when it starts and forward when it stops. After the animation, before the character is updated.
   *  speed: how fast it drives, in meters per second. */
  pose(delta, speed) {
    if (!delta) return;
    const push = THREE.MathUtils.clamp((speed - this.speed) / delta * LEAN, -MOST_LEAN, MOST_LEAN);
    this.speed += (speed - this.speed) * Math.min(1, delta * 7);
    this.tipping += ((-push - this.tip) * 90 - this.tipping * 11) * delta; // A spring
    this.tip = THREE.MathUtils.clamp(this.tip + this.tipping * delta, -MOST_LEAN, MOST_LEAN);
    if (Math.abs(this.tip) > 0.001) this.spine.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), this.tip));
  }

  /** Once the character has its new pose. They roll as far as they are moved over the ground, so also when it turns
   *  on the spot or dances. driven: meters that the window moves it. state: "ground", "air" or "held". */
  update(delta, driven, state) {
    this.time += delta;
    for (const tread of this.sides) {
      const now = tread.look(), { last } = tread;
      tread.last = now;
      if (state === 'ground') {
        const moved = driven + (last ? now.at.clone().sub(last.at).dot(now.front) : 0);
        tread.speed = delta ? THREE.MathUtils.clamp(moved / delta, -6, 6) : 0;
      } else if (state === 'held') { // It would like to drive away
        const wanted = HELD_SPEED * Math.sin(this.time * 2.3 + (tread === this.sides[0] ? 0 : 0.9));
        tread.speed += (wanted - tread.speed) * Math.min(1, delta * 5);
      } else tread.speed *= Math.exp(-delta * SPIN_DOWN);
      if (Math.abs(tread.speed) > 0.002) tread.roll(tread.speed * delta);
    }
  }
}
