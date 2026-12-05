"use client";
import { accountStyles } from "@/components/account/styles";
import { track } from "@/lib/analytics";
import { launchOffer } from "@/lib/launch-offer";
import { rememberPurchase, clearPurchase } from "@/lib/purchase-intent";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, isTerminalOrder } from "@/lib/api/client";
import { formatCountdown, formatDateTime, formatVnd } from "@/lib/api/format";
import type { Order, OrderStatus, Plan } from "@/lib/api/types";
import { CheckCircle2, Clock, Crown, Check, UserRound, Gauge, History, ReceiptText } from "lucide-react";
import { PageHeading } from "../ui";
import { Badge, Card, Meter, Notice, kit } from "../kit/kit";
import c from "./customer.module.css";
import { useSampleMode } from "../preferences";
import { Guard, loadSession, useSession } from "./session";
import { ErrorNotice, PagedTable, ResourceState, useResource, type Column } from "./common";
import { QrImage } from "./qr-image";

const orderStatusNames: Record<OrderStatus, string> = { PENDING: "Chờ thanh toán", PAID: "Đã thanh toán", EXPIRED: "Hết hạn", CANCELLED: "Đã hủy", MISMATCH: "Cần đối soát" };
export const orderStatus = (value: string) => orderStatusNames[value as OrderStatus] || value;
const statusTone: Record<string, "positive" | "warn" | "negative" | "neutral" | "info"> = { PENDING: "warn", PAID: "positive", EXPIRED: "neutral", CANCELLED: "neutral", MISMATCH: "negative" };
const textLink = c.link;
const orderColumns: Column<Order>[] = [
    { key: "order_code", label: "Mã đơn", render: o => o.order_code },
    { key: "amount", label: "Số tiền", render: o => formatVnd(o.amount) },
    { key: "status", label: "Trạng thái", render: o => <Badge tone={statusTone[o.status] ?? "neutral"}>{orderStatus(o.status)}</Badge> },
    { key: "created_at", label: "Tạo lúc", render: o => formatDateTime(o.created_at) },
    { key: "expires_at", label: "Hạn thanh toán", render: o => formatDateTime(o.expires_at) },
    { key: "open", label: "Thao tác", render: o => <Link className={textLink} href={`/orders/${o.order_id}`}>Xem đơn →</Link> },
];
const paymentColumns: Column<Order>[] = [
    { key: "order_code", label: "Mã giao dịch", render: o => o.order_code },
    { key: "amount", label: "Số tiền", render: o => formatVnd(o.amount) },
    { key: "status", label: "Trạng thái", render: o => o.status === "PAID" ? <Badge tone="positive">Đã xác nhận</Badge> : <Badge tone="negative">Cần đối soát</Badge> },
    { key: "reason", label: "Lý do", render: o => o.failure_reason || "—" },
    { key: "paid_at", label: "Ghi nhận lúc", render: o => formatDateTime(o.paid_at ?? o.created_at) },
    { key: "open", label: "Thao tác", render: o => <Link className={textLink} href={`/orders/${o.order_id}`}>Xem đơn →</Link> },
];

