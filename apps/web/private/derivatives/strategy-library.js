// Futures strategy library: live state, edge health and method cards for VN30F intraday strategies.
const strategyLibrary = (() => {
  const STATUS = {reference:'Tham chiếu', experimental:'Chưa kiểm định', rejected:'Đã loại', validated:'Đã kiểm định'};
  const STATE = {
    forming_range:'Đang tạo biên', waiting:'Chờ phá biên', long:'Long', short:'Short',
    exited:'Đã thoát', no_trade:'Không có lệnh'
  };
  const HEALTH = {active:'Edge đang hoạt động', paused:'Tạm dừng: edge suy giảm', insufficient_data:'Chưa đủ lệnh để đánh giá'};
  const fmt = new Intl.NumberFormat('vi-VN',{maximumFractionDigits:2});
  const pct = value => value===null || value===undefined ? '—' : fmt.format(value*100)+'%';
  const num = (value, digits=2) => value===null || value===undefined ? '—' : new Intl.NumberFormat('vi-VN',{maximumFractionDigits:digits}).format(value);
  const money = value => value===null || value===undefined ? '—' : Math.round(value).toLocaleString('vi-VN')+' ₫';
  const cards = Object.fromEntries((typeof futuresStrategyCards==='undefined' ? [] : futuresStrategyCards).map(card => [card.id, card]));

  function node(tag, props={}, children=[]) {
    const element = document.createElement(tag);
    for (const [key,value] of Object.entries(props)) {
      if (key==='text') element.textContent = value;
      else if (key==='className') element.className = value;
      else element.setAttribute(key,value);
    }
    element.append(...children);
    return element;
  }

  function facts(rows) {
    return node('dl',{className:'library-facts'},rows.map(([name,value]) => node('div',{},[node('dt',{text:name}),node('dd',{text:value})])));
  }

  function todayText(today) {
    if (!today || !today.session) return 'Chưa có dữ liệu phiên.';
    const leg = today.leg==='afternoon' ? ' · chân chiều' : '';
    const parts = [STATE[today.state] || today.state];
    if (today.range_high!==null && today.range_low!==null) parts.push('biên '+num(today.range_low,1)+' – '+num(today.range_high,1));
    if (today.state==='long' || today.state==='short') {
      parts.push(today.entry_price===null ? 'khớp ở giá mở nến kế tiếp' : 'vào '+num(today.entry_price,1)+' lúc '+today.entry_label);
      if (today.stop_level!==null) parts.push('dừng '+num(today.stop_level,1));
    }
    if (today.state==='exited') parts.push(today.exit_price===null ? 'thoát ở giá mở nến kế tiếp' : 'ra '+num(today.exit_price,1)+' lúc '+today.exit_label);
    if (today.pnl_points!==null) parts.push((today.pnl_points>0?'+':'')+num(today.pnl_points,2)+' điểm/HĐ sau chi phí');
    if (today.size) parts.push('khối lượng gợi ý '+num(today.size,2)+' HĐ');
    return 'Phiên '+today.session.split('-').reverse().join('/')+leg+': '+parts.join(' · ');
  }

  function cardBody(card) {
    if (!card) return [];
    const rows = [];
    rows.push(node('p',{className:'strategy-body',text:card.short}));
    if (card.formulaLatex) rows.push(node('p',{className:'strategy-body'},[node('code',{text:card.formulaLatex})]));
    if (Array.isArray(card.variables) && card.variables.length)
      rows.push(node('ul',{className:'library-list'},card.variables.map(v => node('li',{text:v.symbol+': '+v.vi}))));
    for (const [label,key] of [['Ví dụ','example'],['Điều kiện','conditions'],['Cách dùng','usage'],['Giới hạn','limitations']])
      if (card[key]) rows.push(node('p',{className:'strategy-body'},[node('strong',{text:label+'. '}),card[key]]));
    if (Array.isArray(card.parameters) && card.parameters.length)
      rows.push(node('p',{className:'strategy-body',text:'Tham số: '+card.parameters.map(p => p.name+' '+p.value).join(' · ')}));
    if (Array.isArray(card.sources) && card.sources.length)
      rows.push(node('p',{className:'strategy-body',text:'Nguồn: '+card.sources.join(' · ')}));
    return rows;
  }

  function evidenceRows(evidence) {
    return [
      ['Sharpe 2018–06/2024', num(evidence.dev_sharpe)+' · t '+num(evidence.dev_nw_t)],
      ['Sharpe ngoài mẫu từ 07/2024', num(evidence.holdout_sharpe)+' · t '+num(evidence.holdout_nw_t)],
      ['Ngoài mẫu, trễ 5 phút + trượt 2 bước', num(evidence.holdout_manual_sharpe)]
    ];
  }

  function strategyPanel(strategy) {
    const health = strategy.health || {};
    const backtest = strategy.backtest || {};
    const head = node('div',{className:'strategy-head'},[
      node('h3',{text:strategy.name}),
      node('span',{className:'tag library-'+strategy.status,text:STATUS[strategy.status] || strategy.status})
    ]);
    const details = node('details',{className:'strategy-io'},[node('summary',{text:'Phương pháp, ví dụ và giới hạn'}),...cardBody(cards[strategy.card_id])]);
    return node('article',{className:'library-item'},[
      head,
      node('p',{className:'strategy-body',text:todayText(strategy.today)}),
      node('p',{className:'strategy-body',text:(HEALTH[health.status] || '—')+(health.t_stat!==null && health.t_stat!==undefined ? ' · t 250 phiên '+num(health.t_stat)+' · kỳ vọng '+num(health.expectancy_points)+' điểm/lệnh' : '')}),
      facts([
        ...evidenceRows(strategy.evidence || {}),
        ['Khoảng 400 ngày gần nhất', (backtest.trades ?? '—')+' lệnh · thắng '+pct(backtest.win_rate)+' · '+money(backtest.net_pnl_vnd)]
      ]),
      details
    ]);
  }

  function group(title, items) {
    if (!items.length) return null;
    return node('details',{className:'strategy-io'},[node('summary',{text:title}),...items.map(card =>
      node('div',{className:'library-card'},[node('h4',{text:card.vi+' · '+card.en}),...cardBody(card)]))]);
  }

  function render(intraday) {
    const host = document.getElementById('strategy-desk');
    if (!host) return;
    document.getElementById('strategy-library')?.remove();
    const panel = node('section',{id:'strategy-library',className:'panel library','aria-label':'Thư viện chiến lược VN30F'});
    panel.append(node('h2',{text:'Thư viện chiến lược VN30F'}));
    panel.append(node('p',{className:'strategy-body',text:'Trạng thái để theo dõi và tự đặt lệnh tại công ty chứng khoán. Chưa chiến lược nào qua đủ năm cổng kiểm định; số liệu là kiểm định lịch sử trên VN30F1M, một hợp đồng, sau phí và trượt giá, chưa gồm thuế. Kết quả quá khứ không bảo đảm kết quả tương lai.'}));
    if (!intraday) panel.append(node('p',{className:'strategy-body',text:'Chưa có dữ liệu chiến lược trong phiên.'}));
    else if (intraday.error) panel.append(node('p',{className:'strategy-body',text:'Chưa tải được nến 5 phút ('+intraday.error+').'}));
    else panel.append(...intraday.strategies.map(strategyPanel));
    const all = Object.values(cards);
    const rejected = group('Phương pháp đã thử và bị loại', all.filter(card => card.status==='rejected'));
    const studied = group('Chiến lược đang theo dõi thêm', all.filter(card => card.kind==='strategy' && card.status==='experimental' &&
      !(intraday?.strategies || []).some(s => s.card_id===card.id)));
    const concepts = group('Khái niệm kiểm định', all.filter(card => card.kind==='concept'));
    for (const block of [studied, rejected, concepts]) if (block) panel.append(block);
    host.prepend(panel);
  }

  return {render};
})();
