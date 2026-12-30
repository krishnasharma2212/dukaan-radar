'use strict';

/* ---------------------------------------------------------------- small helpers */

const $ = id => document.getElementById(id);
const KEEP = localStorage;

/* h('p', {class: 'x', onclick: f}, 'text', child): builds elements, text is always text, never HTML */
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || (v === false && !k.startsWith('aria'))) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.className = v;
    else if (k in el && !k.startsWith('aria')) el[k] = v;
    else el.setAttribute(k, v);
  }
  el.append(...kids.flat().filter(k => k != null && k !== false));
  return el;
}
async function api(path, data, raw) {
  const reply = await fetch(path, data === undefined ? {} : {method: 'POST', body: raw ? data : JSON.stringify(data)});
  const answer = await reply.json();
  if (!reply.ok) throw new Error(answer.error || 'Kuch gadbad hui');
  return answer;
}
function notice(text) { $('notice').textContent = text || ''; $('notice').hidden = !text; }
const plus = colour => h('i', {class: 'plus ' + colour});
const plural = {medical: 'medical store mile', hospital: 'hospital mile', both: 'dukaan aur hospital mile'};

/* ---------------------------------------------------------------- state */

const app = {shops: new Map(), clients: [], today: [], tab: 'today', open: null, scan: null, running: false, find: '', only: 'need', shown: 80};
const map = new RadarMap($('map'), id => openShop(id));
map.covered = (w, h) => !document.body.classList.contains('reel') ? {top: innerWidth > 900 ? 78 : 160} : h > w * 1.2 ? {top: h * .28} : {left: w * .34};

async function load() {
  const s = await api('/api/state');
  Object.assign(app, {statuses: s.statuses, clients: s.clients, scan: s.scan, scans: s.scans, running: s.running, kinds: s.kinds, demo: s.demo});
  map.url = s.tiles;
  app.shops = new Map(s.shops.map(x => [x.id, x]));
  if (!$('kinds').querySelector('input')) {
    const last = s.scan ? s.scan.kinds : ['medical'];
    for (const [k, label] of Object.entries(s.kinds))
      $('kinds').append(h('label', {}, h('input', {type: 'checkbox', name: 'kind', value: k, checked: last.includes(k)}), label));
    for (const r of s.radii) $('radius').append(h('option', {value: r, selected: r === (s.scan ? s.scan.radius : 3)}, r + ' km tak'));
    if (s.scan && !s.demo) $('place').value = s.scan.label;
    if (s.demo) $('place').value = 'Namuna Nagar';
  }
  map.clear();
  if (s.scan) map.target(s.scan.lat, s.scan.lng, s.scan.radius); else map.draw();
  for (const shop of app.shops.values()) map.put(shop);
  startClock();
  setRunning(s.running);
  if (s.scan && !s.running) notice(s.scan.left ? ENDINGS[s.scan.state] : '');
  await freshToday();
  count(); show();
}
async function freshToday() { app.today = await api('/api/today'); }

/* ---------------------------------------------------------------- the big numbers */

function count() {
  const all = [...app.shops.values()].filter(s => !s.skip), kinds = app.scan ? app.scan.kinds : [];
  $('count').hidden = !app.scan;
  $('n-found').textContent = all.length;
  $('l-found').textContent = plural[kinds.length > 1 ? 'both' : kinds[0]] || 'mile';
  $('n-open').textContent = all.filter(s => s.needs).length;
  $('l-source').textContent = app.demo ? 'Demo: banawati dukaanein' : `${sourceOf(app.scan)} ke hisaab se`;
}
const sourceOf = x => x && x.source === 'osm' ? 'OpenStreetMap' : 'Google Maps';
let started = 0;
function startClock() { started = Date.now() - (app.scan ? app.scan.seconds || 0 : 0) * 1000; }
function tick() {
  if (!app.scan) return;
  const secs = app.running ? (Date.now() - started) / 1000 : app.scan.seconds;
  $('clock').textContent = secs < 1 ? '' : secs < 60 ? `${Math.floor(secs)} second mein` : `${Math.floor(secs / 60)}:${String(Math.floor(secs % 60)).padStart(2, '0')} minute mein`;
}
setInterval(tick, 500);

