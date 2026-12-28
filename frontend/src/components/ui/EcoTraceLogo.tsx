interface EcoTraceLogoProps {
  inverted?: boolean;
  size?: 'sm' | 'md';
}

export function EcoTraceLogo({ inverted = false, size = 'md' }: EcoTraceLogoProps) {
  const dim = size === 'sm' ? 30 : 36;
  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <svg
        width={dim}
        height={dim}
        viewBox="0 0 40 40"
        fill="none"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect width="40" height="40" rx="12" fill={inverted ? '#B7F36B' : '#0B2E22'} />
        <circle
          cx="20"
          cy="20"
          r="11"
          stroke={inverted ? '#0B2E22' : '#B7F36B'}
          strokeWidth="3"
          strokeDasharray="50 18"
          strokeLinecap="round"
        />
        <path
          d="M15 21.5L18.5 25L25.5 16.5"
          stroke={inverted ? '#0B2E22' : '#B7F36B'}
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span
        className={`font-extrabold tracking-tight ${size === 'sm' ? 'text-lg' : 'text-xl'} ${
          inverted ? 'text-white' : 'text-eco-dark'
        }`}
      >
        Eco<span className={inverted ? 'text-eco-lime' : 'text-eco-primary'}>Trace</span>
      </span>
    </span>
  );
}
