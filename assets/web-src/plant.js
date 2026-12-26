// Digit's plant in its hands or on its head, how it carries it, and the watering can. plant.py decides
// when, and draws the same plant on the floor. Only for characters whose effects.json has "movies".
import * as THREE from 'three';

const GREEN = new THREE.Color('#6fd05a'), PALE = new THREE.Color('#d5df7a'), BROWN = new THREE.Color('#9a6b3a'), STEM = new THREE.Color('#3f9a3a');
const DRY = new THREE.Color('#8a6a4a'), WET = new THREE.Color('#4a2f1f');
const YOUNG = { leaves: 2, tall: 0.44, bloom: 0, droop: 0, brown: 0, pale: 0, wet: 1, dead: false, pot: 1, roots: false, puddle: false, hungry: false, crusty: false, hot: false };
const POTS = [1, 1.22, 1.45], BANDS = ['#c0563b', '#3f7fb8', '#8257b5']; // How big each pot is, and its color. As in plant.py

const paint = (color, glow = 0.35) => new THREE.MeshLambertMaterial({ color, emissive: color, emissiveIntensity: glow, side: THREE.DoubleSide });

function add(group, geometry, material, x = 0, y = 0, z = 0) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.set(x, y, z);
  mesh.frustumCulled = false;
  group.add(mesh);
  return mesh;
}

function dispose(group) {
  group?.removeFromParent();
  group?.traverse((object) => { object.geometry?.dispose(); object.material?.dispose(); });
}

/** One unit tall when young, standing on 0. */
class Pot {
  constructor(look) {
    this.group = new THREE.Group();
    const tin = new THREE.Group(), size = POTS[look.pot - 1];
    tin.scale.setScalar(size);
    this.group.add(tin);
    add(tin, new THREE.CylinderGeometry(0.2, 0.17, 0.38, 20), paint('#b4bfcb', 0.2), 0, 0.19);
    add(tin, new THREE.CylinderGeometry(0.196, 0.186, 0.16, 20, 1, true), paint(BANDS[look.pot - 1]), 0, 0.2).scale.set(1.03, 1, 1.03);
    add(tin, new THREE.CylinderGeometry(0.185, 0.185, 0.02, 20), paint(DRY.clone().lerp(WET, look.wet)), 0, 0.38);
    if (look.puddle) add(tin, new THREE.CylinderGeometry(0.17, 0.17, 0.02, 20), paint('#6ebeff', 0.5), 0, 0.392);
    for (let i = 0; look.crusty && i < 7; i++) add(tin, new THREE.SphereGeometry(0.022, 6, 4), paint('#f2efe6'), 0.13 * Math.sin(i * 2.4), 0.392, 0.13 * Math.cos(i * 2.4));
    for (let i = 0; look.roots && i < 4; i++) { // They peek out near the bottom
      const root = add(tin, new THREE.CapsuleGeometry(0.014, 0.12, 3, 6), paint('#d8c3a0'), 0.21 * Math.sin(i * 1.3 - 2), 0.1 + 0.05 * (i % 2), 0.21 * Math.cos(i * 1.3 - 2));
      root.rotation.z = i % 2 ? 0.5 : -0.5;
    }
    this.sprout = new THREE.Group(); // Sways
    this.sprout.position.y = 0.38 * size;
    this.group.add(this.sprout);
    this.grow(look);
  }

