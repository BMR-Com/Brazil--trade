// Cotton > China: crop progress and estimates (China Cotton Association surveys), cotton and cotton-yarn imports
// (China customs, UN Comtrade), domestic prices in ¢/lb vs ICE, Cotlook A landed and the Xinjiang target price.
// Data: data/china/cotton.json (models/china_cotton.py).
const ChinaCotton = (() => {
  let D = null, progKey = 'xinjiang_pick', impKey = 'yarn';
  const md = s => String(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
  const kpi = (l, v, s2) => `<div class="card kpi"><div class="lbl">${l}</div><div class="val">${v}</div><div class="sub">${s2}</div></div>`;
  const pct = (v, d = 1) => v == null ? '–' : sgn(v, d, '%');
  const dayLabel = d => { const t = new Date(Date.UTC(2001, 8, 1) + d * 864e5); return `${MON[t.getUTCMonth()]} ${t.getUTCDate()}`; };

  // Zhengzhou against New York (models/zce.py)
  const zName = c => `${{ F: 'January', H: 'March', K: 'May', N: 'July', U: 'September', X: 'November', Z: 'December' }[c[2]]} ${c.slice(3)}`, up = v => `${v >= 0 ? 'up' : 'down'} ${fmt(Math.abs(v), 1)}%`, dm = d => `${+d.slice(8)} ${MON[+d.slice(5, 7) - 1]}`;
  function zceCard(q) {
    const k = q.rank, read = k <= 25 ? 'a weak sign for New York over the next three months' : k >= 75 ? 'a supportive sign for New York over the next three months' : 'a neutral reading for New York';
    return `<div class="card"><h2>Zhengzhou against New York</h2>
      <p>Zhengzhou ${zName(q.contract)} settled at ${fmt(q.z, 0)} yuan a tonne on ${dm(q.z_date)}, ${up(q.z_d)} on the day${q.new_low ? ' and at its lowest in 60 sessions' : ''}. Over 60 sessions Zhengzhou is ${up(q.z_60)} and New York ${up(q.n_60)}.</p>
      <p>The margin for bringing New York cotton into China has gone from ${fmt(q.margin_20, 1)}¢ to ${fmt(q.margin, 1)}¢ a pound in 20 sessions. That is the ${k}${k % 100 > 10 && k % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][k % 10] || 'th'} percentile of three years, ${read}. When Chinese prices do not pay for imports, New York has tended to lose ground; when they pay well, it has tended to gain.</p>
      <p>A new low in Zhengzhou is not a sell signal by itself. New York has followed only when Zhengzhou kept falling.</p>
      ${q.sea?.z[1] >= 10 ? `<p>From this date to the end of ${q.sea.to}, the same Zhengzhou contract month rose in ${q.sea.z[0]} of the last ${q.sea.z[1]} years, with a middle result of ${sgn(q.sea.z[2], 1, '%')}. New York rose in ${q.sea.n[0]} of ${q.sea.n[1]}.</p>` : ''}
      <div class="grid g2"><div><h3>This year, first session = 100</h3><div class="chart"><canvas id="cZceY"></canvas></div></div><div><h3>Import margin, ¢ a pound</h3><div class="chart"><canvas id="cZceM"></canvas></div></div></div>
      <div class="tbl"><table class="plain"><thead><tr><th class="l">Zhengzhou, yuan a tonne</th>${q.curve.map(r => `<th>${zName(r.c).slice(0, 3)} ${r.c.slice(5)}</th>`).join('')}</tr></thead><tbody><tr><td class="l">Settlement</td>${q.curve.map(r => `<td><b>${fmt(r.px, 0)}</b></td>`).join('')}</tr><tr><td class="l">Five sessions</td>${q.curve.map(r => `<td>${sgn(r.w, 0)}</td>`).join('')}</tr></tbody></table></div>
      <p class="note">Margin is the most active Zhengzhou contract without 9% tax, less the second New York month with 1% quota duty. Freight and port costs are left out, so the rank matters more than the level. Contract rolls are removed from the price lines. New York as of ${dm(q.n_date)}.</p></div>`;
  }
  function zceCharts(q) {
    const l = (label, data, borderColor, x = {}) => ({ label, data, borderColor, borderWidth: 1.8, pointRadius: 0, ...x });
    chart('cZceY', { type: 'line', data: { labels: q.year.d, datasets: [l('Zhengzhou', q.year.z, '#c0392b'), l('New York', q.year.n, '#2c6fbb')] } });
    chart('cZceM', { type: 'line', data: { labels: q.m.d, datasets: [l('Margin', q.m.v, '#2f6b3a'), l('Middle half of three years', q.m.hi, 'rgba(47,107,58,.25)', { borderWidth: 0, backgroundColor: 'rgba(47,107,58,.13)', fill: '+1' }), l('_', q.m.lo, 'transparent')] }, options: { plugins: { legend: { labels: { filter: x => x.text !== '_' } } } } });
  }
  // landed cost, stocks and imports (models/china_landed.py)
  const yn = v => fmt(v, 0), ps = a => a.map(t => `<p>${t}</p>`).join(''), mt = v => fmt(v / 100, 2);
  function costCard(o) {
    return `<div class="card"><h2>What foreign cotton costs in China</h2>${ps(o.t_cost)}
      <div class="tbl"><table class="plain"><thead><tr><th class="l">Way in</th><th>Duty</th><th>Landed cost,<br>yuan a tonne</th><th>Gain on<br>China spot</th><th>Gain on<br>Zhengzhou ${o.zm}</th><th>${o.lead} New York<br>to break even</th></tr></thead><tbody>
      ${o.routes.map(r => `<tr><td class="l">${r.n}<br><span class="note">${r.vol}</span></td><td>${fmt(r.d, 0)}%</td><td><b>${yn(r.y)}</b></td><td>${sgn(r.spot, 0)}</td><td>${sgn(r.fut, 0)}</td><td>${fmt(r.be, 1)}¢</td></tr>`).join('')}</tbody></table></div>
      ${o.orig?.rows?.length ? `<h3>By origin, inside the quota</h3><div class="tbl"><table class="plain"><thead><tr><th class="l">Cotton</th><th>Basis on<br>${o.lead}, ¢</th><th class="l">As of</th><th>Delivered,<br>¢</th><th>Landed cost,<br>yuan a tonne</th><th>Gain on<br>China spot</th><th>${o.lead} New York<br>to break even</th></tr></thead><tbody>${o.orig.rows.map(r => `<tr><td class="l">${r.n}</td><td>${sgn(r.b, 2)}</td><td class="l">${dm(r.d)}</td><td>${fmt(r.cnf, 2)}</td><td><b>${yn(r.y)}</b></td><td>${sgn(r.spot, 0)}</td><td>${fmt(r.be, 1)}¢</td></tr>`).join('')}</tbody></table></div>
      <h3>Basis over New York, ¢ a pound</h3><div class="chart"><canvas id="cCnBas"></canvas></div>
      <p class="note">Brazil and Australia are dealers' offers for cotton in bond at Chinese ports, against the contract named in each offer; stock being cleared can sit well below the price of new shipments. US cotton is updated daily: USDA's spot price for the Memphis and eastern markets plus the latest gap to USDA's price delivered to the Far East, which USDA gives by month. The daily figure is usually within 2¢ of USDA's. The US landed cost includes the 10% extra duty.</p>` : ''}
      <h3>China's spot price less the landed cost, yuan a tonne</h3><p>${o.t_gap}</p><div class="chart"><canvas id="cCnGap"></canvas></div>
      <p class="note">Same average import quality in every row: ${fmt(o.m, 2)}¢ a pound delivered to a Chinese port on ${dm(o.px_date)}, freight included. The cost adds duty, 9% VAT on price plus duty, and 200 yuan of port charges. China spot is the China Cotton Index 3128B, ${yn(o.cc)} yuan on ${dm(o.asof)}; Zhengzhou ${o.zm} settled at ${yn(o.z)}; New York ${o.lead} at ${fmt(o.fut, 2)}¢ on ${dm(o.ny_date)}. Quota goes to mills with 50,000 spindles or more, and a third of it to state traders. Cotton kept in bond for yarn that is exported pays neither duty nor VAT. Duty rules as of ${dm(o.policy_date)}. The chart uses the Cotlook A price by month and the VAT rate of the time.</p></div>`;
  }
  function stockCard(o) {
    const S = o.stock, m = MON[+S.month.slice(5) - 1], N = Object.keys(S.s).sort(), d = (a, b) => sgn((a - b) / 100, 2);
    return `<div class="card" style="margin-top:12px"><h2>Is China oversupplied?</h2>${ps(o.t_stock)}
      <div class="grid g2"><div>${o.sup ? `<div class="tbl"><table class="plain"><thead><tr><th class="l">Million tonnes, end-${m}</th><th>${N.at(-1)}</th><th>${N.at(-2)}</th><th>Change</th></tr></thead><tbody>${o.sup.rows.map((r, i, a) => { const b = i === a.length - 1 ? ['<b>', '</b>'] : ['', '']; return `<tr><td class="l">${b[0]}${r[0]}${b[1]}</td><td>${b[0]}${mt(r[1])}${b[1]}</td><td>${mt(r[2])}</td><td>${d(r[1], r[2])}</td></tr>`; }).join('')}
      <tr><td class="l">Stocks at the end of July, same use as last season</td><td>${mt(o.sup.end)}</td><td>${mt(o.sup.end_l)}</td><td>${d(o.sup.end, o.sup.end_l)}</td></tr></tbody></table></div>` : ''}</div>
      <div><h3>Commercial stocks at month end, million tonnes</h3><div class="chart"><canvas id="cCnStk"></canvas></div></div></div>
      <p class="note">China Cotton Association month-end surveys: commercial stocks are cotton held by ginners, traders and bonded warehouses; mill stocks are cotton at spinners. State reserve stocks are not published and are left out. Crop and inspection figures are the association's.</p></div>`;
  }
  function importCard(o) {
    const e = o.est, r = (a, b, c = '') => `<tr><td class="l">${a}</td><td>${b}</td><td class="l">${c}</td></tr>`;
    return `<div class="card" style="margin-top:12px"><h2>How much China may import</h2>${ps(o.t_est)}
      <div class="grid g2"><div><h3>Imports ${e.my}, August to July, thousand tonnes</h3><div class="tbl"><table class="plain"><tbody>
        ${r(`Arrived by end-${e.to}`, `<b>${yn(e.done)}</b>`, `${yn(e.done_ly)} a year earlier`)}${r('Desk estimate', `<b>${yn(e.base)}</b>`, `${yn(e.lo)} to ${yn(e.hi)}`)}${r('If the state reserve restocks', `<b>${yn(e.state)}</b>`, `up to ${yn(e.state_hi)}`)}${r('USDA', yn(e.usda))}${r('China Cotton Association', yn(e.cca))}</tbody></table></div></div>
      <div><h3>Imports by calendar year against the quota issued</h3><div class="chart"><canvas id="cCnYrs"></canvas></div></div></div>
      <p class="note">Imports are China customs figures in thousand tonnes; the last bar runs to ${o.years.part}. Quota is the 894 thousand tonnes China must offer each year at 1% duty plus the extra quota it chose to issue; 2012 to 2014 are USDA estimates. US sales are from USDA's weekly report to ${dm(e.us_week)}.</p></div>`;
  }
  function landedCharts(o) {
    const G = o.gap, S = o.stock, N = Object.keys(S.s).sort().slice(-4), zero = { grid: { color: c => c.tick.value === 0 ? '#8a948c' : '#ebe9e0' } };
    chart('cCnGap', { type: 'line', data: { labels: G.d, datasets: [{ label: 'With quota, 1% duty', data: G.q, borderColor: '#2f6b3a', pointRadius: 0 }, { label: 'Without quota, 40% duty', data: G.n, borderColor: '#c0392b', pointRadius: 0 }] }, options: { scales: { y: zero } } });
    if (o.orig?.rows?.length) chart('cCnBas', { type: 'line', data: { datasets: Object.entries(o.orig.s).map(([label, v], i) => ({ label, data: v.map(p => ({ x: Date.parse(p[0]), y: p[1] })), borderColor: ['#2f6b3a', '#2c6fbb', '#c0392b'][i], borderWidth: 1.8, pointRadius: 2 })) }, options: { scales: { x: { type: 'linear', min: Date.parse('2025-01-01'), ticks: { maxTicksLimit: 9, callback: v => { const t = new Date(v); return `${MON[t.getUTCMonth()]} ${t.getUTCFullYear()}`; } } } } } });
    chart('cCnStk', { type: 'line', data: { labels: S.m, datasets: N.map((n, i) => { const last = i === N.length - 1, prev = i === N.length - 2; return { label: n, data: S.s[n].map(v => v == null ? null : v / 100), spanGaps: true, borderColor: last ? '#c0392b' : prev ? '#2c6fbb' : '#9aa39c', borderWidth: last ? 2.6 : 1.5, pointRadius: last ? 3 : 0 }; }) }, options: { scales: { y: { min: 0 } } } });
    chart('cCnYrs', { type: 'bar', data: { labels: o.years.y, datasets: [{ type: 'line', label: 'Quota issued', data: o.years.quota, borderColor: '#24352b', borderWidth: 2, stepped: 'middle', pointRadius: 0 }, { label: 'Imports', data: o.years.kt, backgroundColor: o.years.y.map((y, i, a) => i === a.length - 1 ? '#c0392b' : '#9fb8a5') }] }, options: { scales: { x: { ticks: { maxTicksLimit: 15 } } } } });
  }
  // crop size from the inspection count (models/china_crop.py)
  function cropCard(o) {
    const pc = v => `<span style="color:${v < 0 ? '#c0392b' : '#2f6b3a'}">${sgn(v, 1)}%</span>`;
    return `<div class="card" id="cnCrop" style="margin-bottom:12px"><h2>How big is China's ${o.season} crop?</h2>${ps(o.t)}
      <div class="tbl"><table class="plain"><thead><tr><th class="l">What we looked at</th><th class="l">What it shows this season</th></tr></thead><tbody>${o.rows.map(r => `<tr><td class="l"><b>${r[0]}</b>${r[2] == null ? '' : `<br>${fmt(r[2], 2)} million`}</td><td class="l" style="white-space:normal">${r[1]}</td></tr>`).join('')}<tr><td class="l"><b>Desk estimate<br>${fmt(o.est, 2)} million</b></td><td class="l" style="white-space:normal">All of the above, with more weight on what worked best in past seasons</td></tr></tbody></table></div>
      <div class="grid g2" style="margin-top:12px"><div><h3>Cotton inspected since the start of the season, million tonnes</h3><div class="chart"><canvas id="cCnIns"></canvas></div></div>
      <div><h3>Xinjiang: days above 37°C in July and August</h3><div class="chart"><canvas id="cCnHeat"></canvas></div></div></div>
      <h3>Crop estimates, million tonnes</h3><div class="tbl"><table class="plain"><thead><tr><th class="l">Source</th><th>${o.last}</th><th>${o.season}</th><th>Change</th></tr></thead><tbody>${o.ag.map((r, i) => `<tr><td class="l">${i ? r[0] : `<b>${r[0]}</b>`}</td><td>${fmt(r[1], 2)}</td><td><b>${fmt(r[2], 2)}</b></td><td>${pc(r[3])}</td></tr>`).join('')}</tbody></table></div>
      <p class="note">Nearly all Chinese cotton is weighed and graded by the state after ginning, so the count shows what was really produced. The desk estimate is the season's total inspections; other sources measure the crop in their own way, so compare the changes rather than the levels. Counts from the China Fibre Quality Monitoring Centre, to ${dm(o.date)}; harvest dates from the China Cotton Association; weather from NASA POWER for seven cotton districts, weighted by output. 2022/23 is not shown because Covid controls delayed ginning.</p></div>`;
  }
  // textile demand (models/china_demand.py)
  function demandCard(o) {
    return `<div class="card" style="margin-bottom:12px"><h2>Is China's textile industry using more cotton?</h2>${ps(o.t)}<div class="grid g2"><div><div class="tbl"><table class="plain"><thead><tr><th class="l"></th><th>Latest</th><th class="l">Period</th><th>On the year</th></tr></thead><tbody>${o.rows.map(r => `<tr><td class="l">${r[0]}</td><td>${r[1]}</td><td class="l">${r[2]}</td><td style="color:${r[3] < 0 ? '#c0392b' : '#2f6b3a'}">${sgn(r[3], 1)}%</td></tr>`).join('')}</tbody></table></div></div>
      <div><h3>Change on the year, %</h3><div class="chart"><canvas id="cCnDem"></canvas></div></div></div>
      <p class="note">Yarn output and factory profits from the National Bureau of Statistics, trade from China customs, some as reported by the China Cotton Association. Profits cover firms with sales above 20 million yuan. January to March is left out of the export line because the New Year holiday moves.</p></div>`;
  }
  function cropChart(o) {
    const N = Object.keys(o.series), C = ['#9aa39c', '#b98a2f', '#2c6fbb', '#c0392b'], k = N.length;
    const st = [[30, 'Oct'], [61, 'Nov'], [91, 'Dec'], [122, 'Jan'], [153, 'Feb']];
    chart('cCnHeat', { type: 'bar', data: { labels: o.heat.y, datasets: [{ label: 'Days above 37°C', data: o.heat.d, backgroundColor: o.heat.y.map((y, i, a) => i === a.length - 1 ? '#c0392b' : '#c9b8a0') }] }, options: { plugins: { legend: { display: false } }, scales: { y: { min: 0 } } } });
    chart('cCnIns', { type: 'line', data: { datasets: N.map((n, i) => ({ label: `${n}/${String(+n + 1).slice(2)}`, data: o.series[n].map(p => ({ x: p[0], y: p[1] })), borderColor: C[4 - k + i], borderWidth: i === k - 1 ? 3 : 1.6, pointRadius: i === k - 1 ? 2.5 : 0 })) },
      options: { scales: { x: { type: 'linear', min: 30, max: 170, afterBuildTicks: a => { a.ticks = st.map(t => ({ value: t[0] })); }, ticks: { autoSkip: false, callback: v => (st.find(t => t[0] === v) || [])[1] || '' } }, y: { min: 0 } }, plugins: { tooltip: { callbacks: { title: a => { const t = new Date(Date.UTC(2025, 8, 1) + a[0].parsed.x * 864e5); return `${t.getUTCDate()} ${MON[t.getUTCMonth()]}`; } } } } } });
  }
  async function mount(el) {
    el.innerHTML = '<div class="card"><p class="note">Loading China cotton…</p></div>';
    D = await getJSON('data/china/cotton.json').catch(() => null);
    if (!D || !D.brief) {   // a failed build never overwrites cotton.json, but fall back to the last dated copy just in case
      const ix = await getJSON('data/china/history/index.json').catch(() => null);
      if (ix?.latest) D = await getJSON('data/china/history/' + ix.latest).catch(() => null);
    }
    if (!D) { el.innerHTML = '<div class="card"><p class="note">China cotton data not built yet.</p></div>'; return; }
    const E = D.estimates || {}, P = D.progress || {}, I = D.imports || {}, X = D.prices || {}, L = X.latest || {};
    const xj = P.latest?.xinjiang_pick, ya = I.yarn, co = I.cotton;
    const Q = await getJSON('data/china/zce.json').catch(() => null), B = await getJSON('data/china/landed.json').catch(() => null), Y = await getJSON('data/china/crop.json').catch(() => null), Z = await getJSON('data/china/demand.json').catch(() => null);
    el.innerHTML = `${Y ? cropCard(Y) : ''}${Z && Z.rows.length ? demandCard(Z) : ''}${B ? costCard(B) + stockCard(B) + importCard(B) : ''}${Q ? `<div${B ? ' style="margin-top:12px"' : ''}>${zceCard(Q)}</div>` : ''}
      <div class="card"${Q || B ? ' style="margin-top:12px"' : ''}><h2>China cotton brief</h2>
        ${D.brief.map(b => `<p><b>${b.h}.</b> ${md(b.t)}</p>`).join('')}
        <p class="note">Updated ${D.generated}. Sources: China Cotton Association surveys and price indices (${a(D.sources.cca, 'china-cotton.org')}), China customs monthly bulletin (${a(D.sources.gacc, 'GACC')}),
        UN Comtrade (origins), Zhengzhou CF/CY and ICE from TradingView, USDA PSD. Rule-based read; research use only.</p></div>
      <div class="grid g4" style="margin-top:12px">
        ${kpi('CCA crop estimate', E.latest ? `${fmt(E.latest.prod_kt / 1000, 2)} mt` : '–', E.latest ? `${E.latest.survey} survey · last season ${fmt((E.last_year_final_kt || 0) / 1000, 2)} mt · projected final ${E.projection ? fmt(E.projection.kt / 1000, 2) : '–'}` : '')}
        ${kpi('Xinjiang picking', xj ? `${fmt(xj.pct, 1)}%` : '–', xj ? `at ${xj.obs} · last year ${fmt(xj.last_year, 1)}% · avg ${fmt(xj.avg5, 1)}%` : '')}
        ${kpi('Cotton yarn imports YTD', ya ? `${fmt(ya.ytd_kt[ya.year], 0)} kt` : '–', ya ? `Jan–${MON[ya.last_month - 1]} ${ya.year}: ${pct(ya.ytd_yoy_pct)} y/y · ${pct(ya.ytd_vs_avg5_pct)} vs 5-yr avg` : '')}
        ${kpi('CCIndex 3128B', L.cc ? `${fmt(L.cc_clb, 1)}¢/lb` : '–', L.cc ? `${fmt(L.cc, 0)} yuan/t · ${sgn(L.cc_vs_target, 0)} vs 18,600 target · ${sgn(L.imp_margin_1pct, 0)} vs imports (1% duty)` : '')}
      </div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>Picking and selling progress by season</h2><div class="ctrls" id="cnProgSel"></div><div class="chart"><canvas id="cCnProg"></canvas></div>
          <p class="note" id="cnProgNote"></p></div>
        <div class="card"><h2>CCA crop estimate by survey (mt)</h2><div class="chart"><canvas id="cCnEst"></canvas></div>
          <p class="note">China Cotton Association monthly farm surveys (Jul–Nov). Bold line: this season. Dots at December: the association's final figure where published.</p></div>
      </div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>Imports by month (China customs, thousand t)</h2><div class="ctrls" id="cnImpSel"></div><div class="chart"><canvas id="cCnImp"></canvas></div>
          <p class="note" id="cnImpNote"></p></div>
        <div class="card"><h2>Year to date by year (thousand t)</h2><div class="chart"><canvas id="cCnYtd"></canvas></div>
          <p class="note" id="cnYtdNote"></p></div>
      </div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>Cumulative imports (thousand t)</h2><div class="ctrls" id="cnCumSel"></div><div class="chart"><canvas id="cCnCum"></canvas></div>
          <p class="note" id="cnCumNote"></p></div>
        <div class="card"><h2>USDA check: marketing-year imports and mill use</h2><div class="tbl" id="cnUsda"></div><p class="note" id="cnUsdaNote"></p></div>
      </div>
      <div class="card" style="margin-top:12px" id="cnPolyCard"><h2>Cotton vs polyester in China (weekly)</h2><div class="chart"><canvas id="cCnPoly"></canvas></div><p class="note" id="cnPolyNote"></p></div>
      <div class="card" style="margin-top:12px"><h2>Demand pulled into the countries that sell China yarn</h2><div class="tbl" id="cnOrgD"></div><p class="note" id="cnOrgDNote"></p></div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>China vs world prices (¢/lb, weekly)</h2><div class="ctrls" id="cnPxSel"></div><div class="chart"><canvas id="cCnPx"></canvas></div>
          <p class="note">CCIndex 3128B (spot, delivered to mill) and Zhengzhou cotton front month converted at USD/CNY; both include 9% VAT, shown ex-VAT with the toggle. Target price: 18,600 yuan/t, Xinjiang, 2026–28.</p></div>
        <div class="card"><h2>Target-price gap and spinning margin (yuan/t)</h2><div class="chart"><canvas id="cCnMg"></canvas></div>
          <p class="note">Target-price gap = CCIndex 3128B minus 18,600 (below zero: Xinjiang growers receive the difference as subsidy). Spinning margin proxy = Zhengzhou yarn (CY) minus cotton (CF).</p></div>
      </div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>Crop estimates by source (thousand t)</h2><div class="tbl" id="cnEstTbl"></div>
          <p class="note">September survey and last survey: China Cotton Association. CCA final: the association's published final / balance-sheet production. NBS: National Bureau of Statistics. USDA: PSD (480-lb bales converted). Agencies differ in level; compare revisions.</p></div>
        <div class="card"><h2>Where China's yarn comes from (HS 5205, share %)</h2><div class="tbl" id="cnOrg"></div>
          <p class="note">UN Comtrade (latest year China has reported). Sept 2026 per trade press: Vietnam 46%, India 16%, Pakistan 12%, Uzbekistan 8.5%.</p></div>
      </div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>China grain and fibre imports, year to date (customs, thousand t)</h2><div class="tbl" id="cnGr"></div></div>
        <div class="card"><h2>Seed-cotton price paid to farmers (yuan/kg, CCA surveys)</h2><div class="chart"><canvas id="cCnSeed"></canvas></div></div>
      </div>`;
    if (Q) zceCharts(Q); if (B) landedCharts(B);
    if (Y) cropChart(Y);
    if (Z && Z.rows.length) chart('cCnDem', { type: 'line', data: { labels: Z.m.map(m => `${MON[+m.slice(5) - 1]} ${m.slice(2, 4)}`), datasets: [{ label: 'Textile and apparel exports', data: Z.exp, borderColor: '#2c6fbb', pointRadius: 2, spanGaps: false }, { label: 'Yarn output', data: Z.yarn, borderColor: '#c0392b', pointRadius: 2, spanGaps: true }] }, options: { scales: { y: { grid: { color: c => c.tick.value === 0 ? '#8a948c' : '#ebe9e0' } } } } });
    for (const f of [progress, estimates, imports, cumulative, usdaCheck, originDemand, polyester, prices, tables]) { try { f(); } catch (e) { console.error('china', f.name, e); } }
  }
  const a = (u, l) => `<a href="${u}" target="_blank" rel="noopener">${l} ↗</a>`;

  function progress() {
    const S = D.progress?.series || {};
    const keys = [['xinjiang_pick', 'Xinjiang picking'], ['xinjiang_sell', 'Xinjiang selling'], ['national_pick', 'National picking'], ['national_sell', 'National selling']].filter(k => S[k[0]]);
    const draw = () => {
      $('#cnProgSel').innerHTML = keys.map(([k, l]) => `<button class="btn ${k === progKey ? 'on' : ''}" data-k="${k}">${l}</button>`).join(' ');
      $$('#cnProgSel button').forEach(b => b.onclick = () => { progKey = b.dataset.k; draw(); });
      const ser = S[progKey] || {}; const yrs = Object.keys(ser).map(Number).sort().filter(y => y >= Math.max(...Object.keys(ser).map(Number)) - 6);
      const cy = yrs.at(-1);
      chart('cCnProg', { type: 'line', data: { datasets: yrs.map((y, i) => ({ label: String(y), data: ser[y].map(p => ({ x: p[0], y: p[1] })),
        borderColor: y === cy ? '#c0392b' : y === cy - 1 ? '#2c6fbb' : PAL[(i + 2) % PAL.length], borderWidth: y === cy ? 2.6 : 1.2, pointRadius: y === cy ? 4 : 2, tension: .2 })) },
        options: { scales: { x: { type: 'linear', min: 0, max: 120, ticks: { callback: v => dayLabel(v) } }, y: { min: 0, max: 100, title: { display: true, text: '% of crop' } } },
          plugins: { tooltip: { callbacks: { title: it => dayLabel(it[0].parsed.x) } } } } });
      const z = D.progress.latest?.[progKey];
      $('#cnProgNote').innerHTML = z ? `${z.season}: ${fmt(z.pct, 1)}% at ${z.obs}; same date last year ${fmt(z.last_year, 1)}%, average of ${z.n_avg} earlier seasons ${fmt(z.avg5, 1)}% (interpolated between survey dates). China Cotton Association farm surveys (Xinjiang mid-month, national month-end).` : '';
    };
    if (keys.length) draw();
  }

  function estimates() {
    const E = D.estimates; if (!E) return;
    const yrs = Object.keys(E.paths).map(Number).sort().slice(-6); const cy = yrs.at(-1);
    const mx = s => { const [y, m] = s.split('-').map(Number); return m + (y - 0) * 0; };
    chart('cCnEst', { type: 'line', data: { datasets: [
      ...yrs.map((y, i) => ({ label: String(y), data: E.paths[y].filter(p => +p[0].slice(0, 4) === y && +p[0].slice(5, 7) >= 6).map(p => ({ x: mx(p[0]), y: p[1] / 1000 })),
        borderColor: y === cy ? '#c0392b' : y === cy - 1 ? '#2c6fbb' : PAL[(i + 2) % PAL.length], borderWidth: y === cy ? 2.6 : 1.2, pointRadius: 3 })),
      { label: 'CCA final', type: 'scatter', data: yrs.filter(y => E.finals?.[y] && y < cy).map(y => ({ x: 12, y: E.finals[y] / 1000 })), backgroundColor: '#333', pointRadius: 4 }] },
      options: { scales: { x: { type: 'linear', min: 6, max: 12.4, ticks: { stepSize: 1, callback: v => MON[v - 1] || '' } }, y: { title: { display: true, text: 'million t' } } } } });
  }

  function imports() {
    const I = D.imports; if (!I) return;
    const keys = [['yarn', 'Cotton yarn'], ['cotton', 'Raw cotton'], ['fibre', 'Cotton + yarn (lint eq.)']].filter(k => I[k[0]]);
    const draw = () => {
      $('#cnImpSel').innerHTML = keys.map(([k, l]) => `<button class="btn ${k === impKey ? 'on' : ''}" data-k="${k}">${l}</button>`).join(' ');
      $$('#cnImpSel button').forEach(b => b.onclick = () => { impKey = b.dataset.k; draw(); });
      const x = I[impKey]; const yrs = Object.keys(x.monthly_kt).map(Number).sort(); const cy = yrs.at(-1);
      chart('cCnImp', { type: 'line', data: { labels: MON, datasets: yrs.map((y, i) => ({ label: String(y), data: x.monthly_kt[y], spanGaps: false,
        borderColor: y === cy ? '#c0392b' : y === cy - 1 ? '#2c6fbb' : PAL[(i + 2) % PAL.length], borderWidth: y === cy ? 2.6 : 1.1, pointRadius: y === cy ? 3 : 0 })) },
        options: { scales: { y: { min: 0, title: { display: true, text: 'thousand t' } } } } });
      $('#cnImpNote').innerHTML = `Jan–${MON[x.last_month - 1]} ${x.year}: ${fmt(x.ytd_kt[x.year], 0)} kt (${pct(x.ytd_yoy_pct)} y/y; 5-yr avg ${fmt(x.avg5_kt, 0)} kt). Customs publishes quantities in 10,000 t, so single months are ±10 kt; Jan–Feb are often released together.
        ${impKey === 'yarn' ? 'Customs "cotton yarn" covers pure and blended yarn (HS 5204–5207).' : impKey === 'fibre' ? `Raw cotton plus yarn counted as lint (yarn ×${I.combined?.factor || 1.1}).` : ''}`;
      const ys = Object.keys(x.ytd_kt).map(Number).sort();
      chart('cCnYtd', { type: 'bar', data: { labels: ys, datasets: [
        { label: `Jan–${MON[x.last_month - 1]}`, data: ys.map(y => x.ytd_kt[y]), backgroundColor: ys.map(y => y === cy ? '#c0392b' : '#9fb8a5') },
        { label: 'Full year', data: ys.map(y => x.full_kt[y] ?? null), backgroundColor: '#d9d9d9' }] }, options: { scales: { y: { title: { display: true, text: 'thousand t' } } } } });
      const cb = I.combined?.by_year || {};
      $('#cnYtdNote').innerHTML = Object.keys(cb).length ? `Cotton + yarn as lint (yarn ×${I.combined.factor}), Jan–${MON[I.combined.through_month - 1]}: ${Object.keys(cb).sort().map(y => `${y} ${fmt(cb[y].total, 0)} kt`).join(' · ')}.` : '';
    };
    if (keys.length) draw();
  }

  let cumKey = 'cotton', cumBasis = 'my';
  function cumulative() {
    const C = D.imports?.cumulative; if (!C) return;
    const draw = () => {
      $('#cnCumSel').innerHTML = [['cotton', 'Raw cotton'], ['yarn', 'Cotton yarn'], ['fibre', 'Cotton + yarn']].filter(([k]) => C[k]).map(([k, l]) => `<button class="btn ${k === cumKey ? 'on' : ''}" data-k="${k}">${l}</button>`).join(' ') + ' &nbsp; ' +
        [['my', 'Marketing year Aug–Jul'], ['calendar', 'Calendar year']].map(([k, l]) => `<button class="btn ${k === cumBasis ? 'on' : ''}" data-b="${k}">${l}</button>`).join(' ');
      $$('#cnCumSel button[data-k]').forEach(b => b.onclick = () => { cumKey = b.dataset.k; draw(); });
      $$('#cnCumSel button[data-b]').forEach(b => b.onclick = () => { cumBasis = b.dataset.b; draw(); });
      const S = C[cumKey][cumBasis], keys = Object.keys(S).sort().slice(-6), cy = keys.at(-1);
      const labels = cumBasis === 'my' ? C[cumKey].my_months : MON;
      const ds = keys.map((k, i) => ({ label: k, data: S[k], spanGaps: true, borderColor: k === cy ? '#c0392b' : i === keys.length - 2 ? '#2c6fbb' : PAL[(i + 2) % PAL.length], borderWidth: k === cy ? 2.6 : 1.2, pointRadius: k === cy ? 3 : 0 }));
      const U = D.imports.usda_check?.imports;
      if (cumKey === 'cotton' && cumBasis === 'my' && U?.usda_kt) ds.push({ label: `USDA ${U.my}`, data: labels.map(() => U.usda_kt), borderColor: '#555', borderDash: [5, 4], borderWidth: 1.2, pointRadius: 0 });
      chart('cCnCum', { type: 'line', data: { labels, datasets: ds }, options: { scales: { y: { min: 0, title: { display: true, text: 'thousand t' } } } } });
      const f = D.imports.filled_from_cca || [];
      $('#cnCumNote').innerHTML = `China customs, cumulative from ${cumBasis === 'my' ? 'August (USDA and CCA marketing year for cotton)' : 'January'}. Months the bulletin skipped are interpolated.${f.length ? ` Latest month from the CCA import report (customs figures, ahead of the English bulletin): ${f.join(', ')}.` : ''}`;
    };
    draw();
  }
  function usdaCheck() {
    const U = D.imports?.usda_check; if (!U) return;
    const a = U.imports, kt = v => v == null ? '–' : fmt(v, 0);
    $('#cnUsda').innerHTML = `<table><tr><th>Marketing year</th><th>Imports by end-${a.through} (kt)</th><th>Full year, customs</th><th>USDA</th><th>Share by ${a.through}</th></tr>
      ${a.hist.slice().reverse().map(h => `<tr><td>${h.my}</td><td>${kt(h.full_kt * h.share_pct / 100)}</td><td>${kt(h.full_kt)}</td><td>${kt(h.usda_kt)}</td><td>${fmt(h.share_pct, 0)}%</td></tr>`).join('')}
      <tr><td><b>${a.my}</b></td><td><b>${kt(a.to_date_kt)}</b></td><td>pace ≈ ${kt(a.pace_implied_kt)}</td><td>${kt(a.usda_kt)}</td><td>${fmt(a.usda_pct_done, 0)}% of USDA</td></tr></table>`;
    const u = U.use || {};
    $('#cnUsdaNote').innerHTML = `USDA ${a.my}: mill use ${kt(u.usda_kt)} kt (${fmt(u.usda_kt / 217.725, 1)} m bales), production ${kt(u.usda_prod_kt)} kt, ending stocks ${kt(u.usda_end_kt)} kt. Yarn imports Aug–${a.through}: ${kt(u.yarn_to_date_kt)} kt vs ${kt(u.yarn_to_date_prev_kt)} kt a year earlier. USDA PSD (Aug–Jul, 480-lb bales converted).`;
  }

  function polyester() {
    const P = D.prices?.polyester;
    if (!P) { $('#cnPolyCard').style.display = 'none'; return; }
    const W = P.weekly;
    chart('cCnPoly', { type: 'line', data: { labels: W.date, datasets: [
      { label: 'Zhengzhou cotton CF (yuan/t)', data: W.cf, borderColor: '#c0392b', borderWidth: 1.6, pointRadius: 0, yAxisID: 'y' },
      { label: 'Polyester staple fibre PF (yuan/t)', data: W.pf, borderColor: '#2c6fbb', borderWidth: 1.6, pointRadius: 0, yAxisID: 'y' },
      { label: 'PTA (yuan/t)', data: W.ta, borderColor: '#7f8c8d', borderWidth: 1, pointRadius: 0, yAxisID: 'y', hidden: true },
      { label: 'Cotton ÷ polyester', data: W.ratio, borderColor: '#2f6b3a', borderWidth: 2, pointRadius: 0, yAxisID: 'y1' },
      { label: 'Brent ($/bbl)', data: W.brent, borderColor: '#d68910', borderDash: [4, 3], borderWidth: 1.2, pointRadius: 0, yAxisID: 'y2' }] },
      options: { scales: { x: { ticks: { callback: function (v) { return this.getLabelForValue(v).slice(0, 7); } } }, y: { title: { display: true, text: 'yuan/t' } },
        y1: { position: 'right', grid: { display: false }, title: { display: true, text: 'cotton ÷ PSF' } }, y2: { display: false } } } });
    $('#cnPolyNote').innerHTML = `Latest ${P.date}: cotton ${fmt(P.cf, 0)}, PSF ${fmt(P.pf, 0)} yuan/t (${fmt(P.pf_clb, 1)}¢/lb incl. VAT), ratio ${fmt(P.ratio, 2)} (${ordn(P.ratio_pctile)} percentile since Oct 2020, average ${fmt(P.ratio_avg, 2)}). Six-month change: Brent ${sgn(P.chg_26w.brent, 0, '%')}, PTA ${sgn(P.chg_26w.pta, 0, '%')}, PSF ${sgn(P.chg_26w.psf, 0, '%')}, cotton ${sgn(P.chg_26w.cotton, 0, '%')}. Zhengzhou front months and ICE Brent via TradingView.`;
  }

  function originDemand() {
    const O = D.imports?.origin_demand; if (!O?.rows?.length) return;
    const kt = v => v == null ? '–' : fmt(v, 0), m = MON[O.through_month - 1];
    $('#cnOrgD').innerHTML = `<table><tr><th>Country</th><th>Yarn to China Jan–${m} ${O.year} (kt)</th><th>Year earlier</th><th>Extra yarn</th><th>Extra lint (m bales)</th><th>% of its USDA imports</th><th>US share (5-yr)</th><th>≈ US cotton (m bales)</th><th>Mills spin</th></tr>
      ${O.rows.map(r => `<tr><td>${r.country}</td><td>${kt(r.yarn_ytd_kt)}</td><td>${kt(r.yarn_prev_kt)}</td><td>${sgn(r.extra_yarn_kt, 0)}</td><td>${sgn(r.extra_lint_mbales, 2)}</td><td>${r.extra_pct_of_imports != null ? sgn(r.extra_pct_of_imports, 0, '%') : '–'}</td><td>${r.us_share5_pct != null ? fmt(r.us_share5_pct, 0) + '%' : '–'}</td><td>${r.implied_us_mbales != null ? sgn(r.implied_us_mbales, 2) : '–'}</td><td class="l">${/own/.test(r.note) && !/imported/.test(r.note) ? 'own crop' : /home-grown/.test(r.note) ? 'own + imported' : 'imported'}</td></tr>`).join('')}</table>`;
    $('#cnOrgDNote').innerHTML = `Each tonne of yarn China buys is about ${D.imports.combined?.factor || 1.1} t of lint spun in the supplying country. Country split this year: ${O.share_source}; last year: ${O.share_base || 'same'}. Customs "cotton yarn" includes blends, so the lint is an upper bound. US share and commitments from the desk's cotton export-sales brief; USDA imports are the current WASDE forecast.`;
  }

  let exVat = false;
  function prices() {
    const W = D.prices?.weekly; if (!W) return;
    const draw = () => {
      $('#cnPxSel').innerHTML = `<button class="btn ${!exVat ? 'on' : ''}" data-v="0">incl. VAT</button> <button class="btn ${exVat ? 'on' : ''}" data-v="1">ex-VAT</button>`;
      $$('#cnPxSel button').forEach(b => b.onclick = () => { exVat = b.dataset.v === '1'; draw(); });
      const k = exVat ? '_xvat' : '';
      const pts = key => W.date.map((d, i) => ({ x: d, y: W[key]?.[i] ?? null })).filter(p => p.y != null);
      const tgt = W.date.map((d, i) => ({ x: d, y: W.target_clb[i] == null ? null : W.target_clb[i] / (exVat ? 1.09 : 1) })).filter(p => p.y != null);
      chart('cCnPx', { type: 'line', data: { datasets: [
        { label: 'CCIndex 3128B', data: pts('cc_clb' + k), borderColor: '#c0392b', borderWidth: 1.8, pointRadius: 0 },
        { label: 'Zhengzhou CF', data: pts('cf_clb' + k), borderColor: '#d68910', borderWidth: 1.2, pointRadius: 0 },
        { label: 'ICE cotton', data: pts('ct'), borderColor: '#2c6fbb', borderWidth: 1.4, pointRadius: 0 },
        { label: 'Cotlook A', data: pts('a'), borderColor: '#17a589', borderWidth: 1.4, pointRadius: 0 },
        { label: 'Target price', data: tgt, borderColor: '#555', borderDash: [5, 4], borderWidth: 1.2, pointRadius: 0 }] },
        options: { parsing: true, scales: { x: { type: 'category', labels: W.date, ticks: { callback: function (v) { const s = this.getLabelForValue(v); return s.slice(0, 4); }, maxTicksLimit: 10 } }, y: { title: { display: true, text: '¢/lb' } } } } });
    };
    draw();
    const lab = W.date.map((d, i) => i).filter(i => W.date[i] >= '2021-01-01');
    chart('cCnMg', { type: 'line', data: { labels: lab.map(i => W.date[i]), datasets: [
      { label: 'CCIndex – target price', data: lab.map(i => W.cc_vs_target?.[i] ?? null), borderColor: '#555', borderDash: [5, 4], borderWidth: 1.2, pointRadius: 0, spanGaps: true },
      { label: 'Yarn – cotton (CY–CF)', data: lab.map(i => W.cy?.[i] != null && W.cf?.[i] != null ? W.cy[i] - W.cf[i] : null), borderColor: '#2c6fbb', borderWidth: 1.4, pointRadius: 0, spanGaps: true }] },
      options: { scales: { x: { ticks: { callback: function (v) { return this.getLabelForValue(v).slice(0, 7); } } }, y: { title: { display: true, text: 'yuan/t' } } } } });
  }

  function tables() {
    const E = D.estimates;
    const kt = v => v == null ? '–' : fmt(v, 0);
    if (E?.table) $('#cnEstTbl').innerHTML = `<table><tr><th>Season</th><th>CCA Sep survey</th><th>CCA last survey</th><th>CCA final</th><th>NBS</th><th>USDA</th></tr>
      ${E.table.slice().reverse().map(r => `<tr><td>${r.season}</td><td>${kt(r.sep)}</td><td>${kt(r.last_survey)}</td><td>${kt(r.cca_final)}</td><td>${kt(r.nbs)}</td><td>${kt(r.usda)}</td></tr>`).join('')}</table>
      ${E.projection ? `<p class="note">Projected final ${E.season}: ${kt(E.projection.kt)} kt (range ${kt(E.projection.lo_kt)}–${kt(E.projection.hi_kt)}), applying past moves from the ${MON[+E.latest.survey.slice(5) - 1]} survey to the final figure (${E.projection.n} seasons).</p>` : ''}`;
    const O = D.imports?.origins?.yarn;
    if (O) $('#cnOrg').innerHTML = `<table><tr><th>Origin</th>${O.years.map(y => `<th>${y}</th>`).join('')}</tr>${Object.keys(O.share).map(p => `<tr><td>${p}</td>${O.share[p].map(v => `<td>${fmt(v, 1)}</td>`).join('')}</tr>`).join('')}</table>`;
    const G = D.grains;
    if (G) { const ys = Object.keys(G.rows[0].ytd).map(Number).sort().slice(-6);
      $('#cnGr').innerHTML = `<table><tr><th>Jan–${MON[G.through_month - 1]}</th>${ys.map(y => `<th>${y}</th>`).join('')}<th>y/y</th><th>vs 5-yr</th></tr>${G.rows.map(r => `<tr><td>${r.name}</td>${ys.map(y => `<td>${kt(r.ytd[y])}</td>`).join('')}<td>${pct(r.yoy_pct, 0)}</td><td>${pct(r.vs_avg5_pct, 0)}</td></tr>`).join('')}</table>
        <p class="note">China customs monthly bulletin, "major import commodities" (10,000 t, rounded).</p>`; }
    const SP = (D.seed_price || []).filter(r => r.yuan_kg > 3 && r.yuan_kg < 15).sort((x, y) => x.pub < y.pub ? -1 : 1);
    if (SP.length) chart('cCnSeed', { type: 'line', data: { datasets: [{ label: 'Seed cotton, yuan/kg', data: SP.map(r => ({ x: r.pub, y: r.yuan_kg })), borderColor: '#2f6b3a', pointRadius: 2, borderWidth: 1.4 }] },
      options: { scales: { x: { type: 'category', labels: SP.map(r => r.pub), ticks: { callback: function (v) { return this.getLabelForValue(v).slice(0, 7); } } } } } });
  }
  return { mount };
})();