export function AccountPage() { return <Guard><Account /></Guard>; }
const quotaTone = (remaining: number, limit: number) => (limit <= 0 ? "neutral" : remaining / limit >= 0.4 ? "positive" : remaining / limit >= 0.15 ? "warn" : "negative") as "positive" | "warn" | "negative" | "neutral";
function Account() {
    const session = useSession();
    const usage = useResource(signal => api.usage(signal));
    const name = session.profile?.display_name || "Tài khoản của bạn";
    const email = session.profile?.email && !/@example\./.test(session.profile.email) ? session.profile.email : null;
    const u = usage.data;
    return <><PageHeading title="Tài khoản"><Link className={kit.btnPrimary} href="/plans">Xem các gói</Link></PageHeading>
    <div className={c.grid}>
      <Card tone="info" icon={UserRound} title="Thông tin tài khoản"><div className={c.profile}><span className={c.avatar} aria-hidden="true">{name.trim().charAt(0).toUpperCase()}</span><div><h2>{name}</h2>{email && <p>{email}</p>}<p>Đăng nhập bằng Google</p></div></div></Card>
      <Card tone="positive" icon={Gauge} title="Quyền sử dụng"><ResourceState {...usage} retry={usage.reload}/>{u && <div className={c.quota}>
        <div className={c.quotaHead}><Badge tone={u.active ? "positive" : "neutral"} icon={Crown}>{u.active ? u.plan.name : "Chưa có gói hiệu lực"}</Badge>{u.subscription_valid_until && <span className={kit.muted} style={{ fontSize: 14 }}>Hiệu lực đến {formatDateTime(u.subscription_valid_until)}</span>}</div>
        <Meter label="Yêu cầu phân tích còn lại hôm nay" valueText={`${u.remaining}/${u.daily_limit}`} value={u.remaining} max={Math.max(1, u.daily_limit)} tone={quotaTone(u.remaining, u.daily_limit)}/>
        {u.screening.limit == null ? <Meter label="Lượt xem quét hôm nay" valueText="Không giới hạn" value={100} tone="info"/> : <Meter label="Lượt xem quét còn lại hôm nay" valueText={`${u.screening.remaining}/${u.screening.limit}`} value={u.screening.remaining ?? 0} max={Math.max(1, u.screening.limit)} tone={quotaTone(u.screening.remaining ?? 0, u.screening.limit)}/>}
        <Meter label="Phân tích đang chạy" valueText={`${u.active_jobs}/${u.active_limit}`} value={u.active_jobs} max={Math.max(1, u.active_limit)} tone="info"/>
        <p className={kit.muted} style={{ margin: 0, fontSize: 14 }}>Hạn mức đặt lại lúc 00:00 giờ Việt Nam.</p></div>}</Card>
    </div>
    <Card tone="model" icon={History} title="Lịch sử"><div className={c.history}><Link className={kit.btn} href="/account/orders"><ReceiptText size={16}/>Lịch sử đơn hàng</Link><Link className={kit.btn} href="/account/payments"><History size={16}/>Lịch sử giao dịch</Link></div></Card>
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
    const items = [...(result.data?.items ?? [])].sort((a, b) => a.price_vnd - b.price_vnd);
    return <><PageHeading title="Gói phân tích" description="Gói có hiệu lực theo thời hạn, giới hạn số yêu cầu mỗi ngày. Mua tiếp sẽ nối sau các kỳ đã mua."></PageHeading><ResourceState {...result} retry={result.reload}/>{result.data && <><div className={c.plans}>{items.map(plan => <PlanCard key={plan.plan_id} plan={plan}/>)}</div>{!items.length && <Card title="Gói dịch vụ đang được cập nhật"><p>Hiện chưa có gói được công bố. Danh sách sẽ xuất hiện tại đây khi gói được mở bán.</p><Link className={c.link} href="/account">Xem tài khoản →</Link></Card>}</>}</>;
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
    const perks = ["Quét toàn sàn: xếp hạng và nhóm cần thận trọng theo từng ca", "Báo cáo Quant: biến động, chế độ thị trường, nón giá, kế hoạch giao dịch", "Hạn mức lượt phân tích đặt lại lúc 00:00 giờ Việt Nam"];
    return <article ref={card} tabIndex={-1} data-pro={paid || undefined} className={c.plan}>
      {paid && <span className={c.ribbon}>Đề xuất</span>}
      <div className={c.planName}><h2>{plan.name}</h2><Badge tone={paid ? "accent" : "neutral"}>{paid ? `${plan.duration_days} ngày` : "Cấp khi đăng ký"}</Badge></div>
      {discounted && plan.list_price_vnd && <div className={c.offer}><del aria-label="Giá niêm yết">{formatVnd(plan.list_price_vnd)}</del><Badge tone="accent">Ưu đãi đăng ký đợt này</Badge></div>}
      <div><p className={c.price} data-free={!paid || undefined}>{paid ? formatVnd(plan.price_vnd) : "Miễn phí"}</p>{paid && <p className={c.perDay}>≈ {formatVnd(Math.round(plan.price_vnd / Math.max(1, plan.duration_days) / 100) * 100)}/ngày</p>}</div>
      <div className={c.big}><strong>{plan.daily_request_limit}</strong><span>lượt phân tích mỗi ngày</span></div>
      <dl className={kit.facts}><div><dt>Phân tích chạy cùng lúc</dt><dd>{plan.active_limit}</dd></div><div><dt>Lượt xem quét mỗi ngày</dt><dd>{plan.screening_quota == null ? "Không giới hạn" : plan.screening_quota}</dd></div></dl>
      <ul className={c.perks}>{perks.map(f => <li key={f}><Check size={16} aria-hidden="true"/>{f}</li>)}</ul>
      <div className={c.spacer}/>
      <ErrorNotice error={error}/>
      {plan.price_vnd === 0 ? <><p className={kit.muted} style={{ margin: 0, fontSize: 14 }}>Cấp tự động cho tài khoản mới, không cần thanh toán.</p><Link className={kit.btn} href={session.state === "ready" ? "/account" : "/login"}>{session.state === "ready" ? "Xem quyền sử dụng của tôi" : "Đăng nhập để bắt đầu"}</Link></> : session.state === "idle" || session.state === "loading" ? <button className={kit.btn} disabled>Đang kiểm tra đăng nhập…</button> : session.state === "error" ? <button className={kit.btn} onClick={() => void loadSession()}>Thử lại kết nối đăng nhập</button> : session.state === "ready" ? <button className={kit.btnPrimary} disabled={!plan.purchasable || busy} onClick={() => void buy()}>{busy ? "Đang tạo đơn…" : "Tiếp tục thanh toán"}</button> : <Link className={kit.btnPrimary} onClick={() => { rememberPurchase("plan", plan.plan_id); track("select_plan", { plan: plan.name, price: plan.price_vnd, location: "plans" }); }} href="/login">Đăng nhập để mua</Link>}
      {paid && !plan.purchasable && <p className={kit.muted} style={{ margin: 0, fontSize: 14 }}>Gói này hiện chưa mở thanh toán.</p>}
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
    const mm = Math.max(0, Math.floor(remaining / 1000));
    return <><PageHeading title="Chi tiết đơn hàng"><Link className={kit.btn} href="/account/orders">Các đơn của tôi</Link></PageHeading><ResourceState {...result} retry={result.reload}/><ErrorNotice error={error}/>{order && <div className={c.order}>
    <Card tone={order.status === "PAID" ? "positive" : order.status === "PENDING" ? "warn" : "negative"} icon={ReceiptText} title={`Đơn #${order.order_code}`} action={order.status === "PENDING" && canTransfer ? <Badge tone={mm < 120 ? "negative" : "warn"} size="lg" icon={Clock}>Còn {formatCountdown(remaining)}</Badge> : <Badge tone={statusTone[order.status] ?? "neutral"} size="lg">{orderStatus(order.status)}</Badge>}>
    <div className={c.orderTop}><div><div className={c.code}>Số tiền cần thanh toán</div><p className={c.amount}>{formatVnd(order.amount)}</p></div></div>
    {order.status === "PAID" && <div className={c.paid} role="status"><CheckCircle2 size={44} aria-hidden="true"/><div><h3>Đã thanh toán</h3><p>Thanh toán đã được xác nhận. Nếu đang có gói, kỳ vừa mua sẽ nối tiếp kỳ hiện tại. <Link className={textLink} href="/account">Xem gói và hạn mức ngày →</Link></p></div></div>}
    {canTransfer && <><div className={c.checkout}>{order.qr_code && <div><div className={c.qrFrame}><div className={c.qrInner}><QrImage value={order.qr_code}/></div></div><p className={c.qrNote}>Quét mã bằng ứng dụng ngân hàng. Nếu mã không hiển thị, mở trang thanh toán.</p></div>}<dl className={kit.facts}><div><dt>Số tiền</dt><dd><span className={c.copyRow}>{formatVnd(order.amount)} <button className={textLink} onClick={() => void copy(String(order.amount), "số tiền")}>Sao chép</button></span></dd></div><div><dt>Mã đơn</dt><dd><span className={c.copyRow}>{order.order_code} <button className={textLink} onClick={() => void copy(String(order.order_code), "mã đơn")}>Sao chép</button></span></dd></div><div><dt>Hết hạn</dt><dd>{formatDateTime(order.expires_at)}</dd></div></dl></div><Notice tone="info">Chuyển đúng số tiền. Hệ thống tự xác nhận khi nhận được giao dịch.</Notice><p aria-live="polite" className={kit.muted} style={{ margin: 0 }}>{copied}</p><div className={kit.actions}>{order.checkout_url && <a className={kit.btnPrimary} href={order.checkout_url} target="_blank" rel="noopener noreferrer">Mở trang thanh toán PayOS</a>}{sample && <button className={kit.btn} disabled={busy} onClick={() => void simulate()}>Mô phỏng thanh toán</button>}</div></>}
    {pending && result.error && <Notice tone="warn" role="status">Tạm ẩn thông tin chuyển khoản vì chưa cập nhật được trạng thái đơn. Hệ thống sẽ tự thử lại; nếu đã chuyển tiền, không chuyển thêm.</Notice>}
    {pending && !result.error && !canTransfer && <Notice tone="warn" role="status">Đã hết thời gian chuyển khoản. Đang chờ máy chủ xác nhận trạng thái đơn; không chuyển tiền vào đơn này.</Notice>}
    {order.status === "MISMATCH" && <Notice tone="negative" role="status"><b>Giao dịch đang được đối soát.</b> Đã có giao dịch liên quan đến đơn{order.failure_reason ? ` (${order.failure_reason})` : ""}. Bạn không cần chuyển thêm tiền hoặc tạo đơn mới cho lần thanh toán này. Mã tham chiếu: <b>{order.order_code}</b> <button className={textLink} onClick={() => void copy(String(order.order_code), "mã tham chiếu")}>Sao chép mã hỗ trợ</button></Notice>}
    {(order.status === "EXPIRED" || order.status === "CANCELLED") && <Notice tone="warn">Đơn đã đóng. <Link className={textLink} href="/plans">Chọn gói và tạo đơn mới →</Link></Notice>}
    <p className={kit.muted} style={{ margin: 0, fontSize: 14 }}>Tạo lúc {formatDateTime(order.created_at)} · Hạn {formatDateTime(order.expires_at)}{order.paid_at ? ` · Thanh toán lúc ${formatDateTime(order.paid_at)}` : ""}</p>
  </Card></div>}</>;
}
export function HistoryPage({ payments = false }: { payments?: boolean }) {
    return <Guard><PageHeading title={payments ? "Lịch sử giao dịch" : "Lịch sử đơn hàng"}><Link className={kit.btn} href="/account">Tài khoản</Link></PageHeading><Card tone="model" icon={payments ? History : ReceiptText} title={payments ? "Giao dịch của tôi" : "Đơn hàng của tôi"}>
        {payments
            ? <PagedTable<Order> fetchPage={(cursor, signal) => api.listOrders(cursor, signal)} columns={paymentColumns} filter={o => o.status === "PAID" || o.status === "MISMATCH"}/>
            : <PagedTable<Order> fetchPage={(cursor, signal) => api.listOrders(cursor, signal)} columns={orderColumns}/>}
    </Card></Guard>;
}
