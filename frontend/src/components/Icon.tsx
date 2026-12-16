import {
  ArrowSquareOut,
  Basket,
  Bell,
  BookOpen,
  CalendarBlank,
  CaretLeft,
  CaretRight,
  ChartBar,
  Check,
  Clock,
  DeviceMobile,
  Gear,
  Heart,
  House,
  Info,
  LinkSimple,
  List,
  Lock,
  MagnifyingGlass,
  Monitor,
  PawPrint,
  PencilSimple,
  QrCode,
  Question,
  QuestionMark,
  SquaresFour,
  Star,
  Users,
  Warning,
  Wrench,
  X,
  type Icon as PhosphorIcon,
} from "@phosphor-icons/react";

/**
 * The app's icon set, drawn by Phosphor Icons (MIT). Screens ask for icons by our own names,
 * so swapping the library again only touches this table. Icons are SVG, never emoji or
 * Unicode symbols, so they render the same on every machine and font.
 */
const ICONS = {
  check: Check,
  alert: Warning,
  info: Info,
  close: X,
  chevronLeft: CaretLeft,
  chevronRight: CaretRight,
  external: ArrowSquareOut,
  bell: Bell,
  lock: Lock,
  star: Star,
  pencil: PencilSimple,
  basket: Basket,
  paw: PawPrint,
  book: BookOpen,
  heart: Heart,
  qr: QrCode,
  wrench: Wrench,
  home: House,
  search: MagnifyingGlass,
  calendar: CalendarBlank,
  clock: Clock,
  menu: List,
  users: Users,
  grid: SquaresFour,
  phone: DeviceMobile,
  monitor: Monitor,
  chart: ChartBar,
  link: LinkSimple,
  help: Question,
  questionMark: QuestionMark,
  gear: Gear,
} satisfies Record<string, PhosphorIcon>;

/** Name of an icon in the set. */
export type IconName = keyof typeof ICONS;

/** Map the old stroke widths callers pass onto Phosphor's weights. */
function weightFor(strokeWidth: number): "light" | "regular" | "bold" {
  if (strokeWidth >= 2.4) return "bold";
  if (strokeWidth <= 1.6) return "light";
  return "regular";
}

/** Decorative icon; hidden from screen readers because nearby text always says the same thing. */
export function Icon({
  name,
  className = "h-4 w-4",
  strokeWidth = 2,
}: {
  name: IconName;
  className?: string;
  strokeWidth?: number;
}) {
  const Glyph = ICONS[name];
  return (
    <Glyph
      aria-hidden="true"
      focusable="false"
      weight={weightFor(strokeWidth)}
      className={`inline-block shrink-0 ${className}`}
    />
  );
}
