import Link from "next/link";

const LAYERS = [
  "Bối cảnh thị trường",
  "Chất lượng dữ liệu",
  "Khả năng mua bán",
  "Tín hiệu có hướng",
  "Trạng thái & xác nhận",
  "Phân phối & rủi ro",
  "Vốn & mức phơi nhiễm",
  "Điều kiện hành động",
  "Sức khỏe hệ thống",
];

const MODELS = [
  {
    tag: "Phân phối & kịch bản",
    name: "GARCH-t Monte Carlo",
    desc: "Một đường giá là một khả năng. Cả phân phối mới cho thấy rủi ro.",
  },
  {
    tag: "Nhận diện trạng thái",
    name: "Hidden Markov Model",
    desc: "Giá, biến động và thanh khoản gợi ý trạng thái ẩn của thị trường.",
  },
  {
    tag: "Biến động có điều kiện",
    name: "GARCH(1,1)-t",
    desc: "Cú sốc hôm qua và mức biến động trước đó tạo nên rủi ro hôm nay.",
  },
];

const FAQ = [
  "QuanTik có phải khuyến nghị mua bán không?",
  "Dữ liệu lấy từ đâu?",
  "Một lượt phân tích được tính thế nào?",
  "Thanh toán ra sao?",
  "Mua thêm khi gói còn hạn thì sao?",
  "Mô hình có đảm bảo thắng không?",
];

const EARLY = [
  { name: "Portfolio Intelligence", desc: "Tương quan, đóng góp rủi ro, mô phỏng kịch bản và kế hoạch giảm vị thế cho cả danh mục." },
  { name: "Định giá quyền chọn", desc: "Giá lý thuyết, Greeks và bề mặt biến động hàm ý theo giá thực hiện và kỳ hạn." },
  { name: "Phái sinh chỉ số VN30F", desc: "Basis giữa hợp đồng và VN30, rủi ro đòn bẩy theo ký quỹ và kịch bản đảo hạn." },
  { name: "Hợp đồng tương lai", desc: "Cấu trúc kỳ hạn, chi phí roll và phân phối lãi/lỗ theo từng kỳ hạn." },
  { name: "Chứng quyền có bảo đảm", desc: "Giá trị hợp lý, độ nhạy và điểm hòa vốn của chứng quyền theo cổ phiếu cơ sở." },
];

function SearchBox() {
  return (
    <form action="/analysis" className="flex w-full max-w-xl items-center gap-2 rounded-lg border border-emerald-900/60 bg-[#0b1f14] p-1.5">
      <input
        name="symbol"
        placeholder="Nhập mã cổ phiếu, ví dụ FPT"
        className="min-w-0 flex-1 bg-transparent px-3 py-2 text-sm text-emerald-50 placeholder:text-emerald-200/40 outline-none"
      />
      <button type="submit" className="shrink-0 rounded-md bg-[#ff8a4c] px-5 py-2.5 text-sm font-semibold text-[#1a0e04] hover:bg-[#ff9a63]">
        Kiểm định →
      </button>
    </form>
  );
}

