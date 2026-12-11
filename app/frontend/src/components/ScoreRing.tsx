import { motion } from "framer-motion";

interface ScoreRingProps {
  score: number;
  size?: number;
  strokeWidth?: number;
  label?: string;
  sublabel?: string;
}

export function getScoreColor(score: number): { stroke: string; text: string; glow: string } {
  if (score >= 80) {
    return { stroke: "#10b981", text: "text-emerald-400", glow: "rgba(16,185,129,0.35)" };
  }
  if (score >= 66) {
    return { stroke: "#06b6d4", text: "text-cyan-400", glow: "rgba(6,182,212,0.35)" };
  }
  if (score >= 50) {
    return { stroke: "#818cf8", text: "text-indigo-400", glow: "rgba(129,140,248,0.35)" };
  }
  if (score >= 35) {
    return { stroke: "#f59e0b", text: "text-amber-400", glow: "rgba(245,158,11,0.35)" };
  }
  return { stroke: "#f43f5e", text: "text-rose-400", glow: "rgba(244,63,94,0.35)" };
}

export function ScoreRing({
  score,
  size = 112,
  strokeWidth = 9,
  label,
  sublabel,
}: ScoreRingProps) {
  const clamped = Math.max(0, Math.min(100, Number.isFinite(score) ? score : 0));
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (clamped / 100) * circumference;
  const palette = getScoreColor(clamped);

  return (
    <div className="flex flex-col items-center gap-1.5">
      <div className="relative flex items-center justify-center" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90">
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="currentColor"
            strokeOpacity={0.12}
            strokeWidth={strokeWidth}
          />
          <motion.circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={palette.stroke}
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circumference}
            initial={{ strokeDashoffset: circumference }}
            animate={{ strokeDashoffset: offset }}
            transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
            style={{ filter: `drop-shadow(0 0 8px ${palette.glow})` }}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span
            className="font-bold tracking-tight"
            style={{ fontSize: size * 0.24, color: palette.stroke }}
          >
            {Math.round(clamped)}
          </span>
          {sublabel && (
            <span className="text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
              {sublabel}
            </span>
          )}
        </div>
      </div>
      {label && (
        <span className="text-center text-xs font-medium text-[var(--text-secondary)] leading-tight max-w-[120px]">
          {label}
        </span>
      )}
    </div>
  );
}
