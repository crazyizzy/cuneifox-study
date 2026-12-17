import styles from "./PetFox.module.css";

/**
 * Original Cuneifox pet illustrations.
 *
 * The fox wears the same clay-and-cream palette as the brand mark, plus the
 * pink scarf and clay-tablet tag from the anime mascot so the pet reads as the
 * same character everywhere. Both drawings are inline SVG: the dock styles the
 * tail, blink and Zzz groups through the CSS module, so a theme switch,
 * `prefers-reduced-motion`, or the sleep state needs no extra assets.
 */

interface PetArtProps {
  className?: string;
}

export function AwakeFoxArt({ className }: PetArtProps) {
  return (
    <svg
      className={className}
      viewBox="0 0 128 128"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient id="cuneifoxPetFurAwake" x1="0.2" y1="0" x2="0.8" y2="1">
          <stop offset="0" stopColor="#FFA45A" />
          <stop offset="1" stopColor="#EF7A33" />
        </linearGradient>
      </defs>

      {/* bushy tail */}
      <g className={styles.tail}>
        <path
          d="M86 103 C106 102 119 85 112 68 C107 55 92 53 85 62 C94 66 98 76 95 86 C92 95 84 99 78 100 Z"
          fill="url(#cuneifoxPetFurAwake)"
          stroke="#7C3A17"
          strokeWidth="3.4"
          strokeLinejoin="round"
        />
        <path
          d="M85 62 C92 53 107 55 112 68 C104 64 96 65 91 70 C88 67 86 64 85 62 Z"
          fill="#FFF4E7"
        />
      </g>

      {/* sitting body */}
      <ellipse cx="64" cy="102" rx="27" ry="21" fill="url(#cuneifoxPetFurAwake)" stroke="#7C3A17" strokeWidth="3.4" />
      <ellipse cx="64" cy="105" rx="16" ry="14" fill="#FFF4E7" />

      {/* pink scarf + little clay-tablet tag */}
      <path
        d="M44 86 Q64 96 84 86 L82 94 Q64 104 46 94 Z"
        fill="#FF8FBD"
        stroke="#7C3A17"
        strokeWidth="2.4"
        strokeLinejoin="round"
      />
      <g transform="translate(64 99)">
        <rect x="-9" y="-6" width="18" height="13" rx="3.6" fill="#F7C690" stroke="#7C3A17" strokeWidth="2.2" />
        <g fill="#9A5525">
          <path d="M-5 -2 L-1 -1 L-4 1 Z" />
          <path d="M1 1 L5 2 L2 4 Z" />
        </g>
      </g>

      {/* ears */}
      <path d="M42 52 L32 22 L58 38 Z" fill="url(#cuneifoxPetFurAwake)" stroke="#7C3A17" strokeWidth="3.4" strokeLinejoin="round" />
      <path d="M86 52 L96 22 L70 38 Z" fill="url(#cuneifoxPetFurAwake)" stroke="#7C3A17" strokeWidth="3.4" strokeLinejoin="round" />
      <path d="M44 44 L40 31 L53 38 Z" fill="#FFE0C4" />
      <path d="M84 44 L88 31 L75 38 Z" fill="#FFE0C4" />

      {/* head: orange crown, cream cheeks and blaze */}
      <ellipse cx="64" cy="68" rx="37" ry="32" fill="url(#cuneifoxPetFurAwake)" stroke="#7C3A17" strokeWidth="3.4" />
      <ellipse cx="45" cy="81" rx="22" ry="16" fill="#FFF4E7" />
      <ellipse cx="83" cy="81" rx="22" ry="16" fill="#FFF4E7" />
      <ellipse cx="64" cy="83" rx="17" ry="13" fill="#FFF4E7" />
      <path d="M64 44 C58 54 58 61 64 68 C70 61 70 54 64 44 Z" fill="#FFF4E7" />
      <ellipse cx="39" cy="79" rx="7" ry="3.8" fill="#FFA7C9" opacity="0.75" />
      <ellipse cx="89" cy="79" rx="7" ry="3.8" fill="#FFA7C9" opacity="0.75" />

      {/* eyes */}
      <g className={styles.eyes}>
        <ellipse cx="50" cy="68" rx="6" ry="8" fill="#3B2113" />
        <ellipse cx="78" cy="68" rx="6" ry="8" fill="#3B2113" />
        <circle cx="47.6" cy="64.5" r="2.3" fill="#FFFFFF" />
        <circle cx="75.6" cy="64.5" r="2.3" fill="#FFFFFF" />
        <circle cx="52.4" cy="71.5" r="1.2" fill="#FFD2EB" />
        <circle cx="80.4" cy="71.5" r="1.2" fill="#FFD2EB" />
      </g>

      {/* nose + smile */}
      <path d="M60 78 C60 75.5 61.8 74 64 74 C66.2 74 68 75.5 68 78 C68 80.5 66.2 82 64 82 C61.8 82 60 80.5 60 78 Z" fill="#3B2113" />
      <path
        d="M64 82 L64 86 M64 86 C61.5 89 58 89.5 55.5 87.5 M64 86 C66.5 89 70 89.5 72.5 87.5"
        fill="none"
        stroke="#7C3A17"
        strokeWidth="2.4"
        strokeLinecap="round"
      />

      {/* paws */}
      <ellipse cx="49" cy="116" rx="11" ry="7" fill="#FFF4E7" stroke="#7C3A17" strokeWidth="3" />
      <ellipse cx="79" cy="116" rx="11" ry="7" fill="#FFF4E7" stroke="#7C3A17" strokeWidth="3" />

      {/* clay base with cuneiform impressions */}
      <rect x="24" y="119" width="80" height="7" rx="3.5" fill="#E8A566" stroke="#7C3A17" strokeWidth="2.4" />
      <g fill="#9A5525" opacity="0.8">
        <path d="M38 122 L44 122 L41 124 Z" />
        <path d="M62 122 L68 122 L65 124 Z" />
        <path d="M86 122 L92 122 L89 124 Z" />
      </g>
    </svg>
  );
}

