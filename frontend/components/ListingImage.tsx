import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

// Drawn illustrations instead of photos: the listings are synthetic, so a
// photo would show a property that does not exist, and drawing them here
// means the page loads nothing from another site.

interface Palette {
  skyTop: string;
  skyBottom: string;
  sun: string;
  far: string;
  ground: string;
  wall: string;
  wallShade: string;
  earth: string;
  accent: string;
  glass: string;
  plant: string;
  pool: string;
}

// Three moods: day, sunset and evening. In the evening the windows are lit.
const PALETTES: Palette[] = [
  {
    skyTop: "#9fd0ec", skyBottom: "#e4f2f8", sun: "#ffd56b", far: "#c4dde6",
    ground: "#e6d6b8", wall: "#f6f0e6", wallShade: "#e2d6c2", earth: "#e5b386",
    accent: "#c2623c", glass: "#86bfdc", plant: "#5c8c57", pool: "#4fb0d8",
  },
  {
    skyTop: "#f29d76", skyBottom: "#fde2c2", sun: "#fff3d6", far: "#eebc9b",
    ground: "#e0c59f", wall: "#f8e8d5", wallShade: "#e7cdb0", earth: "#e3a271",
    accent: "#a6452a", glass: "#f5c58c", plant: "#677c49", pool: "#5fa5c4",
  },
  {
    skyTop: "#27345e", skyBottom: "#73709f", sun: "#f2ebd0", far: "#4c5084",
    ground: "#b29f80", wall: "#e3d4bf", wallShade: "#c5b39b", earth: "#b9855e",
    accent: "#8c3f28", glass: "#ffd27a", plant: "#3d5841", pool: "#386a8c",
  },
];

const TILE = "#2f7f7a";
const SLAB = "#34343a";
const TRUNK = "#8a6a4a";

// sky is the url() of this image's own sky gradient.
type Scene = (p: Palette, sky: string) => ReactNode;

function Palm({ x, p }: { x: number; p: Palette }) {
  const top = { x: x + 4, y: 118 };
  return (
    <g>
      <path
        d={`M${x} 200 Q${x + 9} 160 ${top.x} ${top.y}`}
        stroke={TRUNK}
        strokeWidth={5}
        strokeLinecap="round"
        fill="none"
      />
      {[-150, -110, -70, -30, 10, 50].map((angle) => (
        <ellipse
          key={angle}
          cx={top.x + 20}
          cy={top.y}
          rx={22}
          ry={5.5}
          fill={p.plant}
          transform={`rotate(${angle} ${top.x} ${top.y})`}
        />
      ))}
    </g>
  );
}

function Backdrop({ p }: { p: Palette }) {
  return (
    <>
      <circle cx={320} cy={58} r={22} fill={p.sun} />
      <path d="M0 200 L0 168 Q60 140 120 160 T250 150 T400 162 L400 200 Z" fill={p.far} />
      <rect x={0} y={200} width={400} height={50} fill={p.ground} />
    </>
  );
}

const villa: Scene = (p) => (
  <>
    <Backdrop p={p} />
    {/* upper floor */}
    <rect x={125} y={72} width={110} height={40} fill={p.wall} />
    <rect x={118} y={66} width={124} height={7} fill={SLAB} />
    <rect x={140} y={82} width={80} height={20} fill={p.glass} />
    {/* ground floor */}
    <rect x={90} y={112} width={170} height={88} fill={p.wall} />
    <rect x={82} y={106} width={186} height={8} fill={SLAB} />
    <rect x={105} y={130} width={60} height={70} fill={p.glass} />
    <rect x={180} y={130} width={60} height={50} fill={p.glass} />
    <path d="M135 130 V200 M210 130 V180" stroke={p.wallShade} strokeWidth={2} />
    {/* side wing */}
    <rect x={260} y={140} width={72} height={60} fill={p.wallShade} />
    <rect x={254} y={134} width={84} height={7} fill={SLAB} />
    <rect x={276} y={154} width={40} height={26} fill={p.glass} />
    {/* pool */}
    <rect x={110} y={210} width={210} height={16} rx={3} fill={p.pool} />
    <path d="M125 217 H175 M200 220 H260" stroke="#ffffff" strokeOpacity={0.5} strokeWidth={2} />
    <Palm x={48} p={p} />
  </>
);

const riad: Scene = (p) => (
  <>
    <Backdrop p={p} />
    <rect x={80} y={95} width={240} height={105} fill={p.earth} />
    {/* crenellations along the roof */}
    {Array.from({ length: 12 }, (_, i) => (
      <rect key={i} x={82 + i * 20} y={86} width={12} height={10} fill={p.earth} />
    ))}
    {/* zellige band, behind the door */}
    {Array.from({ length: 24 }, (_, i) => (
      <rect
        key={i}
        x={80 + i * 10}
        y={184}
        width={10}
        height={6}
        fill={i % 2 ? TILE : p.wall}
      />
    ))}
    {/* horseshoe arch door */}
    <path d="M176 200 V156 A30 30 0 1 1 224 156 V200 Z" fill={p.wall} />
    <path d="M183 200 V158 A24 24 0 1 1 217 158 V200 Z" fill={p.accent} />
    <path d="M200 200 V140" stroke={p.earth} strokeWidth={2} />
    {/* small arched windows */}
    {[115, 150, 250, 285].map((x) => (
      <path key={x} d={`M${x - 9} 150 V130 A9 9 0 0 1 ${x + 9} 130 V150 Z`} fill={p.glass} />
    ))}
    <Palm x={340} p={p} />
    <Palm x={44} p={p} />
  </>
);

