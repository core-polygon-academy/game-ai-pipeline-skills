/* Programme settings, read by lib/engine.js (browser) and tools/render.mjs, tools/encode.sh (node).
 * Keep these equal to the Deliverable line in design/CANON.md. */
window.COMP_CONFIG = {
  fps: 30,
  frames: 1800,          // 60 s
  width: 1920,
  height: 1080,
  // Every font face the film uses; compReady fails the render if one does not load. Declare them in fonts.css.
  fonts: [],             // e.g. ['400 40px Inter', '900 40px Inter', '700 40px Prompt']
  fontSample: 'Aa',      // include a glyph from each script on screen, e.g. 'Aaกข'
};
