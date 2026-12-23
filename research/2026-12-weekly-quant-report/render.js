// node render.js <vào.html> <ra.pdf> [thư mục ảnh]: soát chữ rồi mới xuất PDF. Có lỗi thì dừng, không ghi PDF.
const { chromium } = require('playwright');
const path = require('path');

const inspect = () => {
  const FLOOR = 17, FOOTER_FLOOR = 16, errors = [];
  const lum = c => { const v = c.map(x => x / 255).map(x => x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
  const rgb = s => { const m = /rgba?\(([^)]+)\)/.exec(s || ''); if (!m) return null; const v = m[1].split(',').map(Number); return v.length > 3 && v[3] < 0.5 ? null : v.slice(0, 3); };
  document.querySelectorAll('.page').forEach((page, k) => {
    const name = `trang ${k + 1}`, P = page.getBoundingClientRect(), foot = page.querySelector('footer'), items = [];
    const walker = document.createTreeWalker(page, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode, el = node.parentElement;
      if (!node.textContent.trim()) continue;
      const range = document.createRange(); range.selectNodeContents(node);
      const cs = getComputedStyle(el), size = parseFloat(cs.fontSize), inSvg = !!el.closest('svg'), label = node.textContent.trim().slice(0, 50);
      if (/NaN|undefined|None|null|inf/.test(node.textContent)) errors.push(`${name}: giá trị hỏng "${label}"`);
      const limit = el.closest('footer') ? FOOTER_FLOOR : FLOOR;
      if (size < limit) errors.push(`${name}: chữ ${size}px dưới sàn ${limit} "${label}"`);
      for (const r of range.getClientRects()) {
        const pad = r.height * 0.2, box = { l: r.left, r: r.right, t: r.top + pad, b: r.bottom - pad, label, el, node };
        if (r.left < P.left + 88 || r.right > P.right - 88 || r.top < P.top || r.bottom > P.bottom - 10) errors.push(`${name}: tràn trang "${label}"`);
        if (foot && !el.closest('footer') && r.bottom > foot.getBoundingClientRect().top - 6) errors.push(`${name}: đè nguồn "${label}"`);
        items.push(box);
      }
      const r = range.getBoundingClientRect(), fg = rgb(inSvg ? cs.fill : cs.color);
      window.scrollTo(0, P.top + window.scrollY);
      const q = range.getBoundingClientRect();
      let bg = [255, 255, 255];
      for (const e of document.elementsFromPoint(q.left + q.width / 2, q.top + q.height / 2)) {
        if (e.tagName === 'text' || e === el) { if (e.tagName === 'text') continue; }
        const s = getComputedStyle(e), c = ['rect', 'circle', 'polygon'].includes(e.tagName) ? rgb(s.fill) : rgb(s.backgroundColor);
        if (c) { bg = c; break; }
      }
      const a = lum(fg), b = lum(bg), ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      if (ratio < (size >= 30 ? 3 : 4.5)) errors.push(`${name}: tương phản ${ratio.toFixed(1)} "${label}"`);
      window.scrollTo(0, 0);
    }
    for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
      const a = items[i], b = items[j];
      if (a.node === b.node) continue;
      const w = Math.min(a.r, b.r) - Math.max(a.l, b.l), h = Math.min(a.b, b.b) - Math.max(a.t, b.t);
      if (w > 2 && h > 2) errors.push(`${name}: chữ chồng chữ "${a.label}" và "${b.label}"`);
    }
    // Đường dữ liệu không được chạy qua chữ trong cùng biểu đồ.
    page.querySelectorAll('main svg').forEach(s => {
      const texts = items.filter(t => s.contains(t.el));
      s.querySelectorAll('polyline, line').forEach(g => {
        const n = 200, len = g.getTotalLength(), m = g.getScreenCTM();
        for (let i = 0; i <= n; i++) {
          const p = g.getPointAtLength(len * i / n).matrixTransform(m);
          const hit = texts.find(t => p.x > t.l + 1 && p.x < t.r - 1 && p.y > t.t + 1 && p.y < t.b - 1);
          if (hit) { errors.push(`${name}: đường chạy qua chữ "${hit.label}"`); break; }
        }
      });
    });
    const main = page.querySelector('main');
    if (main && foot) {
      const free = foot.getBoundingClientRect().top - main.getBoundingClientRect().bottom;
      if (free > 170) errors.push(`${name}: bỏ trống ${Math.round(free)}px cuối trang`);
    }
  });
  return [...new Set(errors)];
};

(async () => {
  const [input, output, shots] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  await page.goto('file://' + path.resolve(input));
  await page.evaluate(() => document.fonts.ready);
  const missing = await page.evaluate(() => ['IBM Plex Sans', 'Source Serif 4'].filter(f => ![...document.fonts].some(x => x.family.includes(f) && x.status === 'loaded')));
  const errors = [...missing.map(f => `thiếu phông ${f}`), ...await page.evaluate(inspect)];
  if (shots) {
    const pages = await page.$$('.page');
    for (let i = 0; i < pages.length; i++) await pages[i].screenshot({ path: path.join(shots, `${String(i + 1).padStart(2, '0')}.png`) });
  }
  if (errors.length) { console.error(errors.join('\n')); process.exitCode = 1; }
  else { await page.pdf({ path: output, width: '1920px', height: '1080px', printBackground: true }); console.log(`đạt: ${output}`); }
  await browser.close();
})();