  grow({ leaves, tall, bloom, droop, brown, pale, dead, hungry, hot }) {
    const { sprout } = this;
    const green = GREEN.clone().lerp(PALE, pale).lerp(BROWN, brown), stem = STEM.clone().lerp(BROWN, brown);
    // The stem bends over when it is thirsty
    const line = new THREE.QuadraticBezierCurve3(new THREE.Vector3(), new THREE.Vector3(-0.03 + 0.03 * droop, tall * (0.62 + 0.25 * droop), 0), new THREE.Vector3(0.2 * droop, tall * (1 - 0.3 * droop), 0.05 * droop));
    add(sprout, new THREE.TubeGeometry(line, 10, 0.026, 7), paint(stem));
    const shape = new THREE.SphereGeometry(1, 12, 7).translate(1, 0, 0); // Grows from the stem outward
    const pairs = Math.floor(leaves / 2);
    for (let i = 0; i < leaves; i++) {
      const pair = Math.floor(i / 2), side = i % 2 ? 1 : -1;
      if (dead && i % 3 === 1 && leaves > 2) continue; // They fell off
      const long = 0.17 * (pair === 0 && pairs > 1 ? 0.86 : 1);
      const leaf = add(sprout, shape, paint(green.clone().multiplyScalar(1 - 0.07 * pair), 0.45));
      leaf.position.copy(line.getPoint(1 - 0.68 * pair / Math.max(1, pairs)));
      leaf.scale.set(long, 0.03, 0.095 * (1 - 0.35 * brown));
      // Each pair is turned a little further around the stem
      leaf.rotation.set(0.5, side > 0 ? 0 : Math.PI, 0);
      leaf.quaternion.premultiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(0, pair * 0.75, side * (0.3 - 0.08 * pair - 1.35 * droop))));
      const mark = (color, x, z, scale) => { // On the leaf, whose own size is stretched
        const dot = add(leaf, new THREE.SphereGeometry(1, 8, 5), paint(color, 0.6), x, 0, z);
        dot.scale.set(...scale);
      };
      if (hungry) for (const [x, z] of [[0.7, 0.3], [1.15, -0.3], [1.4, 0.25]]) mark('#ffe23c', x, z, [0.13, 1.25, 0.2]);
      if (hot) mark('#b0672c', 1.72, 0, [0.3, 1.2, 0.6]);
    }
    if (bloom > 0.05) {
      const flower = new THREE.Group();
      flower.position.copy(line.getPoint(1));
      sprout.add(flower);
      const size = 0.06 + 0.1 * bloom, petal = new THREE.SphereGeometry(1, 10, 6), pink = paint('#ff7fb0', 0.5);
      if (bloom < 0.45) add(flower, petal, pink, 0, size * 0.7, 0).scale.set(size * 0.6, size, size * 0.6);
      else {
        flower.position.z += 0.05;
        for (let i = 0; i < 6; i++) {
          const angle = i * Math.PI / 3;
          const each = add(flower, petal, pink, Math.sin(angle) * size * 0.8, Math.cos(angle) * size * 0.8, 0);
          each.scale.set(size * 0.45, size * 0.72, size * 0.16);
          each.rotation.z = -angle;
        }
        add(flower, petal, paint('#ffd23c', 0.6), 0, 0, 0.02).scale.setScalar(size * 0.42);
      }
    }
  }
}

/** Its spout points along +x. One unit is as long as its body is high. */
function wateringCan() {
  const group = new THREE.Group(), body = paint('#3c8fd9', 0.3), dark = paint('#2b6ba8', 0.25);
  add(group, new THREE.CylinderGeometry(0.42, 0.48, 0.8, 20), body, 0, -0.75);
  add(group, new THREE.TorusGeometry(0.42, 0.05, 8, 24, Math.PI), dark, 0, -0.38).scale.set(1, 0.85, 1); // The handle that it is held by
  const spout = add(group, new THREE.CylinderGeometry(0.06, 0.11, 0.95, 10), dark, 0.75, -0.62);
  spout.rotation.z = -0.85;
  const rose = add(group, new THREE.CylinderGeometry(0.2, 0.07, 0.16, 14), body, 1.13, -0.28);
  rose.rotation.z = -0.95;
  return group;
}

// Where the plant goes, in the rest pose, as parts of the character's height
const PLACES = {
  head: { bone: 'head', at: [0.0, 0.985, 0.0], size: 0.16, turn: [0, 0, -0.09] },
  hands: { bone: 'chest', at: [0.0, 0.475, 0.185], size: 0.24, turn: [0.05, 0, 0] },
};
const ARMS = ['leftUpperArm', 'leftLowerArm', 'leftHand', 'rightUpperArm', 'rightLowerArm', 'rightHand'];
const CARRY = 'proud', CARRY_AT = 0.2; // The movement, and the part of it, in which the arms hold something
const TILT = 0.75, CAN = 0.13;

