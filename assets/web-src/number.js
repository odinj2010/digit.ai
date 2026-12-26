// The number on the chest, for characters whose effects.json has one. Its file holds the digits 0 to 9
// for both places ("left7", "right0"), already in the shape of the chest.
import * as THREE from 'three';

export class ChestNumber {
  /** scene: what is in the file. */
  constructor(vrm, options, scene) {
    this.group = new THREE.Group();
    this.digits = {};
    let material = null;
    vrm.scene.traverse((object) => { if (!material && object.isMesh) material = [object.material].flat().find((m) => m.name.startsWith(options.material)); });
    const uv = options.uv || [0.5, 0.5]; // The place on the palette that glows
    scene.updateMatrixWorld(true);
    scene.traverse((object) => {
      if (!object.isMesh) return;
      const count = object.geometry.attributes.position.count;
      object.geometry.setAttribute('uv', new THREE.Float32BufferAttribute(Array.from({ length: 2 * count }, (_, i) => uv[i % 2]), 2));
      const mesh = new THREE.Mesh(object.geometry, material);
      mesh.frustumCulled = mesh.visible = false;
      object.material.dispose();
      this.digits[object.name] = mesh;
    });
    this.group.add(...Object.values(this.digits));
    vrm.humanoid.getRawBoneNode(options.bone).add(this.group);
  }

  set(text) {
    for (const [name, mesh] of Object.entries(this.digits)) mesh.visible = name === `left${text[0]}` || name === `right${text[1]}`;
  }
}
