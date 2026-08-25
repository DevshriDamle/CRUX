"use client";

import { useState } from "react";

import { cn, colorFromString, getInitials, resolveMediaUrl } from "@/lib/utils";

interface AvatarProps {
  name: string | null | undefined;
  src?: string | null;
  size?: "xs" | "sm" | "md" | "lg" | "xl";
  className?: string;
}

const SIZES = { xs: 24, sm: 32, md: 40, lg: 56, xl: 88 } as const;

export function Avatar({ name, src, size = "md", className }: AvatarProps) {
  const [failed, setFailed] = useState(false);
  const px = SIZES[size];
  const resolved = resolveMediaUrl(src);

  if (resolved && !failed) {
    return (
      // Avatars come from arbitrary hosts (Google, S3, local uploads), so a
      // plain <img> avoids next/image's per-host allowlist.
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={resolved}
        alt={name ?? "avatar"}
        width={px}
        height={px}
        onError={() => setFailed(true)}
        className={cn("rounded-full object-cover flex-shrink-0 bg-background", className)}
        style={{ width: px, height: px }}
      />
    );
  }

  return (
    <div
      aria-label={name ?? "avatar"}
      className={cn(
        "rounded-full flex items-center justify-center font-bold text-white flex-shrink-0 select-none",
        className
      )}
      style={{
        width: px,
        height: px,
        backgroundColor: colorFromString(name),
        fontSize: px * 0.38,
      }}
    >
      {getInitials(name)}
    </div>
  );
}
