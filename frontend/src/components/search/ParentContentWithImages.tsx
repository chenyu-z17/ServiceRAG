import { Fragment } from "react";
import type { ImageRef } from "@/api/types";
import { ProtectedImage } from "@/components/ui/ProtectedImage";

/** 后端父块内容中的图片占位文本，例如 `[图片：检索设置]`；兼容半角冒号与无标签写法。 */
const IMAGE_PLACEHOLDER_SOURCE = "\\[图片(?:[：:]([^\\]]*))?\\]";

export type ParentContentSegment =
  | { type: "text"; text: string }
  | { type: "image"; image: ImageRef };

export interface ParentContentLayout {
  segments: ParentContentSegment[];
  matchedKeys: Set<string>;
}

/** 图片在“父块 + 图片 ID”维度上的唯一键，同一图片可能绑定到多个父块。 */
export function parentImageKey(image: ImageRef): string {
  return `${image.parent_id}|${image.image_id}`;
}

/**
 * 把父块文本中的 `[图片：标签]` 占位符替换为对应图片，
 * 按标签匹配同一父块下 `alt` 或 `caption`，未命中的占位符保留原文本。
 */
export function buildParentContentLayout(
  content: string,
  images: ImageRef[],
  parentId: string,
): ParentContentLayout {
  const candidates = images.filter((image) => image.parent_id === parentId);
  const usedKeys = new Set<string>();
  const matchedKeys = new Set<string>();
  const segments: ParentContentSegment[] = [];
  const pattern = new RegExp(IMAGE_PLACEHOLDER_SOURCE, "g");
  let lastIndex = 0;

  for (const match of content.matchAll(pattern)) {
    const start = match.index ?? 0;
    const label = (match[1] ?? "").trim();

    // 1. 优先按占位标签匹配尚未使用的同父块图片。
    let found = candidates.find((image) => {
      const key = parentImageKey(image);
      if (usedKeys.has(key)) return false;
      const alt = (image.alt ?? "").trim();
      const caption = (image.caption ?? "").trim();
      return label !== "" && (alt === label || caption === label);
    });

    // 2. 无标签占位符（[图片]）按绑定顺序取该父块下一张未使用图片。
    if (!found && label === "") {
      found = candidates.find((image) => !usedKeys.has(parentImageKey(image)));
    }

    // 3. 未找到对应图片时保留占位文本，由后续文本片段原样展示。
    if (!found) continue;

    if (start > lastIndex) {
      segments.push({ type: "text", text: content.slice(lastIndex, start) });
    }
    segments.push({ type: "image", image: found });
    const key = parentImageKey(found);
    usedKeys.add(key);
    matchedKeys.add(key);
    lastIndex = start + match[0].length;
  }

  if (lastIndex < content.length) {
    segments.push({ type: "text", text: content.slice(lastIndex) });
  }
  return { segments, matchedKeys };
}

/** 渲染父块文本，并把命中占位符的图片插入到原文本位置。 */
export function ParentContentWithImages({
  segments,
  className,
  compact = false,
}: {
  segments: ParentContentSegment[];
  className?: string;
  /** 右侧引用来源等窄栏中使用更紧凑的图片尺寸 */
  compact?: boolean;
}) {
  return (
    <div className={className}>
      {segments.map((segment, index) =>
        segment.type === "text" ? (
          <Fragment key={`text-${index}`}>
            <span className="whitespace-pre-wrap break-words">{segment.text}</span>
          </Fragment>
        ) : (
          <figure
            key={`image-${parentImageKey(segment.image)}-${index}`}
            className={compact ? "my-2 max-w-full" : "my-3 max-w-[460px]"}
          >
            <ProtectedImage
              image={segment.image}
              className={compact ? "h-36 w-full border border-line bg-mist" : "h-52 w-full bg-mist"}
              imgClassName="object-contain"
            />
            <figcaption
              className={
                compact
                  ? "mt-1 px-0.5 text-[10px] leading-4 text-ink-muted"
                  : "mt-1.5 px-0.5 text-[10.5px] leading-5 text-ink-muted"
              }
            >
              {segment.image.caption || segment.image.alt || segment.image.image_id}
            </figcaption>
          </figure>
        ),
      )}
    </div>
  );
}
