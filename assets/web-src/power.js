// Lights that go out while the character sleeps and flicker on when it wakes, for
// characters whose effects.json asks for it. Works on everything that glows.
const DOWN = 1.5, UP = 1.3; // Seconds
const FLICKER = [0.2, 0.9, 0.1, 0.6, 0.05, 1.5, 0.4, 1.7, 1.2];

export class Power {
  constructor(vrm, options) {
    this.standby = options.standby || [0.1, 0.5];
    this.asleep = false;
    this.time = 99; // Since it last fell asleep or woke up
    this.lights = [];
    vrm.scene.traverse((object) => {
      for (const material of [object.material].flat()) {
        if (material?.emissiveIntensity !== undefined && !this.lights.some((light) => light.material === material)) {
          this.lights.push({ material, normal: material.emissiveIntensity });
        }
      }
    });
  }

  get isChanging() { return this.time < (this.asleep ? DOWN : UP); }

  level() {
    const [low, high] = this.standby;
    if (this.asleep) {
      const left = 1 - this.time / DOWN;
      if (left > 0) return left * (Math.sin(this.time * 38) > 0.55 ? 0.3 : 1);
      return low + (high - low) * (0.5 - 0.5 * Math.cos((this.time - DOWN) * 1.5));
    }
    return this.time < UP ? FLICKER[Math.floor(this.time / UP * FLICKER.length)] : 1;
  }

  update(delta, asleep) {
    if (asleep !== this.asleep) {
      this.asleep = asleep;
      this.time = 0;
    }
    this.time += delta;
    const level = this.level();
    for (const { material, normal } of this.lights) material.emissiveIntensity = normal * level;
  }
}
