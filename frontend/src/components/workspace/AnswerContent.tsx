import { Fragment, useState } from "react";
import type { ReactNode } from "react";
import { Check, Copy } from "lucide-react";
import type { Citation, ImageRef } from "@/api/types";
import { ProtectedImage } from "@/components/ui/ProtectedImage";
import { cn, copyText } from "@/lib/utils";

interface InlineOptions {
  citations: Citation[];
  activeCitation: number | null;
  onCitationClick?: (index: number) => void;
  images: ImageRef[];
  parentId?: string;
  compactImages: boolean;
}

/** 在给定图片中按占位符标签匹配 alt 或 caption，无标签时取第一张。 */
function findPlaceholderImage(
  label: string,
  images: ImageRef[],
  parentId?: string,
): ImageRef | undefined {
  const candidates = parentId
    ? images.filter((image) => image.parent_id === parentId)
    : images;
  if (!label) return candidates[0];
  return candidates.find(
    (image) =>
      (image.alt ?? "").trim() === label || (image.caption ?? "").trim() === label,
  );
}

type Block =
  | { type: "heading"; level: number; text: string }
  | { type: "paragraph"; text: string }
  | { type: "ul"; items: string[] }
  | { type: "ol"; items: string[] }
  | { type: "quote"; text: string }
  | { type: "code"; lang: string; text: string }
  | { type: "table"; headers: string[]; alignments: Array<"left" | "center" | "right" | null>; rows: string[][] }
  | { type: "hr" };

type TableAlignment = "left" | "center" | "right" | null;

const BLOCK_START = /^(#{1,4}\s+|```|>\s?|[-*+]\s+|\d+[.)]\s+|\|)/;

/** 按未转义的竖线拆分表格行，自动去掉首尾竖线并去除单元格首尾空白。 */
function splitTableRow(line: string): string[] {
  const escaped = line.replace(/\\\|/g, "\u0000");
  let cells = escaped.split("|").map((cell) => cell.replace(/\u0000/g, "|").trim());
  if (cells[0] === "") cells = cells.slice(1);
  if (cells.length > 0 && cells[cells.length - 1] === "") cells = cells.slice(0, -1);
  return cells;
}

/** 判断一行是否为 Markdown 表格分隔行，例如 `| --- | :---: | ---: |`。 */
function isTableDelimiter(line: string): boolean {
  const trimmed = line.trim();
  if (!trimmed.includes("-") || !trimmed.includes("|")) return false;
  const cells = splitTableRow(trimmed);
  // GFM 规范允许分隔单元格只有 1 个及以上连字符，例如 `|:--|:--|:--|:--|`
  return cells.length > 0 && cells.every((cell) => /^:?-+:?$/.test(cell));
}

/** 根据分隔行单元格解析各列对齐方式。 */
function parseTableAlignments(line: string, columnCount: number): TableAlignment[] {
  const cells = splitTableRow(line);
  return Array.from({ length: columnCount }, (_, index) => {
    const cell = cells[index] ?? "";
    const left = cell.startsWith(":");
    const right = cell.endsWith(":");
    if (left && right) return "center";
    if (right) return "right";
    if (left) return "left";
    return null;
  });
}

/** 把轻量 Markdown 文本拆成标题、段落、列表、引用、代码块等块级结构。 */
function parseBlocks(source: string): Block[] {
  const lines = source.replace(/\r\n/g, "\n").split("\n");
  const blocks: Block[] = [];
  let cursor = 0;

  while (cursor < lines.length) {
    const line = lines[cursor];
    const trimmed = line.trim();

    if (!trimmed) {
      cursor += 1;
      continue;
    }

    // 代码块：兼容流式输出中暂时没有闭合围栏的情况
    if (trimmed.startsWith("```")) {
      const lang = trimmed.slice(3).trim();
      const codeLines: string[] = [];
      cursor += 1;
      while (cursor < lines.length && !lines[cursor].trim().startsWith("```")) {
        codeLines.push(lines[cursor]);
        cursor += 1;
      }
      if (cursor < lines.length) cursor += 1;
      blocks.push({ type: "code", lang, text: codeLines.join("\n") });
      continue;
    }

    // 表格：当前行含竖线且下一行是分隔行时，连续读取数据行（兼容流式输出中表格暂未闭合）
    if (
      trimmed.includes("|") &&
      cursor + 1 < lines.length &&
      isTableDelimiter(lines[cursor + 1])
    ) {
      const headers = splitTableRow(trimmed);
      const alignments = parseTableAlignments(lines[cursor + 1], headers.length);
      const rows: string[][] = [];
      cursor += 2;
      while (cursor < lines.length) {
        const rowLine = lines[cursor].trim();
        if (!rowLine || !rowLine.includes("|")) break;
        const cells = splitTableRow(rowLine);
        rows.push(Array.from({ length: headers.length }, (_, index) => cells[index] ?? ""));
        cursor += 1;
      }
      blocks.push({ type: "table", headers, alignments, rows });
      continue;
    }

    const headingMatch = line.match(/^(#{1,4})\s+(.*)$/);
    if (headingMatch) {
      blocks.push({ type: "heading", level: headingMatch[1].length, text: headingMatch[2] });
      cursor += 1;
      continue;
    }

    if (/^([-*+])\s+/.test(line)) {
      const items: string[] = [];
      while (cursor < lines.length && /^([-*+])\s+/.test(lines[cursor])) {
        items.push(lines[cursor].replace(/^([-*+])\s+/, ""));
        cursor += 1;
      }
      blocks.push({ type: "ul", items });
      continue;
    }

    if (/^\d+[.)]\s+/.test(line)) {
      const items: string[] = [];
      while (cursor < lines.length && /^\d+[.)]\s+/.test(lines[cursor])) {
        items.push(lines[cursor].replace(/^\d+[.)]\s+/, ""));
        cursor += 1;
      }
      blocks.push({ type: "ol", items });
      continue;
    }

    if (/^>\s?/.test(line)) {
      const quoteLines: string[] = [];
      while (cursor < lines.length && /^>\s?/.test(lines[cursor])) {
        quoteLines.push(lines[cursor].replace(/^>\s?/, ""));
        cursor += 1;
      }
      blocks.push({ type: "quote", text: quoteLines.join("\n") });
      continue;
    }

    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      blocks.push({ type: "hr" });
      cursor += 1;
      continue;
    }

    const paragraphLines: string[] = [];
    while (cursor < lines.length && lines[cursor].trim() && !BLOCK_START.test(lines[cursor])) {
      paragraphLines.push(lines[cursor]);
      cursor += 1;
    }
    if (paragraphLines.length === 0) {
      // 遇到无法识别的块起始标记时按普通段落消费，避免死循环
      paragraphLines.push(lines[cursor]);
      cursor += 1;
    }
    blocks.push({ type: "paragraph", text: paragraphLines.join("\n") });
  }

  return blocks;
}

