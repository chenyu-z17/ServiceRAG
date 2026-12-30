import { useEffect, useState } from "react";
import { authApi } from "@/api/auth";
import { isAbortError } from "@/api/errors";
import { cn, initialsOf } from "@/lib/utils";

/**
 * 用户头像：设置了自定义头像时通过带 Authorization 的请求拉取 Blob 渲染，
 * 未设置时回退为姓名首字；不使用裸 `<img src="/api/v1/auth/me/avatar">`。
 */
export function UserAvatar({
  avatarUrl,
  name,
  className,
  textClassName,
}: {
  avatarUrl: string | null | undefined;
  name: string;
  className?: string;
  textClassName?: string;
}) {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    let objectUrl: string | undefined;
    const controller = new AbortController();
    setSrc(null);
    if (!avatarUrl) return;

    // 1. 头像地址变化（上传/替换/删除）时重新拉取，旧 Blob URL 在清理阶段释放。
    authApi
      .fetchAvatar(controller.signal)
      .then((blob) => {
        if (controller.signal.aborted) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      })
      .catch((reason: unknown) => {
        if (isAbortError(reason)) return;
        setSrc(null);
      });

    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [avatarUrl]);

  return (
    <span
      className={cn(
        "grid shrink-0 place-items-center overflow-hidden rounded-full bg-strong font-semibold text-ink",
        className,
      )}
      aria-hidden="true"
    >
      {avatarUrl && src ? (
        <img src={src} alt="" className="h-full w-full object-cover" />
      ) : (
        <span className={textClassName}>{initialsOf(name)}</span>
      )}
    </span>
  );
}
