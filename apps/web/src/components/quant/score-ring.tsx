"use client";

/** Animated 0–100 ring; the arc draws in when it mounts. */
export function ScoreRing({
  value,
  label,
  tone,
  size = 132,
}: {
  value: number | null;
  label: string;
  tone: "positive" | "neutral" | "negative";
  size?: number;
}) {
  const stroke = 10;
  const radius = (size - stroke) / 2;
  const clamped = value == null ? 0 : Math.max(0, Math.min(100, value));
  const color = `var(--${tone})`;
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        role="img"
        aria-label={`${label}: ${value == null ? "-" : Math.round(clamped)}/100`}
        className="-rotate-90"
      >
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="var(--raised)" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          pathLength={100}
          strokeDasharray="100 100"
          strokeDashoffset={100 - clamped}
          className="q-ring-arc"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-mono text-[34px] leading-none font-semibold" style={{ color }}>
          {value == null ? "-" : Math.round(clamped)}
        </span>
        <span className="mt-1 text-[11px] tracking-[0.12em] text-[var(--muted)] uppercase">{label}</span>
      </div>
    </div>
  );
}
