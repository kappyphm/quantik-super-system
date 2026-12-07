// Fills the covered-warrant pricer from the analysis API: terms, underlying close, fixings and implied volatility.
const liveWarrants = (() => {
  const TOKEN_KEY = 'quantik_access_token';
  const SYMBOL = /^C[A-Z0-9]{7}$/;
  const MESSAGES = {
    PLAN_REQUIRED:'Dữ liệu chứng quyền dành cho tài khoản QuanTik Pro còn hiệu lực.',
    QUOTA_EXCEEDED:'Bạn đã dùng hết hạn mức phân tích hôm nay.',
    AUTH_REQUIRED:'Cần đăng nhập lại để tải dữ liệu.',
    TOKEN_INVALID:'Cần đăng nhập lại để tải dữ liệu.',
    WARRANT_NOT_FOUND:'Không tìm thấy mã chứng quyền.',
    INVALID_SYMBOL:'Mã chứng quyền gồm chữ C và 7 ký tự, ví dụ CFPT2601.',
    IDENTITY_UNAVAILABLE:'Tạm thời chưa kiểm tra được gói. Vui lòng thử lại sau.',
    NETWORK_ERROR:'Không kết nối được tới máy chủ.'
  };
  const vnd = value => Math.round(value).toLocaleString('vi-VN');
  const dayMs = 86400000;
  const between = (from, to) => Math.round((Date.parse(to) - Date.parse(from)) / dayMs);

  function setValue(id, value) {
    el(id).value = value;
  }

  async function load(symbol) {
    const token = localStorage.getItem(TOKEN_KEY);
    let response;
    try {
      response = await fetch('/api/analysis/api/v1/warrants/' + encodeURIComponent(symbol), {headers: token ? {Authorization: 'Bearer ' + token} : {}});
    } catch {
      throw new Error('NETWORK_ERROR');
    }
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.code || body.detail?.code || 'HTTP_' + response.status);
    return body;
  }

  function apply(summary) {
    const terms = summary.terms;
    const days = between(summary.asof, terms.maturity_date);
    const vol = summary.implied_vol?.vol ?? summary.historical_vol_60;
    setValue('spot', summary.underlying_close);
    setValue('strike', terms.strike);
    setValue('ratio', terms.ratio);
    setValue('days', Math.min(365, Math.max(1, days)));
    if (vol) setValue('vol', Math.min(70, Math.max(5, Math.round(vol * 100))));
    const known = summary.settlement.known_closes;
    const rows = Array.from(document.querySelectorAll('#fixings .row'));
    summary.settlement.window.forEach((session, index) => {
      const row = rows[index];
      if (!row) return;
      row.querySelector('.fixing-day').value = Math.max(1, between(session, terms.maturity_date));
      row.querySelector('.fixing-close').value = session <= summary.asof && known[index] !== undefined ? known[index] : '';
    });
    el('spot').dispatchEvent(new Event('input', {bubbles: true}));
    const parts = [
      terms.symbol + ' · ' + terms.underlying + ' · đáo hạn ' + terms.maturity_date.split('-').reverse().join('/'),
      'giá cơ sở ' + vnd(summary.underlying_close) + ' VND phiên ' + summary.asof.split('-').reverse().join('/')
    ];
    if (summary.last_price !== null) parts.push('giá CW gần nhất ' + vnd(summary.last_price) + ' VND');
    if (summary.implied_vol?.vol) parts.push('biến động hàm ý ' + number(summary.implied_vol.vol * 100, 1) + '%');
    else if (summary.historical_vol_60) parts.push('biến động lịch sử 60 phiên ' + number(summary.historical_vol_60 * 100, 1) + '%');
    if (days > 365) parts.push('kỳ hạn ' + days + ' ngày vượt thang 365 ngày của biểu đồ');
    return parts.join(' · ');
  }

  async function submit(event) {
    event.preventDefault();
    const status = el('warrant-live-status');
    const symbol = el('warrant-symbol').value.trim().toUpperCase();
    if (!SYMBOL.test(symbol)) {
      status.textContent = MESSAGES.INVALID_SYMBOL;
      return;
    }
    el('warrant-load').disabled = true;
    status.textContent = 'Đang tải ' + symbol + '…';
    try {
      status.textContent = apply(await load(symbol));
    } catch (error) {
      status.textContent = MESSAGES[error.message] || 'Chưa tải được dữ liệu chứng quyền (' + error.message + ').';
    } finally {
      el('warrant-load').disabled = false;
    }
  }

  function sync() {
    el('warrant-live').hidden = el('model').value !== 'warrant';
  }

  el('warrant-live').addEventListener('submit', submit);
  el('model').addEventListener('change', sync);
  sync();
  return {sync};
})();
