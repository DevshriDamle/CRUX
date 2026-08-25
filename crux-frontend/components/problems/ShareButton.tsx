"use client";

import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { toast } from "@/lib/store";

interface ShareButtonProps {
  /** Path relative to the app origin, e.g. `/dashboard/problems/some-slug`. */
  path: string;
  title: string;
  text?: string;
  size?: "xs" | "sm" | "md";
}

export function ShareButton({ path, title, text, size = "sm" }: ShareButtonProps) {
  const [copied, setCopied] = useState(false);

  async function share() {
    const url = `${window.location.origin}${path}`;

    // Use the native share sheet where it exists (mobile, some desktops),
    // otherwise fall back to copying the link.
    if (navigator.share) {
      try {
        await navigator.share({ title, text, url });
        return;
      } catch (error) {
        // A user cancelling the sheet is not a failure worth reporting.
        if ((error as Error)?.name === "AbortError") return;
      }
    }

    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      toast.success("Link copied to clipboard");
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error("Could not copy the link");
    }
  }

  return (
    <Button variant="outline" size={size} onClick={share}>
      {copied ? "✓ Copied" : "🔗 Share"}
    </Button>
  );
}
