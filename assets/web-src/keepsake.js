// What a fight leaves behind: a medal on the chest, or a plaster on the forehead.
import * as THREE from 'three';

function plate(size, draw) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 128;
  draw(canvas.getContext('2d'));
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  return new THREE.Mesh(new THREE.PlaneGeometry(size, size), new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false, side: THREE.DoubleSide }));
}

function medal(pen) {
  pen.lineJoin = 'round';
  for (const [side, color] of [[-1, '#e0245e'], [1, '#2b7bff']]) { // The ribbon
    pen.fillStyle = color;
    pen.beginPath();
    pen.moveTo(64 + side * 34, 4); pen.lineTo(64 + side * 10, 4); pen.lineTo(64 - side * 6, 62); pen.lineTo(64 + side * 12, 66);
    pen.fill();
  }
  pen.fillStyle = '#ffc928'; pen.strokeStyle = '#9a6400'; pen.lineWidth = 6;
  pen.beginPath(); pen.arc(64, 88, 33, 0, 7); pen.fill(); pen.stroke();
  pen.fillStyle = '#fff3b8';
  pen.beginPath();
  for (let i = 0; i < 10; i++) {
    const far = i % 2 ? 9 : 22, angle = -Math.PI / 2 + i * Math.PI / 5;
    pen.lineTo(64 + Math.cos(angle) * far, 88 + Math.sin(angle) * far);
  }
  pen.fill();
}

function plaster(pen) {
  pen.translate(64, 64);
  for (const turn of [-0.7, 0.7]) {
    pen.save();
    pen.rotate(turn);
    pen.fillStyle = '#f2b98a'; pen.strokeStyle = '#a8683c'; pen.lineWidth = 4;
    pen.beginPath(); pen.roundRect(-56, -17, 112, 34, 16); pen.fill(); pen.stroke();
    pen.fillStyle = '#fbe0c8'; pen.fillRect(-17, -13, 34, 26);
    pen.fillStyle = '#a8683c';
    for (const x of [-42, -30, 30, 42]) for (const y of [-6, 6]) { pen.beginPath(); pen.arc(x, y, 2.4, 0, 7); pen.fill(); }
    pen.restore();
  }
}

// bone, size, and place next to the bone, as parts of the character's height
const KINDS = {
  medal: { draw: medal, bone: 'chest', size: 0.15, at: [0.075, 0.02, 0.15], turn: [-0.08, 0.15, 0] },
  plaster: { draw: plaster, bone: 'head', size: 0.13, at: [-0.065, 0.225, 0.135], turn: [-0.45, -0.3, 0.2] },
};

export class Keepsake {
  /** place: what is different on this body. */
  constructor(vrm, height, kind, place) {
    const { draw, bone, size, at, turn } = { ...KINDS[kind], ...place };
    this.kind = kind;
    this.mesh = plate(size * height, draw);
    this.mesh.position.set(...at.map((part) => part * height));
    this.mesh.rotation.set(...turn);
    this.mesh.frustumCulled = false;
    vrm.humanoid.getRawBoneNode(bone).add(this.mesh);
  }

  dispose() {
    this.mesh.removeFromParent();
    this.mesh.material.map.dispose();
    this.mesh.material.dispose();
    this.mesh.geometry.dispose();
  }
}
