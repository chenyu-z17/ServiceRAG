import { ENDPOINTS } from "./endpoints";
import { apiRequest } from "./http";
import type {
  UploadDocumentParams,
  UploadDocumentResult,
  UploadImagesResponse,
} from "./types";

export const uploadsApi = {
  /** 上传图片资产：multipart/form-data，字段名重复的 `files`。 */
  uploadImages(files: File[], signal?: AbortSignal): Promise<UploadImagesResponse> {
    const formData = new FormData();
    files.forEach((file) => formData.append("files", file));
    return apiRequest<UploadImagesResponse>(ENDPOINTS.uploads.images, {
      method: "POST",
      body: formData,
      signal,
    });
  },

  /** 上传 Markdown 并同步入库：FormData 由浏览器自动生成 boundary。 */
  uploadDocument(params: UploadDocumentParams): Promise<UploadDocumentResult> {
    const formData = new FormData();
    formData.append("file", params.file);
    formData.append("source_type", params.source_type);
    formData.append("force", String(Boolean(params.force)));
    return apiRequest<UploadDocumentResult>(ENDPOINTS.documents.upload, {
      method: "POST",
      body: formData,
    });
  },
};
