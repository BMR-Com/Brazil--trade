// Desk watch: moves outside the normal range, alerts and the track record on the front page, the full
// delivery-period dashboard (#delivery), and the sugar ethanol-parity read on the Ethanol parity tab.
// Data: data/overview/what_changed.json, data/alerts/state.json, data/scorecard/scorecard.json, data/delivery/delivery.json,
// data/sugar/parity_read.json (all written by the desk-watch workflow).
const DeskWatch = (() => {
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const n = (v, d = 2) => v == null || isNaN(v) ? '–' : Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }).replace('-', '−');
  const s = (v, d = 2) => v == null || isNaN(v) ? '–' : `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : ''}">${v > 0 ? '+' : ''}${n(v, d)}</span>`;
  const get = u => getJSON(u).catch(() => null);
  const css = `
  .dw-row{display:grid;grid-template-columns:150px 1fr;gap:8px;padding:7px 0;border-bottom:1px solid var(--line);align-items:start}
  .dw-row:last-child{border-bottom:0}
  .dw-row .nm{font-weight:600;font-size:13px}.dw-row .nm span{display:block;font-weight:400;font-size:11px;color:var(--muted)}
  .dw-chips{display:flex;flex-wrap:wrap;gap:4px}
  .dw-chip{font-size:12px;padding:2px 8px;border-radius:6px;background:#fff7d1;border:1px solid #e8d27a}
  .dw-chip.q{background:#f3f3f1;border-color:var(--line);color:#555}
  .dw-det summary{cursor:pointer;font-size:12px;color:#1d4f91;margin-top:3px}
  .dw-det table{font-size:12px}.dw-det td.l,.dw-det th.l{text-align:left;white-space:normal}
  .dw-al{font-size:12.5px;padding:4px 8px;border-radius:6px;margin:3px 0;background:#fdf1f0;border:1px solid #f0b0aa}
  .dw-al b{font-size:10px;background:#111;color:#fff;border-radius:4px;padding:0 4px;margin-right:5px}
  .dw-al.data{background:#f3f3f1;border-color:var(--line)}
  .dw-g2{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));margin-top:12px}
  .dw-read{margin:4px 0 8px 18px}.dw-read li{margin:3px 0;line-height:1.45}
  .dw-mk{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}
  @media (max-width:600px){.dw-row{grid-template-columns:1fr}}`;
  function addCss() { if (!document.getElementById('dw-css')) { const st = document.createElement('style'); st.id = 'dw-css'; st.textContent = css; document.head.appendChild(st); } }

  // ---------- What changed ----------
  function itemRow(i) {
    if (i.kind === 'na') return `<tr><td class="l">${esc(i.item)}</td><td colspan="4" class="l note">${esc(i.note)}</td></tr>`;
    const u = esc(i.unit), fl = (v, f) => f ? `<b>${s(v, i.dp)}</b>` : s(v, i.dp);
    return `<tr><td class="l">${esc(i.item)}</td><td>${n(i.now, i.dp)} ${u}</td><td>${i.kind === 'weekly' ? '<span class="note">weekly</span>' : fl(i.d1, i.flag1)}${i.norm1 != null && i.kind !== 'weekly' ? ` <span class="note">±${n(i.norm1, i.dp)}</span>` : ''}</td>
      <td>${fl(i.d5, i.flag5)}${i.norm5 != null ? ` <span class="note">±${n(i.norm5, i.dp)}</span>` : ''}</td><td class="l note">${esc(i.date)}${i.note ? ' · ' + esc(i.note) : ''}</td></tr>`;
  }
  // ---------- Delivery ----------
  const unit = m => m.sym === 'CC' ? '$/t' : '¢/lb', dp = m => m.sym === 'CC' ? 0 : 2;
  function dvSummary(X) {
    return `<div class="tbl"><table><tr><th class="l">Contract</th><th class="l">Next step</th><th>Business days</th><th>Against next month</th><th>Certified stock</th><th>Change</th><th class="l">What it means</th></tr>${X.markets.filter(m => m.calendar).map(m => { const c = m.calendar[0], C = m.certs, ch = C && (C.chg_1w ?? C.chg); return `<tr><td class="l"><b>${Shell.tick(m.sym)} ${esc(m.name.replace(' No. 11', '').replace(' C', ''))} ${esc(m.label)}</b></td><td class="l">${esc(c.event.toLowerCase())}, ${esc(c.date)}</td><td>${c.bd}</td><td>${s(m.spread.now, dp(m))}${m.sym === 'CC' ? ' $/t' : '¢'}</td><td>${C ? n(C.now, 0) + ' ' + esc(C.unit) : 'none'}</td><td>${ch == null ? '' : s(ch, 0)}</td><td class="l">${esc((m.read || []).slice(-1)[0] || '')}</td></tr>`; }).join('')}</table></div>`;
  }
  function dvMarket(m) {
    if (!m.calendar) return `<div class="card"><p class="note">${esc(m.name)}: not built (${esc((m.errors || []).join('; '))}).</p></div>`;
    const O = m.oi, Sp = m.spread, C = Sp.carry, Ce = m.certs, Oc = m.oncall, M = m.mm, Op = m.options, IR = m.index_roll;
    const kp = (l, v, sub) => `<div class="kpi card" style="padding:10px"><div class="lbl">${l}</div><div class="val" style="font-size:19px">${v}</div>${sub ? `<div class="sub">${sub}</div>` : ''}</div>`;
    return `<div class="card" id="dv-${m.sym}"><h2>${esc(m.name)} ${esc(m.label)} <span class="note">against ${esc(m.spread ? m.spread.pair.split("/")[1] : "")}</span></h2>
      <ul class="dw-read">${(m.read || []).map(t => `<li>${esc(t)}</li>`).join('')}</ul>
      <div class="grid g4">${m.calendar.map(r => kp(esc(r.event), esc(r.date), r.bd >= 0 ? `${r.bd} business days` : `${-r.bd} business days ago`)).join('')}
        ${kp('Index roll', `GSCI ${esc(IR.gsci[0].slice(5))} – ${esc(IR.gsci[1].slice(5))}`, `BCOM ${esc(IR.bcom[0])} to ${esc(IR.bcom[1])}${m.index_roll_past ? ' (done)' : ''}`)}</div>
      <div class="dw-g2">
        ${O ? `<div><h3>Open interest in ${esc(m.label)}</h3><p>${n(O.oi, 0)} lots on ${esc(O.asof)}: ${n(O.pct_left, 1)}% of its level ${O.K0} business days before ${esc(O.T0_kind)} (past rolls ${n(O.band.lo, 1)}–${n(O.band.hi, 1)}%, median ${n(O.band.mid, 1)}%); ${n(O.share_of_all_oi, 1)}% of all open interest. Recent pace ${n(O.pace_lots_per_day, 0)} lots a day.</p>
          <div class="tbl"><table><tr><th class="l">Report</th><th>bd to notice</th><th>Open interest</th><th>Change</th><th>% left</th><th>Spread</th></tr>${O.path.slice().reverse().map(r => `<tr><td class="l">${esc(r.date)}</td><td>${r.bd_to_notice}</td><td>${n(r.oi, 0)}</td><td>${s(r.chg, 0)}</td><td>${n(r.pct_left, 1)}%</td><td>${s(r.spread, dp(m))}</td></tr>`).join('')}</table></div><p class="note">${esc(O.src)}.</p></div>` : ''}
        <div><h3>Spread ${esc(Sp.pair)}</h3><p>${s(Sp.now, dp(m))} ${unit(m)} on ${esc(Sp.date)} (${esc(Sp.sign)}), ${s(Sp.chg_1w, dp(m))} on the week. Front ${n(Sp.front, dp(m))}, next ${n(Sp.next, dp(m))}.</p>
          ${C ? `<div class="tbl"><table><tr><td class="l">Next over front</td><td>${s(C.next_over_front)}¢</td></tr><tr><td class="l">Full carry (storage ${n(C.storage)}, financing ${n(C.financing)}, penalties ${n(C.penalties)})</td><td>${n(C.full_carry)}¢</td></tr>
            <tr><td class="l">Share of full carry</td><td><b>${n(C.pct_of_full_carry, 1)}%</b>${C.pct_1w_ago != null ? ` <span class="note">week ago ${n(C.pct_1w_ago, 1)}%</span>` : ''}</td></tr><tr><td class="l">Average ICE premium of the certs on board</td><td>${s(C.cert_premium_pts, 0)} pts</td></tr></table></div><p class="note">${esc(C.date)}; full carry and premiums as on the Certs tab (${esc(C.basis)}).</p>` : ''}
          ${Ce ? `<h3>Certified stocks</h3><p>${n(Ce.now, 0)} ${esc(Ce.unit)} on ${esc(Ce.date)}${Ce.chg_1w != null ? `, ${s(Ce.chg_1w, 0)} on the week` : Ce.chg != null ? `, ${s(Ce.chg, 0)} since ${esc(Ce.chg_vs)}` : ''}${Ce.pending != null ? `; ${n(Ce.pending, 0)} bags pending grading` : ''}. <span class="note">${esc(Ce.src)}</span></p>` : ''}</div>
        ${Oc ? `<div><h3>On-call against ${esc(Oc.contract)}</h3><p>Unfixed call sales ${n(Oc.sales, 0)} lots (${s(Oc.sales_chg, 0)}), unfixed call purchases ${n(Oc.purchases, 0)} (${s(Oc.purchases_chg, 0)}), net ${s(Oc.net, 0)} lots. <span class="note">${esc(Oc.src)}, ${esc(Oc.date)}</span></p></div>` : ''}
        ${M ? `<div><h3>Managed money</h3><p>Long ${n(M.long, 0)}, short ${n(M.short, 0)}, net ${s(M.net, 0)} lots; spreading ${n(M.spreading, 0)} (${s(M.spreading_chg, 0)}), ${n(M.spreading_share_oi, 1)}% of open interest, ${ordn(M.spreading_pct3y)} percentile of 3 years. <span class="note">${esc(M.src)}, ${esc(M.date)}</span></p></div>` : ''}
        ${Op ? `<div><h3>Options: ${esc(Op.series)} on ${esc(Op.underlying)}</h3><p>Expiry ${esc(Op.expiry)} (${Op.bd_to_expiry} bd). Call OI ${n(Op.call_oi, 0)}, put OI ${n(Op.put_oi, 0)} (P/C ${n(Op.pc_oi)}).${Op.expired.length ? ` <span class="note">${Op.expired.map(esc).join('; ')}.</span>` : ''}</p>
          <div class="tbl"><table><tr><th>Call strike</th><th>OI</th><th>1d</th><th>Put strike</th><th>OI</th><th>1d</th></tr>${[0, 1, 2, 3, 4].map(i => { const c = Op.top_calls[i], p = Op.top_puts[i]; return `<tr><td>${c ? '<b>' + c.K + '</b>' : ''}</td><td>${c ? n(c.oi, 0) : ''}</td><td>${c ? s(c.chg, 0) : ''}</td><td>${p ? '<b>' + p.K + '</b>' : ''}</td><td>${p ? n(p.oi, 0) : ''}</td><td>${p ? s(p.chg, 0) : ''}</td></tr>`; }).join('')}</table></div><p class="note">${esc(Op.src)}.</p></div>` : ''}
      </div>${m.errors && m.errors.length ? `<p class="note">Not read: ${m.errors.map(esc).join('; ')}</p>` : ''}</div>`;
  }
  async function showDelivery() {
    addCss();
    const el = document.getElementById('delivery');
    const X = await get('data/delivery/delivery.json');
    const want = (location.hash.match(/^#delivery\/(\w+)/) || [])[1];
    if (!X) { el.innerHTML = '<div class="card"><p class="note">Delivery dashboard not built yet.</p></div>'; return; }
    el.innerHTML = `<div class="wrap stack"><div class="card"><h2>Four contracts into delivery <span class="note">settlements of ${esc(X.asof)}</span></h2>${dvSummary(X)}
      <div class="dw-mk">${X.markets.map(m => `<button class="chip" data-go="${m.sym}">${esc(m.name)} ${esc(m.label || '')}</button>`).join('')}</div>
      <p class="note">Index roll: S&amp;P GSCI 5th–9th, BCOM 6th–10th business day of the month before delivery.</p></div>
      ${X.markets.map(dvMarket).join('')}</div>`;
    el.querySelectorAll('[data-go]').forEach(b => b.onclick = () => { history.replaceState(null, '', '#delivery/' + b.dataset.go); document.getElementById('dv-' + b.dataset.go)?.scrollIntoView({ behavior: 'smooth' }); });
    if (want) setTimeout(() => document.getElementById('dv-' + want)?.scrollIntoView(), 50); else history.replaceState(null, '', '#delivery');
  }

  // ---------- front page: moves outside the normal range and alerts in one list, detail and track record folded ----------
  async function frontPage(a, b) {
    addCss(); if (!a || !b) return;
    const [W, A, S] = await Promise.all([get('data/overview/what_changed.json'), get('data/alerts/state.json'), get('data/scorecard/scorecard.json')]);
    const SY = { Cotton: 'CT', 'Sugar No. 11': 'SB', 'Coffee C': 'KC', Cocoa: 'CC' }, nm = x => x.replace(' No. 11', '').replace('Coffee C', 'Coffee');
    const al = ((A && A.active) || []).filter(a => a.market !== 'Data' && !/^Managed money net/.test(a.text));
    const mv = t => { const x = t.match(/^(.*?) ([+−-][\d,.]+) (\S+) (on the day|on the week|in the week to \S+) \(normal within ±([\d,.]+)\)$/); if (!x) return esc(t);
      const w = x[1].replace(/^Flat price \((.*?)\)$/, 'Price, $1').replace(/^Front spread \((.*?)\)$/, 'Spread, $1').replace('Managed money net', 'Managed money'), u = x[3].replace('/lb', '').replace('$/t', '');
      return `<span class="mv-r"><span>${esc(w)}</span><b class="${x[2][0] === '+' ? 'up' : 'dn'}">${esc(x[2])}${u === 'lots' ? ' lots' : esc(u)}</b><i>${x[4] === 'on the day' ? 'day' : 'week'}, normal ±${esc(x[5])}</i></span>`; };
    const rows = ((W && W.markets) || []).map(m => { const L = [...m.flags.map(mv), ...al.filter(a => a.market === m.name).map(a => esc(a.text))]; return `<div><b>${SY[m.name] ? Shell.tick(SY[m.name]) : ''}${esc(nm(m.name))}</b><ul>${L.length ? L.map(t => `<li>${t}</li>`).join('') : '<li class="note">Everything within its normal range.</li>'}</ul></div>`; }).join('');
    const heat = typeof Heat !== 'undefined' ? await Heat.card() : '';
    a.innerHTML = heat + (W ? `<div class="card"><h2>Moves outside the normal range <span class="note">settlements of ${esc(W.asof)}</span></h2><div class="mv">${rows}</div>
        <details class="dw-det"><summary>Every series, one-day and one-week change</summary>${W.markets.map(m => `<h3>${esc(nm(m.name))}</h3><div class="tbl"><table><tr><th class="l">Series</th><th>Now</th><th>1 day (normal)</th><th>1 week (normal)</th><th class="l">Date and source</th></tr>${m.items.map(itemRow).join('')}</table></div>`).join('')}</details></div>` : '');
    b.innerHTML = S ? `<div class="card"><h2>How the desk's calls have done</h2><p>${S.n_closed} calls closed since November: ${S.hits} right${S.hit_rate != null ? ` (${S.hit_rate}%)` : ''}. ${S.open.length} are open.</p>${callTable(S.open, false)}${S.closed.length ? `<details class="dw-det"><summary>Closed calls</summary>${callTable(S.closed.slice().reverse(), true)}</details>` : ''}</div>` : '';
  }
  function callTable(R, done) {
    const dir = r => r.kind === 'spread' ? (r.direction === 'up' ? 'firmer' : 'weaker') : (r.direction === 'up' ? 'higher' : 'lower'), leg = r => r.kind === 'spread' ? `${r.leg1}/${r.leg2}` : r.leg1;
    return `<div class="tbl"><table><tr><th class="l">Call</th><th class="l">Logged</th><th>Entry</th>${done ? '<th>Exit</th><th>Move</th><th class="l">Result</th>' : '<th class="l">Scored on</th>'}</tr>${R.map(r => `<tr><td class="l"><b>${esc(leg(r))}</b> ${dir(r)} <span class="note">${esc(r.source.toLowerCase())}</span></td><td class="l">${esc(r.logged)}</td><td>${esc(r.entry)}</td>${done ? `<td>${esc(r.exit)}</td><td>${esc(r.move)}</td><td class="l"><b class="${r.status === 'hit' ? 'up' : 'dn'}">${r.status === 'hit' ? 'right' : r.status === 'miss' ? 'wrong' : esc(r.status)}</b></td>` : `<td class="l">${esc(r.horizon)}</td>`}</tr>`).join('')}</table></div>`;
  }

  // ---------- Sugar parity card ----------
  async function sugarCard(el) {
    if (!el) return;
    const P = await get('data/sugar/parity_read.json'); if (!P) { el.innerHTML = ''; return; }
    const w = P.now, K = P.constants, U = P.mix.unica, F = P.mix.fortnight;
    el.innerHTML = `<div class="card" style="margin-bottom:12px"><h2>Export vs ethanol: where sugar stands <span class="note">No. 11 ${esc(w.contract_label)} settlement ${esc(w.date)}</span></h2>
      <div class="grid g4"><div class="kpi"><div class="lbl">No. 11 ${esc(w.contract_label)}</div><div class="val">${n(w.sb)} ¢/lb</div><div class="sub">ICE settlement ${esc(w.date)}</div></div>
        <div class="kpi"><div class="lbl">Hydrous ethanol parity</div><div class="val">${n(w.parity)} ¢/lb</div><div class="sub">R$${n(w.eth, 0)}/m³ (${esc(w.eth_date)}${w.eth_age_bd > 1 ? `, ${w.eth_age_bd} business days old` : ''}) at R$${n(w.fx, 4)}/US$ (${esc(w.fx_date)})</div></div>
        <div class="kpi"><div class="lbl">Sugar over ethanol</div><div class="val">${s(w.gap)} ¢/lb</div><div class="sub">${w.sugar_pays ? 'sugar pays more: mills keep the sugar mix up' : 'ethanol pays more: mills shift cane to ethanol'}</div></div>
        <div class="kpi"><div class="lbl">Break-even levels</div><div class="val" style="font-size:17px">${n(w.sb_level_ethanol_equal)} ¢/lb</div><div class="sub">No. 11 at which ethanol pays the same; or hydrous at R$${n(w.eth_level_sugar_equal, 0)}/m³ to match today's No. 11</div></div></div>
      <p>${U ? `UNICA sugar mix ${n(U.mix_sugar, 1)}% in ${new Date(U.month + '-15').toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })} (${esc(U.season)}; ${n(U.mix_sugar_ly, 1)}% a year earlier).` : ''} ${F ? `Fortnight to ${esc(F.end)}: ${n(F.mix_sugar, 1)}% (${esc(F.src)}).` : ''}</p>
      <p class="note">Ethanol price: ${esc(w.eth_src)}.${w.b3_parity != null && !/^B3/.test(w.eth_src) ? ` B3 hydrous futures front: R$${n(w.b3_eth, 0)}/m³ (${esc(w.b3_date)}), parity ${n(w.b3_parity)} ¢/lb.` : ''} Parity ¢/lb = (ethanol R$/m³ × ${K.atr_kg_per_kg_sugar} ÷ ${K.atr_kg_per_litre_hydrous} + R$${n(K.fob_logistics_brl_t, 0)}/t mill-to-FOB Santos) ÷ USD/BRL ÷ ${K.lb_per_tonne_over_100} ÷ (1 + ${n(K.pol_premium * 100, 2)}% VHP polarisation premium). ATR factors: CONSECANA (kg of ATR per kg of sugar and per litre of hydrous ethanol). Built ${esc(P.generated)}.</p></div>`;
  }
  return { showDelivery, sugarCard, frontPage };
})();
