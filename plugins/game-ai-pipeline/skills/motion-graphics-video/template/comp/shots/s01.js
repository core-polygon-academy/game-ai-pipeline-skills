/* S01 — worked example of the shot contract. Replace with the CANON shot. */
COMP.register('s01', {
  in: 0, out: 90,
  build(root, tl, ctx) {
    const { el, pop, typeOn, f } = FX;
    root.style.background = 'var(--paper)';
    const h = el('div', { class: 'abs', html: 'Hello <span style="color:var(--accent)">world</span>' }, root, {
      left: 'var(--safe-x)', top: '400px', font: '900 150px/1 var(--f-head)', letterSpacing: '-0.04em',
    });
    pop(tl, h, { at: ctx.at(6), dur: ctx.s(14), from: 0.4, origin: '0% 50%' });
    const kicker = el('div', { class: 'abs', text: 'MOTION GRAPHICS' }, root, {
      left: 'var(--safe-x)', top: '350px', font: '700 22px/1 monospace', letterSpacing: '.14em', color: 'var(--accent)',
    });
    typeOn(tl, kicker, { at: ctx.at(20), step: f(1) });
  },
});
