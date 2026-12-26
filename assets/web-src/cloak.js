// A cloaking device: the character fades until only a faint outline shows, and freezes.
// It draws the outline around whatever is on the canvas, so it needs nothing from the character.
const FADE_SECONDS = 1.2;

export class Cloak {
  constructor(canvas, options) {
    this.canvas = canvas;
    this.strength = options.outline ?? 0.3; // How well the outline shows while it hides
    this.body = 1; // How much of the character shows
    this.line = 0; // How much of the outline shows
    this.holder = document.createElement('div');
    this.holder.style.cssText = 'position:absolute;width:0;height:0;overflow:hidden';
    // Light inside dark, so it shows a little on any background
    this.holder.innerHTML = `<svg><filter id="cloak" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
      <feMorphology in="SourceAlpha" operator="erode" radius="1" result="inner"/>
      <feMorphology in="SourceAlpha" operator="dilate" radius="1" result="outer"/>
      <feFlood flood-color="${options.color || '#ffffff'}"/><feComposite operator="in" in2="SourceAlpha"/><feComposite operator="out" in2="inner" result="light"/>
      <feFlood flood-color="#101820"/><feComposite operator="in" in2="outer"/><feComposite operator="out" in2="SourceAlpha" result="dark"/>
      <feMerge result="lines"><feMergeNode in="dark"/><feMergeNode in="light"/></feMerge>
      <feComponentTransfer in="lines" result="faint"><feFuncA type="linear" slope="0"/></feComponentTransfer>
      <feComponentTransfer in="SourceGraphic" result="shown"><feFuncA type="linear" slope="1"/></feComponentTransfer>
      <feMerge><feMergeNode in="shown"/><feMergeNode in="faint"/></feMerge></filter></svg>`;
    document.body.appendChild(this.holder);
    [this.lineAlpha, this.bodyAlpha] = this.holder.querySelectorAll('feFuncA');
  }

  paint(options) { this.holder.querySelector('feFlood').setAttribute('flood-color', options.color); }

  /** state: "gone" (nothing shows), "outline", or null. */
  update(delta, state) {
    const step = delta / FADE_SECONDS;
    this.body = state ? Math.max(0, this.body - 1.6 * step) : Math.min(1, this.body + 2 * step);
    // While the character fades the outline is bright, then it goes too
    const wanted = this.body > 0 && this.body < 1 ? 0.9 : state === 'outline' ? this.strength : 0;
    this.line += Math.max(-2.5 * step, Math.min(3 * step, wanted - this.line));
    const isOff = !state && this.body === 1 && this.line <= 0;
    this.canvas.style.filter = isOff ? '' : 'url(#cloak)';
    this.bodyAlpha.setAttribute('slope', this.body.toFixed(3));
    this.lineAlpha.setAttribute('slope', this.line.toFixed(3));
  }

  dispose() {
    this.canvas.style.filter = '';
    this.holder.remove();
  }
}
