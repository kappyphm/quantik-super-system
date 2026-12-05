"use client";
import { accountStyles } from "@/components/account/styles";
import { track } from "@/lib/analytics";
import { launchOffer } from "@/lib/launch-offer";
import { rememberPurchase, clearPurchase } from "@/lib/purchase-intent";
import { tw } from "@/lib/tailwind";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, isTerminalOrder } from "@/lib/api/client";
import { formatCountdown, formatDateTime, formatVnd } from "@/lib/api/format";
import type { Order, OrderStatus, Plan } from "@/lib/api/types";
import { PageHeading, Panel } from "../ui";
import { useSampleMode } from "../preferences";
import { Guard, accountCard, loadSession, useSession } from "./session";
import { ErrorNotice, PagedTable, ResourceState, useResource, type Column } from "./common";
import { QrImage } from "./qr-image";

const orderStatusNames: Record<OrderStatus, string> = { PENDING: "Chờ thanh toán", PAID: "Đã thanh toán", EXPIRED: "Hết hạn", CANCELLED: "Đã hủy", MISMATCH: "Cần đối soát" };
export const orderStatus = (value: string) => orderStatusNames[value as OrderStatus] || value;
const mutedClass = "muted [.terminal_&]:[color:var(--muted)]";
const noticeClass = "account-notice [padding:16px] [border-width:1px] [border-style:solid] [border-color:var(--border)] [border-left-width:3px] [border-left-style:solid] [border-left-color:var(--accent)] [border-radius:4px] [line-height:1.7] [margin:16px_0] [overflow-wrap:anywhere]";
const textLink = "text-link [color:var(--accent)] [text-decoration:underline]";
const orderColumns: Column<Order>[] = [
    { key: "order_code", label: "Mã đơn", render: o => o.order_code },
    { key: "amount", label: "Số tiền", render: o => formatVnd(o.amount) },
    { key: "status", label: "Trạng thái", render: o => orderStatus(o.status) },
    { key: "created_at", label: "Tạo lúc", render: o => formatDateTime(o.created_at) },
    { key: "expires_at", label: "Hạn thanh toán", render: o => formatDateTime(o.expires_at) },
    { key: "open", label: "Thao tác", render: o => <Link className={textLink} href={`/orders/${o.order_id}`}>Xem đơn →</Link> },
];
const paymentColumns: Column<Order>[] = [
    { key: "order_code", label: "Mã giao dịch", render: o => o.order_code },
    { key: "amount", label: "Số tiền", render: o => formatVnd(o.amount) },
    { key: "status", label: "Trạng thái", render: o => o.status === "PAID" ? "Đã xác nhận" : "Cần đối soát" },
    { key: "reason", label: "Lý do", render: o => o.failure_reason || "—" },
    { key: "paid_at", label: "Ghi nhận lúc", render: o => formatDateTime(o.paid_at ?? o.created_at) },
    { key: "open", label: "Thao tác", render: o => <Link className={textLink} href={`/orders/${o.order_id}`}>Xem đơn →</Link> },
];

