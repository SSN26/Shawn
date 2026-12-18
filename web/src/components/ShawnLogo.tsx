import React from "react";

interface ShawnLogoProps {
  size?: "sm" | "md" | "lg";
  showSubtitle?: boolean;
}

/**
 * Official $hawn Brand Logo:
 * Features the stylized "$" Dollar-Sign "S" emblem paired with "hawn" wordmark.
 */
export function ShawnLogo({ size = "md", showSubtitle = false }: ShawnLogoProps) {
  const dim = size === "lg" ? 48 : size === "sm" ? 28 : 36;
  const textSize = size === "lg" ? "text-3xl" : size === "sm" ? "text-lg" : "text-2xl";

  return (
    <div className="inline-flex items-center gap-2.5 select-none" aria-label="Shawn Intelligent AI Payments">
      <svg
        width={dim}
        height={dim}
        viewBox="0 0 64 64"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        role="img"
        aria-label="$hawn dollar-S logo mark"
      >
        <defs>
          <linearGradient id="shawnBg" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#10B981" />
            <stop offset="100%" stopColor="#047857" />
          </linearGradient>
          <linearGradient id="shawnGold" x1="20" y1="10" x2="44" y2="54" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#FDE68A" />
            <stop offset="100%" stopColor="#F59E0B" />
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="60" height="60" rx="16" fill="url(#shawnBg)" />
        <rect x="4" y="4" width="56" height="56" rx="14" stroke="#34D399" strokeOpacity="0.35" strokeWidth="1.5" />
        {/* Vertical dollar-sign strokes forming the stylized S */}
        <path d="M32 10V54" stroke="url(#shawnGold)" strokeWidth="4.2" strokeLinecap="round" />
        <path
          d="M42 20.5C42 16.5 37.5 14 32 14C26 14 21.5 17 21.5 21.5C21.5 26.5 26.8 28.5 32.5 30C38.5 31.6 43 33.8 43 39.2C43 44.2 38.2 47.5 32 47.5C25.8 47.5 21.2 44.8 20.5 40.5"
          stroke="#FFFFFF"
          strokeWidth="4.8"
          strokeLinecap="round"
        />
      </svg>
      <div className="flex flex-col leading-none">
        <span className={`${textSize} font-extrabold tracking-tight text-white`}>
          <span className="text-amber-400">$</span>hawn
        </span>
        {showSubtitle && (
          <span className="text-[11px] font-medium tracking-wider uppercase text-emerald-300/80 mt-0.5">
            Intelligent AI Payments
          </span>
        )}
      </div>
    </div>
  );
}
