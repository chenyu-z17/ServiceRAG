import { useEffect, useState } from "react";
import { ImageOff, ZoomIn } from "lucide-react";
import { fetchProtectedImage } from "@/api/images";
import { AppModal } from "./AppModal";
import { cn } from "@/lib/utils";

export interface ProtectedImageData {
  image_id: string;
  alt: string | null;
  caption: string | null;
}

/**
 * 通过带 Authorization 的 fetch 获取图片 Blob 后渲染，不使用 `<img src="/api/v1/images/...">` 裸链。
 */
export function ProtectedImage({
  image,
  className,
  imgClassName,
  clickable = true,
}: {
  image: ProtectedImageData;
  className?: string;
  imgClassName?: string;
  clickable?: boolean;
}) {
  const [src, setSrc] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    let active = true;
    let objectUrl: string | undefined;
    setSrc(null);
    setError(null);

    // 1. 共享 Blob 请求不随单个组件卸载中止，卸载后只忽略回调并释放本组件 Object URL。
    fetchProtectedImage(image.image_id)
      .then((blob) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      })
      .catch(() => {
        if (!active) return;
        setError("图片加载失败或当前账号无权查看");
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [image.image_id]);

  if (error) {
    return (
      <div
        role="img"
        aria-label={error}
        title={error}
        className={cn(
          "flex min-h-24 flex-col items-center justify-center gap-1.5 rounded-[12px] border border-dashed border-line-strong bg-mist px-3 py-4 text-[11px] text-ink-muted",
          className,
        )}
      >
        <ImageOff className="h-5 w-5" aria-hidden="true" />
        <span>图片不可用</span>
      </div>
    );
  }

  if (!src) {
    return (
      <div
        aria-label="图片加载中"
        role="status"
        className={cn("min-h-24 animate-pulse rounded-[12px] bg-strong/70", className)}
      />
    );
  }

  const imageNode = (
    <img
      src={src}
      alt={image.alt ?? "引用图片"}
      className={cn("h-full w-full object-contain", imgClassName)}
    />
  );

  if (!clickable) {
    return <div className={cn("overflow-hidden rounded-[12px] bg-mist", className)}>{imageNode}</div>;
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={`放大查看图片：${image.alt ?? "引用图片"}`}
        className={cn(
          "group relative block overflow-hidden rounded-[12px] border border-line bg-mist text-left transition-colors hover:border-selected-focus",
          className,
        )}
      >
        {imageNode}
        <span className="pointer-events-none absolute right-2 top-2 inline-flex items-center gap-1 rounded-full bg-panel/90 px-2 py-1 text-[10px] text-ink-muted opacity-0 shadow-sm transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
          <ZoomIn className="h-3 w-3" aria-hidden="true" />
          放大
        </span>
      </button>
      <AppModal
        isOpen={open}
        onClose={() => setOpen(false)}
        title={image.alt ?? "引用图片"}
        description={image.caption ?? undefined}
        size="4xl"
        bodyClassName="px-4 pb-4 pt-2 sm:px-5 sm:pb-5"
      >
        <div className="flex items-center justify-center rounded-[16px] border border-line bg-mist p-3">
          <img
            src={src}
            alt={image.alt ?? "引用图片"}
            className="max-h-[68dvh] w-auto max-w-full rounded-[10px] object-contain"
          />
        </div>
      </AppModal>
    </>
  );
}
