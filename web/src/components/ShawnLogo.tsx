import React from "react";

interface ShawnLogoProps {
  size?: "sm" | "md" | "lg";
  showSubtitle?: boolean;
}

/**
 * Official $hawn Brand Logo:
 * Clean "$hawn" wordmark featuring the gold "$" dollar-sign S.
 */
export function ShawnLogo({ size = "md", showSubtitle = false }: ShawnLogoProps) {
  const textSize = size === "lg" ? "text-3xl" : size === "sm" ? "text-lg" : "text-2xl";

  return (
    <div className="inline-flex items-center select-none" aria-label="$hawn Smart Payments">
      <div className="flex flex-col leading-none">
        <span className={`${textSize} font-extrabold tracking-tight text-white`}>
          <span className="text-amber-400">$</span>hawn
        </span>
        {showSubtitle && (
          <span className="text-[11px] font-medium tracking-wider uppercase text-emerald-300/80 mt-0.5">
            Smart Payments
          </span>
        )}
      </div>
    </div>
  );
}
