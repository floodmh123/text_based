// 一顶裂开的王冠。裂缝用背景色画出来，所以在任何底色上都成立。
export default function CrownMark({ size = 36 }) {
  return (
    <svg
      className="crown"
      width={size}
      height={(size * 32) / 40}
      viewBox="0 0 40 32"
      role="img"
      aria-label="破碎王冠"
    >
      <path d="M3 27V8l9 8 8-12 8 12 9-8v19z" fill="var(--crown)" />
      <path
        d="M22 3 17 14l5 5-4 8"
        fill="none"
        stroke="var(--paper)"
        strokeWidth="2"
        strokeLinejoin="bevel"
      />
    </svg>
  );
}