export default function Home() {
  return (
    <div className="min-h-screen bg-[#050f09] text-emerald-50">
      <header className="border-b border-emerald-900/40">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <Link href="/" className="text-xl font-bold tracking-tight">
            Quan<span className="text-[#ff8a4c]">Tik</span>
          </Link>
          <nav className="hidden items-center gap-6 text-sm text-emerald-100/80 md:flex">
            <a href="#cach-hoat-dong" className="hover:text-white">Cách hoạt động</a>
            <a href="#bao-cao-mau" className="hover:text-white">Báo cáo mẫu</a>
            <Link href="/plans" className="hover:text-white">Bảng giá</Link>
            <Link href="/screener" className="hover:text-white">Thị trường ↗</Link>
          </nav>
          <div className="flex items-center gap-3">
            <Link href="/login" className="text-sm text-emerald-100/90 hover:text-white">Đăng nhập</Link>
            <Link href="/plans" className="rounded-md bg-[#ff8a4c] px-4 py-2 text-sm font-semibold text-[#1a0e04] hover:bg-[#ff9a63]">Xem bảng giá</Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6">
        <section className="grid items-center gap-10 py-16 lg:grid-cols-2">
          <div>
            <p className="text-xs font-semibold tracking-[0.2em] text-emerald-300/80">● KIỂM ĐỊNH CỔ PHIẾU VIỆT NAM</p>
            <h1 className="mt-5 text-5xl font-bold leading-[1.05] tracking-tight">
              Nghe một mã.<br />Đừng bỏ tiền<br /><span className="text-[#ff8a4c]">khi chưa hiểu.</span>
            </h1>
            <p className="mt-5 max-w-md text-base leading-7 text-emerald-100/75">
              Nhập một mã, nhận hồ sơ bằng chứng trong một báo cáo: nên loại, theo dõi,
              chờ xác nhận hay lập kế hoạch — kèm vùng giá và giới hạn rủi ro để bạn tự quyết định.
            </p>
            <div className="mt-7"><SearchBox /></div>
            <p className="mt-5 text-xs text-emerald-100/60">
              <span className="font-semibold text-emerald-50">1.600+</span> mã HOSE · HNX · UPCOM
              <span className="mx-3">·</span><span className="font-semibold text-emerald-50">9</span> lớp kiểm tra
              <span className="mx-3">·</span><span className="font-semibold text-emerald-50">4</span> kết luận rõ ràng
            </p>
          </div>
          <div className="rounded-xl border border-emerald-900/50 bg-[#0a1c11] p-5">
            <div className="flex items-center justify-between text-[11px] tracking-widest text-emerald-200/60">
              <span>QUANTIK / MODEL EXPLORER</span><span>3D</span>
            </div>
            <p className="mt-4 text-[11px] tracking-widest text-emerald-300/80">● PHÂN PHỐI &amp; RỦI RO</p>
            <div className="mt-1 flex items-center justify-between">
              <h2 className="text-xl font-semibold">GARCH-t Monte Carlo <span className="text-[#ff8a4c]">↗</span></h2>
              <span className="rounded border border-amber-400/40 px-2 py-0.5 text-[10px] text-amber-300">MÔ PHỎNG</span>
            </div>
            <svg viewBox="0 0 520 240" className="mt-4 w-full" role="img" aria-label="Minh họa phân phối Monte Carlo">
              {Array.from({ length: 14 }).map((_, i) => (
                <path key={i} d={`M0 ${200 - i * 6} C 120 ${170 - i * 7}, 260 ${150 - i * 5 + (i % 3) * 8}, 520 ${60 + i * 9}`} fill="none" stroke="#2f7d5b" strokeWidth="1" opacity={0.35 + (i % 4) * 0.12} />
              ))}
              <path d="M0 190 C 140 175, 280 150, 520 110" fill="none" stroke="#ff8a4c" strokeWidth="2.5" />
            </svg>
            <div className="mt-2 flex justify-between text-[11px] text-emerald-200/60">
              <span>MINH HỌA CƠ CHẾ</span><span>Kéo để xoay 3D</span>
            </div>
            <p className="mt-4 border-t border-emerald-900/50 pt-3 text-sm text-emerald-100/80">Nhiều kịch bản. Một ngân sách rủi ro.</p>
            <div className="mt-3 grid grid-cols-3 divide-x divide-emerald-900/50 rounded-lg border border-emerald-900/50 text-center text-xs">
              <span className="py-2.5">Hidden Markov Model ↗</span>
              <span className="py-2.5">GARCH(1,1)-t ↗</span>
              <span className="py-2.5">Hurst Regime ↗</span>
            </div>
          </div>
        </section>

        <section className="border-t border-emerald-900/40 py-16">
          <p className="text-xs font-semibold tracking-[0.2em] text-emerald-300/80">● VÌ SAO CẦN KIỂM ĐỊNH</p>
          <h2 className="mt-4 max-w-2xl text-4xl font-bold leading-tight">Hơn 1.600 mã. Bạn cần <span className="text-[#ff8a4c]">bằng chứng</span>, không cần thêm lời đồn.</h2>
          <p className="mt-4 max-w-2xl text-emerald-100/70">Phần lớn quyết định mua đến từ một cái tên nghe được và một nhịp tăng giá. QuanTik đặt mã đó qua cùng một quy trình kiểm tra, mỗi lần như nhau.</p>
          <div className="mt-10 grid gap-4 md:grid-cols-3">
            {[
              ["01", "Loại sớm mã rủi ro", "Dữ liệu lỗi, thanh khoản mỏng hay biến động bất thường bị gắn cờ trước khi bạn kịp xuống tiền."],
              ["02", "Biết khi nào nên hành động", "Mỗi kết luận đi kèm điều kiện kích hoạt cụ thể, không phải một lời hô mua."],
              ["03", "Kiểm soát số tiền có thể mất", "Vùng giá mô phỏng, điểm dừng lỗ và ngân sách rủi ro hiển thị ngay trong báo cáo."],
            ].map(([n, t, d]) => (
              <div key={n} className="rounded-xl border border-emerald-900/50 bg-[#0a1c11] p-6">
                <p className="text-xs text-emerald-300/70">{n}</p>
                <h3 className="mt-3 font-semibold">{t}</h3>
                <p className="mt-2 text-sm leading-6 text-emerald-100/65">{d}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="cach-hoat-dong" className="border-t border-emerald-900/40 py-16">
          <p className="text-xs font-semibold tracking-[0.2em] text-emerald-300/80">● CÁCH HOẠT ĐỘNG</p>
          <h2 className="mt-4 text-4xl font-bold">Hiểu trước. Quyết định sau.</h2>
          <p className="mt-3 text-emerald-100/70">Ba bước, một báo cáo. Quyết định cuối cùng luôn thuộc về bạn.</p>
          <div className="mt-10 grid gap-4 md:grid-cols-3">
            {[
              ["1", "Nhập mã bạn đang quan tâm", "Mã nghe từ bạn bè, môi giới hay mạng xã hội — chỉ cần 3 ký tự."],
              ["2", "Hệ thống kiểm tra 9 lớp", "Dữ liệu, thanh khoản, xu hướng, trạng thái thị trường, phân phối rủi ro và vốn."],
              ["3", "Nhận hồ sơ bằng chứng", "Kết luận dễ hiểu, vùng giá, rủi ro và các mốc cần theo dõi. Bạn tự quyết định."],
            ].map(([n, t, d]) => (
              <div key={n} className="rounded-xl border border-emerald-900/50 bg-[#0a1c11] p-6">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#ff8a4c] text-sm font-bold text-[#1a0e04]">{n}</span>
                <h3 className="mt-4 font-semibold">{t}</h3>
                <p className="mt-2 text-sm leading-6 text-emerald-100/65">{d}</p>
              </div>
            ))}
          </div>
          <div className="mt-10 flex items-baseline justify-between">
            <h3 className="font-semibold">9 lớp kiểm tra bên trong</h3>
            <p className="text-xs text-emerald-100/50">Bấm từng lớp để xem cách kiểm tra</p>
          </div>
          <div className="mt-3 grid overflow-hidden rounded-xl border border-emerald-900/50 md:grid-cols-3">
            {LAYERS.map((l, i) => (
              <div key={l} className="flex items-center justify-between border-emerald-900/40 px-4 py-3 text-sm [&:not(:last-child)]:border-b md:[&:nth-child(-n+6)]:border-b md:[&:nth-child(3n)]:border-r-0 md:border-r">
                <span><span className="mr-3 text-xs text-emerald-300/60">{String(i + 1).padStart(2, "0")}</span>{l}</span>
                <span className="text-[#ff8a4c]">↗</span>
              </div>
            ))}
          </div>
        </section>

        <section id="bao-cao-mau" className="border-t border-emerald-900/40 py-16">
          <div className="grid gap-10 lg:grid-cols-2">
            <div>
              <p className="text-xs font-semibold tracking-[0.2em] text-emerald-300/80">● BÁO CÁO MẪU</p>
              <h2 className="mt-4 text-4xl font-bold leading-tight">Một báo cáo. <span className="text-[#ff8a4c]">Bốn hướng hành động.</span></h2>
              <p className="mt-4 text-emerald-100/70">Mỗi báo cáo kết thúc bằng một trong bốn kết luận, kèm lý do và điều kiện cụ thể.</p>
              <div className="mt-8 divide-y divide-emerald-900/50">
                {[
                  ["AVOID", "Loại", "Dữ liệu, thanh khoản hoặc rủi ro không đạt điều kiện.", "text-red-300"],
                  ["WATCH", "Theo dõi", "Bằng chứng chưa đủ; giữ mã trong tầm quan sát.", "text-emerald-50"],
                  ["BUY_SETUP", "Chờ xác nhận", "Có cơ hội, cần chờ điều kiện kích hoạt.", "text-amber-300"],
                  ["BUY_NOW", "Lập kế hoạch", "Đối chiếu điều kiện, vốn và giới hạn rủi ro trước khi thực hiện.", "text-emerald-300"],
                ].map(([code, label, desc, color]) => (
                  <div key={code} className="grid grid-cols-[110px_1fr] gap-4 py-4">
                    <span className="text-[11px] tracking-widest text-emerald-200/50">{code}</span>
                    <span><span className={`font-semibold ${color}`}>{label}</span><br /><span className="text-sm text-emerald-100/60">{desc}</span></span>
                  </div>
                ))}
              </div>
            </div>
            <div className="rounded-xl border border-emerald-900/50 bg-[#0a1c11] p-5">
              <div className="flex items-center justify-between text-xs text-emerald-200/60">
                <span><span className="mr-2 rounded bg-emerald-50 px-1.5 py-0.5 font-semibold text-[#0a1c11]">MÃ MẪU</span> Báo cáo kiểm định · horizon 20 phiên</span>
                <span className="rounded border border-amber-400/40 px-2 py-0.5 text-amber-300">Số liệu minh họa</span>
              </div>
              <p className="mt-5 text-xs text-emerald-200/60">Kết luận</p>
              <p className="mt-1 text-2xl font-bold text-amber-300">Chờ xác nhận <span className="text-xs font-normal tracking-widest text-emerald-200/60">BUY_SETUP</span></p>
              <p className="mt-2 text-sm leading-6 text-emerald-100/70">Xu hướng trung hạn tích cực nhưng dòng thuận chưa đủ. Chỉ cân nhắc khi giá đóng cửa vượt vùng kháng cự kèm khối lượng xác nhận.</p>
              <div className="mt-5 grid grid-cols-2 gap-3">
                <div className="rounded-lg border border-emerald-900/50 p-3"><p className="text-xs text-emerald-200/60">Điểm dừng lỗ</p><p className="mt-1 text-lg font-semibold">−6,5%</p></div>
                <div className="rounded-lg border border-emerald-900/50 p-3"><p className="text-xs text-emerald-200/60">Tỷ lệ lời/lỗ kỳ vọng</p><p className="mt-1 text-lg font-semibold">1 : 1,8</p></div>
              </div>
              <p className="mt-5 text-xs text-emerald-200/60">Bằng chứng theo lớp</p>
              <div className="mt-2 space-y-2">
                {[
                  ["Chất lượng dữ liệu", "Đủ phiên, không có bước nhảy bất thường", "Đạt"],
                  ["Khả năng mua bán", "Thanh khoản đủ cho quy mô vốn đã nhập", "Đạt"],
                  ["Xu hướng & dòng tiền", "Momentum trung hạn hỗ trợ", "Đạt"],
                  ["Đồng thuận mô hình", "Mới 2/3 nhánh cùng chiều", "Chờ"],
                  ["Rủi ro đuôi", "Biến động trong ngân sách rủi ro", "Đạt"],
                ].map(([t, d, s]) => (
                  <div key={t} className="flex items-start justify-between rounded-lg border border-emerald-900/50 p-3">
                    <span><span className="block text-sm font-medium">{t}</span><span className="text-xs text-emerald-100/55">{d}</span></span>
                    <span className={`rounded px-2 py-0.5 text-[11px] ${s === "Đạt" ? "bg-emerald-500/15 text-emerald-300" : "bg-amber-500/15 text-amber-300"}`}>{s}</span>
                  </div>
                ))}
              </div>
              <p className="mt-4 border-t border-emerald-900/50 pt-3 text-[11px] text-emerald-100/45">Ví dụ minh họa bố cục — không phải kết quả của một cổ phiếu thật và không phải khuyến nghị đầu tư.</p>
            </div>
          </div>
        </section>

        <section className="border-t border-emerald-900/40 py-16">
          <p className="text-xs font-semibold tracking-[0.2em] text-emerald-300/80">● BÊN TRONG HỆ THỐNG</p>
          <h2 className="mt-4 text-4xl font-bold">Nhìn thấy cơ chế, không phải hộp đen.</h2>
          <p className="mt-3 text-emerald-100/70">Mỗi mô hình ghi rõ đầu vào, đầu ra và giới hạn áp dụng.</p>
          <div className="mt-10 grid gap-4 md:grid-cols-3">
            {MODELS.map((m) => (
              <div key={m.name} className="rounded-xl border border-emerald-900/50 bg-[#0a1c11] p-5">
                <p className="text-xs text-emerald-300/75">{m.tag}</p>
                <h3 className="mt-2 font-semibold">{m.name} <span className="float-right text-[#ff8a4c]">↗</span></h3>
                <p className="mt-2 text-sm leading-6 text-emerald-100/65">{m.desc}</p>
                <p className="mt-4 text-xs text-emerald-100/50">Hiểu mô hình →</p>
              </div>
            ))}
          </div>
          <div className="mt-6 text-center">
            <span className="inline-block rounded-md border border-emerald-800/60 px-4 py-2 text-sm">Xem thêm 4 mô hình</span>
          </div>
        </section>

        <section className="border-t border-emerald-900/40 py-16">
          <p className="text-xs font-semibold tracking-[0.2em] text-emerald-300/80">● BẢNG GIÁ</p>
          <h2 className="mt-4 text-4xl font-bold">Rẻ hơn <span className="text-[#ff8a4c]">một lệnh mua sai.</span></h2>
          <p className="mt-3 text-emerald-100/70">Một gói, đủ để kiểm định mọi mã bạn quan tâm mỗi ngày.</p>
          <div className="mt-10 grid gap-8 lg:grid-cols-2">
            <div>
              <p className="text-xs tracking-widest text-emerald-200/60">ĐÃ BAO GỒM</p>
              <div className="mt-3 space-y-2">
                {[
                  "Quét toàn sàn: 5 mã tốt nhất và 5 mã nên tránh",
                  "Báo cáo Quant đầy đủ: kết luận, vùng giá, rủi ro",
                  "Hạn mức lượt phân tích đặt lại mỗi ngày lúc 00:00",
                  "Gia hạn nối tiếp, không mất ngày còn lại",
                ].map((f) => (
                  <p key={f} className="rounded-lg border border-emerald-900/50 bg-[#0a1c11] px-4 py-3 text-sm"><span className="mr-2 text-emerald-300">✓</span>{f}</p>
                ))}
                <p className="rounded-lg border border-[#ff8a4c]/40 bg-[#0a1c11] px-4 py-3 text-sm"><span className="mr-2 text-[#ff8a4c]">★</span>Truy cập sớm 5 mô hình mới: danh mục, quyền chọn, phái sinh…</p>
              </div>
            </div>
            <div className="relative rounded-xl border-2 border-[#ff8a4c] bg-[#0a1c11] p-6">
              <span className="absolute -top-3 left-5 rounded-full bg-[#ff8a4c] px-3 py-0.5 text-[11px] font-bold text-[#1a0e04]">Đề xuất</span>
              <div className="flex items-baseline justify-between"><h3 className="text-lg font-semibold">QuanTik Pro</h3><span className="text-sm text-emerald-100/60">30 ngày</span></div>
              <p className="mt-3 text-sm text-emerald-100/50"><s>229.000 đ</s> <span className="ml-2 rounded border border-[#ff8a4c]/50 px-2 py-0.5 text-xs text-[#ff8a4c]">Giảm 35% đợt này</span></p>
              <p className="mt-1 text-5xl font-bold text-[#ff8a4c]">149.000 đ</p>
              <p className="mt-2 text-sm text-emerald-100/70">Chỉ khoảng <span className="font-semibold text-emerald-50">5.000 đ/ngày</span> · 20 lượt phân tích mỗi ngày</p>
              <div className="mt-4 flex flex-wrap gap-2 text-xs">
                {["Danh mục", "Options", "Phái sinh", "Futures", "Chứng quyền"].map((t) => (
                  <span key={t} className="rounded-full border border-emerald-800/60 px-3 py-1">{t}</span>
                ))}
              </div>
              <Link href="/plans" className="mt-6 block rounded-md bg-[#ff8a4c] py-3 text-center font-semibold text-[#1a0e04] hover:bg-[#ff9a63]">Chọn QuanTik Pro</Link>
              <p className="mt-3 text-center text-xs text-emerald-100/50">Thanh toán chuyển khoản QR · Hệ thống tự kích hoạt khi nhận tiền</p>
            </div>
          </div>
          <p className="mt-12 text-xs font-semibold tracking-widest text-[#ff8a4c]">★ ĐẶC QUYỀN PRO</p>
          <h3 className="mt-2 text-2xl font-bold">Truy cập sớm các mô hình mới</h3>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {EARLY.map((e) => (
              <div key={e.name} className="rounded-xl border border-emerald-900/50 bg-[#0a1c11] p-4">
                <span className="rounded border border-amber-400/40 px-1.5 py-0.5 text-[10px] text-amber-300">Sắp ra mắt</span>
                <h4 className="mt-3 text-sm font-semibold">{e.name}</h4>
                <p className="mt-2 text-xs leading-5 text-emerald-100/60">{e.desc}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="border-t border-emerald-900/40 py-16">
          <div className="grid gap-10 lg:grid-cols-[1fr_1.4fr]">
            <div>
              <p className="text-xs font-semibold tracking-[0.2em] text-emerald-300/80">● CÂU HỎI THƯỜNG GẶP</p>
              <h2 className="mt-4 text-4xl font-bold">Trước khi bạn bắt đầu.</h2>
            </div>
            <div className="divide-y divide-emerald-900/50 rounded-xl border border-emerald-900/50 bg-[#0a1c11]">
              {FAQ.map((q) => (
                <p key={q} className="flex items-center justify-between px-5 py-4 text-sm">{q}<span className="text-[#ff8a4c]">+</span></p>
              ))}
            </div>
          </div>
        </section>

        <section className="border-t border-emerald-900/40 py-20 text-center">
          <p className="text-xs font-semibold tracking-[0.2em] text-emerald-300/80">● VỐN CỦA BẠN. QUYẾT ĐỊNH CỦA BẠN.</p>
          <h2 className="mt-4 text-4xl font-bold">Bắt đầu từ mã bạn đang quan tâm.</h2>
          <div className="mx-auto mt-8 flex justify-center"><SearchBox /></div>
          <p className="mt-4 text-sm text-emerald-100/60">Hoặc <Link href="/plans" className="underline underline-offset-4 hover:text-white">xem bảng giá</Link></p>
        </section>
      </main>

      <footer className="border-t border-emerald-900/40">
        <div className="mx-auto flex max-w-6xl flex-wrap items-start justify-between gap-6 px-6 py-8">
          <div>
            <p className="font-bold">Quan<span className="text-[#ff8a4c]">Tik</span></p>
            <p className="mt-2 max-w-sm text-xs leading-5 text-emerald-100/50">QuanTik cung cấp công cụ phân tích định lượng, không phải khuyến nghị đầu tư. Hình minh họa trên trang mô tả cơ chế; kết quả thực tế xem trong ứng dụng.</p>
          </div>
          <nav className="flex gap-6 text-sm text-emerald-100/70">
            <Link href="/plans" className="hover:text-white">Bảng giá</Link>
            <Link href="/screener" className="hover:text-white">Thị trường</Link>
            <Link href="/login" className="hover:text-white">Đăng nhập</Link>
            <a href="#top" className="hover:text-white">Về đầu trang ↑</a>
          </nav>
        </div>
      </footer>
    </div>
  );
}
