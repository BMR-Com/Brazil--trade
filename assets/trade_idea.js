// Options pricer > Trade idea analysis: build a strategy on ICE softs options from the settlement chain, rank each leg's
// implied vol against ICE-settlement history for similar time-to-expiry and delta, read skew, and test the trade
// against the desk view (fair value / range) with a payoff chart and a scenario table.
// Data: data/options/trade_idea.json (models/trade_idea_hist.py, run by the softs-options workflow). All maths here.
const TradeIdea = (() => {
  let D = null, node = null, loading = null, sym = null, synced = null, S = null, chart = null;
  const NM = { CT: 'cotton', SB: 'sugar', KC: 'coffee', CC: 'cocoa' };
  const SIZE = { CT: '50,000 lb', SB: '112,000 lb', KC: '37,500 lb', CC: '10 tonnes' };
  const Ncdf = x => { const t = 1 / (1 + .2316419 * Math.abs(x)), d = .3989423 * Math.exp(-x * x / 2), p = d * t * (.3193815 + t * (-.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274)))); return x > 0 ? 1 - p : p; };
  const npdf = x => Math.exp(-x * x / 2) / Math.sqrt(2 * Math.PI);
  function b76(t, F, K, T, v, r) {
    if (t === 'F') return { px: F, delta: 1, gamma: 0, theta: 0, vega: 0 };
    const df = Math.exp(-r * T);
    if (T <= 1e-6 || v <= 0) return { px: t === 'C' ? Math.max(F - K, 0) : Math.max(K - F, 0), delta: t === 'C' ? (F > K ? 1 : 0) : (F < K ? -1 : 0), gamma: 0, theta: 0, vega: 0 };
    const s = v * Math.sqrt(T), d1 = (Math.log(F / K) + v * v * T / 2) / s, d2 = d1 - s;
    const px = t === 'C' ? df * (F * Ncdf(d1) - K * Ncdf(d2)) : df * (K * Ncdf(-d2) - F * Ncdf(-d1));
    return { px, delta: t === 'C' ? df * Ncdf(d1) : -df * Ncdf(-d1), gamma: df * npdf(d1) / (F * s),
      theta: (-F * df * npdf(d1) * v / (2 * Math.sqrt(T)) + r * px) / 365, vega: F * df * npdf(d1) * Math.sqrt(T) / 100 };
  }
  const callDelta = (F, K, T, v) => { const s = v * Math.sqrt(Math.max(T, 1 / 365)); return Ncdf((Math.log(F / K) + s * s / 2) / s); };
  // ---------- formatting ----------
  const M = () => D.markets[sym];
  const dp = () => M().dp;
  const f = (v, d) => v == null || isNaN(v) ? '–' : (+v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const px = v => f(v, dp());
  const usd = v => v == null || isNaN(v) ? '–' : (Math.round(v) < 0 ? '−$' : '$') + Math.abs(Math.round(v)).toLocaleString('en-US');
  const sgn = (v, d = 1) => v == null || isNaN(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + f(Math.abs(v), d);
  const cls = v => v > 0 ? 'up' : v < 0 ? 'dn' : '';
  const ord = v => v == null ? '–' : (typeof ordn === 'function' ? ordn(v) : Math.round(v) + 'th');
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const todayISO = () => { const d = new Date(), p = x => String(x).padStart(2, '0'); return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()); };
  const dayMs = 864e5;
  const daysTo = iso => Math.round((Date.parse(iso + 'T00:00:00Z') - Date.parse(todayISO() + 'T00:00:00Z')) / dayMs);
  const addDays = n => { const d = new Date(Date.parse(todayISO() + 'T00:00:00Z') + n * dayMs); return d.toISOString().slice(0, 10); };
  const nice = iso => { if (!iso) return '–'; const d = new Date(iso + 'T00:00:00Z'); return d.getUTCDate() + ' ' + d.toLocaleString('en-US', { month: 'short', timeZone: 'UTC' }) + ' ' + d.getUTCFullYear(); };
  // ---------- data helpers ----------
  const mo = code => M().months.find(m => m.code === code);
  const baseF = m => (m.fut && m.fut.last) || m.F;
  const dte = m => Math.max(daysTo(m.expiry), 0);
  const strikes = m => m.chain.map(r => r[0]);
  function chainIV(m, K, t) {
    const row = m.chain.find(r => Math.abs(r[0] - K) < 1e-9);
    if (row) { const v = t === 'P' ? (row[4] ?? row[2]) : (row[2] ?? row[4]); if (v != null) return v; }
    const F = m.F, pts = m.chain.map(r => [r[0], r[0] < F ? (r[4] ?? r[2]) : (r[2] ?? r[4])]).filter(p => p[1] != null);
    if (!pts.length) return (m.now && m.now.atm) || 25;
    if (K <= pts[0][0]) return pts[0][1]; if (K >= pts[pts.length - 1][0]) return pts[pts.length - 1][1];
    for (let i = 1; i < pts.length; i++) if (K <= pts[i][0]) return pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * (K - pts[i - 1][0]) / (pts[i][0] - pts[i - 1][0]);
    return pts[0][1];
  }
  const settle = (m, K, t) => { const row = m.chain.find(r => Math.abs(r[0] - K) < 1e-9); return row ? (t === 'P' ? row[3] : row[1]) : null; };
  function tenorKey(days) { for (const [k, a, b] of D.tenors) if (days >= a && days <= b) return k; return null; }
  const TEN_LBL = { '1m': '~1 month', '2m': '~2 months', '3m': '~3 months', '6m': '4–8 months', '12m': '8–14 months' };
  const DEL_LBL = { 10: '10Δ call strikes', 25: '25Δ call strikes', 50: 'at the money', 75: '25Δ put strikes', 90: '10Δ put strikes' };
  function pctOf(arr, v) { if (!arr || !arr.length || v == null) return null; let lo = 0, eq = 0; for (const x of arr) { if (x < v) lo++; else if (x === v) eq++; } return (lo + eq / 2) / arr.length * 100; }
  const quant = (arr, q) => { if (!arr || !arr.length) return null; const i = (arr.length - 1) * q, a = Math.floor(i), b = Math.ceil(i); return arr[a] + (arr[b] - arr[a]) * (i - a); };
  const MINN = 20;   // fewer readings than this: history too short to rank
  const LS = k => { const L = M().long; return L && L.series && L.series[k] ? L.series[k] : null; };
  function pctGrid(q, v) { if (!q || v == null) return null; if (v <= q[0]) return 0; if (v >= q[100]) return 100;
    for (let i = 1; i <= 100; i++) if (v <= q[i]) return q[i] === q[i - 1] ? i - .5 : i - 1 + (v - q[i - 1]) / (q[i] - q[i - 1]); return 100; }
  const win = G => `${G.from.slice(0, 4)}–${G.to.slice(0, 4)}, n=${G.n.toLocaleString('en-US')}`;
  const TEN_CM = { '1m': '1-month', '2m': '2-month', '3m': '3-month', '6m': '6-month', '12m': '12-month' };
  // ---------- strategy ----------
  const PRE = {
    'Long call': (i, w) => [['C', 1, i]],
    'Long put': (i, w) => [['P', 1, i]],
    'Call spread (buy lower, sell higher call)': (i, w) => [['C', 1, i], ['C', -1, i + w]],
    'Put spread (buy higher, sell lower put)': (i, w) => [['P', 1, i], ['P', -1, i - w]],
    'Risk reversal (buy call, sell put)': (i, w) => [['C', 1, i + w], ['P', -1, i - w]],
    'Collar on long futures (buy put, sell call)': (i, w) => [['F', 1, i], ['P', 1, i - w], ['C', -1, i + w]],
    'Straddle (buy call and put, same strike)': (i, w) => [['C', 1, i], ['P', 1, i]],
    'Strangle (buy out-of-the-money call and put)': (i, w) => [['C', 1, i + w], ['P', 1, i - w]],
    'Call butterfly (buy 1, sell 2, buy 1)': (i, w) => [['C', 1, i - w], ['C', -2, i], ['C', 1, i + w]],
    'Calendar (sell near call, buy far call, same strike)': 'cal',
    'Custom (add legs below)': (i, w) => [],
  };
  function atmIdx(m) { const F = baseF(m), K = strikes(m); let b = 0; K.forEach((k, j) => { if (Math.abs(k - F) < Math.abs(K[b] - F)) b = j; }); return b; }
  function buildPreset() {
    const m = mo(S.month), K = strikes(m), i0 = atmIdx(m), w = Math.max(1, S.w), cl = j => K[Math.max(0, Math.min(K.length - 1, j))];
    const p = PRE[S.strat];
    if (p === 'cal') {
      const ms = M().months, j = ms.findIndex(x => x.code === S.month), far = ms[j + 1];
      if (!far) { S.legs = []; S.msg = `No later option month listed after ${m.label} for a calendar.`; return; }
      const k = cl(i0), Kf = strikes(far).reduce((a, b) => Math.abs(b - k) < Math.abs(a - k) ? b : a);
      S.legs = [{ m: m.code, t: 'C', K: k, q: -S.lots }, { m: far.code, t: 'C', K: Kf, q: S.lots }];
    } else S.legs = p(i0, w).map(([t, q, j]) => ({ m: m.code, t, K: t === 'F' ? null : cl(j), q: q * S.lots }));
    S.msg = '';
  }
  // per-leg state at entry (today, latest futures, settlement IV at the strike)
  function legInfo(L) {
    const m = mo(L.m), F0 = baseF(m), d = dte(m), T = d / 365, r = D.rate / 100;
    if (L.t === 'F') return { m, F0, d, T, iv: null, dc: .5, o: b76('F', F0, F0, T, 0, r) };
    const iv = chainIV(m, L.K, L.t), o = b76(L.t, F0, L.K, T, iv / 100, r);
    return { m, F0, d, T, iv, dc: callDelta(F0, L.K, T, iv / 100), o, st: settle(m, L.K, L.t) };
  }
  const primary = () => { const ls = S.legs.map(L => mo(L.m)); return ls.length ? ls.reduce((a, b) => dte(b) < dte(a) ? b : a) : mo(S.month); };
  const horizon = () => dte(primary());
  // value of the whole position (price units, sum of q × leg value) at primary-month price P after `days`, with vol shifts
  function value(P, days, ivs, sks, I) {
    const pm = primary(), mv = P - baseF(pm), r = D.rate / 100;
    let v = 0, g = { delta: 0, gamma: 0, theta: 0, vega: 0 };
    S.legs.forEach((L, k) => {
      const x = I[k], F = Math.max(x.F0 + mv, x.F0 * 1e-4);   // every month moves by the same amount: spreads held
      if (L.t === 'F') { v += L.q * (F - x.F0); g.delta += L.q; return; }
      const T = Math.max(x.d - days, 0) / 365, vol = Math.max(x.iv + ivs + 2 * sks * (.5 - x.dc), 1) / 100;
      const o = b76(L.t, F, L.K, T, vol, r);
      v += L.q * (o.px - x.o.px); for (const kk in g) g[kk] += L.q * o[kk];
    });
    return { v, ...g };
  }
  // ---------- desk view defaults ----------
  function techRange(Fp, pm) {
    const mk = M(), dk = mk.desk || {}, fut = mk.futures || {}, L = dk.levels || {}, ref = dk.price_contract && fut[dk.price_contract] ? fut[dk.price_contract].last : Fp, sp = Fp - ref;
    let lo = L.support && L.support.length ? Math.min(...L.support) : null, hi = L.resistance && L.resistance.length ? Math.max(...L.resistance) : null, nl = 'outer support', nh = 'outer resistance';
    if (lo == null || lo >= ref) { lo = L.lo52 ?? ref * .9; nl = '52-week low (price is below the support levels)'; }
    if (hi == null || hi <= ref) { hi = L.hi52 ?? ref * 1.1; nh = '52-week high (price is above the resistance levels)'; }
    return { lo: lo + sp, hi: hi + sp, nl, nh, sp };
  }
  function modelOpts() { return [...(M().models || []).map(x => [x.id, x.label]), ['tech', 'Technical key levels (centre = current price)']]; }
  function deskDefaults() {
    const mk = M(), pm = primary(), Fp = baseF(pm), fut = mk.futures || {}, ms = mk.models || [], mon = pm.und.slice(0, 3).toUpperCase();
    const findFut = m3 => { const k = Object.keys(fut).find(l => l.startsWith(m3) && fut[l].last != null); return k ? [k, fut[k].last] : null; };
    if (!S.model || !modelOpts().some(o => o[0] === S.model)) S.model = (ms.find(x => (x.for || []).includes(mon)) || ms[0] || { id: 'tech' }).id;
    const T = techRange(Fp, pm), x = ms.find(z => z.id === S.model);
    if (x) {
      const ref = findFut(x.ref) || [pm.und, Fp], sp = Fp - ref[1], mv = Math.abs(sp) > 1e-9 ? `; moved to ${pm.und} by today's ${ref[0]} spread (${sgn(sp, dp())})` : '';
      const c = x.c != null ? x.c + sp : Fp, lo = x.lo != null ? x.lo + sp : T.lo, hi = x.hi != null ? x.hi + sp : T.hi;
      return { c, lo, hi, src: `${x.label} — ${x.src}${x.c == null ? '; centre = current futures' : ''}${x.hi == null ? `; high = technical ${T.nh}` : ''}${mv}` };
    }
    return { c: Fp, lo: T.lo, hi: T.hi, src: `Technical key levels — centre = current ${pm.und} futures, low = ${T.nl}, high = ${T.nh}${Math.abs(T.sp) > 1e-9 ? `, moved to ${pm.und} by today's spread` : ''}. ${ms.length ? '' : `No price model publishes a range for ${NM[sym]}. `}Key levels are a near-term band: widen them for a longer view` };
  }
  function volRange() {
    const pm = primary(), atm = pm.now && pm.now.atm, k = tenorKey(pm.dte), pool = k ? M().pools[k] : null, vm = M().vol_model, G = k ? LS(`atm_${k}`) : null;
    if (atm == null) return null;
    if (vm && vm.lo != null) return { atm, lo: vm.lo, hi: vm.hi, src: `${vm.src}; applied to ${pm.label} at-the-money vol` };
    if (G) return { atm, lo: G.q[25], hi: G.q[75], src: `25th–75th percentile of constant ${TEN_CM[k]} at-the-money vol, ${win(G)}` };
    if (pool && pool['50'].length >= MINN) return { atm, lo: quant(pool['50'], .25), hi: quant(pool['50'], .75), src: `25th–75th percentile of at-the-money implied vol for options ${TEN_LBL[k]} from expiry, ICE settlements ${nice(pool.from)}–${nice(pool.to)} (${pool['50'].length} readings)` };
    return { atm, lo: atm * .85, hi: atm * 1.15, src: `history too short to rank, so ±15% of today's at-the-money vol` };
  }
  // ---------- rendering ----------
  function newMarket(s) {
    sym = s; const ms = M().months;
    const def = ms.find(m => m.dte >= 30 && m.now && m.now.atm) || ms[0];
    S = { month: def.code, strat: 'Call spread (buy lower, sell higher call)', w: sym === 'CT' ? 4 : 4, lots: 1, legs: [], days: 0, ivs: 0, sks: 0, P: null, desk: null, msg: '', model: null };
    buildPreset(); resetView();
  }
  function resetView() { S.P = baseF(primary()); S.days = Math.min(S.days, horizon()); S.desk = deskDefaults(); }
  function render() {
    if (!node) return;
    if (!D || !D.markets || !Object.keys(D.markets).length) { node.innerHTML = '<div class="card" style="margin-top:12px"><h2>Trade idea analysis</h2><p class="note">Option data not built yet.</p></div>'; return; }
    const mk = M(), m = mo(S.month), syms = Object.keys(D.markets);
    node.innerHTML = `<div class="card tia" style="margin-top:12px">
      <h2>Trade idea analysis <span class="note">${mk.name} options · ICE settlement ${nice(mk.asof)} · futures to ${nice((m.fut || {}).date || mk.asof)}</span></h2>
      ${optStale(mk.asof) ? `<p class="note" style="border-left:4px solid #c0392b;padding-left:8px"><b>Old vols:</b> settlements are from ${mk.asof} (${bdAge(mk.asof)} business days). Use this for structure only and type in a live implied vol before sizing.</p>` : ''}<p class="note">Build a trade, see where each option's implied vol sits against ICE settlement history for options with a similar time to expiry and delta, check the skew, and test the trade against the desk's price view. Premiums are re-priced with Black-76 at the latest futures price, holding each strike's settlement implied vol. 1 lot = ${SIZE[sym]}; prices in ${mk.unit}.</p>
      <div class="mk-bar">${syms.map(k => `<button data-tm="${k}" class="${k === sym ? 'on' : ''}">${D.markets[k].name}</button>`).join('')}</div>
      <div class="op-in" style="margin-top:8px">
        <label>Option month<select id="tiMo">${mk.months.map(x => `<option value="${x.code}" ${x.code === S.month ? 'selected' : ''}>${x.label}${x.und !== x.label ? ' (on ' + x.und + ')' : ''} · ${dte(x)} days</option>`).join('')}</select></label>
        <label>Strategy<select id="tiSt">${Object.keys(PRE).map(k => `<option ${k === S.strat ? 'selected' : ''}>${k}</option>`).join('')}</select></label>
        <label>Width (listed strikes)<input id="tiW" type="number" min="1" step="1" value="${S.w}"></label>
        <label>Lots<input id="tiL" type="number" min="1" step="1" value="${S.lots}"></label></div>
      ${sym === 'CT' ? '<p class="note">Cotton: old-crop Mar, May and Jul options only (no October, no serial months).</p>' : ''}
      ${S.msg ? `<p class="note dn">${esc(S.msg)}</p>` : ''}
      <div class="tbl"><table id="tiLegs"></table></div>
      <div class="mk-bar" style="margin-top:4px"><button id="tiAddC">+ call</button><button id="tiAddP">+ put</button><button id="tiAddF">+ futures</button></div>
      <div id="tiSum"></div>
      <h3>Skew: ${esc(m.label)} options against history</h3><div id="tiSkew"></div>
      <h3>Payoff</h3>
      <div class="op-in">
        <label>${esc(primary().und)} futures <b id="tiPl"></b><input id="tiP" type="range"></label>
        <label>Implied vol shift <b id="tiVl"></b><input id="tiV" type="range" min="-15" max="15" step="0.5" value="${S.ivs}"></label>
        <label>Skew shift (25Δ risk reversal) <b id="tiKl"></b><input id="tiK" type="range" min="-10" max="10" step="0.5" value="${S.sks}"></label>
        <label>Days forward <b id="tiDl"></b><input id="tiD" type="range" min="0" max="${Math.max(1, horizon())}" step="1" value="${S.days}"></label></div>
      <div class="mk-bar" style="margin-top:4px"><button id="tiReset">Reset sliders</button></div>
      <div style="position:relative;height:320px;margin-top:6px"><canvas id="tiChart"></canvas></div>
      <div id="tiRead"></div>
      <h3>Scenarios against the desk view</h3>
      <div class="op-in">
        <label>Price range from<select id="tiMdl">${modelOpts().map(([v, l]) => `<option value="${v}" ${v === S.model ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></label>
        <label>Desk low<input id="tiDlo" type="number" step="any" value="${+S.desk.lo.toFixed(dp())}"></label>
        <label>Desk centre (fair value)<input id="tiDc" type="number" step="any" value="${+S.desk.c.toFixed(dp())}"></label>
        <label>Desk high<input id="tiDhi" type="number" step="any" value="${+S.desk.hi.toFixed(dp())}"></label></div>
      <p class="note" id="tiDsrc"></p>
      <div id="tiScen"></div>
      <p class="note">${esc(D.note)} History for ${mk.name}: ${mk.long ? `long daily vol and skew history ${mk.long.start.slice(0, 4)}–${mk.long.end.slice(0, 4)} at constant maturities (at-the-money, 110%/90% skew, 1-month 25Δ), continued with ICE settlements after ${nice(mk.long.end)}; ` : ''}ICE settlements ${nice(mk.hist_from)}–${nice(mk.asof)} (${mk.hist_sessions} sessions) for deltas and maturities the long history does not cover. Only percentiles and highs/lows are published, not the history itself. Marketing year ${mk.my_name}. Greeks and P&amp;L are per position (lots × contract size); commissions and the early-exercise value of American options are ignored. Research use only.</p>
    </div>`;
    wire(); legsTable(); summary(); skew(); sliders(); draw(); scen();
  }
  function wire() {
    const q = s => node.querySelector(s);
    node.querySelectorAll('[data-tm]').forEach(b => b.onclick = () => { newMarket(b.dataset.tm); render(); });
    q('#tiMo').onchange = e => { S.month = e.target.value; S.model = null; buildPreset(); resetView(); render(); };
    q('#tiSt').onchange = e => { S.strat = e.target.value; buildPreset(); resetView(); render(); };
    q('#tiW').onchange = e => { S.w = Math.max(1, +e.target.value || 1); buildPreset(); resetView(); render(); };
    q('#tiL').onchange = e => { S.lots = Math.max(1, +e.target.value || 1); buildPreset(); resetView(); render(); };
    const add = t => { const m = mo(S.month); S.legs.push({ m: m.code, t, K: t === 'F' ? null : strikes(m)[atmIdx(m)], q: 1 }); resetView(); render(); };
    q('#tiAddC').onclick = () => add('C'); q('#tiAddP').onclick = () => add('P'); q('#tiAddF').onclick = () => add('F');
    q('#tiReset').onclick = () => { S.ivs = 0; S.sks = 0; S.days = 0; S.P = baseF(primary()); render(); };
    const dk = () => { const lo = +q('#tiDlo').value, c = +q('#tiDc').value, hi = +q('#tiDhi').value; if (lo > 0 && hi > lo && c > 0) { S.desk = { ...S.desk, lo, c, hi, edited: true }; draw(); scen(); } };
    ['#tiDlo', '#tiDc', '#tiDhi'].forEach(id => q(id).onchange = dk);
    q('#tiMdl').onchange = e => { S.model = e.target.value; S.desk = deskDefaults(); render(); };
  }
  function legsTable() {
    const tb = node.querySelector('#tiLegs'), mk = M(), I = S.legs.map(legInfo);
    if (!S.legs.length) { tb.innerHTML = '<tr><td class="l note">No legs yet: pick a strategy or add legs.</td></tr>'; return; }
    tb.innerHTML = `<tr><th class="l">Month</th><th class="l">Buy / sell</th><th class="l">Type</th><th>Strike</th><th>Lots</th><th>Settle IV %</th><th class="l">IV vs history</th><th>Premium (${mk.unit})</th><th>Premium $</th><th>Delta (lots)</th><th>Gamma</th><th>Theta $/day</th><th>Vega $/vol pt</th><th></th></tr>` +
      S.legs.map((L, k) => {
        const x = I[k], m = x.m, buy = L.q > 0, a = Math.abs(L.q);
        let hist = '–';
        if (L.t !== 'F') {
          const tk = tenorKey(x.d), dl = [10, 25, 50, 75, 90].reduce((b, c) => Math.abs(c / 100 - x.dc) < Math.abs(b / 100 - x.dc) ? c : b), P = tk ? mk.pools[tk] : null, arr = P ? P[String(dl)] : null;
          const lk = !tk ? null : dl === 50 ? `atm_${tk}` : tk === '1m' && dl === 25 ? 'c25_1m' : tk === '1m' && dl === 75 ? 'p25_1m' : null, G = lk ? LS(lk) : null;
          hist = x.d < D.min_iv_dte ? `<span class="note">under ${D.min_iv_dte} days: not ranked</span>`
            : G ? `<b>${ord(pctGrid(G.q, x.iv))}</b> percentile<div class="note">${TEN_LBL[tk]} to expiry, ${DEL_LBL[dl]} · ${win(G)} (constant ${TEN_CM[tk]})</div>`
            : !arr || arr.length < MINN ? `<span class="note">history too short (${arr ? arr.length : 0} readings)</span>`
            : `<b>${ord(pctOf(arr, x.iv))}</b> percentile<div class="note">${TEN_LBL[tk]} to expiry, ${DEL_LBL[dl]} · ICE settlements ${nice(P.from)}–${nice(P.to)}, n=${arr.length} (no long history for this delta and tenor)</div>`;
        }
        const sel = (k2, opts, v) => `<select data-k="${k2}" data-i="${k}">${opts.map(([val, lb]) => `<option value="${val}" ${String(val) === String(v) ? 'selected' : ''}>${lb}</option>`).join('')}</select>`;
        return `<tr><td class="l">${sel('m', mk.months.map(z => [z.code, z.label]), L.m)}</td><td class="l">${sel('side', [['b', 'Buy'], ['s', 'Sell']], buy ? 'b' : 's')}</td>
          <td class="l">${sel('t', [['C', 'Call'], ['P', 'Put'], ['F', 'Futures']], L.t)}</td>
          <td>${L.t === 'F' ? `<span class="note">at ${px(x.F0)}</span>` : sel('K', strikes(m).map(s => [s, f(s, s % 1 ? (dp() || 2) : 0)]), L.K)}</td>
          <td><input data-k="q" data-i="${k}" type="number" min="1" step="1" value="${a}" style="width:56px"></td>
          <td>${L.t === 'F' ? '–' : f(x.iv, 1)}</td><td class="l" style="white-space:normal;min-width:190px;max-width:260px">${hist}</td>
          <td>${L.t === 'F' ? '–' : f(x.o.px, dp() + (sym === 'CC' ? 0 : 1)) + (x.st != null ? `<div class="note">settle ${f(x.st, dp() + (sym === 'CC' ? 0 : 1))}</div>` : '')}</td>
          <td class="${buy ? 'dn' : 'up'}">${L.t === 'F' ? '–' : (buy ? 'pay ' : 'get ') + usd(Math.abs(L.q * x.o.px * mk.mult))}</td>
          <td>${f(L.q * x.o.delta, 2)}</td><td>${f(L.q * x.o.gamma, 4)}</td><td>${usd(L.q * x.o.theta * mk.mult)}</td><td>${usd(L.q * x.o.vega * mk.mult)}</td>
          <td><button class="op-x" data-x="${k}" title="remove leg">✕</button></td></tr>`;
      }).join('');
    tb.querySelectorAll('select,input').forEach(el => el.onchange = e => {
      const L = S.legs[+el.dataset.i], k = el.dataset.k, v = e.target.value;
      if (k === 'side') L.q = (v === 'b' ? 1 : -1) * Math.abs(L.q);
      else if (k === 'q') L.q = Math.sign(L.q || 1) * Math.max(1, Math.round(+v || 1));
      else if (k === 't') { L.t = v; if (v !== 'F' && L.K == null) L.K = strikes(mo(L.m))[atmIdx(mo(L.m))]; if (v === 'F') L.K = null; }
      else if (k === 'K') L.K = +v;
      else if (k === 'm') { L.m = v; if (L.t !== 'F') { const ks = strikes(mo(v)); L.K = ks.reduce((a, b) => Math.abs(b - L.K) < Math.abs(a - L.K) ? b : a); } }
      S.strat = 'Custom (add legs below)'; resetView(); render();
    });
    tb.querySelectorAll('[data-x]').forEach(b => b.onclick = () => { S.legs.splice(+b.dataset.x, 1); S.strat = 'Custom (add legs below)'; resetView(); render(); });
  }
  // expiry profile on a wide grid: max gain/loss, breakevens
  function expiryProfile(I) {
    const pm = primary(), F = baseF(pm), H = horizon(), xs = [];
    for (let i = 0; i <= 800; i++) xs.push(F * (0.001 + 3.999 * i / 800));
    S.legs.forEach((L, k) => { if (L.t !== 'F') xs.push(L.K + F - I[k].F0); }); xs.sort((a, b) => a - b);
    const ys = xs.map(x => value(x, H, S.ivs, S.sks, I).v * M().mult);
    const be = []; for (let i = 1; i < xs.length; i++) if ((ys[i] > 0) !== (ys[i - 1] > 0) && Math.abs(ys[i] - ys[i - 1]) > 1e-9) be.push(xs[i - 1] + (xs[i] - xs[i - 1]) * (0 - ys[i - 1]) / (ys[i] - ys[i - 1]));
    const n = xs.length, slope = (ys[n - 1] - ys[n - 2]) / (xs[n - 1] - xs[n - 2]), tol = 0.1 * M().mult;   // below 0.1 lot of futures exposure = bounded (discounting only)
    const atm = ((pm.now && pm.now.atm) || 25) / 100, sd = atm * Math.sqrt(Math.max(H, 10) / 365), bl = F * Math.exp(-4 * sd), bh = F * Math.exp(4 * sd);
    const yin = ys.filter((y, i) => xs[i] <= F * Math.exp(5 * sd));   // max/min within 5 standard deviations (far tails only add discounting noise)
    return { be: be.filter(b => b > bl && b < bh), maxG: slope > tol ? null : Math.max(...yin), maxL: slope < -tol ? null : Math.min(...yin) };
  }
  function summary() {
    const el = node.querySelector('#tiSum'), mk = M(); if (!S.legs.length) { el.innerHTML = ''; return; }
    const I = S.legs.map(legInfo), prem = S.legs.reduce((a, L, k) => a + (L.t === 'F' ? 0 : L.q * I[k].o.px), 0);
    const g = value(baseF(primary()), 0, 0, 0, I), E = expiryProfile(I), pm = primary();
    const cal = new Set(S.legs.map(L => L.m)).size > 1;
    el.innerHTML = `<div class="grid g2" style="margin-top:6px"><div class="tbl"><table>
      <tr><td class="l">Net premium</td><td><b>${prem >= 0 ? 'pay' : 'receive'} ${f(Math.abs(prem), dp() + (sym === 'CC' ? 0 : 1))} ${mk.unit} = ${usd(Math.abs(prem) * mk.mult)}</b></td></tr>
      <tr><td class="l">Max gain at ${cal ? 'first expiry' : 'expiry'} (${nice(pm.expiry)})</td><td class="up">${E.maxG == null ? 'unlimited' : usd(E.maxG)}</td></tr>
      <tr><td class="l">Max loss at ${cal ? 'first expiry' : 'expiry'}</td><td class="dn">${E.maxL == null ? 'unlimited' : usd(E.maxL)}</td></tr>
      <tr><td class="l">Breakeven${E.be.length > 1 ? 's' : ''} at ${cal ? 'first expiry' : 'expiry'} (${esc(pm.und)})</td><td>${E.be.map(px).join(' · ') || '–'}</td></tr></table></div>
      <div class="tbl"><table><tr><th class="l">Position Greeks (today)</th><th>Value</th><th>$</th></tr>
      <tr><td class="l">Delta (futures-equivalent lots)</td><td>${f(g.delta, 2)}</td><td>${usd(g.delta * mk.mult)} per 1 ${mk.unit.split('/')[0]}</td></tr>
      <tr><td class="l">Gamma (delta change per 1 ${mk.unit.split('/')[0]})</td><td>${f(g.gamma, 4)}</td><td></td></tr>
      <tr><td class="l">Theta (per calendar day)</td><td></td><td>${usd(g.theta * mk.mult)}</td></tr>
      <tr><td class="l">Vega (per 1 vol point)</td><td></td><td>${usd(g.vega * mk.mult)}</td></tr></table></div></div>
      ${cal ? '<p class="note">Legs in different months: the underlying slider moves every month by the same amount (spreads between months held); "expiry" means the first expiry, with later legs valued at their remaining time and vol.</p>' : ''}`;
  }
  function skew() {
    const el = node.querySelector('#tiSkew'), mk = M(), m = mo(S.month), now = m.now;
    if (!now) { el.innerHTML = '<p class="note">No settlement-implied smile for this month on the last session.</p>'; return; }
    const tk = tenorKey(m.dte), P = tk ? mk.pools[tk] : null;
    const rows = [
      { k: 'atm', lb: 'At-the-money implied vol', lng: tk && `atm_${tk}`, pool: '50' },
      { k: 'sk', lb: 'Skew: 110% call vol − 90% put vol', lng: tk && `sk_${tk}`, pool: 'sk' },
      { k: 'rr25', lb: '25Δ risk reversal (call vol − put vol)', lng: tk === '1m' ? 'rr25_1m' : null, pool: 'rr25' },
      { k: 'c10w', lb: '10Δ call wing (vs ATM)', pool: 'c10w' }, { k: 'p10w', lb: '10Δ put wing (vs ATM)', pool: 'p10w' }];
    const fv = (k, v) => k === 'atm' ? f(v, 1) : sgn(v);
    const pk = (o, k, w) => o ? `${fv(k, o[w])} <span class="note">${nice(o[w + '_date'])}</span>` : '–';
    const row = (lb, k, v, G, arr, peaks, basis) => {
      const p = G ? pctGrid(G.q, v) : arr && arr.length >= MINN ? pctOf(arr, v) : null;
      const h = p == null ? `<span class="note">history too short (${arr ? arr.length : 0})</span>` : `<b>${ord(p)}</b> pct <span class="note">${G ? win(G) : 'ICE ' + (P ? P.from.slice(0, 4) : '') + ', n=' + arr.length}</span>`;
      return `<tr><td class="l">${lb}</td><td><b>${fv(k, v)}</b></td><td class="l">${h}</td><td>${pk(peaks.my, k, 'hi')}</td><td>${pk(peaks.my, k, 'lo')}</td><td>${pk(peaks.cy, k, 'hi')}</td><td>${pk(peaks.cy, k, 'lo')}</td><td class="l note">${basis}</td></tr>`;
    };
    let body = rows.map(R => { const G = R.lng ? LS(R.lng) : null;
      return row(R.lb, R.k, now[R.k], G, P ? P[R.pool] : null, G ? { my: G.my, cy: G.cy } : (m.peaks[R.k] || {}), G ? `constant ${TEN_CM[tk]}, long history` : `${esc(m.label)} settlements (ICE)`); }).join('');
    const R1 = LS('rr25_1m');
    if (tk !== '1m' && R1 && R1.now != null) body += row(`1-month 25Δ risk reversal <span class="note">(${nice(R1.now_date)})</span>`, 'rr25', R1.now, R1, null, { my: R1.my, cy: R1.cy }, 'constant 1-month, long history');
    const L = mk.long;
    el.innerHTML = `<div class="tbl"><table><tr><th class="l">${esc(m.label)} (${m.dte} days at settlement)</th><th>Now</th><th class="l">vs history</th><th>Marketing-year high</th><th>Marketing-year low</th><th>${mk.cy_start.slice(0, 4)} high</th><th>${mk.cy_start.slice(0, 4)} low</th><th class="l">Highs / lows from</th></tr>${body}</table></div>
      <p class="note">${L ? `Long history: daily implied vol and skew at constant maturities from ${L.start.slice(0, 4)} to ${nice(L.end)}, continued with ICE settlements to ${nice(mk.asof)}; percentiles rank today's ${esc(m.label)} reading against the maturity closest to its ${m.dte} days.` : ''} The 10Δ wings and longer-dated risk reversals have no long history, so they rank against ICE settlements only (${P ? nice(P.from) + '–' + nice(P.to) + ', ' + P.n_dates + ' sessions' : 'none'}). Marketing year ${mk.my_name}, from ${nice(mk.my_start)}. Positive risk reversal or skew = calls dearer than puts.</p>`;
  }
  const o1 = m => { const s = m.series; return s && s.length ? ` (${nice(s[0][0])})` : ''; };
  function sliders() {
    const q = s => node.querySelector(s), F = baseF(primary()), H = horizon(), P = q('#tiP');
    P.min = +(F * .6).toFixed(dp()); P.max = +(F * 1.4).toFixed(dp()); P.step = sym === 'CC' ? 10 : sym === 'KC' ? .5 : .05; P.value = S.P;
    const lab = () => { q('#tiPl').textContent = px(S.P) + ' (' + sgn((S.P / F - 1) * 100, 1) + '%)'; q('#tiVl').textContent = sgn(S.ivs) + ' pts'; q('#tiKl').textContent = sgn(S.sks) + ' pts';
      q('#tiDl').textContent = S.days + ' → ' + nice(addDays(S.days)) + (S.days >= H ? ' (expiry)' : ''); };
    lab();
    P.oninput = e => { S.P = +e.target.value; lab(); draw(); };
    q('#tiV').oninput = e => { S.ivs = +e.target.value; lab(); draw(); };
    q('#tiK').oninput = e => { S.sks = +e.target.value; lab(); draw(); };
    q('#tiD').oninput = e => { S.days = +e.target.value; lab(); draw(); };
  }
  function draw() {
    const cv = node.querySelector('#tiChart'); if (!cv || !window.Chart) return;
    const mk = M(), I = S.legs.map(legInfo), pm = primary(), F = baseF(pm), H = horizon();
    if (!S.legs.length) { if (chart) { chart.destroy(); chart = null; } node.querySelector('#tiRead').innerHTML = ''; return; }
    const atm = (pm.now && pm.now.atm) || 25, sd = Math.max(atm / 100 * Math.sqrt(Math.max(H, 10) / 365), .06);
    let lo = F * Math.exp(-3 * sd), hi = F * Math.exp(3 * sd);
    lo = Math.min(lo, S.desk.lo * .97, S.P * .97); hi = Math.max(hi, S.desk.hi * 1.03, S.P * 1.03);
    const xs = []; for (let i = 0; i <= 160; i++) xs.push(lo + (hi - lo) * i / 160);
    const c = x => x * mk.mult;
    const now = xs.map(x => ({ x, y: c(value(x, 0, 0, 0, I).v) })), at = xs.map(x => ({ x, y: c(value(x, S.days, S.ivs, S.sks, I).v) })), ex = xs.map(x => ({ x, y: c(value(x, H, S.ivs, S.sks, I).v) }));
    const all = [...now, ...at, ...ex].map(p => p.y), ymin = Math.min(...all), ymax = Math.max(...all);
    const vline = (x, lb, col, dash) => ({ label: lb, data: [{ x, y: ymin }, { x, y: ymax }], borderColor: col, backgroundColor: col, borderWidth: 1, borderDash: dash || [], pointRadius: 0 });
    const ds = [
      { label: 'today', data: now, borderColor: '#8a8984', backgroundColor: '#8a8984', borderWidth: 1.5, pointRadius: 0 },
      { label: `on ${nice(addDays(S.days))}${S.ivs || S.sks ? ' (vol ' + sgn(S.ivs) + ', skew ' + sgn(S.sks) + ')' : ''}`, data: at, borderColor: '#c48a1c', backgroundColor: '#c48a1c', borderWidth: 2, borderDash: [5, 3], pointRadius: 0 },
      { label: `at expiry ${nice(pm.expiry)}`, data: ex, borderColor: '#2f6db3', backgroundColor: '#2f6db3', borderWidth: 2, pointRadius: 0 },
      vline(S.P, 'chosen futures', '#1a1a1a'), vline(S.desk.c, 'desk centre', '#2f6b3a', [2, 3]), vline(S.desk.lo, 'desk low / high', '#7fae8a', [2, 3]), { ...vline(S.desk.hi, 'desk high', '#7fae8a', [2, 3]), hidden: false }];
    const cfg = { type: 'line', data: { datasets: ds }, options: { animation: false, responsive: true, maintainAspectRatio: false, interaction: { mode: 'nearest', axis: 'x', intersect: false },
      scales: { x: { type: 'linear', min: lo, max: hi, title: { display: true, text: `${pm.und} futures (${mk.unit})` } }, y: { title: { display: true, text: 'P&L ($)' } } },
      plugins: { legend: { position: 'bottom', labels: { boxWidth: 12, filter: it => it.text !== 'desk high' } },
        tooltip: { filter: it => it.datasetIndex < 3, callbacks: { title: it => it.length ? px(it[0].parsed.x) : '', label: it => `${it.dataset.label}: ${usd(it.parsed.y)}` } } } } };
    if (chart && chart.canvas === cv) { chart.data = cfg.data; chart.options = cfg.options; chart.update('none'); } else { if (chart) chart.destroy(); chart = new Chart(cv, cfg); }
    const p0 = value(S.P, 0, 0, 0, I).v, p1 = value(S.P, S.days, S.ivs, S.sks, I).v, p2 = value(S.P, H, S.ivs, S.sks, I).v, g1 = value(S.P, S.days, S.ivs, S.sks, I);
    node.querySelector('#tiRead').innerHTML = `<p>At ${esc(pm.und)} <b>${px(S.P)}</b>: P&amp;L today <b class="${cls(p0)}">${usd(c(p0))}</b> · on ${nice(addDays(S.days))} <b class="${cls(p1)}">${usd(c(p1))}</b> · at expiry <b class="${cls(p2)}">${usd(c(p2))}</b>. Position then: delta ${f(g1.delta, 2)} lots, theta ${usd(g1.theta * mk.mult)}/day, vega ${usd(g1.vega * mk.mult)}/vol pt.</p>
      <p class="note">Grey: value today. Orange: value on the chosen date with the vol and skew shifts. Blue: at expiry. Green dotted lines: desk low, centre and high. Skew shift tilts each leg's vol by its delta: +1 adds ½ pt to 25Δ calls and takes ½ pt from 25Δ puts.</p>`;
  }
  function scen() {
    const el = node.querySelector('#tiScen'), src = node.querySelector('#tiDsrc'), mk = M(); if (!S.legs.length) { el.innerHTML = ''; src.textContent = ''; return; }
    const I = S.legs.map(legInfo), pm = primary(), F = baseF(pm), H = horizon(), VR = volRange(), c = x => x * mk.mult;
    src.textContent = (S.desk.edited ? 'Edited by you. Default was: ' : 'Default: ') + S.desk.src + '.';
    const times = []; [[30, 'In 1 month'], [60, 'In 2 months'], [91, 'In 3 months']].forEach(([d, l]) => { if (d < H - 3) times.push([d, l]); });
    if (H - 30 > 3 && !times.some(t => Math.abs(t[0] - (H - 30)) < 6)) times.push([H - 30, '1 month before expiry']);
    times.sort((a, b) => a[0] - b[0]); times.push([H, 'At expiry']);
    const prices = [['Desk low', S.desk.lo], ['Current', F], ['Desk centre', S.desk.c], ['Desk high', S.desk.hi]].sort((a, b) => a[1] - b[1]);
    const sl = VR ? VR.lo - VR.atm : 0, sh = VR ? VR.hi - VR.atm : 0, multiMo = new Set(S.legs.map(L => L.m)).size > 1;
    const cell = (P, d) => { const v = c(value(P, d, 0, 0, I).v); const showVol = VR && (d < H || multiMo);
      return `<td><b class="${cls(v)}">${usd(v)}</b>${showVol ? `<div class="note">vol low ${usd(c(value(P, d, sl, 0, I).v))}<br>vol high ${usd(c(value(P, d, sh, 0, I).v))}</div>` : ''}</td>`; };
    // probability-weighted payoff at expiry: lognormal with median at the desk centre, desk low/high = ±1 standard deviation
    const prem = S.legs.reduce((a, L, k) => a + (L.t === 'F' ? 0 : L.q * I[k].o.px), 0);
    const sig = (Math.log(S.desk.hi) - Math.log(S.desk.lo)) / 2, mu = Math.log(S.desk.c);
    let E = 0, W = 0, pp = 0, Em = 0, Wm = 0;
    const atm = ((pm.now && pm.now.atm) || 25) / 100, sm = atm * Math.sqrt(Math.max(H, 1) / 365), mum = Math.log(F) - sm * sm / 2;
    for (let i = -400; i <= 400; i++) { const z = i / 100, w = npdf(z);
      const v = value(Math.exp(mu + sig * z), H, 0, 0, I).v; E += w * v; W += w; if (v > 0) pp += w;
      Em += w * value(Math.exp(mum + sm * z), H, 0, 0, I).v; Wm += w; }
    E /= W; pp = pp / W * 100; Em /= Wm;
    const payoff = E + prem;   // expected value of the position at expiry (before premium)
    el.innerHTML = `<div class="tbl"><table><tr><th class="l">${esc(pm.und)} price</th>${times.map(([d, l]) => `<th>${l}<div class="note">${nice(addDays(d))}</div></th>`).join('')}</tr>
      ${prices.map(([l, P]) => `<tr><td class="l">${l} <b>${px(P)}</b> <span class="note">${sgn((P / F - 1) * 100, 1)}%</span></td>${times.map(([d]) => cell(P, d)).join('')}</tr>`).join('')}</table></div>
      <p class="note">P&amp;L in $ for the whole position, vols held at today's settlement levels (bold). ${VR ? `Vol low / high: at-the-money vol ${f(VR.lo, 1)}% / ${f(VR.hi, 1)}% against ${f(VR.atm, 1)}% now, applied as a parallel shift to every leg — ${esc(VR.src)}.` : ''}</p>
      <div class="grid g2" style="margin-top:6px"><div class="tbl"><table>
        <tr><th class="l" colspan="2">Probability-weighted outcome at expiry (${nice(pm.expiry)})</th></tr>
        <tr><td class="l">Premium ${prem >= 0 ? 'paid' : 'received'}</td><td>${usd(Math.abs(c(prem)))}</td></tr>
        <tr><td class="l">Expected value at expiry on the desk view</td><td><b>${usd(c(payoff))}</b></td></tr>
        <tr><td class="l">Expected P&amp;L on the desk view</td><td><b class="${cls(E)}">${usd(c(E))}</b></td></tr>
        <tr><td class="l">Chance of a profit on the desk view</td><td>${f(pp, 0)}%</td></tr>
        <tr><td class="l">Expected P&amp;L if the market's own vol is right</td><td class="${cls(Em)}">${usd(c(Em))}</td></tr></table></div>
        <p class="note">How this is worked out: ${esc(pm.und)} futures at expiry are assumed to follow a lognormal distribution whose middle (median) is the desk centre ${px(S.desk.c)}, with the desk low ${px(S.desk.lo)} and high ${px(S.desk.hi)} one standard deviation either side (about a two-in-three chance of finishing inside the range; spread ${f(sig * 100, 1)}%). The trade's expiry value is averaged over that distribution. The last line repeats the sum with the distribution the option prices imply (centred on today's futures, at-the-money vol ${f(atm * 100, 1)}%), which comes out close to zero by construction (what is left reflects the skew: each leg is priced at its own strike's vol, the check uses one flat vol); the gap between the two lines is what the desk view adds over the market.</p></div>`;
  }
  // ---------- public ----------
  async function load() { if (!loading) loading = getJSON('data/options/trade_idea.json').then(x => { D = x; }).catch(() => { D = { markets: {} }; }); return loading; }
  function attach(slot, optSym) {
    if (!slot) return;
    if (!node) { node = document.createElement('div'); node.id = 'tradeIdea'; node.innerHTML = '<div class="card" style="margin-top:12px"><h2>Trade idea analysis</h2><p class="note">Loading…</p></div>'; }
    slot.replaceWith(node);
    const want = optSym && optSym !== synced ? optSym : null; synced = optSym || synced;
    load().then(() => {
      const ok = k => D && D.markets && D.markets[k];
      if (want && ok(want) && want !== sym) { newMarket(want); render(); }
      else if (!sym) { const k = ok(optSym) ? optSym : Object.keys(D.markets || {})[0]; if (k) newMarket(k); render(); }
      else if (chart) requestAnimationFrame(() => chart && chart.resize());
    });
  }
  return { attach, b76 };
})();