export function AccountPage() { return <Guard><Account /></Guard>; }
function Account() {
    const session = useSession();
    const usage = useResource(signal => api.usage(signal));
    return <><PageHeading title="Tài khoản"><Link className={accountStyles.buttonPrimary} href="/plans">Xem các gói</Link></PageHeading>
    <div className="account-grid grid [grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))] [gap:20px] [margin:20px_0]"><Panel title="Thông tin tài khoản"><div className={accountStyles.card}><h2>{session.profile?.display_name || "Tài khoản của bạn"}</h2><dl className={accountStyles.facts}><div><dt>Email</dt><dd>{session.profile?.email || "Chưa có email được xác minh"}</dd></div><div><dt>Phương thức đăng nhập</dt><dd>Google</dd></div></dl><details><summary>Mã tài khoản</summary><code className="account-id [overflow-wrap:anywhere] [font-size:12px]">{session.profile?.id}</code></details><p className={mutedClass}>Giao diện đang lưu trên thiết bị này.</p></div></Panel>
    <Panel title="Quyền sử dụng"><div className={accountStyles.card}><ResourceState {...usage} retry={usage.reload}/>{usage.data && <><h2>{usage.data.active ? usage.data.plan.name : "Chưa có gói hiệu lực"}</h2><dl className={accountStyles.facts}>
        <div><dt>Yêu cầu phân tích còn lại hôm nay</dt><dd>{usage.data.remaining}/{usage.data.daily_limit}</dd></div>
        <div><dt>Phân tích chạy cùng lúc</dt><dd>{usage.data.active_jobs}/{usage.data.active_limit}</dd></div>
        <div><dt>Lượt xem quét hôm nay</dt><dd>{usage.data.screening.limit == null ? "Không giới hạn" : `${usage.data.screening.remaining}/${usage.data.screening.limit}`}</dd></div>
        <div><dt>Gói có hiệu lực đến</dt><dd>{formatDateTime(usage.data.subscription_valid_until)}</dd></div></dl>
        <p className={mutedClass}>Hạn mức đặt lại lúc 00:00 giờ Việt Nam ({formatDateTime(usage.data.daily_reset_at)}).</p></>}</div></Panel></div>
    <div className={accountStyles.actions}><Link className={accountStyles.buttonSecondary} href="/account/orders">Lịch sử đơn hàng</Link><Link className={accountStyles.buttonSecondary} href="/account/payments">Lịch sử giao dịch</Link></div>
  </>;
}
export function PlansPage() {
    const result = useResource(signal => api.plans(signal));
    const reload = result.reload;
    useEffect(() => {
        const refresh = () => { if (document.visibilityState === "visible") reload(); };
        window.addEventListener("focus", refresh);
        document.addEventListener("visibilitychange", refresh);
        return () => { window.removeEventListener("focus", refresh); document.removeEventListener("visibilitychange", refresh); };
    }, [reload]);
    const items = result.data?.items ?? [];
    return <><PageHeading title="Gói phân tích" description="Gói có hiệu lực theo thời hạn, giới hạn số yêu cầu mỗi ngày. Mua tiếp sẽ nối sau các kỳ đã mua."></PageHeading><ResourceState {...result} retry={result.reload}/>{result.data && <><div className="account-grid grid [grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))] [gap:20px] [margin:20px_0]">{items.map(plan => <PlanCard key={plan.plan_id} plan={plan}/>)}</div>{!items.length && <Panel title="Gói dịch vụ đang được cập nhật"><div className="space-y-3 p-6 text-sm leading-7"><p>Hiện chưa có gói được công bố. Danh sách sẽ xuất hiện tại đây khi gói được mở bán.</p><Link className="text-[var(--accent)] underline" href="/account">Xem tài khoản →</Link></div></Panel>}</>}</>;
}
function PlanCard({ plan }: { plan: Plan }) {
    const session = useSession(), router = useRouter();
    const discounted = launchOffer.enabled && plan.price_vnd === launchOffer.priceVnd;
    const [busy, setBusy] = useState(false), [error, setError] = useState<Error | null>(null);
    const key = useRef<string | null>(null);
    const card = useRef<HTMLElement>(null);
    useEffect(() => { if (new URLSearchParams(location.search).get("selected") === plan.plan_id) { card.current?.scrollIntoView({ behavior: "smooth", block: "center" }); card.current?.focus({ preventScroll: true }); } }, [plan.plan_id]);
    async function buy() {
        if (busy || !plan.purchasable) return;
        if (session.state !== "ready" || !session.profile) { setError(new Error("Vui lòng đăng nhập lại để tạo đơn.")); return; }
        setBusy(true);
        setError(null);
        const storageKey = `quantik.order.intent.${session.profile.id}.${plan.plan_id}`;
        // Chỉ lưu khóa yêu cầu ẩn danh để thử lại an toàn sau khi hết thời gian chờ.
        if (!key.current) { try { key.current = sessionStorage.getItem(storageKey); } catch { /* Storage có thể bị tắt. */ } }
        key.current ??= crypto.randomUUID();
        try { sessionStorage.setItem(storageKey, key.current); } catch { /* dùng bộ nhớ tạm */ }
        try {
            const order = await api.createOrder({ plan_id: plan.plan_id }, key.current);
            try { sessionStorage.removeItem(storageKey); } catch { /* tùy chọn */ }
            key.current = null;
            clearPurchase();
            track("begin_checkout", { plan: plan.name, price: plan.price_vnd });
            router.push(`/orders/${order.order_id}`);
        }
        catch (err) { setError(err as Error); }
        finally { setBusy(false); }
    }
    const paid = plan.price_vnd > 0;
    return <article ref={card} tabIndex={-1} data-recommended={paid || undefined} className="panel account-card plan-card relative [padding:24px] data-[recommended]:[border-color:var(--accent)]! data-[recommended]:[border-width:2px]! data-[recommended]:[box-shadow:0_0_60px_color-mix(in_srgb,var(--accent)_10%,transparent)] min-w-0 [&_>_p]:[line-height:1.7] [&_>_p]:[margin:12px_0] [&_h2]:[font-size:19px] [&_h2]:[margin:10px_0] max-[640px]:[padding:18px] [background:var(--surface)] [border-width:1px] [border-style:solid] [border-color:var(--border)] [border-radius:4px] overflow-hidden">{paid && <span className="absolute -top-px right-6 rounded-b-md bg-[var(--accent)] px-3 py-1 text-xs font-semibold text-[#172016] [.terminal[data-theme='light']_&]:text-white">Đề xuất</span>}<span className="account-eyebrow [font-size:12px] [letter-spacing:.12em] [color:var(--accent)]">{plan.duration_days} NGÀY</span><h2>{plan.name}</h2>{discounted && plan.list_price_vnd && <div className="mt-5 flex flex-wrap items-center gap-3 text-sm"><del className="text-[var(--muted)]" aria-label="Giá niêm yết">{formatVnd(plan.list_price_vnd)}</del><span className="rounded border border-[var(--accent)] px-2 py-1 text-[var(--accent)]">Ưu đãi đăng ký đợt này</span></div>}<strong className="account-price block [color:var(--accent)] data-[free]:[color:var(--text)] [font-size:clamp(32px,4vw,44px)] [font-weight:600] [letter-spacing:-0.02em] [margin:20px_0_4px]" data-free={!paid || undefined}>{paid ? formatVnd(plan.price_vnd) : "Miễn phí"}</strong>{paid && <p className="!mt-0 text-sm text-[var(--muted)]">≈ {formatVnd(Math.round(plan.price_vnd / Math.max(1, plan.duration_days) / 100) * 100)}/ngày</p>}<dl className={accountStyles.facts}><div><dt>Lượt phân tích mỗi ngày</dt><dd>{plan.daily_request_limit}</dd></div><div><dt>Phân tích chạy cùng lúc</dt><dd>{plan.active_limit}</dd></div><div><dt>Lượt xem quét mỗi ngày</dt><dd>{plan.screening_quota == null ? "Không giới hạn" : plan.screening_quota}</dd></div></dl><ul className="my-4 list-none space-y-2 p-0 text-sm leading-6">{["Quét toàn sàn: xếp hạng và nhóm cần thận trọng theo từng ca", "Báo cáo Quant: biến động, chế độ thị trường, nón giá, kế hoạch giao dịch", "Hạn mức lượt phân tích đặt lại lúc 00:00 giờ Việt Nam"].map(f => <li key={f} className="flex gap-2"><span aria-hidden="true" className="text-[var(--positive)]">✓</span>{f}</li>)}</ul>
    <ErrorNotice error={error}/>
    {plan.price_vnd === 0 ? <><p>Cấp tự động cho tài khoản mới, không cần thanh toán.</p><Link className={accountStyles.buttonSecondary} href={session.state === "ready" ? "/account" : "/login"}>{session.state === "ready" ? "Xem quyền sử dụng của tôi" : "Đăng nhập để bắt đầu"}</Link></> : session.state === "idle" || session.state === "loading" ? <button className="min-h-10 rounded-[4px] border border-[var(--border)] px-4 text-sm" disabled>Đang kiểm tra đăng nhập…</button> : session.state === "error" ? <button className="min-h-10 rounded-[4px] border border-[var(--border)] px-4 text-sm" onClick={() => void loadSession()}>Thử lại kết nối đăng nhập</button> : session.state === "ready" ? <button className={`${accountStyles.buttonPrimary} w-full`} disabled={!plan.purchasable || busy} onClick={() => void buy()}>Tiếp tục thanh toán</button> : <Link className={`${accountStyles.buttonPrimary} w-full`} onClick={() => { rememberPurchase("plan", plan.plan_id); track("select_plan", { plan: plan.name, price: plan.price_vnd, location: "plans" }); }} href="/login">Đăng nhập để mua</Link>}
    {paid && !plan.purchasable && <p className={mutedClass}>Gói này hiện chưa mở thanh toán.</p>}
  </article>;
}
export function OrderPage({ id }: { id: string }) { return <Guard><OrderDetail id={id}/></Guard>; }
function OrderDetail({ id }: { id: string }) {
    const sample = useSampleMode();
    const result = useResource(signal => api.order(id, signal), [id]);
    const [error, setError] = useState<Error | null>(null), [busy, setBusy] = useState(false), [copied, setCopied] = useState("");
    const [now, setNow] = useState(() => Date.now());
    const serverOffset = useRef(0);
    const order = result.data;
    const pending = order?.status === "PENDING";
    useEffect(() => { if (order?.server_now) { serverOffset.current = new Date(order.server_now).getTime() - Date.now(); setNow(Date.now() + serverOffset.current); } }, [order?.server_now]);
    useEffect(() => {
        if (!pending) return;
        const timer = setInterval(() => setNow(Date.now() + serverOffset.current), 1000);
        return () => clearInterval(timer);
    }, [pending]);
    const reload = result.reload;
    useEffect(() => {
        if (!order || isTerminalOrder(order)) return;
        const timer = setInterval(() => { if (document.visibilityState === "visible") reload(); }, result.error ? 15000 : 4000);
        return () => clearInterval(timer);
    }, [order, result.error, reload]);
    const remaining = order ? new Date(order.expires_at).getTime() - now : 0;
    const canTransfer = !result.error && pending && remaining > 0;
    async function copy(value: string, label: string) {
        try { await navigator.clipboard.writeText(value); setCopied(`Đã sao chép ${label}.`); }
        catch { setCopied("Không sao chép được. Bạn có thể chọn và sao chép thông tin bên dưới."); }
    }
    async function simulate() {
        setBusy(true); setError(null);
        try { await api.simulatePaid(id); reload(); }
        catch (err) { setError(err as Error); }
        finally { setBusy(false); }
    }
    return <><PageHeading title="Chi tiết đơn hàng"><Link className={accountStyles.buttonSecondary} href="/account/orders">Các đơn của tôi</Link></PageHeading><ResourceState {...result} retry={result.reload}/><ErrorNotice error={error}/>{order && <section className={accountCard}><div className="account-section-heading flex justify-between [gap:15px] flex-wrap items-center"><h2>Đơn #{order.order_code}</h2><span className={tw(`account-status ${order.status === "PAID" ? "positive" : ""}`)}>{orderStatus(order.status)}</span></div><strong className="account-price block [color:var(--accent)] [font-size:clamp(24px,4vw,34px)] [margin:20px_0]">{formatVnd(order.amount)}</strong>
    {canTransfer && <><p role="status">Còn {formatCountdown(remaining)} để thanh toán</p><div className="account-checkout grid [grid-template-columns:minmax(200px,280px)_minmax(0,1fr)] [gap:30px] [align-items:start] max-[640px]:[grid-template-columns:1fr]">{order.qr_code && <div><QrImage value={order.qr_code} className="account-qr block w-full [height:auto] [border-radius:4px] [background:white] max-[640px]:[max-width:280px] max-[640px]:[margin:auto]"/><p className={mutedClass}>Quét mã bằng ứng dụng ngân hàng. Nếu mã không hiển thị, mở trang thanh toán.</p></div>}<dl className={accountStyles.facts}><div><dt>Số tiền</dt><dd>{formatVnd(order.amount)} <button className={textLink} onClick={() => void copy(String(order.amount), "số tiền")}>Sao chép</button></dd></div><div><dt>Mã đơn</dt><dd>{order.order_code} <button className={textLink} onClick={() => void copy(String(order.order_code), "mã đơn")}>Sao chép</button></dd></div><div><dt>Hết hạn</dt><dd>{formatDateTime(order.expires_at)}</dd></div></dl></div><p className={noticeClass}>Chuyển đúng số tiền. Hệ thống tự xác nhận khi nhận được giao dịch.</p><p aria-live="polite">{copied}</p><div className={accountStyles.actions}>{order.checkout_url && <a className={accountStyles.buttonPrimary} href={order.checkout_url} target="_blank" rel="noopener noreferrer">Mở trang thanh toán PayOS</a>}{sample && <button className={accountStyles.buttonSecondary} disabled={busy} onClick={() => void simulate()}>Đã thanh toán (dữ liệu mẫu)</button>}</div></>}
    {pending && result.error && <p role="status">Tạm ẩn thông tin chuyển khoản vì chưa cập nhật được trạng thái đơn. Hệ thống sẽ tự thử lại; nếu đã chuyển tiền, không chuyển thêm.</p>}
    {pending && !result.error && !canTransfer && <p role="status">Đã hết thời gian chuyển khoản. Đang chờ máy chủ xác nhận trạng thái đơn; không chuyển tiền vào đơn này.</p>}
    {order.status === "MISMATCH" && <div className="my-5 rounded-[4px] border border-[var(--accent)] p-5 leading-7" role="status"><h3>Giao dịch đang được đối soát</h3><p>Đã có giao dịch liên quan đến đơn{order.failure_reason ? ` (${order.failure_reason})` : ""}. Bạn không cần chuyển thêm tiền hoặc tạo đơn mới cho lần thanh toán này.</p><p>Mã tham chiếu: <strong>{order.order_code}</strong></p><button className="text-[var(--accent)] underline" onClick={() => void copy(String(order.order_code), "mã tham chiếu")}>Sao chép mã hỗ trợ</button></div>}
    {order.status === "PAID" && <p className={`${noticeClass} positive [.terminal_&]:[color:var(--positive)]`}>Thanh toán đã được xác nhận. Nếu đang có gói, kỳ vừa mua sẽ nối tiếp kỳ hiện tại. <Link className={textLink} href="/account">Xem gói và hạn mức ngày →</Link></p>}
    {(order.status === "EXPIRED" || order.status === "CANCELLED") && <p>Đơn đã đóng. <Link className={textLink} href="/plans">Chọn gói và tạo đơn mới →</Link></p>}
    <p className={mutedClass}>Tạo lúc {formatDateTime(order.created_at)} · Hạn {formatDateTime(order.expires_at)}{order.paid_at ? ` · Thanh toán lúc ${formatDateTime(order.paid_at)}` : ""}</p>
  </section>}</>;
}
export function HistoryPage({ payments = false }: { payments?: boolean }) {
    return <Guard><PageHeading title={payments ? "Lịch sử giao dịch" : "Lịch sử đơn hàng"}><Link className={accountStyles.buttonSecondary} href="/account">Tài khoản</Link></PageHeading><Panel title={payments ? "Giao dịch của tôi" : "Đơn hàng của tôi"}><div className={accountStyles.card}>
        {payments
            ? <PagedTable<Order> fetchPage={(cursor, signal) => api.listOrders(cursor, signal)} columns={paymentColumns} filter={o => o.status === "PAID" || o.status === "MISMATCH"}/>
            : <PagedTable<Order> fetchPage={(cursor, signal) => api.listOrders(cursor, signal)} columns={orderColumns}/>}
    </div></Panel></Guard>;
}
