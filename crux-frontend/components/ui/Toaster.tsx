"use client";

import { useToastStore } from "@/lib/store";
import { cn } from "@/lib/utils";

const VARIANTS = {
  success: { icon: "✓", className: "border-success/25 bg-success-light text-success" },
  error: { icon: "!", className: "border-danger/25 bg-danger-light text-danger" },
  info: { icon: "i", className: "border-primary/25 bg-primary-light text-primary" },
} as const;

export function Toaster() {
  const toasts = useToastStore((state) => state.toasts);
  const dismiss = useToastStore((state) => state.dismiss);

  if (!toasts.length) return null;

  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed bottom-5 right-5 z-[100] flex w-full max-w-sm flex-col gap-2"
    >
      {toasts.map((toast) => {
        const variant = VARIANTS[toast.variant];
        return (
          <div
            key={toast.id}
            className={cn(
              "pointer-events-auto flex items-start gap-2.5 rounded-xl border bg-white px-4 py-3 shadow-lg",
              "animate-[slide-in_0.2s_ease-out]",
              variant.className
            )}
          >
            <span className="mt-0.5 flex h-5 w-5 flex-shrink-0 items-center justify-center rounded-full bg-current text-[11px] font-bold text-white">
              {variant.icon}
            </span>
            <p className="flex-1 text-sm leading-snug">{toast.message}</p>
            <button
              onClick={() => dismiss(toast.id)}
              aria-label="Dismiss"
              className="text-xs opacity-50 transition-opacity hover:opacity-100"
            >
              ✕
            </button>
          </div>
        );
      })}
    </div>
  );
}
