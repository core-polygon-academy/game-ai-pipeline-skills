// Dev HUD: fps, position, zone, spawn menu, lighting look + post effects, roof/ceiling and collider toggles.
const FX_KEYS = ['bloom', 'led', 'grade', 'ink', 'reflect', 'air'];
export class Hud {
  constructor(el, { spawns, onSpawn, onRoof, onColliders, onOverview, onDoors, looks = [], look, fx = {}, onLook, onFx }) {
    this.el = el;
    this.frames = 0;
    this.acc = 0;
    this.fps = 0;
    this.refresh = 0;
    el.innerHTML = `
      <div class="row"><span class="k">fps</span><span data-f="fps">-</span></div>
      <div class="row"><span class="k">mode</span><span data-f="mode">walk</span></div>
      <div class="row"><span class="k">xyz</span><span data-f="pos">-</span></div>
      <div class="row"><span class="k">zone</span><span data-f="zone">-</span></div>
      <div class="row"><span class="k">state</span><span data-f="state">-</span></div>
      <div class="row"><span class="k">speed</span><span data-f="speed">-</span></div>
      <div class="row"><span class="k">camera</span><span data-f="cam">-</span></div>
      <div class="row"><span class="k">parts</span><span data-f="parts">-</span></div>
      <div class="row"><span class="k">crowd</span><span data-f="crowd">-</span></div>
      <hr>
      <select data-f="spawn" aria-label="Spawn point"></select>
      <select data-f="look" aria-label="Lighting look"></select>
      <div class="fx">
        <label><input type="checkbox" data-f="bloom"> bloom</label>
        <label><input type="checkbox" data-f="led"> LED pixels</label>
        <label><input type="checkbox" data-f="grade"> atmosphere</label>
        <label><input type="checkbox" data-f="ink"> ink lines</label>
        <label><input type="checkbox" data-f="reflect"> reflections</label>
        <label><input type="checkbox" data-f="air"> air (steam, light cones, dust, haze)</label>
      </div>
      <label><input type="checkbox" data-f="ov"> overview / free-fly (O)</label>
      <label><input type="checkbox" data-f="roof" checked> roofs / ceilings</label>
      <label><input type="checkbox" data-f="doors"> door leaves (ghost, open)</label>
      <label><input type="checkbox" data-f="col"> collider wireframe</label>
      <div class="help">WASD move · Shift run · Space jump<br>drag / dbl-click lock: orbit · wheel: boom<br>R respawn · H hide HUD · O overview<br>overview: WASD fly · E/Q up/down · Shift x4</div>`;
    this.f = {};
    el.querySelectorAll('[data-f]').forEach((n) => { this.f[n.dataset.f] = n; });
    const groups = {};
    for (const s of spawns) {
      let parent = this.f.spawn;
      if (s.group) {
        if (!groups[s.group]) {
          groups[s.group] = document.createElement('optgroup');
          groups[s.group].label = s.group;
          this.f.spawn.appendChild(groups[s.group]);
        }
        parent = groups[s.group];
      }
      const o = document.createElement('option');
      o.value = s.id; o.textContent = s.label || s.id;
      parent.appendChild(o);
    }
    for (const l of looks) {
      const o = document.createElement('option');
      o.value = l.id; o.textContent = `look: ${l.label}`;
      this.f.look.appendChild(o);
    }
    this.f.look.addEventListener('change', () => { onLook?.(this.f.look.value); this.f.look.blur(); });
    for (const k of FX_KEYS) {
      this.f[k].addEventListener('change', () => { onFx?.(k, this.f[k].checked); this.f[k].blur(); });
    }
    this.setLook(look, fx);
    this.f.doors.addEventListener('change', () => { onDoors?.(this.f.doors.checked); this.f.doors.blur(); });
    this.f.ov.addEventListener('change', () => { onOverview?.(this.f.ov.checked); this.f.ov.blur(); });
    this.f.spawn.addEventListener('change', () => { onSpawn(this.f.spawn.value); this.f.spawn.blur(); });
    this.f.roof.addEventListener('change', () => { onRoof(this.f.roof.checked); this.f.roof.blur(); });
    this.f.col.addEventListener('change', () => { onColliders(this.f.col.checked); this.f.col.blur(); });
  }

  select(id) { if ([...this.f.spawn.options].some((o) => o.value === id)) this.f.spawn.value = id; }

  setLook(id, fx) {
    if (id) this.f.look.value = id;
    for (const k of FX_KEYS) this.f[k].checked = !!fx[k];
  }

  setMode(m) { this.f.ov.checked = m === 'overview'; this.f.mode.textContent = m; }

  toggle() { this.el.style.display = this.el.style.display === 'none' ? '' : 'none'; }

  update(dt, s) {
    this.frames++; this.acc += dt; this.refresh += dt;
    if (this.acc >= 0.5) { this.fps = this.frames / this.acc; this.frames = 0; this.acc = 0; }
    if (this.refresh < 0.2) return;
    this.refresh = 0;
    const p = s.mode === 'overview' ? s.fly.position : s.player.position;
    this.f.fps.textContent = this.fps.toFixed(0);
    const f2 = (v) => (Math.abs(v) < 0.005 ? 0 : v).toFixed(2);
    this.f.pos.textContent = `${f2(p.x)} ${f2(p.y)} ${f2(p.z)}`;
    this.f.zone.textContent = s.zone ?? 'outside';
    this.f.state.textContent = (s.player.onGround ? 'ground' : 'air') + (s.anim ? ` · ${s.anim}` : '');
    this.f.speed.textContent = `${Math.hypot(s.player.velocity.x, s.player.velocity.z).toFixed(2)} m/s`;
    this.f.cam.textContent = `${s.cam.distance.toFixed(2)} m${s.cam.pulledIn ? ' (pulled in)' : ''}`;
    this.f.parts.textContent = s.parts;
    this.f.crowd.textContent = s.crowd ?? 'off';
  }
}
