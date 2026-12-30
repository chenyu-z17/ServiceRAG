import { useEffect, useRef } from "react";
import type { KeyboardEvent } from "react";
import { CornerDownLeft, Send, Square } from "lucide-react";
import { Button } from "@/components/ui/Button";

export function Composer({
  value,
  onChange,
  onSend,
  streaming,
  disabled = false,
  onStop,
}: {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  streaming: boolean;
  disabled?: boolean;
  onStop: () => void;
}) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const element = textareaRef.current;
    if (!element) return;
    element.style.height = "auto";
    element.style.height = `${Math.min(element.scrollHeight, 168)}px`;
  }, [value]);

  const canSend = value.trim().length > 0 && !streaming && !disabled;

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey) return;
    // 输入法组合输入期间按 Enter 只确认候选词，不发送
    if (event.nativeEvent.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    if (canSend) onSend();
  }

  return (
    <div className="shrink-0 border-t border-line bg-[#fbfbf9]/80 px-3 pb-3 pt-3 backdrop-blur sm:px-5 sm:pb-4">
      <div className="mx-auto w-full max-w-[860px]">
        <div className="rounded-[22px] border border-line-strong bg-panel p-2 shadow-soft transition-colors focus-within:border-selected-focus focus-within:ring-4 focus-within:ring-selected/10">
          <textarea
            ref={textareaRef}
            id="workspace-composer"
            aria-label="输入问题"
            rows={1}
            maxLength={2000}
            value={value}
            disabled={disabled}
            onChange={(event) => onChange(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={
              disabled
                ? "正在加载对话记录…"
                : "描述你遇到的问题，例如：Cloud 知识库检索为什么没有命中结果？"
            }
            className="block max-h-[168px] min-h-[44px] w-full resize-none bg-transparent px-2.5 pb-1 pt-2 text-[13.5px] leading-6 text-ink outline-none placeholder:text-ink-subtle disabled:cursor-not-allowed disabled:opacity-60"
          />
          <div className="flex items-center justify-between gap-2 px-1 pt-1">
            <p className="hidden min-w-0 items-center gap-1.5 pl-1.5 text-[10.5px] text-ink-subtle sm:flex">
              <CornerDownLeft className="h-3 w-3 shrink-0" aria-hidden="true" />
              <span className="truncate">Enter 发送 · Shift + Enter 换行 · 回答仅基于当前账号可访问的资料</span>
            </p>
            <span className="pl-1 font-mono text-[10px] text-ink-subtle sm:hidden">
              {value.length}/2000
            </span>
            <div className="flex shrink-0 items-center gap-2">
              {value.length > 1600 ? (
                <span className="hidden font-mono text-[10px] text-ink-subtle sm:inline">
                  {value.length}/2000
                </span>
              ) : null}
              {streaming ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={onStop}
                  leftIcon={<Square className="h-3 w-3 fill-current" aria-hidden="true" />}
                >
                  停止生成
                </Button>
              ) : (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={onSend}
                  disabled={!canSend}
                  rightIcon={<Send className="h-3.5 w-3.5" aria-hidden="true" />}
                  className="h-9 rounded-[11px] px-3.5"
                >
                  发送
                </Button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