export function AsleepFoxArt({ className }: PetArtProps) {
  return (
    <svg
      className={className}
      viewBox="0 0 128 128"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient id="cuneifoxPetFurAsleep" x1="0.2" y1="0" x2="0.8" y2="1">
          <stop offset="0" stopColor="#FFA45A" />
          <stop offset="1" stopColor="#EF7A33" />
        </linearGradient>
      </defs>

      {/* curled tail wrapped around the sleeping body */}
      <path
        d="M100 92 C102 112 82 123 60 123 C40 123 24 112 24 96 C34 110 52 114 70 111 C86 108 96 102 100 92 Z"
        fill="url(#cuneifoxPetFurAsleep)"
        stroke="#7C3A17"
        strokeWidth="3.4"
        strokeLinejoin="round"
      />
      <path
        d="M24 96 C24 89 28 84 34 81 C32 88 32 95 35 101 C30 100 26 98 24 96 Z"
        fill="#FFF4E7"
      />

      {/* curled body */}
      <ellipse cx="68" cy="90" rx="40" ry="29" fill="url(#cuneifoxPetFurAsleep)" stroke="#7C3A17" strokeWidth="3.4" />
      <ellipse cx="70" cy="96" rx="25" ry="17" fill="#FFF4E7" />

      {/* head resting on the left, eyes closed */}
      <g transform="rotate(-8 44 86)">
        <path d="M31 72 L22 48 L45 60 Z" fill="url(#cuneifoxPetFurAsleep)" stroke="#7C3A17" strokeWidth="3.4" strokeLinejoin="round" />
        <path d="M58 70 L68 47 L44 58 Z" fill="url(#cuneifoxPetFurAsleep)" stroke="#7C3A17" strokeWidth="3.4" strokeLinejoin="round" />
        <path d="M33 64 L29 52 L42 58 Z" fill="#FFE0C4" />
        <path d="M56 63 L61 51 L47 56 Z" fill="#FFE0C4" />
        <ellipse cx="45" cy="84" rx="26" ry="22" fill="url(#cuneifoxPetFurAsleep)" stroke="#7C3A17" strokeWidth="3.4" />
        <ellipse cx="37" cy="94" rx="16" ry="11" fill="#FFF4E7" />
        <ellipse cx="53" cy="94" rx="16" ry="11" fill="#FFF4E7" />
        <ellipse cx="45" cy="96" rx="12" ry="9" fill="#FFF4E7" />
        <path d="M45 71 C42 77 42 81 45 85 C48 81 48 77 45 71 Z" fill="#FFF4E7" />
        <ellipse cx="30" cy="93" rx="5" ry="2.8" fill="#FFA7C9" opacity="0.75" />
        <ellipse cx="60" cy="93" rx="5" ry="2.8" fill="#FFA7C9" opacity="0.75" />
        <path d="M35 84 Q39 88 43 84" fill="none" stroke="#3B2113" strokeWidth="2.8" strokeLinecap="round" />
        <path d="M49 84 Q53 88 57 84" fill="none" stroke="#3B2113" strokeWidth="2.8" strokeLinecap="round" />
        <path d="M42.5 92 C42.5 90.4 43.7 89.4 45 89.4 C46.3 89.4 47.5 90.4 47.5 92 C47.5 93.6 46.3 94.4 45 94.4 C43.7 94.4 42.5 93.6 42.5 92 Z" fill="#3B2113" />
        <path
          d="M45 94.4 L45 96.6 M45 96.6 C43 98.6 40.5 98.8 38.5 97.4 M45 96.6 C47 98.6 49.5 98.8 51.5 97.4"
          fill="none"
          stroke="#7C3A17"
          strokeWidth="2.1"
          strokeLinecap="round"
        />
      </g>

      {/* pink scarf hint */}
      <path d="M82 109 Q92 107 100 99 L98 106 Q92 113 83 114 Z" fill="#FF8FBD" stroke="#7C3A17" strokeWidth="2" strokeLinejoin="round" />

      {/* clay base */}
      <rect x="24" y="119" width="80" height="7" rx="3.5" fill="#E8A566" stroke="#7C3A17" strokeWidth="2.4" />

      {/* Zzz, drawn from primitives so the theme's ink colour reaches it */}
      <g className={styles.zzz} fill="currentColor">
        <path d="M88 44 L99 44 L89 55 L100 55 L100 58 L86 58 L96 47 L88 47 Z" />
        <path d="M101 30 L113 30 L102 42 L114 42 L114 45 L99 45 L110 33 L101 33 Z" />
        <path d="M106 14 L119 14 L107 27 L120 27 L120 30 L104 30 L116 17 L106 17 Z" />
      </g>
    </svg>
  );
}
