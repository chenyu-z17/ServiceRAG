import { ENDPOINTS } from "./endpoints";
import { apiBlob, getAccessToken } from "./http";

// 图片 Blob 缓存有效期，与后端 Cache-Control: private, max-age=300 保持一致。
const IMAGE_CACHE_TTL_MS = 5 * 60 * 1000;

interface CachedImage {
  promise: Promise<Blob>;
  expiresAt: number;
}

const imageCache = new Map<string, CachedImage>();
let cacheToken: string | null = null;

/** 清空受保护图片缓存，退出登录、全局 401 或切换账号时调用。 */
export function clearProtectedImageCache(): void {
  imageCache.clear();
  cacheToken = null;
}

async function requestProtectedImage(imageId: string): Promise<Blob> {
  return apiBlob(ENDPOINTS.images.detail(imageId));
}

/**
 * 获取受保护的图片二进制。
 * 同一 image_id 共享一次 Blob 请求；缓存按登录令牌隔离，失败时移除缓存以便重试。
 * 真实环境通过带 Authorization 的 fetch 获取 Blob，绝不将 JWT 拼入 URL。
 */
export function fetchProtectedImage(imageId: string): Promise<Blob> {
  // 1. 登录令牌变化时清空缓存，避免不同账号复用同一张图片。
  const token = getAccessToken();
  if (token !== cacheToken) {
    imageCache.clear();
    cacheToken = token;
  }

  // 2. 命中未过期缓存时直接共享已有 Promise，自动合并并发请求。
  const now = Date.now();
  const cached = imageCache.get(imageId);
  if (cached && cached.expiresAt > now) {
    return cached.promise;
  }

  // 3. 发起新请求并缓存 Promise，失败时只移除当前条目，避免影响后续重试。
  const entry: CachedImage = {
    promise: requestProtectedImage(imageId),
    expiresAt: now + IMAGE_CACHE_TTL_MS,
  };
  imageCache.set(imageId, entry);
  entry.promise.catch(() => {
    if (imageCache.get(imageId) === entry) {
      imageCache.delete(imageId);
    }
  });
  return entry.promise;
}
