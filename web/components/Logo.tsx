export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true">
      <path d="M8 42h32" stroke="#141816" strokeWidth="1.6" />
      <path d="M24 42V16" stroke="#141816" strokeWidth="1.6" />
      <path d="M24 16l-2.2 3.2h4.4z" fill="#141816" />
      <g transform="rotate(-8 24 16)">
        <path d="M7 16h34" stroke="#141816" strokeWidth="1.6" />
        <path d="M9 16v5" stroke="#5CC8E8" strokeWidth="1.4" />
        <path d="M39 16v5" stroke="#FF9F43" strokeWidth="1.4" />
        <path d="M4 21c0 4.2 2.2 7 5 7s5-2.8 5-7" stroke="#5CC8E8" strokeWidth="1.6" fill="none" />
        <path d="M34 21c0 4.2 2.2 7 5 7s5-2.8 5-7" stroke="#FF9F43" strokeWidth="1.6" fill="none" />
      </g>
    </svg>
  );
}
