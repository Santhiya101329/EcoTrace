/**
 * Custom EcoTrace hero SVG illustration:
 * Laptop and mobile phone inside a continuous lime-accent recycling ring.
 */
export function HeroIllustration() {
  return (
    <svg
      viewBox="0 0 460 400"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="w-full max-w-[440px] h-auto drop-shadow-2xl"
      role="img"
      aria-label="Illustration of a laptop and smartphone inside a green recycling verification ring"
    >
      {/* Subtle outer glow */}
      <circle cx="230" cy="200" r="168" fill="#0F7A4F" fillOpacity="0.18" />
      <circle cx="230" cy="200" r="142" stroke="#B7F36B" strokeOpacity="0.18" strokeWidth="2" strokeDasharray="8 10" />

      {/* Main Recycling Ring with 3 directional arcs */}
      <g>
        <path
          d="M128 112 A135 135 0 0 1 355 152"
          stroke="#B7F36B"
          strokeWidth="12"
          strokeLinecap="round"
        />
        <polygon points="366,166 341,158 361,138" fill="#B7F36B" />

        <path
          d="M352 252 A135 135 0 0 1 132 292"
          stroke="#27AE74"
          strokeWidth="12"
          strokeLinecap="round"
        />
        <polygon points="116,282 142,279 130,305" fill="#27AE74" />

        <path
          d="M104 248 A135 135 0 0 1 112 132"
          stroke="#B7F36B"
          strokeWidth="12"
          strokeLinecap="round"
          strokeOpacity="0.7"
        />
        <polygon points="122,114 100,130 124,142" fill="#B7F36B" fillOpacity="0.85" />
      </g>

      {/* Laptop body */}
      <g transform="translate(115, 130)">
        {/* Screen frame */}
        <rect x="20" y="10" width="176" height="114" rx="14" fill="#FFFFFF" stroke="#0B2E22" strokeWidth="4" />
        <rect x="30" y="20" width="156" height="94" rx="8" fill="#F5F8F6" />
        {/* Screen UI lines (Passport preview) */}
        <rect x="44" y="34" width="60" height="10" rx="5" fill="#0F7A4F" />
        <rect x="44" y="54" width="90" height="7" rx="3.5" fill="#C7D6CD" />
        <rect x="44" y="68" width="76" height="7" rx="3.5" fill="#C7D6CD" />
        <rect x="44" y="84" width="54" height="18" rx="9" fill="#B7F36B" />
        {/* Mini QR badge on laptop */}
        <rect x="140" y="36" width="32" height="32" rx="6" fill="#0B2E22" />
        <rect x="146" y="42" width="8" height="8" rx="1.5" fill="#B7F36B" />
        <rect x="158" y="42" width="8" height="8" rx="1.5" fill="#B7F36B" />
        <rect x="146" y="54" width="8" height="8" rx="1.5" fill="#B7F36B" />
        <rect x="158" y="54" width="8" height="8" rx="1.5" fill="#FFFFFF" />
        {/* Base keyboard deck */}
        <path
          d="M4 128 H212 C217 128 220 134 216 139 L204 150 C200 153 196 154 190 154 H26 C20 154 16 153 12 150 L0 139 C-4 134 -1 128 4 128 Z"
          fill="#E3EBE6"
          stroke="#0B2E22"
          strokeWidth="4"
        />
        <rect x="86" y="133" width="44" height="5" rx="2.5" fill="#0B2E22" fillOpacity="0.25" />
      </g>

      {/* Smartphone overlapping right */}
      <g transform="translate(278, 168)">
        <rect x="0" y="0" width="74" height="130" rx="16" fill="#0B2E22" stroke="#B7F36B" strokeWidth="3.5" />
        <rect x="7" y="12" width="60" height="106" rx="10" fill="#FFFFFF" />
        <rect x="26" y="5" width="22" height="4" rx="2" fill="#284B3E" />
        {/* Check badge on phone */}
        <circle cx="37" cy="48" r="18" fill="#B7F36B" />
        <path d="M29 48.5L34.5 54L46 42" stroke="#0B2E22" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
        <rect x="17" y="76" width="40" height="6" rx="3" fill="#0F7A4F" />
        <rect x="21" y="88" width="32" height="5" rx="2.5" fill="#C7D6CD" />
        <rect x="19" y="100" width="36" height="10" rx="5" fill="#0B2E22" />
      </g>

      {/* Floating verification badges */}
      <g transform="translate(68, 92)">
        <rect width="118" height="36" rx="18" fill="#FFFFFF" />
        <circle cx="19" cy="18" r="10" fill="#0F7A4F" />
        <path d="M14.5 18L17.5 21L23.5 15" stroke="#B7F36B" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        <text x="36" y="22" fill="#0B2E22" fontSize="11.5" fontWeight="700" fontFamily="Plus Jakarta Sans, sans-serif">
          GPS + OTP
        </text>
      </g>

      <g transform="translate(274, 62)">
        <rect width="128" height="36" rx="18" fill="#0F7A4F" />
        <circle cx="19" cy="18" r="10" fill="#B7F36B" />
        <path d="M15 18H23M19 14V22" stroke="#0B2E22" strokeWidth="2.2" strokeLinecap="round" />
        <text x="36" y="22" fill="#FFFFFF" fontSize="11.5" fontWeight="700" fontFamily="Plus Jakarta Sans, sans-serif">
          QR Passport
        </text>
      </g>
    </svg>
  );
}