/** 解析行内粗体、行内代码与 [n] 引用标记。 */
function renderInline(
  text: string,
  options: InlineOptions,
  keyPrefix: string,
): ReactNode[] {
  const { citations, activeCitation, onCitationClick } = options;
  const citationMap = new Map(citations.map((item) => [item.index, item]));
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\[图片(?:[：:][^\]]*)?\]|\[\d+\])/g;
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let tokenIndex = 0;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(<Fragment key={`${keyPrefix}-t-${tokenIndex++}`}>{text.slice(lastIndex, match.index)}</Fragment>);
    }
    const token = match[0];
    if (token.startsWith("[图片")) {
      const label = (token.match(/^\[图片(?:[：:]([^\]]*))?\]$/)?.[1] ?? "").trim();
      const image = findPlaceholderImage(label, options.images, options.parentId);
      if (!image) {
        nodes.push(<Fragment key={`${keyPrefix}-p-${tokenIndex++}`}>{token}</Fragment>);
      } else if (options.compactImages) {
        nodes.push(
          <span key={`${keyPrefix}-img-${tokenIndex++}`} className="my-2 block max-w-full">
            <ProtectedImage
              image={image}
              className="h-32 w-full border border-line bg-mist"
              imgClassName="object-contain"
            />
            <span className="mt-1 block px-0.5 text-[10px] leading-4 text-ink-muted">
              {image.caption || image.alt || image.image_id}
            </span>
          </span>,
        );
      } else {
        nodes.push(
          <span key={`${keyPrefix}-img-${tokenIndex++}`} className="my-3 block max-w-[460px]">
            <ProtectedImage
              image={image}
              className="h-48 w-full bg-mist"
              imgClassName="object-contain"
            />
            <span className="mt-1.5 block px-0.5 text-[10.5px] leading-5 text-ink-muted">
              {image.caption || image.alt || image.image_id}
            </span>
          </span>,
        );
      }
    } else if (token.startsWith("**") && token.endsWith("**")) {
      nodes.push(
        <strong key={`${keyPrefix}-b-${tokenIndex++}`} className="font-semibold text-ink">
          {token.slice(2, -2)}
        </strong>,
      );
    } else if (token.startsWith("`") && token.endsWith("`")) {
      nodes.push(
        <code
          key={`${keyPrefix}-c-${tokenIndex++}`}
          className="mx-0.5 rounded-[5px] border border-line bg-soft px-1.5 py-0.5 font-mono text-[0.86em] text-ink"
        >
          {token.slice(1, -1)}
        </code>,
      );
    } else {
      const number = Number(token.slice(1, -1));
      const citation = citationMap.get(number);
      if (!citation) {
        nodes.push(<Fragment key={`${keyPrefix}-n-${tokenIndex++}`}>{token}</Fragment>);
      } else if (onCitationClick) {
        const isActive = activeCitation === number;
        nodes.push(
          <button
            key={`${keyPrefix}-r-${tokenIndex++}`}
            type="button"
            onClick={() => onCitationClick(number)}
            title={citation.title}
            aria-label={`查看引用 ${number}：${citation.title}`}
            aria-pressed={isActive}
            className={cn(
              "mx-0.5 inline-flex h-[19px] min-w-[21px] -translate-y-px items-center justify-center rounded-[6px] border px-1 align-baseline font-mono text-[10px] font-semibold leading-none transition-colors",
              isActive
                ? "border-selected bg-selected text-white"
                : "border-line-strong bg-soft text-ink-2 hover:border-selected-focus hover:bg-strong hover:text-ink",
            )}
          >
            [{number}]
          </button>,
        );
      } else {
        nodes.push(
          <span
            key={`${keyPrefix}-s-${tokenIndex++}`}
            title={citation.title}
            className="mx-0.5 inline-flex h-[19px] min-w-[21px] items-center justify-center rounded-[6px] border border-line-strong bg-soft px-1 align-baseline font-mono text-[10px] font-semibold"
          >
            [{number}]
          </span>,
        );
      }
    }
    lastIndex = match.index + token.length;
  }

  if (lastIndex < text.length) {
    nodes.push(<Fragment key={`${keyPrefix}-tail`}>{text.slice(lastIndex)}</Fragment>);
  }
  return nodes;
}

