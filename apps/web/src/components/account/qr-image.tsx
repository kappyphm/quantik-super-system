"use client";
import { useEffect, useState } from "react";
import QRCode from "qrcode";

/** Mã QR thanh toán: nhận đường dẫn ảnh, hoặc chuỗi VietQR/EMVCo để vẽ thành ảnh. */
export function QrImage({ value, className }: { value: string; className?: string }) {
  const [src, setSrc] = useState<string | null>(/^(https?:|data:image)/.test(value) ? value : null);
  useEffect(() => {
    if (/^(https?:|data:image)/.test(value)) { setSrc(value); return; }
    let active = true;
    QRCode.toDataURL(value, { margin: 2, width: 560, errorCorrectionLevel: "M", color: { dark: "#000000", light: "#ffffff" } })
      .then(url => { if (active) setSrc(url); }).catch(() => { if (active) setSrc(null); });
    return () => { active = false; };
  }, [value]);
  if (!src) return null;
  // eslint-disable-next-line @next/next/no-img-element
  return <img className={className} src={src} width={280} height={280} alt="Mã QR thanh toán đơn hàng"/>;
}