function setRunning(on) {
  app.running = on; map.scanning(on);
  const left = !on && app.scan && app.scan.left;
  $('go').textContent = on ? 'Roko' : 'Dhoondo'; $('go').classList.toggle('stop', on);
  let more = $('more');
  if (left && !more) $('go').after(more = h('button', {id: 'more', type: 'button', class: 'plain', style: 'margin-left:6px;min-height:46px', onclick: resume}, 'Aage badhao'));
  if (!left && more) more.remove();
  tick();
}

/* ---------------------------------------------------------------- scanning */

$('ask').addEventListener('submit', async e => {
  e.preventDefault();
  if (app.running) { api('/api/scan/stop', {}); $('go').disabled = true; return; }
  const kinds = [...document.querySelectorAll('[name=kind]:checked')].map(x => x.value);
  if (!kinds.length) return notice('Medical store ya Hospital, kam se kam ek chuno.');
  notice(''); $('go').disabled = true;
  try {
    const s = await api('/api/scan', {place: $('place').value, kinds, radius: Number($('radius').value), source: $('source').value});
    app.scan = s.scan; app.scans = s.scans; app.shops = new Map(s.shops.map(x => [x.id, x])); app.today = []; app.open = null; app.tab = 'all'; startClock();
    map.clear(); map.target(s.scan.lat, s.scan.lng, s.scan.radius); s.shops.forEach(x => map.put(x, true));
    setRunning(true); count(); show();
  } catch (err) { notice(err.message); }
  $('go').disabled = false;
});
async function resume() {
  notice('');
  try { const s = await api('/api/scan/resume', {}); app.scan = s.scan; startClock(); setRunning(true); } catch (err) { notice(err.message); }
}

const live = new EventSource('/api/events'), hear = (kind, f) => live.addEventListener(kind, e => f(JSON.parse(e.data)));
hear('shop', s => { app.shops.set(s.id, s); map.put(s, true); count(); later(); });
hear('cell', c => { map.cell = c; map.draw(); });
hear('moved', c => { Object.assign(app.scan, c); map.target(c.lat, c.lng, app.scan.radius); });
hear('end', async e => {
  Object.assign(app.scan, {state: e.state, left: e.left, seconds: e.seconds});
  $('go').disabled = false; await load(); notice(ENDINGS[e.state]);
  if (e.state === 'done' && !app.shops.size) notice('Yahan kuch nahi mila. Doori badhao, ya sheher ke saath state likho.');
  else if (e.state === 'done' && !app.open) { app.tab = 'today'; show(); }
});
let soon = 0;
function later() { if (!soon) soon = setTimeout(() => { soon = 0; if (app.tab === 'all' && !app.open) show(); }, 600); }

/* ---------------------------------------------------------------- the slip */

document.querySelectorAll('#tabs button').forEach(b => b.addEventListener('click', async () => {
  app.tab = b.dataset.tab; app.open = null; map.picked = null; map.draw();
  if (app.tab === 'today') await freshToday();
  show(true);
}));

