// Photo mode: poses with the arms, jets and portal that go with them, and pictures of the
// character alone in front of a made-up background. photo.py decides when, and saves the files.
import * as THREE from 'three';

const FIELD_OF_VIEW = 20;
const SHAPE = 4 / 5; // Width of a picture compared to its height
const LIFT = 0.1; // How high it floats in a pose with jets
const smooth = THREE.MathUtils.smoothstep;

const PORTAL = `
  uniform float time, open; uniform vec3 core, middle, edge; varying vec2 at;
  void main() {
    vec2 p = (at - 0.5) * 2.0 * ROOM / max(0.05, open);
    float angle = atan(p.y, p.x), far = length(p);
    far *= 1.0 + 0.012 * sin(angle * 5.0 + time * 7.0) + 0.009 * sin(angle * 9.0 - time * 11.0);
    float swirl = 0.5 + 0.5 * sin(angle * 3.0 + far * 9.0 + time * 5.0), waves = 0.5 + 0.5 * sin(far * 22.0 + time * 6.0);
    float inside = 1.0 - smoothstep(0.96, 1.0, far);
    vec3 deep = mix(edge * 0.086, edge * 0.75, smoothstep(0.35, 1.0, far)) + middle * (pow(swirl, 4.0) * 0.35 + pow(waves, 6.0) * 0.16) * smoothstep(0.15, 0.7, far);
    float rim = exp(-pow((far - 1.0) * 26.0, 2.0)), halo = exp(-max(0.0, far - 1.0) * 11.0) * (1.0 - smoothstep(1.12, ROOM, far)) * (1.0 - inside);
    vec3 color = deep * inside * 0.95 + edge * halo * 0.7 + mix(middle, core, rim) * rim;
    float alpha = clamp(inside * 0.95 + halo * 0.7 + rim, 0.0, 1.0);
    gl_FragColor = vec4(color * open, alpha * open);
  }`.replaceAll('ROOM', '1.24');

/** Paints the background into a canvas: a gradient, a pool of light, sparkles and a floor. */
function paint(look, width, height, floor) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const c = canvas.getContext('2d');
  const down = c.createLinearGradient(0, 0, 0, height);
  look.colors.forEach((color, i) => down.addColorStop(i / (look.colors.length - 1), color));
  c.fillStyle = down;
  c.fillRect(0, 0, width, height);
  const glow = c.createRadialGradient(width / 2, height * 0.52, 0, width / 2, height * 0.52, height * 0.62);
  glow.addColorStop(0, look.glow);
  glow.addColorStop(1, look.glow.slice(0, 7) + '00');
  c.fillStyle = glow;
  c.fillRect(0, 0, width, height);
  let seed = 7;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647; // The same ones in every picture
  for (let i = 0; i < (look.sparkles || 0); i++) {
    c.fillStyle = `rgba(255, 255, 255, ${0.15 + 0.6 * random()})`;
    c.beginPath();
    c.arc(random() * width, random() * floor * 0.95, height * (0.0008 + 0.0016 * random()), 0, 7);
    c.fill();
  }
  if (look.floor) {
    const ground = c.createLinearGradient(0, floor, 0, height);
    ground.addColorStop(0, look.floor + '00');
    ground.addColorStop(1, look.floor);
    c.fillStyle = ground;
    c.fillRect(0, floor, width, height - floor);
  }
  return canvas;
}

