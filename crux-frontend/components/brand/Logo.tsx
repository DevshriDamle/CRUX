import Link from "next/link";

import { cn } from "@/lib/utils";

const SIZES = {
  sm: { box: "h-7 w-7 rounded-md", svg: "h-4 w-4", text: "text-lg" },
  md: { box: "h-8 w-8 rounded-lg", svg: "h-5 w-5", text: "text-xl" },
  lg: { box: "h-10 w-10 rounded-xl", svg: "h-6 w-6", text: "text-2xl" },
} as const;

/**
 * The CRUX mark: a geometric C opening into an upward arrow — the arc is the
 * problem, the arrow is the team moving on it.
 */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 22 22" fill="none" className={className} aria-hidden>
      <path
        d="M16 4C16 4 13.5 2 9.5 2C5.5 2 2 5.5 2 10C2 14.5 5.5 18 9.5 18C13.5 18 16 16 16 16"
        stroke="white"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <path
        d="M12 7L16 4L20 7"
        stroke="#FF6B57"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M16 4V13" stroke="#FF6B57" strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  );
}

interface LogoProps {
  href?: string;
  size?: keyof typeof SIZES;
  showWordmark?: boolean;
  showTagline?: boolean;
  className?: string;
}

export function Logo({
  href = "/", size = "md", showWordmark = true, showTagline = false, className,
}: LogoProps) {
  const dimensions = SIZES[size];

  const content = (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <span
        className={cn(
          "flex items-center justify-center bg-primary flex-shrink-0",
          dimensions.box
        )}
      >
        <LogoMark className={dimensions.svg} />
      </span>
      {showWordmark && (
        <span className="min-w-0">
          <span
            className={cn(
              "block font-display font-bold leading-none tracking-tight text-secondary",
              dimensions.text
            )}
          >
            CRUX
          </span>
          {showTagline && (
            <span className="mt-0.5 block text-[11px] text-secondary/45">
              Turning Problems into Teams
            </span>
          )}
        </span>
      )}
    </span>
  );

  if (!href) return content;
  return <Link href={href}>{content}</Link>;
}
