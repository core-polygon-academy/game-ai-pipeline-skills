// Spawn list built from blender/export/manifest.json (T-021):
//   manifest.spawns[NN] = { default, points: [{ id, connection, to, link, pos: [x, floor_y, z], look_dir }] }
//   manifest.links[A..L] = { name, from, to, pos }
// Zone points face into their zone (look_dir). A link spawn stands on the threshold
// and faces from -> to, using the look_dir of the `to` zone's point for that link.
import { ZONES } from './config.js';

const yawOf = (d) => (d ? (Math.atan2(d[0], d[2]) * 180) / Math.PI : 0);

export async function loadSpawns(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`manifest ${url}: HTTP ${res.status}`);
  const m = await res.json();
  const zoneName = (id) => ZONES.find((z) => z.id === id)?.name ?? `Zone ${id}`;
  const spawns = [];
  const zoneIds = Object.keys(m.spawns).sort();
  for (const zid of zoneIds) {
    const z = m.spawns[zid];
    const pts = [...z.points].sort((a, b) => (a.id === z.default ? -1 : b.id === z.default ? 1 : 0));
    for (const p of pts) {
      spawns.push({
        id: p.id, group: 'Zones', zone: zid, kind: 'zone', default: p.id === z.default,
        label: `${zid} ${zoneName(zid)} · ${p.connection}${p.link ? ` (link ${p.link})` : ''} → ${p.to}`,
        position: p.pos, yaw_deg: yawOf(p.look_dir), link: p.link || null,
      });
    }
  }
  for (const [lid, l] of Object.entries(m.links).sort()) {
    const into = m.spawns[l.to]?.points.find((p) => p.link === lid);
    spawns.push({
      id: `link:${lid}`, group: 'Links', zone: l.from, kind: 'link', link: lid,
      label: `Link ${lid} · ${l.name} (${l.from} → ${l.to})`,
      position: l.pos, yaw_deg: yawOf(into?.look_dir),
    });
  }
  return spawns;
}
