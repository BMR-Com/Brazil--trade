// Sugar tab: public-data panels built by models/sugar_world.py into data/sugar/world.json.
// Brazil cane weather (rain vs normal, estimated harvest-stoppage days, ensemble forecast), Centre-South fortnight scorecard
// and season range, fuel policy; India (crush tracker, crop projection, balance and import need); Europe; expiry deliveries and agency revisions. Outputs only: the rules sit in the model.
const SugarWorld = (() => {
  let W = null;
  const load = () => W ? Promise.resolve(W) : getJSON('data/sugar/world.json').then(d => (W = d));
  const f0 = v => fmt(v, 0), f1 = v => fmt(v, 1), f2 = v => fmt(v, 2);
  const kpi = (lab, v, sub) => `<div class="kpi card" style="padding:10px"><div class="lbl">${lab}</div><div class="val" style="font-size:19px">${v}</div>${sub ? `<div class="sub">${sub}</div>` : ''}</div>`;
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const link = (src, url) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(src)}</a>` : esc(src);
  const pct = v => v == null ? '–' : sgn(v, 0, '%');
  const age = d => { if (!d) return ''; const n = Math.round((Date.now() - new Date(d + 'T12:00:00')) / 864e5); return n > 30 ? ` <span class="dn">(${n} days old)</span>` : ''; };
  const foot = () => `<p class="note">Built ${W.built} by the desk from public data. Manual-entry rows show their release date and link; anything older than a month is marked.</p>`;

  // ---------- Brazil cane weather, scorecard, range, fuel policy ----------
  function cane(el) {
    const C = W.cane_weather, R = W.range, K = W.scorecard, fc = C.forecast || {};
    const cs = C.rows.find(r => r.id === 'CS');
    const m = (fc.models || {}).ecmwf_ens || (fc.models || {}).gefs;
    const prev = fc.previous && fc.previous.cs && (fc.previous.cs.ecmwf_ens || fc.previous.cs.gefs);
    const fcTxt = m ? `${f0(m.rain_p50)} mm (normal ${f0(m.rain_normal)})` : (fc.fallback ? `${f0(fc.fallback.rain_p50)} mm (normal ${f0(fc.fallback.rain_normal)})` : '–');
    const fcSub = m ? `${m.from} to ${m.to}, ECMWF ENS median; ${f1(m.stop_p50)} stoppage days (normal ${f1(m.stop_normal)})${prev ? `; previous run ${f0(prev.rain_p50)} mm, ${f1(prev.stop_p50)} days` : ''}`
      : (fc.fallback ? `${fc.fallback.from} to ${fc.fallback.to}, ECMWF ENS median (desk ensemble summary); stoppage forecast pending` : '');
    const row = r => `<tr><td class="l">${r.id === 'CS' ? '<b>' + r.name + '</b>' : r.name}</td><td class="n">${r.id === 'CS' ? '' : f1(r.weight) + '%'}</td>
      <td class="n">${f0(r.rain_mtd.now)}</td><td class="n">${f0(r.rain_mtd.avg)}</td><td class="n">${f0(r.rain_mtd.ly)}</td><td class="n">${pct(r.rain_mtd.vs_avg_pct)}</td>
      <td class="n">${f0(r.stop_mtd.now)}</td><td class="n">${f1(r.stop_mtd.avg)}</td>
      <td class="n">${f0(r.rain_atd.now)}</td><td class="n">${f0(r.rain_atd.avg)}</td><td class="n">${pct(r.rain_atd.vs_avg_pct)}</td>
      <td class="n">${f0(r.stop_atd.now)}</td><td class="n">${f1(r.stop_atd.avg)}</td></tr>`;
    const fn = K.fortnight, cu = K.cumulative;
    const sc = (lab, o, d, pctChg = true) => `<tr><td class="l">${lab}</td><td class="n"><b>${fmt(o.now, d)}</b></td><td class="n">${fmt(o.ly, d)}</td><td class="n">${pctChg ? sgn(100 * (o.now / o.ly - 1), 1, '%') : sgn(o.now - o.ly, d)}</td><td class="n">${fmt(o.avg5, d)}</td><td class="n">${pctChg ? sgn(100 * (o.now / o.avg5 - 1), 1, '%') : sgn(o.now - o.avg5, d)}</td></tr>`;
    const cases = ['wet', 'base', 'dry'].map(k => [k, R.cases[k]]);
    const fp = W.fuel_policy || [], fs = W.fuel_sensitivity;
    el.innerHTML = `<div class="grid g4">
        ${kpi(`Rain this month, CS weighted (to ${C.asof})`, f0(cs.rain_mtd.now) + ' mm', `normal ${f0(cs.rain_mtd.avg)} mm (${pct(cs.rain_mtd.vs_avg_pct)}); last year ${f0(cs.rain_mtd.ly)} mm`)}
        ${kpi('Estimated stoppage days this month', f0(cs.stop_mtd.now), `normal ${f1(cs.stop_mtd.avg)}; last year ${f0(cs.stop_mtd.ly)}`)}
        ${kpi('Rain since 1 April', f0(cs.rain_atd.now) + ' mm', `normal ${f0(cs.rain_atd.avg)} mm (${pct(cs.rain_atd.vs_avg_pct)}); stoppage days ${f0(cs.stop_atd.now)} vs ${f1(cs.stop_atd.avg)}`)}
        ${kpi('Next 15 days rain', fcTxt, fcSub)}</div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>Rain and estimated harvest-stoppage days by state</h2><div class="tbl"><table>
          <tr><th class="l" rowspan="2">State</th><th rowspan="2">Weight</th><th colspan="4">This month, mm</th><th colspan="2">Stoppage days</th><th colspan="3">Since 1 April, mm</th><th colspan="2">Stoppage days</th></tr>
          <tr><th>2026</th><th>Normal</th><th>2025</th><th>vs normal</th><th>2026</th><th>Normal</th><th>2026</th><th>Normal</th><th>vs normal</th><th>2026</th><th>Normal</th></tr>
          ${C.rows.map(row).join('')}</table></div>
          <p class="note">ERA5 daily rain (Open-Meteo) at representative points: São Paulo north-east (Ribeirão Preto), west (Araçatuba) and centre (Piracicaba/Jaú), Goiás (Rio Verde), Triângulo Mineiro (Uberaba), Mato Grosso do Sul (Nova Alvorada do Sul), Paraná (Paranavaí). Normal = 2011–2025 average for the same dates. Weights: ${C.weights_from}. <b>Stoppage days are an estimate from rainfall</b>, not reported mill downtime. ${C.rule}</p></div>
        <div class="card"><h2>Cumulative rain this month, Centre-South weighted</h2><div style="position:relative;height:260px"><canvas id="swRain"></canvas></div>
          <p class="note">mm since the 1st. Forecast: ${fc.available ? `ensembles run ${fc.generated}` : 'per-member stoppage forecast pending the first ensemble fetch; rain from the desk\'s ensemble summary'}.</p></div></div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>Centre-South fortnight to ${K.end} (MAPA)</h2><div class="tbl"><table>
          <tr><th class="l"></th><th>This year</th><th>Last year</th><th>Change</th><th>5-yr avg</th><th>vs avg</th></tr>
          <tr><td class="l" colspan="6"><b>Fortnight</b></td></tr>
          ${sc('Cane, mt', fn.cane_mt, 2)}${sc('Sugar, mt', fn.sugar_mt, 2)}${sc('Ethanol incl. corn, bn L', fn.eth_bnl, 2)}${sc('Sugar kg per t cane', fn.kgt, 1, false)}${sc('Sugar share of ATR, %', fn.mix_raw, 1, false)}
          <tr><td class="l" colspan="6"><b>Season to date</b></td></tr>
          ${sc('Cane, mt', cu.cane_mt, 1)}${sc('Sugar, mt', cu.sugar_mt, 2)}${sc('Ethanol incl. corn, bn L', cu.eth_bnl, 2)}${sc('Sugar kg per t cane', cu.kgt, 1, false)}</table></div>
          <p class="note">5-yr average: ${K.seasons_in_avg.join(', ')}. ${K.mix_corn_adjusted != null ? `Cane sugar mix with corn ethanol taken out (desk estimate): <b>${f1(K.mix_corn_adjusted)}%</b>. ` : ''}${K.note} ATR is published by UNICA, not MAPA. <b>UNICA last published: ${K.unica_last_published || K.unica_position}</b>${K.unica_checked ? ` (checked ${K.unica_checked})` : ''}; UNICA has not been publishing regularly this season, so MAPA is the main series here.</p></div>
        <div class="card"><h2>What the public data implies for the season</h2>
          <p>From the fortnight to ${R.from_fortnight} on, under three rain cases for the rest of the harvest:</p>
          <div class="tbl"><table><tr><th class="l">Case</th><th>Stoppage days to 31 Dec</th><th>Cane still to crush, mt</th><th>Season cane, mt</th><th>Season sugar, mt</th><th>Jan–Mar cane, mt</th></tr>
          ${cases.map(([k, c]) => `<tr><td class="l">${k === 'base' ? '<b>Normal</b>' : k === 'wet' ? 'Wet' : 'Dry'}</td><td class="n">${f1(c.stop_days_to_dec31)}</td><td class="n">${f1(c.remaining_cane_mt)}</td><td class="n">${f1(c.season_cane_mt)}</td><td class="n"><b>${f2(c.season_sugar_mt)}</b></td><td class="n">${f1(c.jan_mar_cane_mt)}</td></tr>`).join('')}</table></div>
          <h3>Season sugar (mt) by sugar per tonne of the remaining cane</h3><div class="tbl"><table><tr><th class="l">Case</th>${R.grid_kgt.map(k => `<th>${f1(k)} kg/t</th>`).join('')}</tr>
          ${R.grid.map(g => `<tr><td class="l">${g.case}</td>${g.season_sugar.map(v => `<td class="n">${f2(v)}</td>`).join('')}</tr>`).join('')}</table></div>
          <p class="note">So far ${f1(R.so_far.cane_mt)} mt cane and ${f2(R.so_far.sugar_mt)} mt sugar; last fortnight ${f2(R.last_fortnight.cane_mt)} mt cane at ${f1(R.last_fortnight.kgt)} kg sugar per tonne (central case for the remaining cane: ${f1(R.last_fortnight.kgt_remaining)} kg/t; last season's post-October crush ran nearer the left-hand columns).
          Cross-checks: the desk's pace projection on the crush tab is ${f1(R.checks.desk_pace_projection_cane)} mt cane and ${f2(R.checks.desk_pace_projection_sugar)} mt sugar; Conab's Centre-South estimate (${R.checks.conab_date}) is ${f1(R.checks.conab_cs_implied)} mt cane and ${f2(R.checks.conab_cs_sugar)} mt sugar.</p>
          <details><summary>Assumptions (public inputs only)</summary><ul>${R.assumptions.map(a => `<li class="note">${a}</li>`).join('')}</ul></details></div></div>
      <div id="swConab" style="margin-top:12px"></div>
      <div class="card" style="margin-top:12px"><h2>Brazil fuel policy that moves ethanol parity</h2><div class="tbl"><table><tr><th class="l">From</th><th class="l">Until</th><th class="l">Measure</th><th class="l">Detail</th><th class="l">Why it matters for sugar</th><th class="l">Source</th></tr>
        ${fp.map(r => `<tr><td class="l">${r.date}</td><td class="l">${esc(r.until)}</td><td class="l"><b>${esc(r.item)}</b></td><td class="l">${esc(r.detail)}</td><td class="l">${esc(r.effect_on_ethanol_parity)}</td><td class="l">${link(r.source, r.url)}</td></tr>`).join('')}</table></div>
        ${fs ? `<p class="note">At USD/BRL ${f2(fs.fx)} (${fs.date}), R$1 per litre of hydrous ethanol at the mill is worth <b>${f2(fs.c_lb_per_real_litre)}¢/lb</b> of sugar-equivalent; the R$${fs.subsidy_r_l}/l producer subsidy (runs to 31 December 2026; not renewed by the 31 December decree) is about <b>${f2(fs.subsidy_c_lb)}¢/lb</b>. Hydrous parity now ${f2(fs.parity_now)}¢/lb against No. 11 front ${f2(fs.sb_now)}¢ (Ethanol parity tab). Whether mills keep the subsidy or pass it to the pump decides how much of it reaches parity.</p>` : ''}</div>${foot()}`;
    getJSON('data/brazil/conab_crops.json').then(J => conabCane(document.getElementById('swConab'), J)).catch(() => {});
    const ch = C.chart;
    chart('swRain', { type: 'line', data: { labels: ch.days.map(d => d.slice(5)), datasets: [
      { label: '2026', data: ch.cur, borderColor: PAL[2], borderWidth: 2.4, pointRadius: 0 },
      { label: '2011–2025 average', data: ch.avg, borderColor: '#7f8c8d', borderDash: [4, 3], borderWidth: 1.4, pointRadius: 0 },
      ...(ch.ly ? [{ label: '2025', data: ch.ly, borderColor: PAL[3], borderWidth: 1.2, pointRadius: 0 }] : [])] },
      options: { scales: { y: { title: { display: true, text: 'mm' } } } } });
  }

  // ---------- India ----------
  function india(el) {
    const I = W.india, P = I.parity, rows = I.releases, inp = P.inputs;
    const prod = rows.filter(r => r.kind === 'production'), pol = rows.filter(r => r.kind === 'policy'), pr = rows.filter(r => r.kind === 'price');
    const dom = P.domestic, sm = prod.filter(r => /all-india/i.test(r.item) && /to date|production to /i.test(r.item)).sort((a, b) => b.date.localeCompare(a.date))[0];
    el.innerHTML = `<div class="grid g4">
        ${sm ? kpi(`Sugar made to ${sm.date}`, f2(+sm.value) + ' lakh t', `${f2(+sm.prev_value)} lakh t a year ago; ${esc(sm.note)}`) : ''}
        ${kpi('Raw import parity (zero duty)', 'Rs ' + f0(P.raw_trq_rs_qtl) + '/qtl', `No. 11 Mar ${f2(inp.sb_mar27_c_lb)}¢ = $${f1(P.raw_usd_t)}/t × ${f2(inp.usd_inr)} INR; ex-freight, before refining`)}
        ${kpi('White import parity, full duty', 'Rs ' + f0(P.white_full_duty_rs_qtl) + '/qtl', `No. 5 Mar $${f1(inp.w_mar27_usd_t)}/t × INR × (1 + ${f0(inp.duty_full_pct)}% duty); at zero duty Rs ${f0(P.white_zero_duty_rs_qtl)}`)}
        ${dom ? kpi('Domestic ex-mill (latest public quote)', 'Rs ' + f0(dom.value) + '/qtl', `${esc(dom.item)}, ${dom.date}${age(dom.date)}`) : ''}</div>
      ${signalsCard(I.signals)}
      ${nextCropCard(I.next_crop, I.crush && I.crush.imports)}
      ${crushCards(I.crush, P)}
      ${quotaCard(I.quota)}
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>Production by state (ISMA)</h2><div class="tbl"><table><tr><th class="l">As of</th><th class="l">Item</th><th>2026/27</th><th>Year ago</th><th class="l">Note</th><th class="l">Source</th></tr>
          ${prod.map(r => `<tr><td class="l">${r.date}${age(r.date)}</td><td class="l">${esc(r.item)}</td><td class="n"><b>${f2(+r.value)}</b> ${esc(r.unit)}</td><td class="n">${r.prev_value ? f2(+r.prev_value) : '–'}</td><td class="l">${esc(r.note)}</td><td class="l">${link(r.source, r.url)}</td></tr>`).join('')}</table></div>
          <p class="note">ISMA publishes production twice a month in season. Karnataka and other states are added when a release gives them.</p></div>
        <div class="card"><h2>Import parity: what the inputs say</h2>
          <div class="tbl"><table><tr><th class="l">Input</th><th>Value</th><th class="l">Date</th></tr>
          <tr><td class="l">ICE No. 11 Mar 27</td><td class="n">${f2(inp.sb_mar27_c_lb)}¢/lb</td><td class="l">${inp.sb_date}</td></tr>
          <tr><td class="l">ICE No. 5 Mar 27</td><td class="n">$${f1(inp.w_mar27_usd_t)}/t</td><td class="l">${inp.w_date}</td></tr>
          <tr><td class="l">USD/INR (Yahoo)</td><td class="n">${f2(inp.usd_inr)}</td><td class="l">${inp.inr_date}</td></tr>
          <tr><td class="l">Duty on raws, TRQ (10 lakh t)</td><td class="n">0%</td><td class="l">to 31 Mar 2027</td></tr>
          <tr><td class="l">Duty on raws, Registration Certificate route (no cap)</td><td class="n">0%</td><td class="l">Bills of Entry to 31 Jul 2027</td></tr>
          <tr><td class="l">Basic duty otherwise (incl. whites)</td><td class="n">${f0(inp.duty_full_pct)}%</td><td class="l">see policy table</td></tr>
          <tr><td class="l">Freight, port, refining</td><td class="n">not included</td><td class="l">no public series</td></tr></table></div>
          ${dom ? `<p>Raw sugar landed duty-free before freight and refining is Rs ${f0(P.raw_trq_rs_qtl)}/qtl against a domestic ex-mill quote of Rs ${f0(dom.value)}/qtl (${dom.date}). The gap, Rs ${f0(dom.value - P.raw_trq_rs_qtl)}/qtl, is what freight, refining and the mill margin must fit inside. Raws come in duty-free with no cap until 31 July 2027; whites still pay the 100% duty, which keeps them far above domestic prices.</p>` : ''}
          <p class="note">${esc(P.note)}</p></div></div>
      ${I.prices ? `<div class="card" style="margin-top:12px"><h2>Ex-mill prices by state, ${I.prices.date} (Rs per quintal, excluding GST)</h2><div class="tbl"><table><tr><th class="l">State</th><th class="l">Grade</th><th>Low</th><th>High</th></tr>
        ${I.prices.latest.map(r => `<tr><td class="l">${esc(r.state)}</td><td class="l">${r.grade}</td><td class="n">${f0(r.lo)}</td><td class="n">${f0(r.hi)}</td></tr>`).join('')}</table></div>
        <p class="note">Source: ${link(I.prices.source, I.prices.url)}, collected daily by the desk.</p></div>`
        : `<div class="card" style="margin-top:12px"><p class="note">Daily ex-mill price collector: ${I.collector ? `last run ${I.collector.run}, ${I.collector.pages_with_prices} pages with prices` : 'not run yet'}. Showing the last manual quote.</p></div>`}
      ${histCard(I.history)}
      <div class="card" style="margin-top:12px"><h2>Policy and quotas</h2><div class="tbl"><table><tr><th class="l">Date</th><th class="l">Item</th><th>Value</th><th class="l">Detail</th><th class="l">Source</th></tr>
        ${pol.map(r => `<tr><td class="l">${r.date}</td><td class="l"><b>${esc(r.item)}</b></td><td class="n">${esc(r.value)} ${esc(r.unit === 'date' ? '' : r.unit)}</td><td class="l">${esc(r.note)}</td><td class="l">${link(r.source, r.url)}</td></tr>`).join('')}
        ${pr.map(r => `<tr><td class="l">${r.date}${age(r.date)}</td><td class="l">${esc(r.item)}</td><td class="n">${f0(+r.value)} ${esc(r.unit)}</td><td class="l">${esc(r.note)}</td><td class="l">${link(r.source, r.url)}</td></tr>`).join('')}</table></div>
        <p class="note">Fortnightly sales quotas (DFPD) are entered when the order is published. Weather in the Indian cane belt is on the "Where it's grown" tab.</p></div>${foot()}`;
    crushChart(I.crush);
    quotaChart(I.quota);
    const zb = document.getElementById('swCrushZ'), rs = document.getElementById('swCrushReg');
    if (zb) zb.onclick = () => { const z = zb.dataset.z !== '1'; zb.dataset.z = z ? '1' : '0'; zb.textContent = z ? 'Show full season' : 'Show first weeks'; crushChart(I.crush, z); };
    if (rs) rs.onchange = () => crushChart(I.crush, zb ? zb.dataset.z === '1' : undefined);
    const H = I.history;
    if (H && H.n >= 20 && document.getElementById('swInH')) {
      const R = H.rows;
      chart('swInH', { type: 'line', data: { labels: R.map(r => r.date), datasets: [
        { label: 'India ex-mill, Maharashtra S/30', data: R.map(r => r.mh_c), borderColor: PAL[3], borderWidth: 2.2, pointRadius: 0, spanGaps: true },
        { label: 'India ex-mill, Uttar Pradesh M/30', data: R.map(r => r.up_c), borderColor: PAL[1], borderWidth: 1.4, pointRadius: 0, spanGaps: true },
        { label: 'London No. 5 white, front', data: R.map(r => r.w5_c), borderColor: PAL[2], borderWidth: 1.6, pointRadius: 0, spanGaps: true },
        { label: 'NY No. 11 raw, front', data: R.map(r => r.sb_c), borderColor: PAL[0], borderWidth: 1.6, pointRadius: 0, spanGaps: true }] },
        options: { scales: { y: { title: { display: true, text: 'US cents per lb' } } } } });
    }
  }

  // India imports by calendar year (models/sugar_next_season.py)
  function calendarCard(C, mt) {
    if (!C) return '';
    return `<h3 style="margin-top:10px">India's imports in calendar 2027: about ${mt(C.central)} Mt if duty-free entry is extended, ${mt(C.no_ext)} Mt if it is not</h3>
      <div class="grid g2"><div><div class="tbl"><table><tr><th class="l">January–December 2027</th><th>Lakh t</th><th>Mt</th></tr>${C.rows.map(r => `<tr><td class="l">${r.central ? '<b>' + esc(r.case) + '</b>' : esc(r.case)}</td><td class="n">${f1(r.kt)}</td><td class="n">${r.central ? '<b>' + mt(r.kt) + '</b>' : mt(r.kt)}</td></tr>`).join('')}</table></div></div>
      <div><div class="tbl"><table><tr><th class="l">When it lands (extended case)</th><th>Lakh t</th></tr><tr><td class="l">January–March</td><td class="n">${f1(C.jan_mar)}</td></tr><tr><td class="l">April–July</td><td class="n">${f1(C.apr_jul)}</td></tr><tr><td class="l">August–December, needs an extension</td><td class="n">${f1(C.aug_dec)}</td></tr></table></div>
      <p class="note">About ${f1(C.landed_2026)} lakh t should have landed by the end of 2026. The August–December line is what ports and refineries can take (${f0(C.pipe)} lakh t a month) against a 2027/28 need of ${f0(C.need_2728)} lakh t. Without an extension that demand waits.</p></div></div>`;
  }

  // Next season's three swing crops, on the World balance tab
  async function nextSeason(el) {
    await load(); const X = W.next_season; if (!X || !el) return;
    const s1 = v => v == null ? '–' : sgn(v, 1), nm = { BR: 'Brazil Centre-South', TH: 'Thailand', IN: 'India' };
    el.innerHTML = `<div class="card" style="margin-bottom:12px"><h2>${X.season}: ${Math.abs(X.net) < 1 ? 'Brazil’s recovery roughly cancels India and Thailand' : X.net > 0 ? 'Brazil adds more than India and Thailand lose' : 'India and Thailand lose more than Brazil adds'}</h2>
      <div class="grid g2"><div class="tbl"><table><tr><th class="l">Sugar, Mt</th><th>2026/27</th><th>${X.season}</th><th>Change</th><th>Range</th><th class="l">Basis</th></tr>
      ${X.rows.map(r => `<tr><td class="l"><b>${esc(r.name)}</b></td><td class="n">${f1(r.now)}</td><td class="n"><b>${f1(r.next)}</b></td><td class="n">${s1(r.chg)}</td><td class="n">${f1(r.low)}–${f1(r.high)}</td><td class="l note">${esc(r.basis)}</td></tr>`).join('')}
      <tr><td class="l"><b>Net</b></td><td></td><td></td><td class="n"><b>${s1(X.net)}</b></td><td></td><td></td></tr></table></div>
      <div><h3 style="margin-top:0">Published forecasts used</h3><div class="tbl"><table><tr><th class="l">Origin</th><th class="l">Source</th><th>Sugar, Mt</th><th>Cane, Mt</th><th class="l">Date</th></tr>${X.published.map(p => `<tr><td class="l">${nm[p.origin]}</td><td class="l">${link(p.source, p.url)}</td><td class="n">${p.sugar_mt == null ? '–' : f1(p.sugar_mt)}</td><td class="n">${p.cane_mt == null ? '–' : f0(p.cane_mt)}</td><td class="l">${esc(p.date)}</td></tr>`).join('')}</table></div></div></div>
      <p class="note">India: gross sugar, no ethanol. Brazil's crop is still growing: January–March rain is the next test, and the sugar share of cane depends on ethanol prices. Variables: ${X.variables.map(esc).join('; ')}.</p></div>`;
  }

  // ---------- India: 2027/28 crop scenarios from the 2026 drought, and the import need ----------
  function nextCropCard(N, IM) {
    if (!N) return '';
    const mt = v => v == null ? '–' : f1(v / 10);
    const B = N.balance, R = N.rain;
    const cell = c => `<td class="n"><b>${f0(c.total)}</b><br><span class="note">${pct(c.vs_2627_pct)}; MH+KA ${f0(c.sw)}</span></td>`;
    return `<div class="card" style="margin-top:12px"><h2>2027/28 crop: what the 2026 drought has already decided</h2>
      <div class="grid g4">
        ${kpi('Central case 2027/28', f0(N.central) + ' lakh t', `${mt(N.central)} Mt, ${pct(100 * (N.central / N.base_2627 - 1))} on this season's ${f0(N.base_2627)}; suru planting at ${f0(100 * N.planting.suru_planted.mid)}% of normal and a normal 2027 monsoon`)}
        ${kpi('Maximum with best weather', f0(N.best) + ' lakh t', `${mt(N.best)} Mt: good suru planting, strong ratoons and a best-case 2027 monsoon`)}
        ${kpi('Worst case', f0(N.worst) + ' lakh t', `${mt(N.worst)} Mt: little suru (no water) and a poor 2027 monsoon`)}
        ${kpi('Already lost', f0(N.locked) + ' lakh t', `adsali and pre-seasonal cane not planted (${f0(N.locked_area_pct)}% of the drought belt's area); about ${f0(N.normal_year - N.best)} lakh t below a normal year (${f0(N.normal_year)}) even at best`)}</div>
      <div class="grid g2" style="margin-top:10px"><div>
        <p><b>Why most of next year is set now.</b> Cane harvested from October 2027 is ratoon from this season's harvest plus cane planted between July 2026 and March 2027. In Maharashtra and Karnataka the 2026 monsoon failed: adsali planting (July–August) nearly stalled and only about 30% of the target area had been planted by mid-December. That cane cannot be replaced. What is still open is suru planting in January–March, which depends on reservoir water (Marathwada's major dams ${f1(N.reservoir.marathwada_pct)}% full against ${f0(N.reservoir.marathwada_last_year)}% a year ago; Jayakwadi ${f0(N.reservoir.jayakwadi_pct)}% against ${f0(N.reservoir.jayakwadi_last_year)}%), and how many drought-stressed ratoons survive. The 2027 monsoon then sets cane yield and recovery. Uttar Pradesh and the north had a normal or wet 2026 monsoon and move with the 2027 monsoon only.</p>
        <div class="tbl"><table><tr><th class="l">Lakh t (gross, no ethanol)</th>${N.grid[0].cells.map(c => `<th>${esc(c.monsoon)}</th>`).join('')}</tr>
          ${N.grid.map(r => `<tr><td class="l">${esc(r.area_case)}<br><span class="note">drought-belt cane area ${f0(100 * r.area_index)}% of this season</span></td>${r.cells.map(cell).join('')}</tr>`).join('')}</table></div>
        <p class="note">Rows: cane area that can be harvested in Maharashtra and Karnataka (ratoon kept ${f0(100 * N.planting.ratoon_kept.low)}–${f0(100 * N.planting.ratoon_kept.high)}%, adsali ${f0(100 * N.planting.adsali_planted.mid)}%, pre-seasonal ${f0(100 * N.planting.preseasonal_planted.low)}–${f0(100 * N.planting.preseasonal_planted.high)}%, suru ${f0(100 * N.planting.suru_planted.low)}–${f0(100 * N.planting.suru_planted.high)}% of normal). Columns: the 2027 monsoon, through yield and recovery against this season's drought-hit levels. Base: ISMA's 2026/27 state estimates. ${N.nfcsf ? link('NFCSF', N.nfcsf.url) + ' warns output may not exceed 20 Mt without corrective steps.' : ''}${N.annual_model ? ` The desk's annual rain-and-price model, which does not yet see the planting shortfall, has ${pct(N.annual_model.pct)} for 2027/28; the planting data override it here.` : ''}</p>
      </div><div>
        ${R ? `<h3>Rain so far (June–September 2026, % of normal)</h3><div class="tbl"><table><tr><th class="l">Region</th><th>2026</th><th>2015</th><th>2018</th><th>2025</th></tr>
          ${R.rows.map(r => `<tr><td class="l">${esc(r.region)}</td><td class="n"><b>${sgn(r.pct_2026, 0, '%')}</b></td><td class="n">${sgn(r.pct_2015, 0, '%')}</td><td class="n">${sgn(r.pct_2018, 0, '%')}</td><td class="n">${sgn(r.pct_2025, 0, '%')}</td></tr>`).join('')}</table></div>
          <p class="note">${esc(R.source)}. 2015 and 2018 are the last two droughts in the cane belt.</p>` : ''}
        <h3 style="margin-top:8px">What happened after the last two droughts</h3>
        <div class="tbl"><table><tr><th class="l">Drought</th><th class="l">Crop after</th><th>Maharashtra</th><th>Karnataka</th><th>India</th><th class="l">Next monsoon</th></tr>
          ${N.analogs.map(a => `<tr><td class="l">${a.drought}</td><td class="l">${a.season}</td><td class="n">${sgn(a.mh_pct, 0, '%')}</td><td class="n">${sgn(a.ka_pct, 0, '%')}</td><td class="n">${sgn(a.in_pct, 0, '%')}</td><td class="l">${esc(a.next_monsoon)}</td></tr>`).join('')}</table></div>
        <p class="note">${N.analogs.map(a => esc(a.season + ': ' + a.note)).join('. ')}. The central case has the drought belt ${pct(N.sw_central_pct)} and India ${pct(100 * (N.central / N.base_2627 - 1))}, in line with these; reservoirs are fuller than in spring 2016, which is why it is not worse.</p>
      </div></div>
      <h3 style="margin-top:10px">What it means for imports</h3>
      <div class="grid g2"><div><div class="tbl"><table><tr><th class="l">2027/28 crop case</th><th>Production</th><th>2027/28 import need</th><th>Range (2026/27 imports and crop)</th></tr>
        ${B.rows.map(r => `<tr><td class="l">${esc(r.case)}</td><td class="n">${f0(r.production)}</td><td class="n"><b>${f0(r.need)}</b> (${mt(r.need)} Mt)</td><td class="n">${f0(r.need_range[0])}–${f0(r.need_range[1])}</td></tr>`).join('')}</table></div>
        <p class="note">Lakh tonnes. Opening stock 1 Oct 2027 ${f0(B.opening.mid)} (range ${f0(B.opening.low)}–${f0(B.opening.high)}) from this season's crop and ${f0(B.imports_2627.low)}–${f0(B.imports_2627.high)} lakh t of 2026/27 imports; consumption ${f0(B.consumption)} (rationed by price); closing stock ${f1(B.norm_months)} months. No sugar to ethanol.</p></div>
        <div><p><b>Feedback into 2026/27.</b> With the 2027/28 crop short in every case, the government cannot run stocks down to the pre-crush floor by September 2027: it needs the carry-out the desk's import model sets for a poor monsoon (about 2.25 months). That pushes 2026/27 imports to what India can land and refine by 31 July 2027${IM ? ` (about ${f0((IM.implied && IM.implied.cap) || (IM.range || [])[1])} lakh t; the model's most likely figure today is ${f0(IM.likely)})` : ''}, and makes an extension of the duty-free Registration Certificate route beyond July likely.</p>
        <p class="note">Next checks: ${N.next_checks.map(esc).join('; ')}.</p></div></div>
      ${calendarCard(N.calendar_2027, mt)}
      <p class="note">Variables: ${N.variables.map(esc).join('; ')}.</p></div>`;
  }

  // ---------- India: production read from the crush next to what prices and policy say ----------
  function signalsCard(G) {
    if (!G || !G.production) return '';
    const Pd = G.production, Pr = G.prices, Po = G.policy || {}, Sc = G.scenarios, Br = G.brazil, In = G.industry || {};
    const mt = v => v == null ? '–' : f1(v / 10);
    const paceRows = (Pd.pace || []).map(r => `<tr><td class="l">${r.from} → ${r.to}</td><td class="n"><b>${f2(r.per_day)}</b></td><td class="n">${r.ly_gross_per_day != null ? f2(r.ly_gross_per_day) : '–'}</td><td class="n">${r.vs_ly_pct != null ? pct(r.vs_ly_pct) : '–'}</td></tr>`).join('');
    const scRows = (Sc ? Sc.rows : []).map(r => `<tr><td class="l">${esc(r.case)}</td><td class="n"><b>${f1(r.production)}</b> (${mt(r.production)} Mt)</td><td class="n">${f1(r.need_desk)}</td><td class="n">${f1(r.need_govt)}</td><td class="n">${f1(r.close_no_imports_months)}</td></tr>`).join('');
    const sl = Po.stock_limits || [], q = Po.quota, gv = Po.govt;
    return `<div class="card" style="margin-top:12px"><h2>2026/27 production: what the crush says, and what prices and policy say</h2>
      <div class="grid g4">
        ${kpi('Headline vs a year ago', pct(Pd.yoy_headline_pct), `${f2(Pd.to_date)} lakh t to ${Pd.as_of} against ${f2(Pd.year_ago_net)} (net of ethanol last year)`)}
        ${kpi('Like for like', pct(Pd.yoy_lfl_pct), `gross of ethanol both years; Maharashtra compared at ${Pd.mh_days} days since its start (${Pd.mh_start} vs ${Pd.mh_start_prev})`)}
        ${kpi('Crush-implied season', Pd.crush_implied != null ? f0(Pd.crush_implied) + ' lakh t' : '–', `last season ${f0(Pd.last_final_gross)} gross (${f0(Pd.last_final_net)} net + ${f0(Pd.diversion_last)} to ethanol) × like-for-like ratio`)}
        ${Pr ? kpi('Import break-even, No. 11', f2(Pr.breakeven_c) + '¢', `at Maharashtra S-grade Rs ${f0(Pr.mh_s_mid * 10)}/t; No. 11 Mar ${f2(Pr.sb)}¢: window ${Pr.read}`) : ''}</div>
      <div class="grid g2" style="margin-top:10px"><div>
        <p><b>Reading.</b> ${(G.lines || []).map(esc).join(' ')}</p>
        <div class="tbl"><table><tr><th class="l">Item</th><th>2026/27</th><th>2025/26 same point</th><th>Change</th></tr>
          <tr><td class="l">All India, by date (headline)</td><td class="n">${f2(Pd.to_date)}</td><td class="n">${f2(Pd.year_ago_net)} net / ${f1(Pd.year_ago_gross)} gross</td><td class="n">${pct(Pd.yoy_headline_pct)} / ${pct(Pd.yoy_gross_pct)}</td></tr>
          <tr><td class="l">Maharashtra, same days since start</td><td class="n">${f2(Pd.mh_now)}</td><td class="n">${f2(Pd.mh_prev_same_days)} net</td><td class="n">${pct(Pd.mh_lfl_pct)} gross</td></tr>
          <tr><td class="l">Rest of India, by date</td><td class="n">${f2(Pd.rest_now)}</td><td class="n">${f2(Pd.rest_prev)} net</td><td class="n">${pct(Pd.rest_lfl_pct)} gross</td></tr>
          <tr><td class="l"><b>Like for like</b></td><td class="n"><b>${f2(Pd.to_date)}</b></td><td class="n">${f1(Pd.lfl_prev_gross)} gross</td><td class="n"><b>${pct(Pd.yoy_lfl_pct)}</b></td></tr></table></div>
        <p class="note">Lakh tonnes of sugar, season to date (ISMA). Last season's releases are net of the ${f0(Pd.diversion_last)} lakh t diverted to ethanol (converted to gross at the season average); there is no diversion this season. Maharashtra began ${Pd.mh_early_days} days earlier this year, so it is compared at the same number of days into its crush.</p>
        <h3 style="margin-top:10px">Crush pace, lakh t a day</h3>
        <div class="tbl"><table><tr><th class="l">Fortnight</th><th>2026/27</th><th>2025/26 gross, same weeks</th><th>Change</th></tr>${paceRows}</table></div>
        ${Pd.slowdown ? `<p class="note">Slowdown check: <b>${esc(Pd.slowdown.flag)}</b>. A fortnight that slows against the one before, or runs well behind last season's gross pace, would point to the low end of the range and imports above 2 Mt. Next: ${esc(Pd.slowdown.next_release)}.</p>` : ''}
      </div><div>
        ${Pr ? `<h3>What Indian prices are pricing</h3>
        <div class="tbl"><table><tr><th class="l">Maharashtra S-grade, Rs/t</th>${Pr.grid.map(g => `<th>${f0(g.sgrade_rs_t)}</th>`).join('')}</tr>
          <tr><td class="l">No. 11 at which imports break even, ¢/lb</td>${Pr.grid.map(g => `<td class="n">${f2(g.breakeven_c)}</td>`).join('')}</tr></table></div>
        <p>Today: S-grade Rs ${f0(Pr.mh_s_low * 10)}–${f0(Pr.mh_s_mid * 10)}/t, No. 11 Mar ${f2(Pr.sb)}¢, rupee ${f2(Pr.inr)}. Imports pay below about ${f2(Pr.breakeven_c)}¢ (headroom ${sgn(Pr.headroom_c, 2)}¢); at today's No. 11 they need S-grade near Rs ${f0(Pr.sgrade_needed_rs_t)}/t.
          Indian white sugar at the mill is ${f2(Pr.gap_sb_c)}¢/lb over No. 11, higher than on ${f0(Pr.gap_sb_pctile)}% of the ${f0(Pr.gap_n)} days in the desk's price history: the home market is pricing a shortage, and with India at import parity its buying puts a floor under No. 11 while the window stays open.
          ${Pr.fair_lo ? `Industry estimates put No. 11 fair value for 2026/27 at ${f2(Pr.fair_lo)}–${f2(Pr.fair_hi)}¢: India imports heavily under the low end; demand suffers near the top.` : ''}</p>
        <p class="note">Break-even uses Maharashtra S/30 ex-mill (ChiniMandi), ICE No. 11 March, USD/INR and the industry rule of thumb (S-grade Rs 50,000/t needs raws at or below about 17.50¢; Rs 52,000/t about 18.50¢), which covers freight, port, refining and margin.</p>` : ''}
        <h3 style="margin-top:10px">Policy signals</h3>
        <div class="tbl"><table><tr><th class="l">Signal</th><th class="l">Now</th><th class="l">What it says</th></tr>
          ${q ? `<tr><td class="l">Monthly sales quota</td><td class="l"><b>${f1(q.quota)} lakh t</b> for ${q.month} (${sgn(q.mom, 1)} m/m, ${sgn(q.yoy, 1)} y/y)</td><td class="l">${pct(q.vs_desk_cons_pct)} vs monthly consumption at 278 lakh t a year, ${pct(q.vs_govt_cons_pct)} at the government's 290. ${link('Mills had to sell 45% by 15 Dec', q.pacing_url)} after slow early-month selling: the government is pushing sugar out of mill godowns to hold prices, while mills prefer to wait.</td></tr>` : ''}
          ${Po.stock_limit_now ? `<tr><td class="l">Dealer stock limits</td><td class="l"><b>${f0(Po.stock_limit_now.limit_qtl)} qtl, ${Po.stock_limit_now.days} days</b> to ${Po.stock_limit_now.valid_to}</td><td class="l">${esc(Po.stock_limit_now.direction)} from ${f0(Po.stock_limit_now.prev_qtl)} qtl and ${Po.stock_limit_now.prev_days} days (October, the tightest point): the hoarding worry has faded as the crush arrived, but curbs stay in place through March.</td></tr>` : ''}
          ${gv ? `<tr><td class="l">Government balance</td><td class="l"><b>${mt(gv.production)} Mt</b> output, ${mt(gv.consumption)} Mt use</td><td class="l">${mt(gv.opening)} Mt opening leaves ${mt(gv.closing_no_imports)} Mt (${f1(gv.closing_months)} months) at end-September without imports; target ${mt(gv.import_target_lo)}–${mt(gv.import_target_hi)} Mt through Registration Certificates, ${f2(gv.arrived / 10)} Mt arrived. ${link('Food Secretary, 18 Dec', gv.url)}</td></tr>` : ''}
          ${In.india_lo ? `<tr><td class="l">Industry estimates</td><td class="l"><b>${mt(In.india_lo)}–${mt(In.india_hi)} Mt</b> white value</td><td class="l">The headline gain is flattered by the early start and no ethanol diversion; a slower crush raises the odds of imports above 2 Mt.</td></tr>` : ''}</table></div>
        <details style="margin-top:6px"><summary>Stock-limit history</summary><div class="tbl"><table><tr><th class="l">From</th><th class="l">To</th><th class="l">Who</th><th>Limit, qtl</th><th>Days</th><th class="l">Source</th></tr>
          ${sl.map(r => `<tr><td class="l">${r.effective}</td><td class="l">${r.valid_to}</td><td class="l">${esc(r.holder)}</td><td class="n">${r.limit_qtl ? f0(r.limit_qtl) : '–'}${r.metro_limit_qtl ? ` (${esc(r.metro)} ${f0(r.metro_limit_qtl)})` : ''}</td><td class="n">${r.holding_days || '–'}</td><td class="l">${link(r.source, r.url)}</td></tr>`).join('')}</table></div></details>
      </div></div>
      ${Sc ? `<h3 style="margin-top:10px">Production cases and the import need</h3>
      <div class="tbl"><table><tr><th class="l">Case</th><th>Production, lakh t</th><th>Imports for ${f1(Sc.norm_months)} months' stock at ${f0(Sc.cons)} use</th><th>Imports for 2 months at the government's ${f0(Sc.govt_cons)}</th><th>End-Sep stock with no imports, months</th></tr>${scRows}</table></div>
      <p class="note">Opening stock ${f0(Sc.opening)} lakh t, no exports. Every case needs imports well beyond the 10 lakh t duty-free quota. Production would have to be above about ${f0(Sc.price_ceiling_production)} lakh t for the quota cargoes already contracted to fill the stock norm, which is when ex-mill prices should drop below import parity; today's prices say the market sees nothing like that.</p>` : ''}
      ${Br ? `<h3 style="margin-top:10px">Centre-South endgame</h3><p>MAPA: ${f2(Br.sugar_mt)} Mt of sugar to ${Br.to} (last fortnight ${f2(Br.last_fortnight_mt)} Mt). ${esc(Br.text)} That leaves ${f2(Br.left_lo)}–${f2(Br.left_hi)} Mt to come from December to March. Next: ${esc(Br.next)}.</p>` : ''}
      <p class="note">Variables: ${(G.variables || []).map(esc).join('; ')}.</p></div>`;
  }

  // ---------- India crush tracker, season projection, balance and import need ----------
  function crushCards(C, par) {
    if (!C) return '';
    const p = C.projection, B = C.balance, L = C.latest || [];
    const lt = v => v == null ? '–' : f2(v);
    const chg = (a, b) => a != null && b ? sgn(100 * (a / b - 1), 0, '%') : '–';
    const rel = { low: 'early season: crushing pace says little yet, so the range leans on the cane-area estimate', medium: 'mid-season: pace and area estimate carry similar weight', high: 'late season: the crushing pace now drives the projection' };
    const mc = C.mh_crush || [];
    return `<div class="grid g2" style="margin-top:12px">
      <div class="card"><h2>Crush tracker: sugar made so far, ${C.season} <span class="note">ISMA, to ${C.as_of}</span></h2>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:6px"><select id="swCrushReg" aria-label="Region"><option value="IN">All India</option><option value="MH">Maharashtra</option></select>
          <button type="button" class="btn" id="swCrushZ" data-z="${C.days_into_season < 120 ? 1 : 0}">${C.days_into_season < 120 ? 'Show full season' : 'Show first weeks'}</button></div>
        <div style="position:relative;height:270px"><canvas id="swCrush"></canvas></div>
        <div class="tbl" style="margin-top:8px"><table><tr><th class="l">To ${C.as_of}</th><th>${C.season}, lakh t</th><th>Mills</th><th>Year ago</th><th>Mills</th><th>Change</th><th>Last season final</th></tr>
          ${L.map(r => `<tr><td class="l">${r.region === 'All India' ? '<b>All India</b>' : r.region}</td><td class="n"><b>${lt(r.now)}</b></td><td class="n">${r.mills ? f0(r.mills) : '–'}</td><td class="n">${lt(r.year_ago)}</td><td class="n">${r.mills_year_ago ? f0(r.mills_year_ago) : '–'}</td><td class="n">${chg(r.now, r.year_ago)}</td><td class="n">${lt(r.final_last_season)}</td></tr>`).join('')}</table></div>
        <p class="note">Season-to-date sugar production (net of any sugar diverted to ethanol) at each ISMA release, by days since 1 October; past seasons for comparison, final production at the right on the full-season view. Maharashtra began crushing on ${C.mh_start} this season, earlier than in any season since 2018/19, so early totals run far ahead of last year without implying a bigger crop. Source of the latest release: ${link(C.source, C.url)}. ISMA publishes twice a month in season; the desk adds each release the day it is reported.</p>
        ${mc.length ? `<h3>Maharashtra cane crushing</h3><div class="tbl"><table><tr><th class="l">As of</th><th>Mills</th><th>Cane crushed, lakh t</th><th>Sugar, lakh t</th><th>Recovery %</th><th class="l">Source</th></tr>
          ${mc.slice(0, 8).map(r => `<tr><td class="l">${r.as_of}${r.season !== C.season ? ` <span class="note">(${r.season})</span>` : ''}</td><td class="n">${r.mills ? f0(r.mills) : '–'}</td><td class="n">${f1(r.cane_lakh_t)}</td><td class="n">${f2(r.sugar_lakh_t)}</td><td class="n">${r.recovery_pct ? f2(r.recovery_pct) : '–'}</td><td class="l">${link(r.source, r.url)}</td></tr>`).join('')}</table></div>
          <p class="note">State figures (Sugar Commissionerate, or NFCSF early in the season) as reported in the press; the Commissionerate's own site is checked each run (${C.collector && C.collector.direct_sources ? Object.entries(C.collector.direct_sources).map(([k, v]) => `${esc(k)}: ${v === 200 ? 'reachable' : 'not reachable from the desk, so news reports of the releases are used'}`).join('; ') : 'first check pending'}).</p>` : ''}
      </div>
      <div class="card"><h2>2026/27 crop: where the crush points</h2>
        ${p ? `<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(130px,1fr))">
          ${kpi('Low', f1(p.low) + ' lakh t', '')}${kpi('<b>Mid</b>', '<b>' + f1(p.mid) + ' lakh t</b>', `${sgn(p.vs_isma_pct, 1, '%')} vs ISMA`)}${kpi('High', f1(p.high) + ' lakh t', '')}</div>
          <div class="tbl" style="margin-top:8px"><table><tr><th class="l"></th><th>Lakh t</th><th class="l">Note</th></tr>
            <tr><td class="l">Desk projection (mid; 80% range)</td><td class="n"><b>${f1(p.mid)}</b></td><td class="l">${f1(p.low)} to ${f1(p.high)}, as of the ${p.as_of} release</td></tr>
            <tr><td class="l">ISMA first estimate (${p.isma_date})</td><td class="n">${f2(p.isma)}</td><td class="l">No sugar to ethanol this season, so gross = net; revision due January 2027</td></tr>
            <tr><td class="l">Last season (2025/26, net)</td><td class="n">${f2(p.last_season_final)}</td><td class="l">after 32.42 lakh t to ethanol</td></tr>
            <tr><td class="l">Made so far</td><td class="n">${f2(p.to_date)}</td><td class="l">${f1(p.share_of_mid_made)}% of the mid projection</td></tr></table></div>
          <p>Reading: ${rel[p.reliability]}. The projection is ${p.vs_isma_pct < -1 ? 'below' : p.vs_isma_pct > 1 ? 'above' : 'in line with'} ISMA's ${f2(p.isma)} lakh t${p.mh_vs_isma ? `. Measured from its early start, Maharashtra's crush pace points ${p.mh_vs_isma === 'in line' ? 'in line with' : p.mh_vs_isma} ISMA's ${f2(p.isma_mh)} lakh t for the state` : ''}${(L.find(r => r.region === 'Uttar Pradesh') || {}).now < (L.find(r => r.region === 'Uttar Pradesh') || {}).year_ago ? '; Uttar Pradesh is behind last year on fewer mills' : ''}.</p>
          <details><summary>Variables used</summary><ul>${C.variables.map(v => `<li class="note">${esc(v)}</li>`).join('')}</ul></details>` : '<p class="note">Projection needs a release with all-India and Maharashtra figures.</p>'}
      </div></div>
      ${importCards(C.imports, B)}`;
  }

  // ---------- India 2026/27 imports: history, market-implied read, scenario matrices, timing, No. 11 read ----------
  function importCards(M, B) {
    if (!M) return '';
    const I = M.implied, T = M.trq, Hs = M.history, st = Hs.stats, d = I.domestic;
    const lt = v => v == null ? '–' : f1(v);
    const cellTd = (c, bold) => `<td class="n">${bold ? '<b>' : ''}${f0(c.likely)}${bold ? '</b>' : ''}<div class="note">${c.requirement > 0 ? 'need ' + f0(c.requirement) : 'need 0'}${c.beyond_trq >= 0.5 ? ' · ' + f0(c.beyond_trq) + ' via RC route' : ''}</div></td>`;
    const crops = r => `<td class="l">${r.crop === 'ISMA' ? '<b>ISMA</b>' : r.crop}</td><td class="n">${f1(r.production)}</td>`;
    const monT = `<div class="tbl"><table><tr><th class="l">2026/27 crop</th><th>Production</th>${Object.entries(M.monsoon.targets).map(([k, v]) => `<th>${k[0].toUpperCase() + k.slice(1)} monsoon<div class="note">end-Sep stock ${f2(v)} months</div></th>`).join('')}</tr>
      ${M.monsoon.rows.map(r => `<tr>${crops(r)}${Object.keys(M.monsoon.targets).map(k => cellTd(r.cells[k], r.crop === 'ISMA' && k === 'normal')).join('')}</tr>`).join('')}</table></div>`;
    const lv = M.ny.levels;
    const nyT = `<div class="tbl"><table><tr><th class="l">No. 11, ¢/lb</th>${lv.map(x => `<th>${x.current ? '<b>' + f2(x.ny) + ' now</b>' : f0(x.ny)}</th>`).join('')}</tr>
      <tr><td class="l">Raws landed, zero duty, Rs/qtl</td>${lv.map(x => `<td class="n">${f0(x.raw_trq)}</td>`).join('')}</tr>
      <tr><td class="l">Raws landed, full duty, Rs/qtl</td>${lv.map(x => `<td class="n">${f0(x.raw_full_duty)}</td>`).join('')}</tr>
      <tr><td class="l">Ex-mill ${esc(d.label)} less duty-free raws (raw basis), Rs/qtl</td>${lv.map(x => `<td class="n">${f0(x.gap)}</td>`).join('')}</tr>
      <tr><td class="l">Duty-free imports pay at today's ex-mill?</td>${lv.map(x => `<td class="n">${x.pays ? '<b class="up">yes</b>' : '<b class="dn">no</b>'}</td>`).join('')}</tr>
      <tr><th class="l">Likely imports, lakh t (normal monsoon)</th>${lv.map(() => '<th></th>').join('')}</tr>
      ${M.ny.rows.map(r => `<tr><td class="l">${r.crop === 'ISMA' ? '<b>ISMA</b>' : r.crop} (${f1(r.production)})</td>${r.cells.map(c => `<td class="n">${r.crop === 'ISMA' && lv.find(x => x.ny === c.ny).current ? '<b>' + f0(c.likely) + '</b>' : f0(c.likely)}<div class="note">at Rs ${f0(c.domestic_needed)}</div></td>`).join('')}</tr>`).join('')}</table></div>`;
    const sc = M.stock.cols;
    const stT = `<div class="tbl"><table><tr><th class="l">2026/27 crop</th><th>Production</th>${sc.map(c => `<th>${esc(c.label)}<div class="note">${f2(c.months)} months, ${f0(c.lakh_t)} lakh t</div></th>`).join('')}</tr>
      ${M.stock.rows.map(r => `<tr>${crops(r)}${r.cells.map(c => cellTd(c, false)).join('')}</tr>`).join('')}</table></div>`;
    const hT = `<div class="tbl"><table><tr><th class="l">Season</th><th>Production</th><th>Consumption</th><th>Imports</th><th>of which raws / whites</th><th>Closing stock</th><th>Months of use</th><th class="l">What followed</th></tr>
      ${Hs.rows.map(r => `<tr><td class="l">${r.months < 2.5 ? '<b>' + r.season + '</b>' : r.season}</td><td class="n">${f0(r.production)}</td><td class="n">${f0(r.consumption)}</td><td class="n">${r.imports ? (r.season === st.max_imports_season ? '<b>' + f1(r.imports) + '</b>' : f1(r.imports)) : '–'}</td>
        <td class="n">${r.raw != null || r.white != null ? lt(r.raw) + ' / ' + lt(r.white) : '–'}</td><td class="n">${f1(r.closing)}</td><td class="n">${r.months < 2.5 ? '<b>' + f1(r.months) + '</b>' : f1(r.months)}</td><td class="l" style="min-width:280px">${esc(r.next)}</td></tr>`).join('')}</table></div>`;
    return `<div class="card" style="margin-top:12px"><h2>2026/27 imports: what is likely, not just what is "needed"</h2>
        <p><b>${esc(M.most_likely)}</b></p>
        <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(160px,1fr))">
          ${kpi('Likely imports 2026/27', f0(M.likely) + ' lakh t', `ISMA crop, normal monsoon; ${f0(M.likely_mid_crop)} on the desk mid crop`)}
          ${kpi('Timing', f0(M.parts.by_march) + ' + ' + f0(M.parts.apr_jul) + ' lakh t', `by 31 Mar (TRQ: ${f2(T.contracted)} contracted, ${f1(T.used)} shipped by ${I.trq_used_date}) + Apr–Jul (RC route, Bills of Entry to ${I.rc_end})`)}
          ${kpi('Duty-free imports pay below', f1(I.breakeven_ny) + '¢/lb', `No. 11 ${esc(I.ny_contract)} ${f2(I.ny)}¢ (${I.ny_date}), INR ${f2(I.inr)}; Indian ceiling about Rs ${f0(I.import_ceiling_rs)}/qtl`)}
          ${kpi('Requirement to reach the 2.5-month norm', f0(M.norm_requirement) + ' lakh t', `secondary: balance arithmetic, before prices and policy; ${f0(M.norm_requirement_mid)} on the desk mid crop`)}</div></div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>What the market is implying</h2>
          <div class="tbl"><table><tr><th class="l">Signal</th><th>Now</th><th class="l">Reading</th></tr>
            <tr><td class="l">Ex-mill ${esc(d.label)}, Rs/qtl (${d.date})</td><td class="n"><b>${f0(d.value)}</b></td><td class="l">${sgn(I.trend_4w_pct, 1, '%')} in 4 weeks, ${sgn(I.vs_12w_pct, 1, '%')} in 12; peak ${f0(d.peak)} (${d.peak_date}), low ${f0(d.low)} (${d.low_date})</td></tr>
            ${I.domestic_up ? `<tr><td class="l">Ex-mill ${esc(I.domestic_up.label)}, Rs/qtl</td><td class="n">${f0(I.domestic_up.value)}</td><td class="l">4 weeks ago ${f0(I.domestic_up.w4)}</td></tr>` : ''}
            ${I.white_basis && I.white_basis.white_premium_usd != null ? `<tr><td class="l" colspan="3"><b>Like for like (white basis), $/t</b></td></tr>
            <tr><td class="l">Ex-mill ${esc(I.domestic.label)} (white)</td><td class="n">${f0(I.white_basis.exmill_usd)}</td><td class="l">Rs ${f0(I.domestic.value)}/qtl at INR ${f2(I.inr)}</td></tr>
            <tr><td class="l">No. 11 raws</td><td class="n">${f0(I.white_basis.raw_usd)}</td><td class="l">${esc(I.ny_contract)} ${f2(I.ny)}¢</td></tr>
            <tr><td class="l">+ refining: London white premium</td><td class="n">${f0(I.white_basis.white_premium_usd)}</td><td class="l">No. 5 ${f0(I.white_basis.london_white_usd)} less No. 11, same month</td></tr>
            <tr><td class="l">+ ocean freight and port</td><td class="n">${f0(I.white_basis.freight_usd.mid)}</td><td class="l">range ${f0(I.white_basis.freight_usd.low)}–${f0(I.white_basis.freight_usd.high)}; desk assumption</td></tr>
            <tr><td class="l">= white from duty-free raws, landed</td><td class="n">${f0(I.white_basis.raw_white_equiv_usd)}</td><td class="l">Rs ${f0(I.white_basis.raw_white_equiv_rs)}/qtl</td></tr>
            <tr><td class="l">Margin over ex-mill</td><td class="n"><b>${f0(I.white_basis.margin_usd)}</b></td><td class="l">${f0(I.white_basis.margin_range_usd[0])} to ${f0(I.white_basis.margin_range_usd[1])} on freight; India pays ${f0(I.white_basis.india_premium_usd)} over raws vs the world's ${f0(I.white_basis.white_premium_usd)} white premium</td></tr>` : ''}
            <tr><td class="l">Raws landed at zero duty, Rs/qtl</td><td class="n">${f0(I.raw_trq)}</td><td class="l">raw basis: before ocean freight, port and refining</td></tr>
            <tr><td class="l"><b>Ex-mill less landed raws</b></td><td class="n"><b>${f0(I.gap)}</b></td><td class="l">room for freight, refining and margin; imports pay below about ${f1(I.breakeven_ny)}¢ (range ${f1(I.breakeven_ny_range[0])}–${f1(I.breakeven_ny_range[1])}¢)</td></tr>
            <tr><td class="l">Whites at full duty (${f0(I.duty_pct)}%), Rs/qtl</td><td class="n">${f0(I.white_full_duty)}</td><td class="l">far above ex-mill: whites stay out; only raws come in</td></tr>
            <tr><td class="l">Duty-free quota (TRQ)</td><td class="n">${f2(I.trq_contracted)} of ${f0(I.trq_quota)}</td><td class="l">contracted (${I.trq_contracted_date}); ${f1(I.trq_used)} shipped by ${I.trq_used_date}; deadline 31 Mar 2027</td></tr>
            <tr><td class="l">Registration Certificate route</td><td class="n">no cap</td><td class="l">Bills of Entry to ${I.rc_end} (contract by about ${I.rc_cutoff.slice(5)}); refined sugar sold at home by ${I.sale_by}; landing capacity about ${f1(I.pipe)} lakh t a month, ${f0(I.cap)} lakh t at most by 31 Jul</td></tr>
            <tr><td class="l">End-Sep 2027 stock if only contracted TRQ cargoes arrive</td><td class="n">${f0(I.closing_trq_only_isma)}</td><td class="l">${f1(I.closing_trq_only_isma_months)} months on ISMA's crop; ${f0(I.closing_trq_only_mid)} (${f1(I.closing_trq_only_mid_months)} months) on the desk mid</td></tr>
            <tr><td class="l">Consumption that needs nothing beyond that (good-monsoon stock)</td><td class="n">${f0(I.consumption_ceiling_good_monsoon)}</td><td class="l">against ${f0(I.consumption)} assumed (range ${f0(I.consumption_range[0])}–${f0(I.consumption_range[1])})</td></tr></table></div>
          <p>${esc(I.read)}</p></div>
        <div class="card"><h2>Likely imports by crop and No. 11 price <span class="note">normal monsoon</span></h2>${nyT}
          <p class="note">Import parity = No. 11 × 22.0462 × USD/INR ÷ 10, raw basis; imports pay when ex-mill (white) covers it plus the London white premium and freight; full duty at ${f0(I.duty_pct)}%. "At Rs" is the ex-mill price at which that tonnage comes in. With no cap since 12 Dec 2026, the marginal cargo sets the Indian price, so a higher No. 11 lifts Indian prices and rations some demand rather than needing a policy step.</p></div></div>
      ${M.no11 ? `<div class="card" style="margin-top:12px"><h2>What India's uncapped imports mean for No. 11</h2>
        <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(160px,1fr))">
          ${kpi('India buys below', f1(I.breakeven_ny) + '¢/lb', `range ${f1(I.breakeven_ny_range[0])}–${f1(I.breakeven_ny_range[1])}¢ by hurdle; ±${f2(I.c_per_rs100)}¢ per Rs 100/qtl ex-mill`)}
          ${kpi('Net trade swing vs ' + M.no11.last_season, f0(M.no11.swing_vs_last) + ' lakh t', `${f0(M.likely)} imported, ${f0(M.no11.exports_last)} no longer exported`)}
          ${M.no11.share_world != null ? kpi('Share of world exports', f1(M.no11.share_world) + '%', `of ${f0(M.no11.world_exports)} lakh t (USDA, ${M.no11.world_year})`) : ''}
          ${kpi('Swing vs export peak', f0(M.no11.swing_vs_peak) + ' lakh t', `${M.no11.exports_peak_season}: ${f0(M.no11.exports_peak)} lakh t exported`)}</div>
        <div class="tbl" style="margin-top:8px"><table><tr><th class="l">No. 11, ¢/lb</th>${M.no11.curve.map(c => `<th>${f2(c.ny)}</th>`).join('')}</tr>
          <tr><td class="l">Likely Indian imports, lakh t (ISMA crop)</td>${M.no11.curve.map(c => `<td class="n"><b>${f0(c.likely)}</b></td>`).join('')}</tr>
          <tr><td class="l">Ex-mill at which they come in, Rs/qtl</td>${M.no11.curve.map(c => `<td class="n">${f0(c.domestic)}</td>`).join('')}</tr></table></div>
        <p>${esc(M.no11.read)}</p></div>` : ''}
      <div class="card" style="margin-top:12px"><h2>Likely imports by crop and 2027 monsoon <span class="note">lakh t, No. 11 at ${f2(I.ny)}¢</span></h2>${monT}
        <p class="note">Bold figure: likely imports; under it, the balance requirement at today's ex-mill, and the part above the 10 lakh t quota that comes in under Registration Certificates. A good 2027 monsoon lets the government accept a lower end-September stock because the 2027/28 crop follows; a poor one needs a bigger carry-out. Capped at what India can land and refine by 31 Jul 2027 (${f0(I.cap)} lakh t; record season ${f1(st.max_imports)}).</p></div>
      <div class="card" style="margin-top:12px"><h2>Likely imports by end-September 2027 stock and crop <span class="note">No. 11 at ${f2(I.ny)}¢</span></h2>${stT}
          <p class="note">How far India is willing to run stocks down drives the answer: each column is an end-September 2027 stock anchored on the history (lakh t at ${f0(I.consumption)} lakh t of consumption). The long-run low quartile and median come from surplus years and are shown for scale, not as targets.</p></div>
      <div class="card" style="margin-top:12px"><h2>History: imports and how low stocks have gone</h2>
          <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
            ${kpi('Record imports', f1(st.max_imports) + ' lakh t', `${st.max_imports_season}; this season\'s ceiling is landing capacity to 31 Jul (${f0(I.cap)})`)}
            ${kpi('Lowest closing stock', f1(st.min_closing) + ' lakh t', `30 Sep ${st.min_closing_season.slice(0, 2)}${st.min_closing_season.slice(5)}`)}
            ${kpi('Lowest in months of use', f2(st.min_months) + ' months', `${st.min_months_season}; low quartile ${f1(st.q1_months)}, median ${f1(st.median_months)} (${st.first}–${st.last})`)}</div>
          ${hT}
          <p class="note">Lakh tonnes, October–September seasons; low-stock seasons (under 2.5 months) in bold. Imports for domestic use (open general licence and quotas), not raws imported for re-export. Source: ${link(Hs.source, Hs.url)}. Duty-free episodes: 2009/10 (raws and whites, record), 2016/17 (5 lakh t raw TRQ), 2026/27 (10 lakh t raw TRQ to 31 Mar 2027, then no cap under Registration Certificates to 31 Jul 2027).</p></div>
      ${B ? `<details style="margin-top:8px"><summary>Balance arithmetic (secondary)</summary><div class="tbl"><table><tr><th class="l">Item</th><th>Lakh t</th><th class="l">Note</th><th class="l">Source</th></tr>
          ${B.rows.map(r => `<tr><td class="l">${esc(r.item)}</td><td class="n">${f1(r.value)}</td><td class="l">${esc(r.note)}</td><td class="l">${r.url ? link(r.source, r.url) : esc(r.source)}</td></tr>`).join('')}</table></div>
          <p class="note">"Imports needed to reach the norm" is balance arithmetic on the desk mid crop; the tables above show what is likely once prices and policy respond.</p></details>` : ''}
      <details><summary>Variables used</summary><ul>${M.variables.map(v => `<li class="note">${esc(v)}</li>`).join('')}</ul></details>`;
  }

  function crushChart(C, zoom) {
    const el = document.getElementById('swCrush');
    if (!C || !el) return;
    zoom = zoom ?? (C.days_into_season < 120);
    const reg = (document.getElementById('swCrushReg') || {}).value || 'IN';
    const P = reg === 'MH' ? C.chart.mh_points : C.chart.points, ss = Object.keys(P).filter(x => P[x].length).sort(), past = ss.filter(x => x !== C.season);
    const pc = ['#d0d0d0', '#b8b8b8', '#9a9a9a', PAL[5], PAL[3], PAL[2]].slice(-past.length);
    const xmax = zoom ? Math.max(92, C.days_into_season + 30) : 364;
    const day = t => { const d = new Date(Date.UTC(2001, 9, 1) + t * 864e5); return d.getUTCDate() + ' ' + MON[d.getUTCMonth()]; };
    const data = x => P[x].filter(q => q[0] <= xmax).map(q => ({ x: q[0], y: q[1] }));
    chart('swCrush', { type: 'line', data: { datasets: ss.map(x => x === C.season
      ? { label: x, data: data(x), borderColor: PAL[1], backgroundColor: PAL[1], borderWidth: 3, pointRadius: 3.5 }
      : { label: x, data: data(x), borderColor: pc[past.indexOf(x)], backgroundColor: pc[past.indexOf(x)], borderWidth: 1.4, pointRadius: 1.5 }) },
      options: { interaction: { mode: 'nearest', intersect: false },
        plugins: { tooltip: { callbacks: { title: it => it.length ? (it[0].parsed.x >= 364 ? 'Season final' : day(it[0].parsed.x)) : '' } } },
        scales: { x: { type: 'linear', min: 0, max: xmax, ticks: { stepSize: zoom ? 15 : 30.5, callback: v => v >= 364 ? 'Final' : day(Math.round(v)) } },
                  y: { min: 0, title: { display: true, text: 'lakh tonnes, season to date' } } } } });
  }

  // ---------- India: monthly domestic sales quota ----------
  const QEXPLAIN = `<div class="grid g2" style="margin-top:6px"><div>
    <p><b>What it is.</b> Since June 2018 the Department of Food and Public Distribution tells each of India's roughly 585 sugar mills how much sugar it may sell in the home market each month. Legally it is a stockholding order under the Sugar (Control) Order (2025, which replaced the 1966 order) and the Essential Commodities Act: everything above the release must stay in the mill's godown. The all-India "quota" is the sum of the mill orders, published around the 25th–30th for the next month.</p>
    <p><b>How it is set.</b> There is no published formula. The ministry starts from consumption in the same month a year earlier (about 23–25 lakh t), then adjusts for festivals (Diwali in October–November, summer demand in April–June), stocks, the pace of the crush and, above all, prices. Each mill's share follows its "notional stock" (opening stock plus sugar made), so the state split mirrors where cane is crushed: Maharashtra, Uttar Pradesh and Karnataka hold about four-fifths, and Maharashtra and Karnataka's shares rise from December as their crush peaks.</p>
    <p><b>The rules around it.</b> The release is a ceiling and, since February 2024, a floor too: a mill that sells under 90% of its quota has the next month cut in proportion, and since November 2026 it is capped at what it actually sold. Selling over the quota is deducted tonne for tonne later (106 mills in July 2024, about 132 in December 2024). Every sale is reported on the National Single Window portal and checked against GST invoices. The minimum price a mill may sell at is Rs 31/kg ex-mill, unchanged since February 2019; a government panel is reviewing it.</p></div><div>
    <p><b>Why it moves prices.</b> The quota is the valve between mill godowns and the market. A release below what the market expects (or below the same month last year) lets mills hold stock and firms ex-mill prices: the December 2018 cut and August 2019 (+Rs 50–60/qtl on the order) are textbook cases, as was March 2026 (22.5 against 23–23.5 expected; UP up Rs 10–15). A larger release weighs on prices, which is why mills protested September 2022's 23.5. Traders read it against three yardsticks: monthly consumption, the same month last year and the trade's own expectation.</p>
    <p><b>Why the link looks weak in the data.</b> The government sets the quota in response to prices, not the other way round. In surplus years it holds releases low to protect mill cash flow (early 2026, when season-to-date output ran about 18% ahead of the year before); when prices spike it releases more (September–November 2026). So bigger quotas often coincide with high prices, and the month-by-month correlation is small. The quota explains the direction of a policy push, not the price level, which the crop and stocks decide.</p>
    <p><b>What changed in 2026.</b> After ex-mill prices hit records in August (UP M/30 about Rs 5,400/qtl), the ministry switched to fortnightly releases from September with at least 40% (then 45%) to be sold in the first week, a 7-day dispatch rule, dealer registration and stock limits, all aimed at mills and traders holding sugar back. December returns to a single monthly release, but mills must sell all of it: at least 45% by 15 December and the rest in the second fortnight.</p></div></div>`;
  function quotaCard(Q) {
    if (!Q || !Q.rows || !Q.rows.length) return '';
    const L = Q.latest, rows = Q.rows.slice().reverse(), lmt = v => v == null ? '–' : f2(v);
    const yr = Q.rows.find(r => r.month === `${+L.month.slice(0, 4) - 1}${L.month.slice(4)}`);
    const SN = { mh: 'Maharashtra', up: 'Uttar Pradesh', ka: 'Karnataka', gj: 'Gujarat', tn: 'Tamil Nadu', other: 'Other states' };
    const st = Object.keys(SN).filter(k => L.states[k] != null || (yr && yr.states[k] != null));
    const S = Q.price_stats, G = Q.grid;
    const mname = m => new Date(m + '-15').toLocaleString('en-GB', { month: 'short', year: 'numeric' });
    const gridRows = Object.entries(G.seasons).reverse().map(([s, v]) => `<tr><td class="l">${s}</td>${v.map(x => `<td class="n">${x == null ? '–' : f1(x)}</td>`).join('')}<td class="n"><b>${G.totals[s] != null ? f1(G.totals[s]) : '–'}</b></td></tr>`).join('');
    const qHead = `<tr><th class="l">Month</th><th>Quota</th><th>Fortnights / extra</th><th>vs year ago</th><th>vs previous month</th><th>vs consumption</th><th>Maharashtra price, month avg</th><th>Price change on month</th><th class="l">Announced</th><th class="l" style="min-width:240px">Rule / note</th><th class="l">Source</th></tr>`;
    const qRow = r => `<tr><td class="l">${mname(r.month)}</td><td class="n"><b>${lmt(r.quota)}</b></td><td class="n">${r.h1 ? f2(r.h1) + ' + ' + f2(r.h2) : ''}${r.extra ? ' +' + f2(r.extra) + ' extra' : ''}</td><td class="n">${r.yoy != null ? sgn(r.yoy, 2) : '–'}</td><td class="n">${r.mom != null ? sgn(r.mom, 2) : '–'}</td><td class="n">${r.vs_cons_pct != null ? sgn(r.vs_cons_pct, 0, '%') : '–'}</td><td class="n">${r.mh_avg ? f0(r.mh_avg) : '–'}</td><td class="n">${r.mh_month_chg_pct != null ? sgn(r.mh_month_chg_pct, 1, '%') : '–'}</td><td class="l">${r.announced || ''}</td><td class="l">${esc(r.rule || '')}</td><td class="l">${link(r.source, r.url)}</td></tr>`;
    return `<div class="card" style="margin-top:12px"><h2>Monthly sales quota: how much sugar mills may sell at home</h2>
      <div class="grid g4">
        ${kpi(`Quota for ${mname(L.month)}`, lmt(L.quota) + ' lakh t', `${L.mom != null ? sgn(L.mom, 2) + ' vs previous month' : ''}${L.yoy != null ? '; ' + sgn(L.yoy, 2) + ' vs a year ago' : ''}`)}
        ${kpi('Against monthly consumption', L.vs_cons_pct != null ? sgn(L.vs_cons_pct, 1, '%') : '–', `consumption about ${f2(L.cons_month)} lakh t a month (season estimate ÷ 12)`)}
        ${kpi('Same month, previous 3 years', L.avg3 != null ? f2(L.avg3) + ' lakh t' : '–', L.avg3 != null ? sgn(L.quota - L.avg3, 2) + ' lakh t this year' : '')}
        ${kpi('Selling rule this month', L.h1 ? `${f2(L.h1)} + ${f2(L.h2)}` : 'monthly', esc(L.rule || ''))}</div>
      ${Q.next ? `<p><b>${mname(Q.next.month)}, first half:</b> ${f2(Q.next.h1)} lakh t may be sold from the 1st to the 15th (announced ${Q.next.announced}, ${link(Q.next.source, Q.next.url)}). The second half is set separately.${Q.next.ly_month ? ` The whole of ${mname(`${+Q.next.month.slice(0, 4) - 1}${Q.next.month.slice(4)}`)} was ${f2(Q.next.ly_month)}.` : ''}</p>` : ''}
      ${qRead(Q)}
      <details style="margin-top:10px"><summary><b>What the quota is, how it is set and why it moves prices</b></summary>${QEXPLAIN}</details>
      <div class="grid g2" style="margin-top:10px">
        <div><div style="position:relative;height:280px"><canvas id="swQuota"></canvas></div><p class="note">Monthly quota (bars) and Maharashtra S/30 ex-mill price, monthly average (line, right axis, Rs per quintal excl. GST, from the desk's daily collector).</p></div>
        <div>${st.length ? `<div class="tbl"><table><tr><th class="l">State</th><th>${mname(L.month)}</th>${yr ? `<th>${mname(yr.month)}</th><th>Change</th>` : ''}<th>Share</th></tr>
          ${st.map(k => `<tr><td class="l">${SN[k]}</td><td class="n"><b>${lmt(L.states[k])}</b></td>${yr ? `<td class="n">${lmt(yr.states[k])}</td><td class="n">${L.states[k] != null && yr.states[k] != null ? sgn(L.states[k] - yr.states[k], 2) : '–'}</td>` : ''}<td class="n">${L.states[k] != null ? f0(100 * L.states[k] / L.quota) + '%' : '–'}</td></tr>`).join('')}
          <tr><td class="l"><b>All India</b></td><td class="n"><b>${lmt(L.quota)}</b></td>${yr ? `<td class="n">${lmt(yr.quota)}</td><td class="n">${sgn(L.quota - yr.quota, 2)}</td>` : ''}<td class="n">100%</td></tr></table></div>
          <p class="note">Lakh tonnes. Each mill's share follows its production and stocks, so the state split mirrors where the cane is crushed: Maharashtra, Uttar Pradesh and Karnataka hold about four-fifths.</p>` : ''}
          ${S ? `<p><b>Does the quota move prices?</b> Across ${S.n} months with both numbers, when the quota was more than 0.5 lakh t above the same month a year earlier (${S.bigger_n} months), Maharashtra ex-mill prices changed a median ${sgn(S.bigger_med, 2, '%')} that month; when it was more than 0.5 lakh t below (${S.smaller_n} months), ${sgn(S.smaller_med, 2, '%')}. Correlation ${f2(S.corr)}.</p>` : ''}</div></div>
      <h3 style="margin-top:12px">Quota by month and season (lakh t, October–September)</h3>
      <div class="tbl"><table><tr><th class="l">Season</th>${G.months.map(m => `<th>${m}</th>`).join('')}<th>Season</th></tr>${gridRows}</table></div>
      <h3 style="margin-top:12px">Every order</h3>
      <div class="tbl"><table>${qHead}${rows.slice(0, 12).map(qRow).join('')}</table></div>
      <details><summary>Older orders (${rows.length - 12})</summary><div class="tbl"><table>${qHead}${rows.slice(12).map(qRow).join('')}</table></div></details>
      <p class="note">Quotas from the Department of Food and Public Distribution orders as reported (lakh tonnes); new orders are picked up automatically from ChiniMandi's reports${Q.collector ? ` (last check ${esc(Q.collector.run)})` : ''}. Consumption per month = the season's consumption estimate ÷ 12. Price columns need the desk's daily ex-mill series, which starts ${esc(Q.price_from || 'May 2023')} and is being extended back.</p></div>`;
  }
  function qRead(Q) {
    const L = Q.latest, s = Q.std, mn = new Date(L.month + '-15').toLocaleString('en-GB', { month: 'long', year: 'numeric' });
    const sameMonth = Q.rows.filter(r => r.month.slice(5) === L.month.slice(5) && r.month < L.month).slice(-4).reverse();
    return `<p style="margin-top:10px"><b>${mn}:</b> ${f2(L.quota)} lakh t${L.mom != null ? `, ${L.mom < 0 ? 'down' : 'up'} ${f2(Math.abs(L.mom))} on the month` : ''}${L.yoy != null ? ` and ${L.yoy < 0 ? 'down' : 'up'} ${f2(Math.abs(L.yoy))} on a year ago` : ''}.
      Same month in earlier years: ${sameMonth.map(r => `${r.month.slice(0, 4)} ${f1(r.quota)}`).join(', ')}.
      ${L.vs_cons_pct != null ? `That is ${f0(Math.abs(L.vs_cons_pct))}% ${L.vs_cons_pct >= 0 ? 'above' : 'below'} a month of consumption (about ${f1(L.cons_month)} lakh t).` : ''}
      ${s && s.ly != null ? `Season to date (${s.months} months of ${s.season}) the government has released ${f1(s.now)} lakh t against ${f1(s.ly)} in the same months last season.` : ''}
      ${L.rule ? `Rule: ${esc(L.rule)}.` : ''}</p>`;
  }
  function quotaChart(Q) {
    const el = document.getElementById('swQuota'); if (!el || !Q) return;
    const R = Q.rows.slice(-48);
    new Chart(el, { data: { labels: R.map(r => r.month), datasets: [
      { type: 'bar', label: 'Quota, lakh t', data: R.map(r => r.quota), backgroundColor: R.map(r => r.month === Q.latest.month ? PAL[1] : PAL[0]), yAxisID: 'y' },
      { type: 'line', label: 'Maharashtra S/30, Rs/qtl', data: R.map(r => r.mh_avg ?? null), borderColor: PAL[3], pointRadius: 0, borderWidth: 2, spanGaps: true, yAxisID: 'y1' }] },
      options: { maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'lakh t' } }, y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Rs/qtl' } } } } });
  }
  function histCard(H) {
    if (!H || !H.rows || !H.rows.length) return '';
    const wk = H.weekly.slice(-26).reverse();
    const gp = v => v == null ? '–' : sgn(v, 2);
    return `<div class="card" style="margin-top:12px"><h2>Indian domestic sugar in ¢/lb against New York and London <span class="note">${H.first} to ${H.last}</span></h2>
      ${H.n >= 20 ? '<div style="position:relative;height:300px"><canvas id="swInH"></canvas></div>' : ''}
      <div class="tbl" style="margin-top:8px"><table><tr><th class="l">Date</th><th>Maharashtra S/30, Rs/qtl</th><th>USD/INR</th><th>Maharashtra, ¢/lb</th><th>UP M/30, ¢/lb</th><th>No. 11 front, ¢/lb</th><th>No. 5 front, ¢/lb</th><th>India − No. 5</th><th>India − No. 11</th></tr>
        ${wk.map(r => `<tr><td class="l">${r.date}</td><td class="n">${f0(r.mh_rs)}</td><td class="n">${f2(r.inr)}</td><td class="n"><b>${f2(r.mh_c)}</b></td><td class="n">${f2(r.up_c)}</td><td class="n">${f2(r.sb_c)}</td><td class="n">${f2(r.w5_c)}</td><td class="n">${gp(r.gap_w5)}</td><td class="n">${gp(r.gap_sb)}</td></tr>`).join('')}</table></div>
      <p class="note">Last quote of each week, newest first${H.weekly.length > 26 ? ' (latest 26 weeks; the chart has every day)' : ''}. Ex-mill prices are per quintal (100 kg) excluding GST, at the mid of the quoted range; converted as Rs per quintal ÷ rupees per dollar ÷ 220.462 lb × 100. London No. 5 is in $/t ÷ 22.046.
        <b>How to read the gap:</b> India − No. 5 below zero means Indian white sugar at the mill is cheaper than London whites, so exports start to pay (before inland freight, port costs and the discount Indian plantation white takes against refined No. 5 quality); above zero, the home market pays more than the world and mills prefer to sell at home, even with an export quota. India − No. 11 shows how far domestic prices sit above the raw-sugar world price. Sources: ${esc(H.sources)}; history is added on every run of the collector.</p></div>`;
  }

  // ---------- Europe ----------
  function europe(el) {
    const E = W.europe, ec = E.ec || [], bw = E.beet_weather || [], pr = E.prices || [];
    const rv = r => `<tr><td class="l">${r.release_date}${age(r.release_date)}</td><td class="l">${esc(r.item)} ${r.season}</td><td class="n"><b>${f2(+r.value)}</b> ${r.unit}</td><td class="n">${r.prev_value !== '' ? f2(+r.prev_value) : '–'}</td><td class="l">${r.prev_release}</td><td class="n">${r.prev_value !== '' ? sgn(r.value - r.prev_value, 2) : '–'}</td><td class="l">${esc(r.note)}</td><td class="l">${link(r.source, r.url)}</td></tr>`;
    const sm = x => x == null ? '–' : fmt(x, 3);
    el.innerHTML = `<div class="grid g2">
        <div class="card"><h2>European Commission balance: what changed</h2><div class="tbl"><table><tr><th class="l">Release</th><th class="l">Item</th><th>Latest</th><th>Previous</th><th class="l">Previous release</th><th>Revision</th><th class="l">Note</th><th class="l">Source</th></tr>${ec.map(rv).join('')}</table></div>
          <p class="note">Revisions, not levels: each agency's balance differs, the direction of its changes is what the market trades.</p></div>
        <div class="card"><h2>EU white sugar price vs London No. 5</h2><div class="tbl"><table><tr><th class="l">Month</th><th>EU average €/t</th><th>Region 1</th><th>Region 2</th><th>Region 3</th><th>No. 5 front in €/t</th><th>EU over No. 5</th><th class="l">Source</th></tr>
          ${pr.map(p => `<tr><td class="l">${p.month}</td><td class="n"><b>${f0(p.eu_avg)}</b></td><td class="n">${f0(p.r1)}</td><td class="n">${f0(p.r2)}</td><td class="n">${f0(p.r3)}</td><td class="n">${f0(p.no5_eur)}</td><td class="n">${sgn(p.premium_eur, 0)}</td><td class="l">${link('EC price reporting, released ' + p.released, p.url)}</td></tr>`).join('')}</table></div>
          <p class="note">No. 5 = monthly average of the front contract (TradingView) converted at the month's average EUR/USD (Yahoo). Region 1: AT, CZ, DK, FI, HU, LT, PL, SE, SK; Region 2: BE, DE, FR, NL; Region 3: ES, HR, IT, RO. The EC publishes each month's price with about a six-week lag.</p></div></div>
      <div class="card" style="margin-top:12px"><h2>Beet regions: October rain and soil moisture</h2><div class="tbl"><table>
        <tr><th class="l" rowspan="2">Region</th><th colspan="4">October rain, mm</th><th colspan="4">Root-zone soil moisture (28–100 cm), m³/m³</th><th colspan="2">Last 30 days rain, mm</th></tr>
        <tr><th>2026</th><th>2025</th><th>2021–25</th><th>2011–25</th><th>2026</th><th>2025</th><th>2021–25</th><th>2011–25</th><th>Now</th><th>Normal</th></tr>
        ${bw.map(r => `<tr><td class="l">${esc(r.name)}</td><td class="n"><b>${f0(r.rain?.oct_2026)}</b></td><td class="n">${f0(r.rain?.oct_2025)}</td><td class="n">${f0(r.rain?.avg_2021_25)}</td><td class="n">${f0(r.rain?.avg_2011_25)}</td>
          <td class="n"><b>${sm(r.sm100?.oct_2026)}</b></td><td class="n">${sm(r.sm100?.oct_2025)}</td><td class="n">${sm(r.sm100?.avg_2021_25)}</td><td class="n">${sm(r.sm100?.avg_2011_25)}</td><td class="n">${f0(r.rain30?.now)}</td><td class="n">${f0(r.rain30?.avg_2011_25)}</td></tr>`).join('') || '<tr><td class="note">Beet-region history is fetched on the first workflow run.</td></tr>'}</table></div>
        <p class="note">ERA5 / ERA5-Land via Open-Meteo, one representative point per beet area (France north and centre, Lower Saxony, Saxony-Anhalt, Kujawy, Flevoland, Hesbaye, Haná). Late-season rain matters for lifting and for the sugar content of beet still in the ground; root-zone moisture shows how much of the summer drought is left. The JRC MARS bulletin (monthly) gives the official beet-yield forecast.</p></div>${foot()}`;
  }

  // ---------- Conab cane surveys, this season against last ----------
  function conabCane(el, J) {
    if (!el) return;
    const V = Object.values(J.cane), c = V[V.length - 1], S = V.filter(v => v.season === c.season), L = c.brazil.last_season ? c : V.filter(v => v.season < c.season).pop();
    const ls = (a, k) => c[a].last_season ? c[a].last_season[k] : L[a][k];
    const rows = [['Brazil cane, mt', 'brazil', 'cane_kt', 1000, 1], ['Centre-South cane, mt', 'cs', 'cane_kt', 1000, 1], ['Harvested area, m ha', 'brazil', 'area_kha', 1000, 2], ['Sugar content (ATR), kg/t', 'brazil', 'atr', 1, 1],
      ['Brazil sugar, mt', 'brazil', 'sugar_kt', 1000, 2], ['Centre-South sugar, mt', 'cs', 'sugar_kt', 1000, 2], ['Cane ethanol, bn L', 'brazil', 'cane_ethanol_ml', 1000, 2]];
    el.innerHTML = `<div class="card"><h2>Conab cane surveys, ${c.season}: Brazil sugar ${f2(c.brazil.sugar_kt / 1000)} mt</h2><div class="tbl"><table><tr><th class="l"></th>${S.map(v => `<th>Survey ${v.survey}${v.released ? '<br>' + v.released : ''}</th>`).join('')}<th>Change</th><th>Last season</th><th>vs last season</th></tr>
      ${rows.map(([n, a, k, d, dp]) => { const now = c[a][k] / d, pv = S.length > 1 ? S[S.length - 2][a][k] / d : null, l = ls(a, k) / d; return `<tr><td class="l">${n}</td>${S.map(v => `<td class="n">${v === c ? '<b>' : ''}${(v[a][k] / d).toFixed(dp)}${v === c ? '</b>' : ''}</td>`).join('')}<td class="n">${pv == null ? '–' : sgn(now - pv, dp)}</td><td class="n">${l.toFixed(dp)}</td><td class="n">${sgn(100 * (now / l - 1), 1)}%</td></tr>`; }).join('')}</table></div>
      <p class="note">Source: ${link('Conab', c.url || 'https://www.gov.br/conab')}. April–March season; cane for sugar and ethanol.</p></div>`;
  }

  // ---------- deliveries and revisions ----------
  async function deliveries(el) {
    const D = W.deliveries || [], R = W.revisions || [];
    const H = await getJSON('data/sugar/deliveries/sb_history.json').catch(() => null);
    const t = v => v ? fmt(+v / 1000, 0) + 'k t' : '–';
    const fig = { official: 'ICE notice', preliminary: 'traders, preliminary', approximate: 'traders, approximate', back_reference: 'later reference' };
    const firms = L => (L || []).map(f => `${f.largest ? '<b>' : ''}${esc(f.firm)}${f.largest ? '</b>' : ''}${f.lots ? ' ' + f0(f.lots) : f.tonnes ? ' ' + t(f.tonnes) : (/\d/.test(f.note || '') ? ` <span class="note">(${esc(f.note)})</span>` : '')}${f.sole ? ' (sole)' : ''}`).join('<br>') || '<span class="note">not reported</span>';
    const E = H ? H.expiries.filter(e => e.lots || e.tonnes) : [];
    const mx = Math.max(...E.map(e => e.lots || e.tonnes / H.lot_tonnes), 1);
    const bar = e => { const v = e.lots || e.tonnes / H.lot_tonnes; return `<div style="background:var(--accent,#4a7dbf);height:8px;width:${(100 * v / mx).toFixed(0)}%;opacity:${e.figure === 'official' ? 1 : .55}"></div>`; };
    const lead = side => (H.leaders[side] || []).slice(0, 8).map(a => `<tr><td class="l">${esc(a.firm)}</td><td class="n">${a.expiries}</td><td class="n">${a.largest}</td><td class="n">${a.sole || '–'}</td><td class="l">${a.last}</td></tr>`).join('');
    const bm = H ? Object.entries(H.by_month).map(([m, o]) => `<tr><td class="l">${m}</td><td class="n">${o.n}</td><td class="n">${f0(o.avg_lots)}</td><td class="n">${f0(o.min_lots)}</td><td class="n">${f0(o.max_lots)}</td></tr>`).join('') : '';
    const last = E[0];
    const sb = !H ? '<div class="card"><h2>Sugar No. 11 expiry deliveries</h2><p class="note">History file not built yet.</p></div>' : `
      <div class="grid g4">
        ${kpi('Latest expiry', last.label, `${f0(last.lots)} lots, ${t(last.tonnes)} (${fig[last.figure]})`)}
        ${kpi('Largest deliverer, latest', esc((last.deliverers.find(f => f.largest) || {}).firm || '–'), '')}
        ${kpi('Largest receiver, latest', esc((last.receivers.find(f => f.largest) || {}).firm || '–'), '')}
        ${kpi('Expiries in the history', H.n_expiries, `${H.first} to ${H.last}`)}</div>
      <div class="card" style="margin-top:12px"><h2>Sugar No. 11 expiry deliveries: who delivered and who received</h2><div class="tbl"><table>
        <tr><th class="l">Contract</th><th class="l">Expiry</th><th>Lots</th><th>Tonnes</th><th class="l" style="min-width:90px">Size</th><th class="l">Figure</th><th class="l">Origin / ports</th><th class="l">Deliverers (lots)</th><th class="l">Receivers (lots)</th><th>Expiry ¢/lb</th><th class="l">Source</th></tr>
        ${H.expiries.map(e => `<tr><td class="l"><b>${e.label}</b></td><td class="l">${e.expiry_date}</td><td class="n">${e.lots ? f0(e.lots) + (e.lots_derived ? '*' : '') : '–'}</td><td class="n">${t(e.tonnes)}</td><td class="l">${(e.lots || e.tonnes) ? bar(e) : ''}</td>
          <td class="l">${fig[e.figure] || esc(e.figure)}${e.auto ? ' <span class="note">(auto)</span>' : ''}</td><td class="l">${esc([e.origins, e.ports].filter(Boolean).join('; ')) || '–'}</td>
          <td class="l">${firms(e.deliverers)}</td><td class="l">${firms(e.receivers)}</td><td class="n">${e.expiry_settle_cents ? f2(e.expiry_settle_cents) : '–'}</td>
          <td class="l">${e.sources.slice(0, 2).map(s => link(s.source + (s.date ? ', ' + s.date : ''), s.url)).join('<br>')}</td></tr>`).join('')}</table></div>
        <p class="note">${esc(H.note)} Bold = largest on that side. * lots from tonnes (50.8 t a lot). Lighter bars are trader figures not yet matched to an ICE notice. Clearing members on the exchange notice are not shown. Built ${H.built}; new expiries are added automatically after each tender.</p></div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>Most often the largest receiver</h2><div class="tbl"><table><tr><th class="l">Firm</th><th>Expiries named</th><th>Largest</th><th>Sole</th><th class="l">Last named</th></tr>${lead('receiver')}</table></div></div>
        <div class="card"><h2>Most often the largest deliverer</h2><div class="tbl"><table><tr><th class="l">Firm</th><th>Expiries named</th><th>Largest</th><th>Sole</th><th class="l">Last named</th></tr>${lead('deliverer')}</table></div>
          <h2 style="margin-top:12px">Delivery size by contract month</h2><div class="tbl"><table><tr><th class="l">Month</th><th>Expiries</th><th>Average lots</th><th>Smallest</th><th>Largest</th></tr>${bm}</table></div></div></div>`;
    el.innerHTML = `${sb}<div id="swWS" style="margin-top:12px"></div><div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>What the agencies changed at their latest update</h2><div class="tbl"><table><tr><th class="l">Agency</th><th class="l">Item</th><th>Season</th><th>Latest</th><th class="l">Released</th><th>Previous</th><th class="l">Released</th><th>Change</th><th class="l">Source</th></tr>
          ${R.map(r => `<tr><td class="l"><b>${esc(r.agency)}</b></td><td class="l">${esc(r.item)}</td><td>${r.season}</td><td class="n">${f2(+r.value)} ${r.unit}</td><td class="l">${r.release_date}${age(r.release_date)}</td><td class="n">${r.prev_value !== '' ? f2(+r.prev_value) : '–'}</td><td class="l">${r.prev_release}</td><td class="n">${r.prev_value !== '' ? sgn(r.value - r.prev_value, 2) : '–'}</td><td class="l">${link(r.source, r.url)}${r.note ? `<div class="note">${esc(r.note)}</div>` : ''}</td></tr>`).join('')}</table></div>
          <p class="note">Shown as changes because each agency's level differs. USDA's country-by-country revisions appear on the World balance tab after each PSD update (May and November).</p></div></div>${foot()}`;
    if (typeof Deliveries !== 'undefined') await Deliveries.mount(document.getElementById('swWS'), 'WS');
  }

  async function mount(el, k) {
    await load();
    return ({ cane, india, europe, deliveries })[k](el);
  }
  return { mount, nextSeason };
})();
