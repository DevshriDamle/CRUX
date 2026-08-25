import {
  InputHTMLAttributes, SelectHTMLAttributes, TextareaHTMLAttributes, forwardRef,
} from "react";

import { cn } from "@/lib/utils";

const CONTROL = cn(
  "w-full rounded-lg border border-secondary/15 bg-white px-3.5 py-2.5",
  "text-sm text-secondary placeholder:text-secondary/35 transition-colors",
  "focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15",
  "disabled:opacity-60 disabled:cursor-not-allowed"
);

const INVALID = "border-danger focus:border-danger focus:ring-danger/15";

interface FieldProps {
  label?: string;
  hint?: string;
  error?: string;
  required?: boolean;
  htmlFor?: string;
  className?: string;
  children: React.ReactNode;
}

export function Field({
  label, hint, error, required, htmlFor, className, children,
}: FieldProps) {
  return (
    <div className={cn("mb-4", className)}>
      {label && (
        <label
          htmlFor={htmlFor}
          className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-secondary/50"
        >
          {label}
          {required && <span className="ml-0.5 text-accent">*</span>}
        </label>
      )}
      {children}
      {error ? (
        <p className="mt-1.5 text-xs text-danger">{error}</p>
      ) : hint ? (
        <p className="mt-1.5 text-xs text-secondary/45">{hint}</p>
      ) : null}
    </div>
  );
}

type InputProps = InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean };

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { className, invalid, ...props }, ref
) {
  return <input ref={ref} className={cn(CONTROL, invalid && INVALID, className)} {...props} />;
});

type TextareaProps = TextareaHTMLAttributes<HTMLTextAreaElement> & { invalid?: boolean };

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  { className, invalid, ...props }, ref
) {
  return (
    <textarea
      ref={ref}
      className={cn(CONTROL, "resize-y leading-relaxed", invalid && INVALID, className)}
      {...props}
    />
  );
});

type SelectProps = SelectHTMLAttributes<HTMLSelectElement> & { invalid?: boolean };

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  { className, invalid, children, ...props }, ref
) {
  return (
    <select
      ref={ref}
      className={cn(CONTROL, "cursor-pointer pr-9", invalid && INVALID, className)}
      {...props}
    >
      {children}
    </select>
  );
});

type CheckboxProps = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  description?: string;
};

export function Checkbox({ label, description, className, ...props }: CheckboxProps) {
  return (
    <label className={cn("group flex cursor-pointer items-start gap-2.5", className)}>
      <input
        type="checkbox"
        className="mt-0.5 h-4 w-4 cursor-pointer rounded border-secondary/25 text-primary focus:ring-primary/30"
        {...props}
      />
      <span className="min-w-0">
        <span className="block text-sm text-secondary">{label}</span>
        {description && (
          <span className="mt-0.5 block text-xs text-secondary/50">{description}</span>
        )}
      </span>
    </label>
  );
}

/** Multi-select rendered as toggleable chips - used for skills and interests. */
export function ChipToggle({
  active, children, onClick, className,
}: {
  active: boolean;
  children: React.ReactNode;
  onClick: () => void;
  className?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        "rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors",
        active
          ? "border-primary bg-primary text-white"
          : "border-secondary/15 bg-white text-secondary/70 hover:border-primary/40 hover:text-primary",
        className
      )}
    >
      {children}
    </button>
  );
}