function show(top) {
  document.querySelectorAll('#tabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.tab === app.tab));
  const pane = $('pane'), at = top ? 0 : pane.scrollTop;
  const typing = document.activeElement && document.activeElement.id === 'find';
  pane.replaceChildren(...(app.open ? shopPage(app.shops.get(app.open)) : app.tab === 'today' ? todayPage() : app.tab === 'all' ? allPage() : clientPage()));
  pane.scrollTop = at;
  if (typing && $('find')) { $('find').focus(); $('find').setSelectionRange(app.find.length, app.find.length); }
}

function row(shop, step) {
  const where = [shop.area || (shop.address || '').split(',')[0], shop.km + ' km'].filter(Boolean).join(', ');
  return h('button', {class: 'row' + (shop.status !== 'new' ? ' done' : ''), onclick: () => openShop(shop.id)},
    step ? h('span', {class: 'nth'}, step) : plus(colourOf(shop)),
    h('strong', {class: 'private'}, shop.name),
    h('em', {}, shop.status !== 'new' ? h('span', {class: 'tag ' + shop.status}, app.statuses[shop.status]) : shop.phone ? 'phone hai' : ''),
    h('small', {class: 'private'}, where + (shop.reviews ? `, ${shop.reviews} review` : '')));
}

function todayPage() {
  if (app.running) return [h('p', {class: 'lead'}, 'Scan poora hote hi aaj ki list yahan banegi.')];
  if (!app.scan) return [h('p', {class: 'lead'}, h('b', {}, 'Apna sheher likho aur Dhoondo dabao.'), ' Pehli dukaan kuch second mein dikhegi. Phir yahan aaj ki 15 dukaan milengi, sab ek hi ilaake ki.')];
  if (!app.today.length) return [h('p', {class: 'lead'}, 'Is ilaake mein koi nayi dukaan nahi bachi. Doosra sheher ya zyada doori dekho.')];
  return [
    h('p', {class: 'lead'}, h('b', {}, `${app.today.length} dukaan, ek hi ilaake mein.`), ' Isi order mein paidal chalo. Pehle jao, phone baad mein. ',
      h('button', {class: 'link', onclick: e => copy(e.target, app.today.map((s, i) => `${i + 1}. ${s.name}\n${[s.area, s.phone].filter(Boolean).join(', ')}\n${s.map}`).join('\n\n'))}, 'List copy karo'), ' aur apne WhatsApp par bhej lo.'),
    h('div', {}, app.today.map((s, i) => row(s, i + 1))),
  ];
}

function allPage() {
  const all = [...app.shops.values()], want = app.find.toLowerCase();
  const list = all.filter(s => (app.only === 'all' || (app.only === 'need' ? s.needs : s.status === app.only)) &&
    (!want || `${s.name} ${s.address || ''} ${s.phone || ''}`.toLowerCase().includes(want)))
    .sort((a, b) => (b.score || 0) - (a.score || 0) || a.km - b.km);
  const filters = [['need', 'Website nahi'], ['all', 'Sab'], ...Object.entries(app.statuses || {}).slice(1)];
  return [
    h('div', {class: 'bar'},
      h('input', {id: 'find', type: 'search', placeholder: 'Naam ya area', value: app.find, 'aria-label': 'List mein dhoondo', oninput: e => { app.find = e.target.value; app.shown = 80; show(true); }}),
      h('select', {'aria-label': 'Kaunsi dukaan', onchange: e => { app.only = e.target.value; app.shown = 80; show(true); }}, filters.map(([v, t]) => h('option', {value: v, selected: v === app.only}, t))),
      h('a', {class: 'plain', href: '/api/export.csv'}, 'Excel')),
    list.length ? h('div', {}, list.slice(0, app.shown).map(s => row(s))) : h('p', {class: 'lead'}, app.running ? 'Dhoond rahe hain...' : 'Is list mein abhi kuch nahi hai.'),
    list.length > app.shown && h('p', {class: 'lead'}, h('button', {class: 'link', onclick: () => { app.shown += 200; show(); }}, `Baaki ${list.length - app.shown} dikhao`)),
    app.scans && app.scans.length > 1 && !app.running && h('p', {class: 'lead'}, 'Purane scan: ',
      h('select', {'aria-label': 'Purane scan', onchange: async e => { await api('/api/scan/open', {id: Number(e.target.value)}); app.open = null; load(); }},
        app.scans.map(s => h('option', {value: s.id, selected: app.scan && s.id === app.scan.id}, `${s.label}, ${s.radius} km (${s.found})`)))),
  ].filter(Boolean);
}

/* ---------------------------------------------------------------- one shop */

function openShop(id) {
  if (!app.shops.has(id)) return;
  app.open = id; map.picked = id; map.draw(); show(true); $('pane').focus();
}
async function copy(button, text) {
  try { await navigator.clipboard.writeText(text); button.textContent = 'Copy ho gaya'; } catch { button.textContent = 'Copy nahi hua, khud select karo'; }
}
let way = 'visit';
function shopPage(s) {
  const web = {none: `${sourceOf(s)} par website nahi hai`, social: 'Sirf social media page hai', links: 'Sirf ek link hai, website nahi', directory: 'Sirf directory ka page hai', site: 'Website hai'}[s.web_kind];
  const mark = async change => { const fresh = await api('/api/shop', {id: s.id, ...change}); app.shops.set(s.id, fresh); map.put(fresh); return fresh; };
  const me = KEEP.getItem('naam') || '', lines = talk(s, way, me);
  const said = lines.filter(l => l[0] === 'me').map(l => l[1]).join('\n\n');
  const talkBox = h('div', {class: 'say'}, lines.map(([who, text]) => h('p', {class: who}, text)),
    h('div', {class: 'actions'}, h('button', {class: 'link', onclick: e => copy(e.target, said)}, 'Copy karo'),
      !me && h('button', {class: 'link', onclick: () => { const box = h('input', {type: 'text', placeholder: 'Aapka naam', 'aria-label': 'Aapka naam', onchange: e => { KEEP.setItem('naam', e.target.value.trim()); show(); }}); talkBox.append(box); box.focus(); }}, 'Apna naam jodo')));
  return [h('div', {class: 'shop'},
    h('p', {}, h('button', {class: 'link', onclick: () => { app.open = null; map.picked = null; map.draw(); show(); }}, 'List par wapas')),
    h('div', {class: 'facts'}, h('h2', {class: 'private'}, s.name), h('p', {class: 'private'}, s.address || ''),
      h('p', {}, `${s.km} km door`, s.rating ? `, rating ${s.rating} (${s.reviews || 0})` : ''),
      h('p', {class: 'web'}, plus(colourOf(s)), s.website ? h('a', {href: s.website, target: '_blank', rel: 'noopener noreferrer'}, web) : h('b', {}, web)),
      s.skip && h('p', {}, h('b', {}, s.skip === 'chain' ? 'Badi chain hai: website head office dekhta hai.' : 'Sarkari jagah hai.'))),
    h('div', {class: 'actions'},
      s.map && h('a', {class: 'plain', href: s.map, target: '_blank', rel: 'noopener'}, 'Map par dekho'),
      s.phone && h('a', {class: 'plain private', href: 'tel:' + s.dial}, s.phone),
      s.wa && h('a', {class: 'plain', target: '_blank', rel: 'noopener', href: `https://wa.me/${s.wa}?text=${encodeURIComponent(talk(s, 'message', me)[0][1])}`}, 'WhatsApp')),
    h('fieldset', {class: 'status'}, h('legend', {}, 'Kya hua?'), Object.entries(app.statuses).map(([k, t]) =>
      h('label', {}, h('input', {type: 'radio', name: 'status', checked: s.status === k, onchange: async () => { await mark({status: k}); show(); }}), t))),
    h('label', {}, h('span', {}, 'Note'), h('textarea', {value: s.note || '', placeholder: 'Jaise: shaam 6 baje ke baad aana', onchange: e => mark({note: e.target.value})})),
    s.needs && h('button', {class: 'main', onclick: () => build(fromShop(s))}, 'Iski website banao'),
    h('div', {style: 'display:grid;gap:10px'}, h('h3', {}, 'Kya bolna hai'),
      h('div', {class: 'seg'}, [['visit', 'Dukaan par'], ['call', 'Phone par'], ['message', 'WhatsApp']].map(([k, t]) =>
        h('button', {'aria-pressed': way === k, onclick: () => { way = k; show(); }}, t))), talkBox))];
}

/* ---------------------------------------------------------------- clients */

function clientPage() {
  const late = app.clients.filter(c => c.due || c.waiting).length;
  return [
    h('p', {class: 'lead'}, app.clients.length ? h('b', {}, late ? `Is hafte ${late} client ka stock badalna hai.` : 'Is hafte ka kaam poora.') : h('b', {}, 'Abhi koi client nahi.'),
      app.clients.length ? ' Sabse purana stock upar hai.' : ' Dukaan haan bole toh yahan uski website 5 step mein banao.'),
    h('div', {class: 'lead actions', style: 'padding-top:0'}, h('button', {class: 'main', onclick: () => build({type: 'retail', theme: 'hara'})}, 'Nayi website banao'),
      !app.clients.some(c => c.sample) && h('button', {class: 'plain', onclick: async () => build(await api('/api/sample', {}))}, 'Sample banao')),
    !app.clients.some(c => c.sample) && h('p', {class: 'lead', style: 'padding-top:0'}, 'Sample ek baar live kar lo: dukaan par apne phone se wahi dikhana hai.'),
    h('div', {}, app.clients.map(c => h('button', {class: 'row', onclick: () => build(c, c.ready ? 3 : 0)},
      h('i', {class: 'dot' + (c.ready ? ' on' : '')}), h('strong', {}, c.name),
      h('em', {class: c.due || c.waiting ? 'due' : ''}, c.stock_age == null ? 'stock daalo' : c.waiting && !c.due ? 'live karo' : c.stock_age === 0 ? 'aaj badla' : `${c.stock_age} din purana`),
      h('small', {}, c.url ? c.url.replace(/^https?:\/\//, '') : 'abhi live nahi hai')))),
  ].filter(Boolean);
}
function fromShop(s) {
  const parts = (s.address || '').split(',').map(x => x.trim()), state = parts.findIndex(x => /pradesh|bihar|maharashtra|delhi|haryana|rajasthan|punjab|gujarat|\d{6}$/i.test(x));
  return {name: s.name, address: s.address, city: state > 0 ? parts[state - 1] : '', phone: s.phone, type: s.kind === 'hospital' ? 'hospital' : 'retail', theme: 'hara', lat: s.lat, lng: s.lng, place_id: s.id};
}

/* ---------------------------------------------------------------- the website builder */

let job = null, edits = {}, saving = Promise.resolve();
function build(client, at) {
  job = JSON.parse(JSON.stringify(client)); edits = {}; $('builder').hidden = false; drawBuilder();
  if (at) document.querySelectorAll('.b-form .step')[at - 1].scrollIntoView();
}
async function closeBuilder() { await saving; $('builder').hidden = true; job = null; await load(); app.tab = 'clients'; app.open = null; show(true); }

/* one save at a time; what you type while one is running goes with the next */
function save(change) {
  Object.assign(job, change); Object.assign(edits, change);
  if (job.name) saving = saving.then(async () => {
    const sent = edits; edits = {};
    if (!Object.keys(sent).length) return;
    try { job = {...await api('/api/client', job.slug ? {slug: job.slug, ...sent} : {...job, ...sent}), ...edits}; refresh(); say('w-details', ''); }
    catch (err) { say('url' in sent ? 'w-url' : 'w-details', err.message, true); }
  });
}
function say(id, text, bad) { const el = $(id); if (el) { el.textContent = text; el.className = bad ? 'bad' : 'good'; } }

function text(key, label, more = {}, hint) {
  const [group, inner] = key.split('.'), value = inner ? (job[group] || {})[inner] : job[key];
  return h('label', {class: 'field'}, h('span', {}, label),
    h('input', {type: 'text', value: value || '', maxLength: 300, ...more, onchange: e => save(inner ? {[group]: {...job[group], [inner]: e.target.value}} : {[key]: e.target.value})}),
    hint && h('small', {}, hint));
}
function choice(key, label) { return h('label', {class: 'check'}, h('input', {type: 'checkbox', checked: !!job[key], onchange: e => save({[key]: e.target.checked})}), label); }
function file(id, label, accept, hint, send) {
  return h('label', {class: 'field'}, h('span', {}, label), h('input', {type: 'file', accept, onchange: async e => {
    const f = e.target.files[0]; if (!f) return;
    await saving;
    if (!job.slug) return say(id, 'Pehle upar dukaan ka naam likho.', true);
    say(id, 'Padh rahe hain...'); try { say(id, await send(f)); refresh(); } catch (err) { say(id, err.message, true); }
  }}), h('small', {}, hint), h('p', {id, role: 'status'}));
}

function drawBuilder() {
  const themes = {hara: '#0b6a48', neela: '#14469c', laal: '#a81f2d', jamuni: '#4c2f85'};
  const step = (n, title, ...kids) => h('section', {class: 'step'}, h('h3', {}, h('b', {}, n), title), kids);
  $('builder').replaceChildren(
    h('header', {class: 'b-top'}, h('h2', {id: 'b-title'}), h('button', {class: 'plain', onclick: closeBuilder}, 'Band karo')),
    h('div', {class: 'b-form'},
      step(1, 'Dukaan', h('p', {id: 'w-details', role: 'status'}),
        h('div', {class: 'two'}, text('name', 'Dukaan ka naam', {}, 'Licence par jaisa hai waisa'), text('name_hi', 'Naam Hindi mein', {}, 'Zaroori nahi')),
        h('label', {class: 'field'}, h('span', {}, 'Kaisi dukaan'), h('select', {onchange: e => save({type: e.target.value})},
          [['retail', 'Medical store'], ['hospital', 'Hospital ke andar ki pharmacy']].map(([v, t]) => h('option', {value: v, selected: job.type === v}, t))),
          h('small', {}, 'Hospital ke andar ki pharmacy ko price list bhi dikhani hai')),
        h('div', {class: 'two'}, text('licences', 'Drug licence number', {}, 'Licence dekhkar likho. Do hain toh comma lagao'), text('holder', 'Licence kiske naam')),
        text('address', 'Pata', {}, 'Licence wala pata'),
        h('div', {class: 'two'}, text('city', 'Sheher'), text('hours', 'Samay', {placeholder: 'Subah 9 se raat 10'})),
        h('div', {class: 'two'}, text('phone', 'Phone', {type: 'tel'}), text('whatsapp', 'WhatsApp', {type: 'tel'}, 'Khaali chhodo agar wahi number hai')),
        h('div', {class: 'field'}, h('span', {}, 'Board ka rang'), h('fieldset', {class: 'themes'}, Object.entries(themes).map(([k, c]) =>
          h('label', {style: `background:${c}`, title: k}, h('input', {type: 'radio', name: 'theme', 'aria-label': k, checked: job.theme === k, onchange: () => save({theme: k})})))))),
      step(2, 'Pharmacist',
        h('div', {class: 'two'}, text('pharmacist.name', 'Pharmacist ka naam'), text('pharmacist.reg_no', 'Registration number')),
        file('w-photo', 'Photo', 'image/jpeg,image/png,image/webp', 'Passport size jaisi. Pharmacist se poochkar lagao, ye sabko dikhegi', async f => { job = await api(`/api/client/${job.slug}/photo`, f, true); return 'Photo lag gayi'; })),
      step(3, 'Stock',
        file('w-stock', 'Stock ki file', '.csv,.xlsx,.xls,.txt', 'Billing software se Excel ya CSV nikalo. Column ke naam badalne ki zaroorat nahi', async f => {
          const r = await api(`/api/client/${job.slug}/stock`, f, true); job = r.client;
          return `${r.items} dawaiyan aa gayi.` + (r.empty ? ` ${r.empty} khatam thi, isliye nahi dikhengi.` : '') + (job.live_on ? ' Ab neeche Dobara live karo.' : '');
        }),
        choice('hide_qty', 'Ginti mat dikhao, sirf "उपलब्ध" likho'), choice('hide_mrp', 'MRP mat dikhao')),
      step(4, 'Live karo', h('div', {id: 'b-live', style: 'display:grid;gap:14px'})),
      step(5, 'Counter ka QR poster', h('div', {id: 'b-poster', style: 'display:grid;gap:12px'}))),
    h('aside', {class: 'b-side'}, h('div', {class: 'phone'}, h('iframe', {id: 'b-frame', title: 'Website kaisi dikhegi'})),
      h('p', {id: 'b-open', style: 'text-align:center'}), h('div', {}, h('h3', {id: 'b-score', style: 'margin-bottom:10px'}), h('ul', {class: 'order', id: 'b-order'}))));
  refresh();
}

function refresh() {
  $('b-title').textContent = job.name || 'Nayi website';
  const made = !!job.slug, base = made ? `/client/${job.slug}` : '';
  $('b-frame').src = made ? `${base}/site/?v=${Date.now()}` : 'about:blank';
  $('b-open').replaceChildren(made ? h('a', {href: base + '/site/', target: '_blank'}, 'Poori website kholo') : 'Dukaan ka naam likhte hi website yahan dikhegi');
  const list = job.checklist || [];
  $('b-score').textContent = list.length ? `Aadesh ki list: ${list.length} mein se ${list.filter(x => x.done).length}` : 'Aadesh ki list';
  $('b-order').replaceChildren(...list.map(x => h('li', {class: x.done ? 'done' : ''}, x.text)));

  const name = (job.url || '').match(/^https:\/\/([a-z0-9-]+)\.pages\.dev$/), at = (document.activeElement || {}).id;
  const project = h('input', {type: 'text', id: 'b-project', value: job.project || (name && name[1]) || job.slug || '', maxLength: 50, onchange: e => save({project: e.target.value})});
  const cloudflare = h('a', {href: 'https://dash.cloudflare.com/?to=/:account/workers-and-pages', target: '_blank', rel: 'noopener'}, 'Cloudflare kholo');
  $('b-live').replaceChildren(...(!made ? [h('p', {}, 'Pehle dukaan ka naam likho.')] : [
    job.waiting && h('p', {class: 'bad'}, 'Yahan badlav hua hai, par website par abhi purana hai. Dobara live karo.'),
    h('div', {class: 'way'}, h('h4', {}, 'Ek click mein'),
      h('p', {}, 'Cloudflare ka free account chahiye. Pehli baar login ki window khulegi.'),
      h('label', {class: 'field'}, h('span', {}, 'Website ka naam'), project, h('small', {}, 'Pata banega: naam.pages.dev')),
      h('div', {class: 'actions'}, h('button', {class: 'main', onclick: e => goLive(e.target, project.value)}, job.live_on ? 'Dobara live karo' : 'Live karo'),
        h('button', {class: 'plain', onclick: async e => { e.target.classList.add('busy'); say('w-live', 'Browser mein Cloudflare ka page khulega...'); try { await api('/api/cloudflare/login', {}); say('w-live', 'Login ho gaya. Ab Live karo dabao.'); } catch (err) { say('w-live', err.message, true); } e.target.classList.remove('busy'); }}, 'Cloudflare login')),
      h('p', {id: 'w-live', role: 'status'})),
    h('div', {class: 'way'}, h('h4', {}, 'Ya khud daalo'),
      h('ol', {}, h('li', {}, h('a', {href: base + '/site.zip', download: job.slug + '.zip'}, 'site.zip download karo')),
        ...(job.live_on ? [h('li', {}, cloudflare, ', is dukaan ka project kholo, phir Create a new deployment'), h('li', {}, 'Production chuno, zip chhodo, Save and deploy dabao')]
          : [h('li', {}, cloudflare, ', phir Create application, Get started, Drag and drop your files'), h('li', {}, 'Naam likho, zip chhodo, Deploy site dabao'), h('li', {}, 'Jo pata mile woh neeche likho')]),
        h('li', {}, 'Phir yahan batao: ', h('button', {class: 'link', id: 'b-done', onclick: uploaded}, 'Daal diya')))),
    text('url', 'Website ka pata', {type: 'url', id: 'b-url', placeholder: 'https://dukaan-ka-naam.pages.dev'}, 'QR isi pate ka banega. Apna .in domain liya ho toh woh likho'),
    h('p', {id: 'w-url', role: 'status'}),
  ].filter(Boolean)));
  if (at && $(at) && document.activeElement !== $(at)) $(at).focus({preventScroll: true});
  $('b-poster').replaceChildren(...(job.url && made ? [
    h('p', {}, 'A4 par rangeen print karo, lamination karo, counter par saamne lagao. Phir phone se scan karke dekho.'),
    h('p', {}, h('a', {class: 'plain', href: base + '/poster.html', target: '_blank'}, 'Poster kholo')),
  ] : [h('p', {}, 'Website live hote hi poster yahan ban jaayega.')]));
}

async function uploaded() {
  await saving;
  try { job = await api(`/api/client/${job.slug}/published`, {url: $('b-url').value}); refresh(); say('w-url', 'Theek hai, website live maani: ' + job.url); }
  catch (err) { say('w-url', err.message, true); }
}
async function goLive(button, project) {
  await saving; button.classList.add('busy'); say('w-live', 'Cloudflare par daal rahe hain, ek minute...');
  try { job = await api(`/api/client/${job.slug}/publish`, {project}); refresh(); say('w-live', 'Live hai: ' + job.url); }
  catch (err) { say('w-live', err.message, true); }
  button.classList.remove('busy');
}

/* ---------------------------------------------------------------- map buttons */

$('closer').onclick = () => map.zoomBy(.7); $('wider').onclick = () => map.zoomBy(-.7);
function toggle(button, name) { const on = document.body.classList.toggle(name); button.setAttribute('aria-pressed', on); return on; }
$('hide').onclick = e => toggle(e.target, 'names-off');
$('reel').onclick = e => { e.target.textContent = toggle(e.target, 'reel') ? 'Recording band' : 'Recording mode'; map.moved = false; if (map.circle) map.fit(); map.draw(); };
addEventListener('keydown', e => { if (e.key === 'Escape' && document.body.classList.contains('reel')) $('reel').click(); });

load().catch(err => notice(err.message));
