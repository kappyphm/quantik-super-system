// Loads VN30 / VN100 front-month sessions from the analysis API with the signed-in user's token.
const liveFutures = (() => {
  const TOKEN_KEY = 'quantik_access_token';
  const REFRESH_KEY = 'quantik_refresh_token';
  const ACCOUNT_KEY = 'quantik_account_id';
  const UNDERLYINGS = ['VN30','VN100'];
  const SESSION_CLOSE = 'T14:45:00+07:00';
  const MESSAGES = {
    PLAN_REQUIRED:'Dữ liệu thị trường dành cho tài khoản QuanTik Pro còn hiệu lực.',
    QUOTA_EXCEEDED:'Bạn đã dùng hết lượt phân tích hôm nay. Mỗi lần mở bàn dùng 2 lượt; lượt mới có lúc 00:00 (giờ Việt Nam).',
    AUTH_REQUIRED:'Cần đăng nhập lại để tải dữ liệu thị trường.',
    TOKEN_INVALID:'Cần đăng nhập lại để tải dữ liệu thị trường.',
    IDENTITY_UNAVAILABLE:'Tạm thời chưa kiểm tra được gói. Vui lòng thử lại sau.',
    NETWORK_ERROR:'Không kết nối được tới máy chủ.'
  };
  // Codes help support, not the reader: they go to the console only.
  function explain(error, fallback) {
    if (MESSAGES[error.message]) return MESSAGES[error.message];
    console.error('futures data',error.message);
    return fallback;
  }
  // Retrying cannot help with these; the reader has to wait, sign in or change plan.
  const ACCOUNT_PROBLEMS = new Set(['PLAN_REQUIRED','QUOTA_EXCEEDED','AUTH_REQUIRED','TOKEN_INVALID']);
  const signalText = {1:'Tăng',[-1]:'Giảm',0:'Trung tính'};
  const reasonText = {TREND:'xu hướng đồng thuận',NO_AGREEMENT:'chưa đồng thuận',VOLATILITY_TOO_HIGH:'biến động quá cao'};

  async function refresh() {
    const token = localStorage.getItem(REFRESH_KEY);
    if (!token) return false;
    try {
      const response = await fetch('/api/identity/api/v1/auth/refresh',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({refresh_token:token})});
      if (!response.ok) return false;
      const body = await response.json();
      localStorage.setItem(TOKEN_KEY,body.access_token);
      if (body.refresh_token) localStorage.setItem(REFRESH_KEY,body.refresh_token);
      if (body.account?.id) localStorage.setItem(ACCOUNT_KEY,body.account.id);
      return true;
    } catch {
      return false;
    }
  }

  async function load(underlying, retried, suffix='') {
    const token = localStorage.getItem(TOKEN_KEY);
    let response;
    try {
      response = await fetch('/api/analysis/api/v1/futures/'+underlying+suffix,{headers:token ? {Authorization:'Bearer '+token} : {}});
    } catch {
      throw new Error('NETWORK_ERROR');
    }
    const body = await response.json().catch(() => ({}));
    if (response.status===401 && !retried && await refresh()) return load(underlying,true,suffix);
    if (!response.ok) throw new Error(body.code || body.detail?.code || 'HTTP_'+response.status);
    return body;
  }

  function percent(value) {
    return value===null || value===undefined ? '—' : number(value*100,1)+'%';
  }

  function money(value) {
    return value===null || value===undefined ? '—' : Math.round(value).toLocaleString('vi-VN')+' ₫';
  }

  const STATE_TEXT = {
    TRADING:'Đang giao dịch',
    LAST_TRADING_DAY:'Ngày giao dịch cuối',
    CLOSED_PENDING_SETTLEMENT:'Đã đóng phiên, chờ thanh toán'
  };

  function day(iso) {
    return iso.split('-').reverse().join('/');
  }

  function remaining(row) {
    if (row.state==='CLOSED_PENDING_SETTLEMENT') return 'Thanh toán '+day(row.settlement_date);
    return row.sessions_to_last_trading_day+' phiên · '+row.days_to_last_trading_day+' ngày';
  }

  /** Expiry calendar of the four listed series; Pro only, no quota, no price data (ADR 0026). */
  async function expiries() {
    const note = el('expiry-note');
    const body = el('expiry-rows');
    try {
      const calendar = await load('VN30',false,'/expiries');
      body.replaceChildren(...calendar.series.map(row => {
        const tr = document.createElement('tr');
        if (row.state!=='TRADING') tr.className = 'selected';
        const head = document.createElement('th');
        head.scope = 'row';
        head.textContent = row.series;
        tr.append(head);
        for (const value of [row.contract_month.split('-').reverse().join('/'),day(row.last_trading_day),day(row.settlement_date),remaining(row),STATE_TEXT[row.state] || row.state]) {
          const cell = document.createElement('td');
          cell.textContent = value;
          tr.append(cell);
        }
        return tr;
      }));
      el('expiry-as-of').textContent = 'Tính lúc '+new Date(calendar.as_of).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'});
      note.textContent = 'VN30F và VN100F dùng chung lịch. Ngày giao dịch cuối là thứ Năm thứ ba của tháng đáo hạn, lùi về phiên liền trước nếu trùng ngày nghỉ; thanh toán vào phiên kế tiếp. Phiên đóng lúc '+calendar.session_close+'.'+
        (calendar.calendar_status==='CONFIRMED' ? '' : ' Lịch nghỉ của năm có kỳ hạn chưa đối chiếu thông báo chính thức của sở: ngày có thể thay đổi nếu sở công bố ngày nghỉ khác.');
      return calendar;
    } catch (error) {
      body.replaceChildren();
      el('expiry-as-of').textContent = '';
      note.textContent = explain(error,'Chưa tải được lịch đáo hạn.');
      return null;
    }
  }

  /** The card names the contract of the last session that has both prices, so price and basis never carry another contract's label. */
  function shown(summary, bar, calendar) {
    if (bar.contract===summary.front_contract) {
      const front = calendar?.series.find(row => row.last_trading_day===summary.front_expiry);
      return {code:bar.contract, lastDay:summary.front_expiry, days:front ? front.days_to_last_trading_day : null};
    }
    const series = calendar?.series.find(row => bar.contract.endsWith('-'+row.contract_month));
    return {code:bar.contract, lastDay:series?.last_trading_day ?? null, days:series ? series.days_to_last_trading_day : null};
  }

  function entry(summary, calendar) {
    const priced = summary.bars.filter(bar => bar.spot!==null && bar.spot!==undefined);
    const rows = priced.map(bar => ({
      time:Date.parse(bar.session+SESSION_CLOSE), close:bar.close, spot:bar.spot
    }));
    if (!rows.length) return null;
    const contract = shown(summary,priced.at(-1),calendar);
    const expiry = contract.lastDay ? day(contract.lastDay) : contract.code.slice(-7).split('-').reverse().join('/');
    const days = contract.days ?? (contract.lastDay ? Math.round((Date.parse(contract.lastDay+SESSION_CLOSE)-rows.at(-1).time)/86400000) : null);
    const signal = summary.signal;
    const backtest = summary.backtest;
    const facts = [
      ['Xu hướng ngày · tham khảo, chưa kiểm định',signal ? signalText[signal.direction]+' · '+(reasonText[signal.reason] || signal.reason) : '—'],
      ['ATR 14 phiên',summary.atr14_points===null ? '—' : number(summary.atr14_points,1)+' điểm'],
      ['Biến động 20 phiên (năm)',percent(summary.realized_vol_20)],
      ['Số HĐ gợi ý · vốn 1 tỷ',String(summary.sizing?.contracts ?? '—')],
      ['Backtest · lãi ròng',money(backtest.net_pnl_vnd)],
      ['Backtest · sụt giảm tối đa',percent(backtest.max_drawdown_pct)]
    ];
    return {
      underlying:summary.underlying, code:contract.code, alias:'F1M', expiry, days,
      rows, daily:true, sourceName:'phiên '+quoteBook.day(rows.at(-1).time), summary, facts
    };
  }

  const loaded = new Set();
  let calendar = null, busy = false;

  /** Loads the indices that are still missing, so a retry never charges again for one already on screen. */
  async function start() {
    if (busy) return;
    busy = true;
    marketLoading = true;
    marketProblem = '';
    const status = el('quote-import-status');
    const failures = [];
    let added = false;
    status.textContent = '';
    el('quotes-retry').hidden = true;
    selectContract(current);
    calendar = calendar || await expiries();
    for (const underlying of UNDERLYINGS.filter(name => !loaded.has(name))) {
      try {
        const summary = await load(underlying,false);
        if (underlying==='VN30' && typeof strategyLibrary!=='undefined') strategyLibrary.render(summary.intraday);
        const live = entry(summary,calendar);
        if (!live) {
          failures.push('Chưa tải được '+underlying+'.');
          continue;
        }
        quoteBook.putLive(live);
        loaded.add(underlying);
        added = true;
      } catch (error) {
        if (ACCOUNT_PROBLEMS.has(error.message)) marketProblem = MESSAGES[error.message]+' Bạn vẫn nạp được tệp CSV của mình.';
        failures.push(explain(error,'Chưa tải được '+underlying+'.'));
      }
    }
    busy = false;
    marketLoading = false;
    selectContract(added ? quoteBook.keepLive() : current);
    status.textContent = [...new Set(failures)].join(' ');
    el('quotes-retry').hidden = !failures.length || Boolean(marketProblem) || quoteBook.firstReal()===-1;
  }

  el('quotes-retry').onclick = start;
  el('market-retry').onclick = start;

  /** Refresh of the intraday strategy library; Pro only, no quota. */
  function intraday(underlying) {
    return load(underlying,false,'/intraday');
  }

  return {start, intraday, messages:MESSAGES};
})();

liveFutures.start();