function CodeBlock({ lang, text }: { lang: string; text: string }) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    const ok = await copyText(text);
    if (ok) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    }
  }

  return (
    <div className="overflow-hidden rounded-[14px] border border-line bg-[#f7f7f4]">
      <div className="flex items-center justify-between border-b border-line px-3 py-1.5">
        <span className="font-mono text-[10.5px] text-ink-muted">{lang || "text"}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 rounded-[7px] px-2 py-1 text-[10.5px] text-ink-muted transition-colors hover:bg-soft hover:text-ink"
        >
          {copied ? (
            <Check className="h-3 w-3" aria-hidden="true" />
          ) : (
            <Copy className="h-3 w-3" aria-hidden="true" />
          )}
          {copied ? "已复制" : "复制"}
        </button>
      </div>
      <pre className="overflow-x-auto p-3 font-mono text-[12px] leading-6 text-ink-2">
        <code>{text}</code>
      </pre>
    </div>
  );
}

const HEADING_CLASS: Record<number, string> = {
  1: "text-[17px] font-semibold tracking-[-0.02em] text-ink",
  2: "text-[15.5px] font-semibold tracking-[-0.015em] text-ink",
  3: "text-[14px] font-semibold text-ink",
  4: "text-[13px] font-semibold text-ink-2",
};