const apartment: Scene = (p) => (
  <>
    <Backdrop p={p} />
    {/* neighbouring building */}
    <rect x={52} y={118} width={62} height={82} fill={p.wallShade} />
    {[0, 1].map((c) =>
      [0, 1, 2].map((r) => (
        <rect key={`n${c}${r}`} x={62 + c * 26} y={128 + r * 24} width={16} height={14} fill={p.glass} />
      )),
    )}
    {/* main block */}
    <rect x={120} y={38} width={160} height={162} fill={p.wall} />
    <rect x={116} y={34} width={168} height={6} fill={SLAB} />
    {[0, 1, 2, 3].map((c) =>
      [0, 1, 2, 3, 4].map((r) => (
        <g key={`m${c}${r}`}>
          <rect x={134 + c * 36} y={50 + r * 26} width={24} height={17} fill={p.glass} />
          <rect x={131 + c * 36} y={66 + r * 26} width={30} height={4} fill={p.wallShade} />
        </g>
      )),
    )}
    <rect x={186} y={176} width={28} height={24} fill={p.accent} />
    {/* side wing */}
    <rect x={280} y={84} width={62} height={116} fill={p.wallShade} />
    {[0, 1].map((c) =>
      [0, 1, 2, 3].map((r) => (
        <rect key={`s${c}${r}`} x={291 + c * 24} y={96 + r * 24} width={16} height={14} fill={p.glass} />
      )),
    )}
    <circle cx={360} cy={182} r={16} fill={p.plant} />
    <rect x={358} y={190} width={4} height={10} fill={TRUNK} />
  </>
);

const studio: Scene = (p, sky) => (
  <>
    {/* the room */}
    <rect x={0} y={0} width={400} height={250} fill={p.wall} />
    <rect x={0} y={192} width={400} height={58} fill={p.ground} />
    <path d="M0 210 H400 M0 230 H400" stroke={p.wallShade} strokeWidth={1.5} />
    {/* window with the sky outside */}
    <rect x={228} y={40} width={136} height={118} fill={p.wallShade} />
    <rect x={236} y={48} width={120} height={102} fill={sky} />
    <circle cx={320} cy={78} r={14} fill={p.sun} />
    <path d="M236 150 V122 H256 V108 H276 V128 H300 V100 H318 V126 H340 V114 H356 V150 Z" fill={p.far} />
    <path d="M296 48 V150 M236 99 H356" stroke={p.wallShade} strokeWidth={4} />
    {/* framed picture */}
    <rect x={86} y={58} width={76} height={50} fill={p.wallShade} />
    <rect x={91} y={63} width={66} height={40} fill={p.skyBottom} />
    <path d="M91 103 L113 80 L127 92 L139 82 L157 103 Z" fill={p.plant} />
    {/* sofa */}
    <rect x={54} y={126} width={144} height={36} rx={10} fill={p.accent} />
    <rect x={44} y={150} width={164} height={40} rx={8} fill={p.accent} />
    <rect x={44} y={150} width={164} height={40} rx={8} fill="#000000" fillOpacity={0.12} />
    <rect x={66} y={138} width={36} height={20} rx={5} fill={p.wall} fillOpacity={0.8} />
    <path d="M54 190 V198 M198 190 V198" stroke={SLAB} strokeWidth={4} />
    {/* rug and lamp */}
    <ellipse cx={150} cy={218} rx={112} ry={12} fill={p.wallShade} />
    <path d="M222 196 V98" stroke={SLAB} strokeWidth={3} />
    <path d="M208 98 L236 98 L230 76 L214 76 Z" fill={p.sun} />
    {/* plant */}
    <ellipse cx={14} cy={150} rx={7} ry={20} fill={p.plant} transform="rotate(-20 14 170)" />
    <ellipse cx={27} cy={150} rx={7} ry={20} fill={p.plant} transform="rotate(22 27 170)" />
    <rect x={8} y={166} width={26} height={26} rx={3} fill={p.accent} />
  </>
);

const SCENES: Record<string, Scene> = { villa, riad, apartment, studio };

export function ListingImage({
  listingId,
  propertyType,
  className,
}: {
  listingId: number;
  propertyType: string;
  className?: string;
}) {
  const scene = SCENES[propertyType.toLowerCase()] ?? apartment;
  // The id picks the mood and the direction, so neighbouring cards differ.
  const palette = PALETTES[Math.abs(listingId) % PALETTES.length];
  const mirrored = Math.floor(Math.abs(listingId) / PALETTES.length) % 2 === 1;
  const sky = `url(#sky-${listingId})`;

  return (
    <svg
      viewBox="0 0 400 250"
      preserveAspectRatio="xMidYMid slice"
      className={cn("block size-full", className)}
      aria-hidden
      focusable="false"
    >
      <defs>
        {/* Several cards share one page: an id per listing keeps each sky its own colour. */}
        <linearGradient id={`sky-${listingId}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={palette.skyTop} />
          <stop offset="1" stopColor={palette.skyBottom} />
        </linearGradient>
      </defs>
      <rect width={400} height={250} fill={sky} />
      <g transform={mirrored ? "translate(400 0) scale(-1 1)" : undefined}>{scene(palette, sky)}</g>
    </svg>
  );
}
