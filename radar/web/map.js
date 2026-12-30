/* A small map: OpenStreetMap tiles underneath, a canvas on top for the radar and the plus signs. */
'use strict';

class RadarMap {
  constructor(box, onPick) {
    this.box = box; this.onPick = onPick;
    this.tiles = box.appendChild(Object.assign(document.createElement('div'), {className: 'tiles'}));
    this.canvas = box.appendChild(document.createElement('canvas'));
    this.pen = this.canvas.getContext('2d');
    this.images = new Map(); this.shops = new Map();
    this.lat = 26.85; this.lng = 80.95; this.zoom = 6.6;
    this.circle = null; this.cell = null; this.picked = null; this.busy = false; this.url = null;
    this.calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    new ResizeObserver(() => { this.size(); if (this.circle && !this.moved) this.fit(); this.draw(); }).observe(box);
    this.size(); this.listen();
  }

  size() {
    const r = this.box.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 2);
    this.w = r.width; this.h = r.height; this.dpr = d;
    this.canvas.width = r.width * d; this.canvas.height = r.height * d;
  }

  /* ---- places and pixels (Web Mercator) ---- */
  world(lat, lng, zoom = this.zoom) {
    const n = 256 * 2 ** zoom, s = Math.sin(lat * Math.PI / 180);
    return [(lng + 180) / 360 * n, (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n];
  }
  screen(lat, lng) {
    const [x, y] = this.world(lat, lng), [cx, cy] = this.world(this.lat, this.lng);
    return [x - cx + this.w / 2, y - cy + this.h / 2];
  }
  moveTo(x, y) {                                   // centre the map on a world pixel
    const n = 256 * 2 ** this.zoom;
    this.lng = x / n * 360 - 180;
    this.lat = Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) * 180 / Math.PI;
    this.lat = Math.max(-84, Math.min(84, this.lat));
  }
  perKm(lat = this.lat) { return 256 * 2 ** this.zoom / (40075 * Math.cos(lat * Math.PI / 180)); }

  /* ---- moving around ---- */
  pan(dx, dy) { const [x, y] = this.world(this.lat, this.lng); this.moveTo(x - dx, y - dy); this.moved = true; this.draw(); }
  zoomBy(step, x = this.w / 2, y = this.h / 2) {
    const to = Math.max(4, Math.min(18.5, this.zoom + step)), k = 2 ** (to - this.zoom);
    const [cx, cy] = this.world(this.lat, this.lng), ox = x - this.w / 2, oy = y - this.h / 2;
    this.zoom = to; this.moveTo((cx + ox) * k - ox, (cy + oy) * k - oy); this.moved = true; this.draw();
  }
  fit() {                                          // the whole circle, in the part nothing covers
    const {lat, lng, km} = this.circle, {top = 0, left = 0} = this.covered ? this.covered(this.w, this.h) : {};
    const w = this.w - left, h = this.h - top, room = Math.min(w, h) * .48;
    this.zoom = Math.log2(room / km * 40075 * Math.cos(lat * Math.PI / 180) / 256);
    const [x, y] = this.world(lat, lng);
    this.moveTo(x - left / 2, y - top / 2);
  }
  target(lat, lng, km) { this.circle = {lat, lng, km}; this.moved = false; this.fit(); this.draw(); }

  listen() {
    const down = new Map(); let travelled = 0, gap = 0;
    this.box.addEventListener('pointerdown', e => { this.box.setPointerCapture(e.pointerId); down.set(e.pointerId, [e.clientX, e.clientY]); travelled = gap = 0; });
    this.box.addEventListener('pointermove', e => {
      const was = down.get(e.pointerId); if (!was) return;
      down.set(e.pointerId, [e.clientX, e.clientY]);
      const dx = e.clientX - was[0], dy = e.clientY - was[1]; travelled += Math.hypot(dx, dy);
      if (down.size === 2) {
        const [a, b] = [...down.values()], now = Math.hypot(a[0] - b[0], a[1] - b[1]), r = this.box.getBoundingClientRect();
        if (gap) this.zoomBy(Math.log2(now / gap), (a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top);
        gap = now;
      } else if (travelled > 4) this.pan(dx, dy);
    });
    const up = e => {
      if (!down.delete(e.pointerId) || travelled > 4 || e.type !== 'pointerup') return;
      const r = this.box.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
      let best = null, near = 18;
      for (const s of this.shops.values()) {
        const [sx, sy] = this.screen(s.lat, s.lng), d = Math.hypot(sx - x, sy - y);
        if (d < near) { near = d; best = s; }
      }
      if (best) this.onPick(best.id);
    };
    this.box.addEventListener('pointerup', up); this.box.addEventListener('pointercancel', up);
    this.box.addEventListener('wheel', e => {
      e.preventDefault(); const r = this.box.getBoundingClientRect();
      this.zoomBy(-e.deltaY / 400, e.clientX - r.left, e.clientY - r.top);
    }, {passive: false});
  }

  /* ---- shops ---- */
  put(shop, fresh) { this.shops.set(shop.id, {...shop, born: fresh && !this.calm ? performance.now() : 0}); this.draw(); }
  clear() { this.shops.clear(); this.cell = this.picked = null; this.draw(); }
  scanning(on) { this.busy = on; if (!on) this.cell = null; this.draw(); }

  draw() { if (!this.waiting) { this.waiting = true; requestAnimationFrame(t => { this.waiting = false; this.paint(t); }); } }

  lay() {                                          // map pictures: only the ones on screen
    if (!this.url || !this.w) return;
    const z = Math.max(3, Math.min(19, Math.round(this.zoom))), k = 2 ** (this.zoom - z), side = 256 * k;
    const [cx, cy] = this.world(this.lat, this.lng), left = cx - this.w / 2, top = cy - this.h / 2, n = 2 ** z, seen = new Set();
    for (let y = Math.floor(top / side); y * side < top + this.h; y++) {
      if (y < 0 || y >= n) continue;
      for (let x = Math.floor(left / side); x * side < left + this.w; x++) {
        const key = `${z}/${x}/${y}`; seen.add(key);
        let img = this.images.get(key);
        if (!img) {
          img = new Image(); img.alt = ''; img.draggable = false;
          img.src = this.url.replace('{z}', z).replace('{x}', ((x % n) + n) % n).replace('{y}', y);
          this.images.set(key, img); this.tiles.appendChild(img);
        }
        img.style.transform = `translate(${x * side - left}px,${y * side - top}px) scale(${k + .002})`;
      }
    }
    for (const [key, img] of this.images) if (!seen.has(key)) { img.remove(); this.images.delete(key); }
  }

  plus(x, y, r, colour) {
    const p = this.pen, a = r / 3;
    p.beginPath();
    p.moveTo(x - a, y - r); p.lineTo(x + a, y - r); p.lineTo(x + a, y - a); p.lineTo(x + r, y - a); p.lineTo(x + r, y + a); p.lineTo(x + a, y + a);
    p.lineTo(x + a, y + r); p.lineTo(x - a, y + r); p.lineTo(x - a, y + a); p.lineTo(x - r, y + a); p.lineTo(x - r, y - a); p.lineTo(x - a, y - a);
    p.closePath(); p.lineWidth = 3; p.strokeStyle = 'rgba(9,26,48,.85)'; p.stroke(); p.fillStyle = colour; p.fill();
  }

  paint(now) {
    const p = this.pen, c = this.circle; let moving = this.busy;
    this.lay();
    p.setTransform(this.dpr, 0, 0, this.dpr, 0, 0); p.clearRect(0, 0, this.w, this.h);
    let sweep = null;
    if (c) {
      const [x, y] = this.screen(c.lat, c.lng), r = c.km * this.perKm(c.lat);
      p.beginPath(); p.rect(0, 0, this.w, this.h); p.moveTo(x + r, y); p.arc(x, y, r, 0, 2 * Math.PI); p.fillStyle = 'rgba(8,23,42,.62)'; p.fill('evenodd');
      p.lineWidth = 1.5; p.strokeStyle = 'rgba(160,195,240,.55)'; p.beginPath(); p.arc(x, y, r, 0, 7); p.stroke();
      p.strokeStyle = 'rgba(160,195,240,.18)';
      for (const part of [1 / 3, 2 / 3]) { p.beginPath(); p.arc(x, y, r * part, 0, 7); p.stroke(); }
      if (this.busy && !this.calm) {
        sweep = (now / 3400 * 2 * Math.PI) % (2 * Math.PI);
        const g = p.createConicGradient(sweep, x, y);
        g.addColorStop(0, 'rgba(120,175,255,0)'); g.addColorStop(.78, 'rgba(120,175,255,0)'); g.addColorStop(1, 'rgba(140,190,255,.42)');
        p.fillStyle = g; p.beginPath(); p.arc(x, y, r, 0, 7); p.fill();
        p.strokeStyle = 'rgba(205,225,255,.9)'; p.lineWidth = 2; p.beginPath(); p.moveTo(x, y); p.lineTo(x + Math.cos(sweep) * r, y + Math.sin(sweep) * r); p.stroke();
      }
      if (this.cell) {
        const [sx, sy] = this.screen(this.cell.lat, this.cell.lng), s = this.cell.km * this.perKm(c.lat);
        p.save(); p.beginPath(); p.arc(x, y, r, 0, 7); p.clip();
        p.fillStyle = 'rgba(255,255,255,.07)'; p.fillRect(sx - s / 2, sy - s / 2, s, s);
        p.strokeStyle = 'rgba(255,255,255,.75)'; p.lineWidth = 1.5; p.strokeRect(sx - s / 2, sy - s / 2, s, s); p.restore();
      }
    }
    const size = Math.max(4.5, Math.min(11, 5.5 + (this.zoom - 12) * 1.5));
    const colours = {red: '#ff4b4b', amber: '#ffb433', green: '#37cf8b', grey: '#7f93ab'}, late = [];
    for (const s of this.shops.values()) {
      const [x, y] = this.screen(s.lat, s.lng);
      if (x < -20 || y < -20 || x > this.w + 20 || y > this.h + 20) continue;
      const age = s.born ? (now - s.born) / 700 : 1;
      if (age < 1) { late.push([s, x, y, age]); continue; }
      this.plus(x, y, size, colours[colourOf(s)]);
      if (s.id === this.picked) late.push([s, x, y, 1]);
    }
    for (const [s, x, y, age] of late) {
      if (age < 1) {
        moving = true;
        p.beginPath(); p.arc(x, y, size + 26 * age, 0, 7); p.strokeStyle = colours[colourOf(s)]; p.globalAlpha = 1 - age; p.lineWidth = 2; p.stroke(); p.globalAlpha = 1;
        this.plus(x, y, size * (1 + 1.5 * (1 - age) ** 2), colours[colourOf(s)]);
      } else {
        this.plus(x, y, size * 1.5, colours[colourOf(s)]);
        p.beginPath(); p.arc(x, y, size * 2.3, 0, 7); p.strokeStyle = '#fff'; p.lineWidth = 2.5; p.stroke();
      }
    }
    if (moving) this.draw();
  }
}

/* red: no website. amber: only a social page or link. green: has one. grey: nothing to sell here */
function colourOf(shop) {
  if (shop.skip || shop.status === 'no') return 'grey';
  return shop.web_kind === 'site' ? 'green' : shop.web_kind === 'none' ? 'red' : 'amber';
}