export function AnswerContent({
  content,
  citations,
  activeCitation = null,
  onCitationClick,
  streaming = false,
  images = [],
  parentId,
  compact = false,
}: {
  content: string;
  citations: Citation[];
  activeCitation?: number | null;
  onCitationClick?: (index: number) => void;
  streaming?: boolean;
  /** 可选：用于内联渲染 `[图片：标签]` 占位符的图片列表 */
  images?: ImageRef[];
  /** 仅匹配指定父块的图片 */
  parentId?: string;
  /** 右侧引用来源等窄栏中使用紧凑排版与图片尺寸 */
  compact?: boolean;
}) {
  const blocks = parseBlocks(content);
  const inlineOptions: InlineOptions = {
    citations,
    activeCitation,
    onCitationClick,
    images,
    parentId,
    compactImages: compact,
  };

  return (
    <div
      className={cn(
        "break-words text-ink-2",
        compact ? "space-y-2 text-[11.5px] leading-[1.8]" : "space-y-3 text-[13.5px] leading-[1.85]",
      )}
    >
      {blocks.map((block, blockIndex) => {
        const key = `block-${blockIndex}`;
        if (block.type === "heading") {
          const level = Math.min(Math.max(block.level, 1), 4);
          const Tag = `h${level + 1}` as "h2" | "h3" | "h4" | "h5";
          return (
            <Tag key={key} className={cn("pt-1 first:pt-0", HEADING_CLASS[level])}>
              {renderInline(block.text, inlineOptions, key)}
            </Tag>
          );
        }
        if (block.type === "paragraph") {
          return (
            <p key={key} className="whitespace-pre-wrap break-words">
              {renderInline(block.text, inlineOptions, key)}
            </p>
          );
        }
        if (block.type === "table") {
          const alignClass = (alignment: TableAlignment) =>
            alignment === "center"
              ? "text-center"
              : alignment === "right"
                ? "text-right"
                : "text-left";
          return (
            <div key={key} className="overflow-x-auto rounded-[14px] border border-line">
              <table className="w-full min-w-[420px] border-collapse text-[12.5px] leading-6">
                <thead className="bg-[#fbfbf9]">
                  <tr>
                    {block.headers.map((header, columnIndex) => (
                      <th
                        key={`${key}-h-${columnIndex}`}
                        scope="col"
                        className={cn(
                          "border-b border-line px-3 py-2 font-semibold text-ink",
                          alignClass(block.alignments[columnIndex] ?? null),
                        )}
                      >
                        {renderInline(header, inlineOptions, `${key}-h-${columnIndex}`)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {block.rows.map((row, rowIndex) => (
                    <tr
                      key={`${key}-r-${rowIndex}`}
                      className="border-t border-line first:border-t-0"
                    >
                      {row.map((cell, columnIndex) => (
                        <td
                          key={`${key}-r-${rowIndex}-c-${columnIndex}`}
                          className={cn(
                            "border-t border-line px-3 py-2 align-top text-ink-2",
                            rowIndex === 0 && "border-t-0",
                            alignClass(block.alignments[columnIndex] ?? null),
                          )}
                        >
                          {renderInline(cell, inlineOptions, `${key}-r-${rowIndex}-c-${columnIndex}`)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }
        if (block.type === "ul") {
          return (
            <ul key={key} className="list-disc space-y-1.5 pl-5 marker:text-ink-subtle">
              {block.items.map((item, itemIndex) => (
                <li key={`${key}-${itemIndex}`} className="pl-0.5">
                  {renderInline(item, inlineOptions, `${key}-${itemIndex}`)}
                </li>
              ))}
            </ul>
          );
        }
        if (block.type === "ol") {
          return (
            <ol key={key} className="list-decimal space-y-1.5 pl-5 marker:font-mono marker:text-[12px] marker:text-ink-muted">
              {block.items.map((item, itemIndex) => (
                <li key={`${key}-${itemIndex}`} className="pl-0.5">
                  {renderInline(item, inlineOptions, `${key}-${itemIndex}`)}
                </li>
              ))}
            </ol>
          );
        }
        if (block.type === "quote") {
          return (
            <blockquote
              key={key}
              className="whitespace-pre-wrap rounded-r-[10px] border-l-2 border-line-strong bg-[#f7f7f4] py-2 pl-3.5 pr-3 text-[12.5px] leading-6 text-ink-muted"
            >
              {renderInline(block.text, inlineOptions, key)}
            </blockquote>
          );
        }
        if (block.type === "code") {
          return <CodeBlock key={key} lang={block.lang} text={block.text} />;
        }
        return <hr key={key} className="border-line" />;
      })}

      {streaming ? (
        <span
          aria-hidden="true"
          className="ml-0.5 inline-block h-4 w-[2px] translate-y-[2px] animate-caret-blink bg-ink"
        />
      ) : null}
    </div>
  );
}
