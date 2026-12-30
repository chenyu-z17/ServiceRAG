import { forwardRef, useId } from "react";
import type {
  InputHTMLAttributes,
  ReactNode,
  TextareaHTMLAttributes,
} from "react";
import { CircleAlert } from "lucide-react";
import { cn } from "@/lib/utils";

interface FieldChromeProps {
  id: string;
  label?: ReactNode;
  labelExtra?: ReactNode;
  className?: string;
}

function FieldHeader({ id, label, labelExtra }: FieldChromeProps) {
  return (
    <>
      {(label || labelExtra) && (
        <div className="flex items-center justify-between gap-3">
          {label ? (
            <label htmlFor={id} className="text-xs font-medium text-ink-2">
              {label}
            </label>
          ) : (
            <span />
          )}
          {labelExtra ? (
            <span className="text-[11px] text-ink-subtle">{labelExtra}</span>
          ) : null}
        </div>
      )}
    </>
  );
}

function FieldError({ id, error }: { id: string; error: string }) {
  return (
    <p
      id={id}
      className="flex items-start gap-1.5 text-[11px] font-medium leading-5 text-ink-2"
    >
      <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{error}</span>
    </p>
  );
}

export interface TextFieldProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, "size" | "prefix"> {
  label?: ReactNode;
  labelExtra?: ReactNode;
  hint?: ReactNode;
  error?: string | null;
  startIcon?: ReactNode;
  endContent?: ReactNode;
  wrapperClassName?: string;
  fieldClassName?: string;
}

export const TextField = forwardRef<HTMLInputElement, TextFieldProps>(function TextField(
  {
    id,
    label,
    labelExtra,
    hint,
    error,
    startIcon,
    endContent,
    wrapperClassName,
    fieldClassName,
    className,
    disabled,
    ...rest
  },
  ref,
) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const messageId = `${inputId}-message`;
  const hasMessage = Boolean(error || hint);

  return (
    <div className={cn("space-y-1.5", wrapperClassName)}>
      <FieldHeader id={inputId} label={label} labelExtra={labelExtra} />
      <div
        className={cn(
          "flex h-11 items-center gap-2.5 rounded-[14px] border bg-[#fbfbf9] px-3.5 transition-colors focus-within:border-selected-focus focus-within:ring-4 focus-within:ring-selected/10",
          error ? "border-ink-2" : "border-line-strong",
          disabled && "cursor-not-allowed bg-soft opacity-65",
          className,
        )}
      >
        {startIcon ? (
          <span className="shrink-0 text-ink-muted [&>svg]:h-4 [&>svg]:w-4" aria-hidden="true">
            {startIcon}
          </span>
        ) : null}
        <input
          ref={ref}
          id={inputId}
          disabled={disabled}
          aria-invalid={error ? true : undefined}
          aria-describedby={hasMessage ? messageId : undefined}
          className={cn(
            "h-full w-full min-w-0 bg-transparent text-sm text-ink outline-none placeholder:text-ink-subtle disabled:cursor-not-allowed",
            fieldClassName,
          )}
          {...rest}
        />
        {endContent ? <span className="shrink-0">{endContent}</span> : null}
      </div>
      {error ? (
        <FieldError id={messageId} error={error} />
      ) : hint ? (
        <p id={messageId} className="text-[11px] leading-5 text-ink-subtle">
          {hint}
        </p>
      ) : null}
    </div>
  );
});

export interface TextAreaFieldProps
  extends Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "size"> {
  label?: ReactNode;
  labelExtra?: ReactNode;
  hint?: ReactNode;
  error?: string | null;
  wrapperClassName?: string;
  fieldClassName?: string;
}

export const TextAreaField = forwardRef<HTMLTextAreaElement, TextAreaFieldProps>(
  function TextAreaField(
    {
      id,
      label,
      labelExtra,
      hint,
      error,
      wrapperClassName,
      fieldClassName,
      className,
      disabled,
      ...rest
    },
    ref,
  ) {
    const autoId = useId();
    const inputId = id ?? autoId;
    const messageId = `${inputId}-message`;
    const hasMessage = Boolean(error || hint);

    return (
      <div className={cn("space-y-1.5", wrapperClassName)}>
        <FieldHeader id={inputId} label={label} labelExtra={labelExtra} />
        <div
          className={cn(
            "rounded-[14px] border bg-[#fbfbf9] px-3.5 py-3 transition-colors focus-within:border-selected-focus focus-within:ring-4 focus-within:ring-selected/10",
            error ? "border-ink-2" : "border-line-strong",
            disabled && "cursor-not-allowed bg-soft opacity-65",
            className,
          )}
        >
          <textarea
            ref={ref}
            id={inputId}
            disabled={disabled}
            aria-invalid={error ? true : undefined}
            aria-describedby={hasMessage ? messageId : undefined}
            className={cn(
              "w-full resize-y bg-transparent text-sm leading-6 text-ink outline-none placeholder:text-ink-subtle disabled:cursor-not-allowed",
              fieldClassName,
            )}
            {...rest}
          />
        </div>
        {error ? (
          <FieldError id={messageId} error={error} />
        ) : hint ? (
          <p id={messageId} className="text-[11px] leading-5 text-ink-subtle">
            {hint}
          </p>
        ) : null}
      </div>
    );
  },
);
