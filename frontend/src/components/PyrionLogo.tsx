import React from "react";

export const PyrionLogo: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <div className="flex items-center gap-3 select-none">
    <svg
      className="w-9 h-9 shrink-0"
      viewBox="0 0 64 64"
      fill="none"
      aria-label="PYRION Emblem"
    >
      <rect width="64" height="64" rx="14" fill="#151622" />
      <rect x="2" y="2" width="60" height="60" rx="12" stroke="#2E3042" strokeWidth="1.5" />
      <circle
        cx="32"
        cy="32"
        r="21"
        stroke="#C9B8E8"
        strokeOpacity="0.45"
        strokeWidth="1.35"
        strokeDasharray="3 3"
      />
      <path
        d="M32 13C32 13 43 24.5 43 34.5C43 40.85 38.07 46 32 46C25.93 46 21 40.85 21 34.5C21 29.2 24.3 23.6 27.6 19.6C27.9 23.8 30.2 25.4 31.8 25.4C30.8 21.1 32 13 32 13Z"
        fill="url(#pyrionLogoGrad)"
      />
      <circle cx="32" cy="36" r="4.2" fill="#151622" />
      <circle cx="32" cy="36" r="2.1" fill="#F2C6D2" />
      <path
        d="M10 32H15M49 32H54M32 7V12M32 52V57"
        stroke="#C9B8E8"
        strokeOpacity="0.7"
        strokeWidth="1.4"
        strokeLinecap="round"
      />
      <defs>
        <linearGradient id="pyrionLogoGrad" x1="32" y1="13" x2="32" y2="46" gradientUnits="userSpaceOnUse">
          <stop stopColor="#D9A45B" />
          <stop offset="1" stopColor="#D97985" />
        </linearGradient>
      </defs>
    </svg>
    {!compact && (
      <div className="leading-tight">
        <div className="flex items-center gap-2">
          <span className="text-sm font-bold tracking-[0.2em] text-[#F5EBDD]">PYRION</span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#C9B8E8]/15 text-[#C9B8E8] border border-[#C9B8E8]/35">
            v2.0
          </span>
        </div>
        <p className="text-[10px] tracking-[0.14em] text-[#AFA9C4] uppercase mt-0.5">
          Predict · Understand · Protect
        </p>
      </div>
    )}
  </div>
);
