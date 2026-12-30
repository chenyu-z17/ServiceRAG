import { BookOpen, ChevronRight, ExternalLink, PanelRightClose, Quote, X } from "lucide-react";
import type { ChatTurn } from "@/stores/chatStore";
import { SourceBadge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/StateViews";
import {
  buildParentContentLayout,
  parentImageKey,
} from "@/components/search/ParentContentWithImages";
import { AnswerContent } from "@/components/workspace/AnswerContent";
import { ProtectedImage } from "@/components/ui/ProtectedImage";
import { editionLabel } from "@/lib/labels";
import { cn, truncate } from "@/lib/utils";

export function SourcesPanel({
  turn,
  activeCitation,
  onSelectCitation,
  onClose,
  onCollapse,
}: {
  turn: ChatTurn | null;
  activeCitation: number | null;
  onSelectCitation: (index: number | null) => void;
  onClose?: () => void;
  /** 桌面端收起右侧引用来源抽屉 */
  onCollapse?: () => void;
}) {
  const citations = turn?.citations ?? [];
  const images = turn?.images ?? [];

  // 1. 把每条引用的原文摘录按 `[图片：标签]` 占位符拆分，并按 parent_id 匹配对应图片。
  const matchedImageKeys = new Set<string>();
  const citationLayouts = citations.map((citation) => {
    const layout = buildParentContentLayout(citation.quote ?? "", images, citation.parent_id);
    layout.matchedKeys.forEach((key) => matchedImageKeys.add(key));
    return { citation };
  });

  // 2. 未在引用摘录中找到占位符的图片仍展示在底部“相关图片”区域。
  const leftoverImages = images.filter((image) => !matchedImageKeys.has(parentImageKey(image)));

  return (
    <div className="flex h-full min-h-0 flex-col bg-panel">
      <header className="flex items-center justify-between gap-2 border-b border-line px-4 py-3.5">
        <div className="flex min-w-0 items-center gap-2">
          <BookOpen className="h-4 w-4 shrink-0 text-ink" aria-hidden="true" />
          <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">引用来源</h2>
          <span className="rounded-full border border-line bg-soft px-2 py-0.5 font-mono text-[10px] text-ink-muted">
            {citations.length}
          </span>
        </div>
        {onClose ? (
          <button
            type="button"
            onClick={onClose}
            aria-label="关闭引用来源"
            className="grid h-8 w-8 place-items-center rounded-[10px] text-ink-muted transition-colors hover:bg-soft hover:text-ink"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        ) : null}
        {onCollapse ? (
          <button
            type="button"
            onClick={onCollapse}
            title="收起引用来源"
            aria-label="收起引用来源"
            className="grid h-8 w-8 place-items-center rounded-[10px] text-ink-muted transition-colors hover:bg-soft hover:text-ink"
          >
            <PanelRightClose className="h-4 w-4" aria-hidden="true" />
          </button>
        ) : null}
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-3.5 py-3.5">
        {citations.length === 0 ? (
          <EmptyState
            icon={<Quote />}
            title="还没有引用来源"
            description="当回答引用了当前账号可访问的文档时，出处、原文片段和相关图片会显示在这里。"
            className="bg-[#fbfbf9] px-4 py-9"
          />
        ) : (
          <div className="space-y-2.5">
            {turn?.traceId ? (
              <p
                title={turn.traceId}
                className="px-1 font-mono text-[10px] text-ink-subtle"
              >
                trace_id · {truncate(turn.traceId, 30)}
              </p>
            ) : null}

            {citationLayouts.map(({ citation }) => {
              const selected = activeCitation === citation.index;
              return (
                <article
                  key={`${turn?.id ?? "turn"}-source-${citation.index}`}
                  className={cn(
                    "rounded-[16px] border bg-panel p-3.5 transition-colors",
                    selected
                      ? "border-selected-focus ring-2 ring-selected/10"
                      : "border-line hover:border-line-strong",
                  )}
                >
                  <button
                    type="button"
                    onClick={() => onSelectCitation(selected ? null : citation.index)}
                    aria-pressed={selected}
                    className="block w-full text-left"
                  >
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={cn(
                          "inline-flex h-[22px] min-w-[26px] items-center justify-center rounded-[7px] border px-1.5 font-mono text-[10.5px] font-semibold",
                          selected
                            ? "border-selected bg-selected text-white"
                            : "border-line-strong bg-soft text-ink-2",
                        )}
                      >
                        {citation.index}
                      </span>
                      <SourceBadge type={citation.source_type} />
                      <span className="rounded-full border border-line bg-[#fbfbf9] px-2 py-0.5 text-[10px] text-ink-muted">
                        {editionLabel(citation.edition)}
                      </span>
                    </div>

                    <h3 className="mt-2.5 text-[13px] font-semibold leading-5 tracking-[-0.01em] text-ink">
                      {citation.title}
                    </h3>

                    {citation.heading_path.length > 0 ? (
                      <ol className="mt-1.5 flex flex-wrap items-center gap-x-0.5 gap-y-0.5 text-[10.5px] leading-5 text-ink-muted">
                        {citation.heading_path.map((heading, index) => (
                          <li key={`${citation.index}-h-${index}`} className="inline-flex items-center">
                            {index > 0 ? (
                              <ChevronRight className="mx-0.5 h-3 w-3 shrink-0 text-ink-subtle" aria-hidden="true" />
                            ) : null}
                            <span>{heading}</span>
                          </li>
                        ))}
                      </ol>
                    ) : null}

                    <p className="mt-1 font-mono text-[10px] text-ink-subtle">{citation.doc_id}</p>
                  </button>

                  <blockquote className="mt-2.5 rounded-[10px] border-l-2 border-line-strong bg-[#f7f7f4] px-3 py-2 text-[11.5px] leading-[1.8] text-ink-2">
                    {citation.quote?.trim() ? (
                      <AnswerContent
                        content={citation.quote}
                        citations={[]}
                        images={images}
                        parentId={citation.parent_id}
                        compact
                      />
                    ) : (
                      "当前来源未提供原文摘录，可打开原文链接核对完整上下文。"
                    )}
                  </blockquote>

                  {citation.source_url ? (
                    <a
                      href={citation.source_url}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="mt-2.5 inline-flex items-center gap-1 text-[11px] font-medium text-ink-2 underline decoration-line-strong underline-offset-4 transition-colors hover:text-ink hover:decoration-ink"
                    >
                      打开原文
                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </a>
                  ) : null}
                </article>
              );
            })}

            {leftoverImages.length > 0 ? (
              <section className="pt-1.5">
                <h3 className="mb-2 px-1 text-[11px] font-medium text-ink-muted">
                  其他相关图片 · {leftoverImages.length}
                </h3>
                <div className="grid grid-cols-2 gap-2">
                  {leftoverImages.map((image) => (
                    <figure key={image.image_id} className="min-w-0">
                      <ProtectedImage
                        image={image}
                        className="h-24 w-full border border-line bg-mist"
                      />
                      {image.alt || image.caption ? (
                        <figcaption className="mt-1 truncate text-[10px] text-ink-muted">
                          {image.alt || image.caption}
                        </figcaption>
                      ) : null}
                    </figure>
                  ))}
                </div>
              </section>
            ) : null}
          </div>
        )}
      </div>

      <footer className="border-t border-line px-4 py-3 text-[10.5px] leading-5 text-ink-subtle">
        引用按当前账号的租户、角色与版本范围检索生成，点击编号可定位到对应来源。
      </footer>
    </div>
  );
}