export class Garden {
  /** places: where this body has them, if not where the first one does. */
  constructor(vrm, height, places = {}) {
    this.vrm = vrm;
    this.height = height;
    this.pot = null;
    this.where = false;
    this.look = YOUNG;
    this.share = 0; // How much the arms carry
    this.holds = null; // [bone, how it is turned] for each part of the arms
    this.can = null;
    this.side = null;
    this.tilt = this.time = 0;
    // Counted from the bones while the character still stands in its rest pose
    this.spots = {};
    for (const where of Object.keys(PLACES)) {
      const { bone: name, at, size, turn } = { ...PLACES[where], ...places[where] };
      const bone = vrm.humanoid.getRawBoneNode(name) || vrm.scene;
      const place = new THREE.Matrix4().compose(new THREE.Vector3(...at).multiplyScalar(height), new THREE.Quaternion().setFromEuler(new THREE.Euler(...turn)), new THREE.Vector3().setScalar(size * height));
      this.spots[where] = { bone, place: place.premultiply(bone.matrixWorld.clone().invert()) };
    }
  }

  /** where: "head", "hands" or false. */
  put(where) {
    this.where = this.spots[where] ? where : false;
    if (!this.where) return this.pot?.group.removeFromParent();
    this.pot ||= new Pot(this.look);
    const { bone, place } = this.spots[where], { group } = this.pot;
    place.decompose(group.position, group.quaternion, group.scale);
    if (where === 'hands') group.scale.multiplyScalar(1 - 0.5 * Math.max(0, this.look.tall - YOUNG.tall)); // So a big one doesn't hide the face
    bone.add(group);
  }

  /** look: from plant.py, see Life.look(). */
  dress(look) {
    this.look = { ...YOUNG, ...look };
    dispose(this.pot?.group);
    this.pot = null;
    this.put(this.where);
  }

  /** hand: "left" or "right" pours, false puts the can away. */
  pour(hand) {
    dispose(this.can);
    this.can = null;
    this.side = hand;
    this.tilt = this.time = 0;
    if (!hand) return;
    this.can = wateringCan();
    this.can.scale.setScalar(0.01);
    this.vrm.scene.add(this.can);
  }

  /** The arms hold the plant, whatever the rest of the body does. After the animation, before the character is updated. */
  pose(delta, actions, current) {
    const carries = this.where === 'hands' && current !== actions[CARRY] && current !== actions.waterleft && current !== actions.waterright;
    this.share += THREE.MathUtils.clamp((carries ? 1 : 0) - this.share, -delta * 4, delta * 4);
    if (this.share <= 0 || !actions[CARRY]) return;
    if (!this.holds) {
      const clip = actions[CARRY].getClip();
      this.holds = ARMS.flatMap((name) => {
        const bone = this.vrm.humanoid.getNormalizedBoneNode(name);
        const track = bone && clip.tracks.find((each) => each.name === `${bone.name}.quaternion`);
        return track ? [[bone, new THREE.Quaternion().fromArray(track.createInterpolant().evaluate(clip.duration * CARRY_AT))]] : [];
      });
    }
    for (const [bone, turned] of this.holds) bone.quaternion.slerp(turned, this.share);
  }

  /** After the character has moved. */
  update(delta, time) {
    if (this.pot) {
      const lively = this.look.dead ? 0.15 : 1;
      this.pot.sprout.rotation.z = 0.1 * lively * Math.sin(time * 2.2);
      this.pot.sprout.rotation.x = 0.07 * lively * Math.sin(time * 1.5 + 1);
    }
    if (!this.can) return;
    this.time += delta;
    const { can, height } = this, out = this.side === 'left' ? 1 : -1; // The character's left is on the right of the picture
    const pours = this.time > 0.75 && this.time < 2.6;
    this.tilt += ((pours ? 1 : 0) - this.tilt) * Math.min(1, delta * 6);
    this.vrm.humanoid.getRawBoneNode(`${this.side}Hand`).getWorldPosition(can.position);
    can.position.y -= 0.02 * height;
    this.vrm.scene.worldToLocal(can.position);
    can.position.z += 0.02 * height;
    can.rotation.set(0, out > 0 ? 0 : Math.PI, 0);
    can.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), -out * TILT * this.tilt));
    can.scale.setScalar(CAN * height * THREE.MathUtils.smoothstep(this.time, 0, 0.3));
  }

  dispose() {
    dispose(this.pot?.group);
    dispose(this.can);
    this.pot = this.can = null;
  }
}
