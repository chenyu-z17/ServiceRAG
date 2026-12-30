import { forwardRef } from "react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

type ButtonVariant = "primary" | "secondary" | "ghost" | "subtle" | "selected";
type ButtonSize = "sm" | "md" | "lg" | "icon" | "iconSm";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
  fullWidth?: boolean;
}

const VARIANT_CLASS: Record<ButtonVariant, string> = {
  primary:
    "border border-ink bg-ink text-white hover:border-selected-dark hover:bg-selected-dark disabled:border-[#c5c5be] disabled:bg-[#c5c5be] disabled:text-white",
  secondary:
    "border border-line-strong bg-panel text-ink-2 hover:border-selected-focus hover:bg-soft hover:text-ink disabled:border-line disabled:text-ink-subtle",
  ghost:
    "border border-transparent bg-transparent text-ink-muted hover:bg-soft hover:text-ink disabled:text-ink-subtle",
  subtle:
    "border border-line bg-soft text-ink-2 hover:bg-strong hover:text-ink disabled:text-ink-subtle",
  selected:
    "border border-selected bg-selected text-white hover:border-selected-dark hover:bg-selected-dark disabled:bg-[#c5c5be] disabled:border-[#c5c5be]",
};

const SIZE_CLASS: Record<ButtonSize, string> = {
  sm: "h-8 gap-1.5 rounded-[10px] px-3 text-xs",
  md: "h-10 gap-2 rounded-[12px] px-4 text-[13px]",
  lg: "h-12 gap-2 rounded-[14px] px-5 text-sm",
  icon: "h-9 w-9 rounded-[11px] p-0",
  iconSm: "h-8 w-8 rounded-[10px] p-0",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  {
    variant = "secondary",
    size = "md",
    loading = false,
    leftIcon,
    rightIcon,
    fullWidth = false,
    className,
    children,
    disabled,
    type = "button",
    ...rest
  },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      className={cn(
        "inline-flex select-none items-center justify-center whitespace-nowrap font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-80",
        VARIANT_CLASS[variant],
        SIZE_CLASS[size],
        fullWidth && "w-full",
        className,
      )}
      {...rest}
    >
      {loading ? (
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
      ) : (
        leftIcon
      )}
      {children}
      {!loading && rightIcon ? rightIcon : null}
    </button>
  );
});
