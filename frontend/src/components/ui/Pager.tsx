import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "./Button";
import { cn } from "@/lib/utils";

function buildPages(current: number, totalPages: number): Array<number | "ellipsis"> {
  if (totalPages <= 7) {
    return Array.from({ length: totalPages }, (_, index) => index + 1);
  }
  const pages: Array<number | "ellipsis"> = [1];
  const start = Math.max(2, current - 1);
  const end = Math.min(totalPages - 1, current + 1);
  if (start > 2) pages.push("ellipsis");
  for (let page = start; page <= end; page += 1) pages.push(page);
  if (end < totalPages - 1) pages.push("ellipsis");
  pages.push(totalPages);
  return pages;
}

export function Pager({
  page,
  pageSize,
  total,
  onChange,
  className,
  itemLabel = "条",
}: {
  page: number;
  pageSize: number;
  total: number;
  onChange: (page: number) => void;
  className?: string;
  itemLabel?: string;
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const safePage = Math.min(Math.max(1, page), totalPages);
  const start = total === 0 ? 0 : (safePage - 1) * pageSize + 1;
  const end = Math.min(total, safePage * pageSize);
  const pages = buildPages(safePage, totalPages);

  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-between gap-3 text-[11.5px] text-ink-muted",
        className,
      )}
    >
      <span>
        第 {start}–{end} {itemLabel} / 共 {total} {itemLabel}
      </span>
      <div className="flex items-center gap-1.5">
        <Button
          size="sm"
          variant="secondary"
          disabled={safePage <= 1}
          onClick={() => onChange(safePage - 1)}
          leftIcon={<ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />}
          className="h-7 rounded-[8px] px-2 text-[11px]"
        >
          上一页
        </Button>
        {pages.map((item, index) =>
          item === "ellipsis" ? (
            <span key={`ellipsis-${index}`} className="px-1 font-mono text-[11px] text-ink-subtle">
              …
            </span>
          ) : (
            <button
              key={item}
              type="button"
              aria-current={item === safePage ? "page" : undefined}
              onClick={() => onChange(item)}
              className={cn(
                "h-7 min-w-7 rounded-[8px] border px-2 font-mono text-[11px] transition-colors",
                item === safePage
                  ? "border-selected bg-selected font-semibold text-white"
                  : "border-line-strong bg-panel text-ink-muted hover:border-selected-focus hover:text-ink",
              )}
            >
              {item}
            </button>
          ),
        )}
        <Button
          size="sm"
          variant="secondary"
          disabled={safePage >= totalPages}
          onClick={() => onChange(safePage + 1)}
          rightIcon={<ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />}
          className="h-7 rounded-[8px] px-2 text-[11px]"
        >
          下一页
        </Button>
      </div>
    </div>
  );
}