export class Studio {
  constructor(vrm, effects, height, scene) {
    this.height = height;
    this.pose = null;
    this.time = 0; // Since the pose began
    this.lift = 0;
    const [core, middle, edge] = (effects.portal?.colors || ['#ffffff', '#63ecff', '#2b7bff']).map((c) => new THREE.Color(c).convertLinearToSRGB());
    const tall = (effects.portal?.height || 1.12) * height, wide = (effects.portal?.front || 0.72) * height;
    this.portal = new THREE.Mesh(new THREE.PlaneGeometry(wide * 1.24, tall * 1.24), new THREE.ShaderMaterial({
      vertexShader: 'varying vec2 at; void main() { at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }', fragmentShader: PORTAL,
      uniforms: { time: { value: 0 }, open: { value: 0 }, core: { value: core }, middle: { value: middle }, edge: { value: edge } }, transparent: true, depthWrite: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, // As in jets.js
    }));
    this.portal.position.set(0, tall / 2, -0.32 * height);
    this.portal.frustumCulled = this.portal.visible = false;
    this.portal.renderOrder = -1;
    scene.add(this.portal);

    // What only shows in pictures
    this.camera = new THREE.PerspectiveCamera(FIELD_OF_VIEW, SHAPE, 0.1, 100);
    this.back = new THREE.Scene();
    this.wall = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
      vertexShader: 'varying vec2 at; void main() { at = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: `uniform sampler2D picture; uniform vec4 shadow; varying vec2 at;
        void main() { vec2 p = (at - shadow.xy) / vec2(shadow.z, shadow.z * 0.16); gl_FragColor = vec4(texture2D(picture, at).rgb * (1.0 - shadow.w * exp(-dot(p, p) * 2.2)), 1.0); }`,
      uniforms: { picture: { value: null }, shadow: { value: new THREE.Vector4() } }, depthTest: false, depthWrite: false,
    }));
    this.wall.frustumCulled = false;
    this.back.add(this.wall);
    this.target = null;
  }

  paint(options) {
    ['core', 'middle', 'edge'].forEach((name, i) => this.portal.material.uniforms[name].value.set(options.colors[i]).convertLinearToSRGB());
  }

  /** pose: what effects.json or photo.py says about it, or null to end it. */
  strike(pose, weapons) {
    if (weapons) {
      for (const name of ['blade', 'cannon']) if (pose?.[name] || this.pose?.[name]) weapons.set(name, Boolean(pose?.[name]));
      if (!pose && this.pose) weapons.target = null;
    }
    this.pose = pose;
    this.time = 0;
    this.fired = 0;
  }

  /** Moves everything but the bones. turntable holds the character. */
  update(delta, clock, turntable, weapons) {
    this.time += delta;
    const { pose, time, height } = this;
    this.lift += ((pose?.jets ? LIFT : 0) - this.lift) * Math.min(1, delta * 5);
    if (this.lift > 0.001) turntable.position.y += (this.lift + 0.012 * Math.sin(clock * 3) * (this.lift / LIFT)) * height;
    if (pose?.portal && time < 0.55) turntable.position.z -= 0.24 * height * (1 - smooth(time, 0.05, 0.55)); // A step out of it
    const portal = this.portal.material.uniforms;
    portal.open.value = THREE.MathUtils.clamp(portal.open.value + delta / (pose?.portal ? 0.3 : -0.3), 0, 1);
    portal.time.value = clock;
    this.portal.visible = portal.open.value > 0;
    if (!pose?.cannon || !weapons) return;
    const [x, y] = pose.cannon;
    weapons.target = new THREE.Vector3(x * height * 3, y * height * 3, 0);
    // Gathers energy, shoots, and starts again
    const round = time - 1.6 - 2.6 * this.fired;
    weapons.charging = round > 0 ? 0.62 : 0;
    if (round > 1.7) { weapons.fire(2); this.fired++; }
  }

  /** One picture of the scene. look: the background, or null for none. Returns a data address. */
  shoot(renderer, scene, look, tall) {
    const wide = Math.round(tall * SHAPE), h = this.height;
    if (this.target?.height !== tall) {
      this.end();
      this.target = new THREE.WebGLRenderTarget(wide, tall, { samples: 4, colorSpace: THREE.SRGBColorSpace, internalFormat: 'RGBA8' });
      this.target.isXRRenderTarget = true; // three.js only writes finished colors to the screen and to these
      this.canvas = document.createElement('canvas');
      this.canvas.width = wide;
      this.canvas.height = tall;
      this.pixels = new Uint8Array(wide * tall * 4);
      this.image = new ImageData(wide, tall);
    }
    const frame = this.pose?.frame || 1.56; // Height of the picture. The blade, the portal and the jets have to fit
    const far = frame * h / 2 / Math.tan(THREE.MathUtils.degToRad(FIELD_OF_VIEW / 2));
    this.camera.position.set(0, 0.36 * frame * h, far);
    this.camera.lookAt(0, 0.36 * frame * h, 0);
    this.camera.updateMatrixWorld();
    const feet = new THREE.Vector3(0, 0, 0).project(this.camera).y / 2 + 0.5;
    const autoClear = renderer.autoClear;
    renderer.setRenderTarget(this.target);
    renderer.clear();
    renderer.autoClear = false;
    if (look) {
      const key = JSON.stringify(look) + tall;
      if (this.key !== key) {
        this.key = key;
        this.wall.material.uniforms.picture.value?.dispose();
        this.wall.material.uniforms.picture.value = new THREE.CanvasTexture(paint(look, wide, tall, tall * (1 - feet - 0.03)));
      }
      this.wall.material.uniforms.shadow.value.set(0.5, feet, 0.3 - 0.6 * this.lift, (look.shadow || 0.5) * (1 - 4 * this.lift));
      renderer.render(this.back, this.camera);
    }
    renderer.render(scene, this.camera);
    renderer.autoClear = autoClear;
    renderer.readRenderTargetPixels(this.target, 0, 0, wide, tall, this.pixels);
    renderer.setRenderTarget(null);
    const { data } = this.image, row = wide * 4;
    for (let y = 0; y < tall; y++) data.set(this.pixels.subarray((tall - 1 - y) * row, (tall - y) * row), y * row);
    if (!look) { // The colors are multiplied by their opacity, and a file wants them without
      for (let i = 0; i < data.length; i += 4) {
        const alpha = data[i + 3];
        if (alpha && alpha < 255) for (let j = i; j < i + 3; j++) data[j] = Math.min(255, data[j] * 255 / alpha);
      }
    }
    this.canvas.getContext('2d').putImageData(this.image, 0, 0);
    return look ? this.canvas.toDataURL('image/jpeg', 0.94) : this.canvas.toDataURL('image/png');
  }

  /** Gives the memory for pictures back. */
  end() {
    this.target?.dispose();
    this.wall.material.uniforms.picture.value?.dispose();
    this.wall.material.uniforms.picture.value = null;
    this.target = this.canvas = this.pixels = this.image = this.key = null;
  }

  dispose() {
    this.end();
    for (const mesh of [this.portal, this.wall]) {
      mesh.removeFromParent();
      mesh.geometry.dispose();
      mesh.material.dispose();
    }
  }
}
