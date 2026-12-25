import type { Product } from "../types";

export function ProductCardArt({ product }: { product: Product }) {
  const accent = product.accent_hex;
  const darkText = accent === "#1C1C1C" ? "#EBFC68" : "#1C1C1C";

  return (
    <div
      className="relative h-44 w-full rounded-xl border-[1.5px] border-charcoal flex items-center justify-center overflow-hidden"
      style={{ backgroundColor: accent === "#1C1C1C" ? "#E8E6DD" : `${accent}55` }}
    >
      {/* Subtle decorative dots & texture */}
      <svg className="absolute inset-0 w-full h-full opacity-35" viewBox="0 0 200 160">
        <circle cx="24" cy="24" r="18" fill={accent} opacity="0.55" />
        <circle cx="176" cy="134" r="26" fill={accent} opacity="0.5" />
        <path
          d="M 10 120 Q 50 95, 90 120 T 190 112"
          fill="none"
          stroke="#1C1C1C"
          strokeWidth="1.2"
          strokeDasharray="4 4"
          opacity="0.28"
        />
      </svg>

      {/* Bespoke minimalist packaging silhouettes */}
      <svg viewBox="0 0 120 130" className="relative h-32 w-28 drop-shadow-[3px_3px_0px_#1C1C1C]">
        {product.art_kind === "stick" && (
          <g>
            <rect x="42" y="18" width="36" height="22" rx="6" fill="#1C1C1C" stroke="#1C1C1C" strokeWidth="2.5" />
            <rect x="42" y="38" width="36" height="76" rx="8" fill={accent} stroke="#1C1C1C" strokeWidth="2.5" />
            <rect x="48" y="54" width="24" height="34" rx="4" fill="#FAF9F5" opacity="0.92" />
            <text x="60" y="70" textAnchor="middle" fontSize="6.5" fontWeight="700" fill="#1C1C1C" fontFamily="Space Grotesk">
              OFFER
            </text>
            <text x="60" y="79" textAnchor="middle" fontSize="5.5" fontWeight="600" fill="#1C1C1C" fontFamily="Space Grotesk">
              STICK
            </text>
            <circle cx="60" cy="100" r="3" fill={darkText === "#EBFC68" ? "#EBFC68" : "#1C1C1C"} />
          </g>
        )}
        {product.art_kind === "bottle" && (
          <g>
            <rect x="49" y="10" width="22" height="10" rx="3" fill="#1C1C1C" />
            <rect x="54" y="20" width="12" height="10" fill="#FAF9F5" stroke="#1C1C1C" strokeWidth="2" />
            <rect x="36" y="30" width="48" height="84" rx="12" fill={accent} stroke="#1C1C1C" strokeWidth="2.5" />
            <rect x="43" y="52" width="34" height="42" rx="6" fill="#FAF9F5" stroke="#1C1C1C" strokeWidth="1.5" />
            <text x="60" y="71" textAnchor="middle" fontSize="6.5" fontWeight="700" fill="#1C1C1C" fontFamily="Space Grotesk">
              {product.category.toUpperCase()}
            </text>
            <text x="60" y="82" textAnchor="middle" fontSize="5.2" fontWeight="600" fill="#5F5F59" fontFamily="JetBrains Mono">
              {product.volume_label}
            </text>
          </g>
        )}
        {product.art_kind === "tube" && (
          <g>
            <path d="M35 20 L85 20 L78 98 L42 98 Z" fill={accent} stroke="#1C1C1C" strokeWidth="2.5" strokeLinejoin="round" />
            <rect x="46" y="98" width="28" height="16" rx="3" fill="#1C1C1C" stroke="#1C1C1C" strokeWidth="2" />
            <rect x="43" y="38" width="34" height="36" rx="5" fill="#FAF9F5" stroke="#1C1C1C" strokeWidth="1.5" />
            <text x="60" y="54" textAnchor="middle" fontSize="6.2" fontWeight="700" fill="#1C1C1C" fontFamily="Space Grotesk">
              CURL
            </text>
            <text x="60" y="64" textAnchor="middle" fontSize="5.2" fontWeight="600" fill="#5F5F59" fontFamily="JetBrains Mono">
              {product.volume_label}
            </text>
          </g>
        )}
        {product.art_kind === "duo" && (
          <g>
            <rect x="20" y="38" width="30" height="72" rx="8" fill="#B9C2DE" stroke="#1C1C1C" strokeWidth="2.4" />
            <rect x="29" y="28" width="12" height="10" rx="2" fill="#1C1C1C" />
            <rect x="46" y="28" width="32" height="82" rx="9" fill="#EBFC68" stroke="#1C1C1C" strokeWidth="2.4" />
            <rect x="55" y="18" width="14" height="10" rx="2" fill="#1C1C1C" />
            <rect x="74" y="42" width="28" height="68" rx="8" fill="#F7D6E0" stroke="#1C1C1C" strokeWidth="2.4" />
            <rect x="82" y="32" width="12" height="10" rx="2" fill="#1C1C1C" />
            <text x="62" y="72" textAnchor="middle" fontSize="6.5" fontWeight="700" fill="#1C1C1C" fontFamily="Space Grotesk">
              TRIO
            </text>
          </g>
        )}
        {(product.art_kind === "kit" || product.art_kind === "jar") && (
          <g>
            <rect x="16" y="46" width="88" height="66" rx="10" fill={accent} stroke="#1C1C1C" strokeWidth="2.5" />
            <rect x="16" y="36" width="88" height="16" rx="6" fill="#1C1C1C" />
            <rect x="28" y="60" width="64" height="36" rx="6" fill="#FAF9F5" stroke="#1C1C1C" strokeWidth="1.5" />
            <text x="60" y="76" textAnchor="middle" fontSize="7.2" fontWeight="700" fill="#1C1C1C" fontFamily="Space Grotesk">
              4-STEP
            </text>
            <text x="60" y="86" textAnchor="middle" fontSize="5.8" fontWeight="600" fill="#5F5F59" fontFamily="JetBrains Mono">
              ROUTINE KIT
            </text>
          </g>
        )}
      </svg>

      {/* Role tag */}
      <span className="absolute top-2.5 left-2.5 text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded-full bg-charcoal text-limepop">
        {product.role.replace("_", " ")}
      </span>
      <span className="absolute top-2.5 right-2.5 text-[10px] font-mono px-2 py-0.5 rounded-full bg-white border border-charcoal text-charcoal">
        ★ {product.rating}
      </span>
    </div>
  );
}
