// The body copies the mouse: it leans and reaches where the mouse goes, and crouches when that is down.
// Works on top of any animation, and for every character. mimic.py sends the way the mouse went.
import * as THREE from 'three';

const LEAN = 0.3; // Radians, spread over the spine and the chest
const TWIST = 0.35;
const CROUCH = 0.75; // How far the thighs go up, in radians

export class Mirror {
  constructor(vrm) {
    const bone = (name) => vrm.humanoid.getNormalizedBoneNode(name);
    this.hips = bone('hips');
    this.spine = bone('spine');
    this.chest = bone('chest') || this.spine;
    this.sides = ['left', 'right'].map((side) => {
      const [arm, forearm, thigh, shin, foot] = ['UpperArm', 'LowerArm', 'UpperLeg', 'LowerLeg', 'Foot'].map((part) => bone(side + part));
      return { out: side === 'left' ? 1 : -1, arm, forearm, thigh, shin, foot, rest: forearm.position.clone().normalize(), way: new THREE.Vector3(0, -1, 0) };
    });
    this.goal = null; // { x, y } from -1 to 1: right and up on the screen
    this.at = { x: 0, y: 0 };
    this.share = 0;
    this.lowered = null; // Where this left the hips, and where they were
  }

  /** Runs after the animation, before the character is updated. */
  pose(delta) {
    const { hips, spine, chest, at } = this;
    // An animation that doesn't move the hips leaves them where the last picture put them
    if (this.lowered && Math.abs(hips.position.y - this.lowered.to) < 1e-6) hips.position.y = this.lowered.from;
    this.lowered = null;
    this.share += ((this.goal ? 1 : 0) - this.share) * Math.min(1, delta * 7);
    if (this.share < 0.01) return;
    const goal = this.goal || { x: 0, y: 0 };
    for (const axis of ['x', 'y']) at[axis] += (goal[axis] - at[axis]) * Math.min(1, delta * 12);
    const { share } = this, turn = (bone, x, y, z) => bone.quaternion.premultiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(x * share, y * share, z * share)));

    const down = CROUCH * Math.max(0, -at.y) * share;
    const heights = () => this.sides.map((side) => side.foot.getWorldPosition(new THREE.Vector3()).y);
    const before = down > 0.01 ? heights() : null;
    for (const side of this.sides) {
      side.thigh.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(X, -down));
      side.shin.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(X, 2 * down));
      side.foot.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(X, -down));
    }
    if (before) { // As low as it takes to keep the feet on the ground
      const from = hips.position.y, after = heights();
      hips.position.y -= Math.min(...after.map((y, i) => y - before[i]));
      this.lowered = { from, to: hips.position.y };
    }

    for (const bone of new Set([spine, chest])) turn(bone, 0.25 * Math.max(0, -at.y) - 0.08 * Math.max(0, at.y), TWIST / 2 * at.x, -LEAN / 2 * at.x);
    for (const side of this.sides) {
      const wanted = new THREE.Vector3(0.5 * side.out + 1.15 * at.x, 1.25 * at.y + 0.05, 0.5).normalize();
      side.way.lerp(wanted, Math.min(1, delta * 14)).normalize();
      const parent = side.arm.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
      const reach = new THREE.Quaternion().setFromUnitVectors(side.rest, side.way.clone().applyQuaternion(parent));
      side.arm.quaternion.slerp(reach, share);
      side.forearm.quaternion.slerp(new THREE.Quaternion().setFromEuler(new THREE.Euler(0, -0.35 * side.out, 0)), share);
    }
  }
}

const X = new THREE.Vector3(1, 0, 0);
