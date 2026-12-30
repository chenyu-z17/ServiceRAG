import { forwardRef, useId } from "react";
import type { ReactNode, SelectHTMLAttributes } from "react";
import { ChevronDown, CircleAlert } from "lucide-react";
import { cn } from "@/lib/utils";

export interface SelectFieldProps
  extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "size"> {
  label?: ReactNode;
  hint?: ReactNode;
  error?: string | null;
  options: Array<{ value: string; label: string }>;
  wrapperClassName?: string;
  selectClassName?: string;
}

export const SelectField = forwardRef<HTMLSelectElement, SelectFieldProps>(
  function SelectField(
    {
      id,
      label,
      hint,
      error,
      options,
      wrapperClassName,
      selectClassName,
      disabled,
      ...rest
    },
    ref,
  ) {
    const autoId = useId();
    const selectId = id ?? autoId;
    const messageId = `${selectId}-message`;

    return (
      <div className={cn("space-y-1.5", wrapperClassName)}>
        {label ? (
          <label htmlFor={selectId} className="block text-xs font-medium text-ink-2">
            {label}
          </label>
        ) : null}
        <div className="relative">
          <select
            ref={ref}
            id={selectId}
            disabled={disabled}
            aria-invalid={error ? true : undefined}
            aria-describedby={error || hint ? messageId : undefined}
            className={cn(
              "h-11 w-full appearance-none rounded-[14px] border bg-[#fbfbf9] pl-3.5 pr-9 text-sm text-ink outline-none transition-colors focus:border-selected-focus focus:ring-4 focus:ring-selected/10 disabled:cursor-not-allowed disabled:bg-soft disabled:opacity-65",
              error ? "border-ink-2" : "border-line-strong",
              selectClassName,
            )}
            {...rest}
          >
            {options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
          <ChevronDown
            className="pointer-events-none absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
            aria-hidden="true"
          />
        </div>
        {error ? (
          <p
            id={messageId}
            className="flex items-start gap-1.5 text-[11px] font-medium leading-5 text-ink-2"
          >
            <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </p>
        ) : hint ? (
          <p id={messageId} className="text-[11px] leading-5 text-ink-subtle">
            {hint}
          </p>
        ) : null}
      </div>
    );
  },
);
