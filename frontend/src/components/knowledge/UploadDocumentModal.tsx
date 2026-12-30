import { useEffect, useRef, useState } from "react";
import type { ChangeEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  Check,
  Copy,
  FileText,
  ImagePlus,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { ApiError, getErrorMessage } from "@/api/errors";
import { uploadsApi } from "@/api/uploads";
import type {
  SourceType,
  UploadDocumentParams,
  UploadDocumentResult,
  UploadedImageItem,
  UploadImagesResponse,
} from "@/api/types";
import { AppModal } from "@/components/ui/AppModal";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { SelectField } from "@/components/ui/SelectField";
import { useRequiredUser } from "@/hooks/useRequiredUser";
import {
  copyText,
  fileExtension,
  formatFileSize,
  parseFrontmatterTemplate,
} from "@/lib/utils";
import { toast } from "@/stores/toastStore";

const MAX_MARKDOWN_BYTES = 5 * 1024 * 1024;
const MAX_IMAGE_BYTES = 10 * 1024 * 1024;
const MAX_IMAGES = 10;
const ALLOWED_IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"];

function isAllowedImage(file: File): boolean {
  if (ALLOWED_IMAGE_TYPES.includes(file.type)) return true;
  const ext = fileExtension(file.name);
  return [".png", ".jpg", ".jpeg", ".webp"].includes(ext);
}

function MarkdownGuide({ sourceType, tenantId }: { sourceType: SourceType; tenantId: string }) {
  const [copied, setCopied] = useState(false);
  const template = parseFrontmatterTemplate(sourceType).replace(
    "tenant_id: tenant-a",
    `tenant_id: ${tenantId}`,
  );

  const requiredText =
    sourceType === "product_doc"
      ? "必填：doc_id、title、edition、topic；edition 只能是 cloud / self-host / both。仅平台管理员可上传。"
      : sourceType === "sop"
        ? `必填：sop_id、title、tenant_id、acl_groups、edition、topic；tenant_id 必须是当前租户 ${tenantId}；acl_groups 只能是 customer / agent / admin 的非空子集。`
        : "必填：ticket_id、title、topic、suggested_acl_groups；suggested_acl_groups 只能包含 agent / admin；edition 可选，默认取当前租户版本。";

  async function handleCopy() {
    const ok = await copyText(template);
    if (!ok) {
      toast.error("复制失败，请手动选择模板内容");
      return;
    }
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1600);
  }

  return (
    <div className="space-y-2">
      <p className="rounded-[12px] border border-line bg-[#f7f7f4] px-3 py-2.5 text-[11px] leading-5 text-ink-2">
        {requiredText}
      </p>
      <p className="text-[11px] leading-5 text-ink-muted">
        图片引用：先上传图片，再在正文中使用相对路径{" "}
        <code className="rounded-[5px] border border-line bg-soft px-1.5 py-0.5 font-mono text-[10.5px] text-ink">
          ![说明](../images/文件名)
        </code>
        。单文件仅支持 .md 且不超过 5 MB。
      </p>
      <pre className="overflow-x-auto rounded-[12px] border border-line bg-[#f7f7f4] p-3 font-mono text-[11px] leading-5 text-ink-2">
        {template}
      </pre>
      <Button
        size="sm"
        variant="secondary"
        onClick={handleCopy}
        leftIcon={
          copied ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : <Copy className="h-3.5 w-3.5" aria-hidden="true" />
        }
      >
        {copied ? "已复制模板" : "复制 frontmatter 模板"}
      </Button>
    </div>
  );
}

export function UploadDocumentModal({
  isOpen,
  onClose,
  onUploaded,
}: {
  isOpen: boolean;
  onClose: () => void;
  onUploaded: (result: UploadDocumentResult) => void;
}) {
  const user = useRequiredUser();
  const isPlatformAdmin = user.role === "platform_admin";
  const sourceOptions = isPlatformAdmin
    ? [{ value: "product_doc", label: "产品文档 product_doc" }]
    : [
        { value: "sop", label: "内部 SOP · sop" },
        { value: "ticket", label: "历史工单 · ticket" },
      ];

  const docInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);

  const [sourceType, setSourceType] = useState<SourceType>(isPlatformAdmin ? "product_doc" : "sop");
  const [force, setForce] = useState(false);
  const [docFile, setDocFile] = useState<File | null>(null);
  const [docError, setDocError] = useState<string | null>(null);
  const [imageFiles, setImageFiles] = useState<File[]>([]);
  const [imageError, setImageError] = useState<string | null>(null);
  const [uploadedImages, setUploadedImages] = useState<UploadedImageItem[]>([]);
  const [copiedImageId, setCopiedImageId] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const imageMutation = useMutation<UploadImagesResponse, Error, File[]>({
    mutationFn: (files) => uploadsApi.uploadImages(files),
    onSuccess: (data) => {
      setUploadedImages((prev) => {
        const next = [...prev];
        data.items.forEach((item) => {
          const existing = next.findIndex((image) => image.image_id === item.image_id);
          if (existing === -1) next.push(item);
          else next[existing] = item;
        });
        return next;
      });
      setImageFiles([]);
      setImageError(null);
      if (imageInputRef.current) imageInputRef.current.value = "";
      toast.success(`已上传 ${data.items.length} 张图片资产`);
    },
    onError: (error) => {
      setImageError(getErrorMessage(error));
    },
  });

  const uploadMutation = useMutation<UploadDocumentResult, Error, UploadDocumentParams>({
    mutationFn: (params) => uploadsApi.uploadDocument(params),
    onSuccess: (result) => {
      onUploaded(result);
    },
    onError: (error) => {
      if (error instanceof ApiError) {
        const fileIssue = error.fieldErrors.find((issue) => issue.field === "file");
        if (fileIssue) setDocError(fileIssue.message);
      }
      setFormError(getErrorMessage(error));
    },
  });

  // 每次打开弹窗都从干净状态开始，且不保留上一次的激活/一次性结果
  useEffect(() => {
    if (!isOpen) return;
    setSourceType(isPlatformAdmin ? "product_doc" : "sop");
    setForce(false);
    setDocFile(null);
    setDocError(null);
    setImageFiles([]);
    setImageError(null);
    setUploadedImages([]);
    setCopiedImageId(null);
    setFormError(null);
    imageMutation.reset();
    uploadMutation.reset();
    if (docInputRef.current) docInputRef.current.value = "";
    if (imageInputRef.current) imageInputRef.current.value = "";
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, isPlatformAdmin]);

  function handleDocSelect(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setFormError(null);
    if (fileExtension(file.name) !== ".md") {
      setDocError("仅支持 Markdown 文件（.md）");
      setDocFile(null);
      return;
    }
    if (file.size > MAX_MARKDOWN_BYTES) {
      setDocError("Markdown 文件不能超过 5 MB");
      setDocFile(null);
      return;
    }
    if (file.size === 0) {
      setDocError("文件内容为空，请检查后重新选择");
      setDocFile(null);
      return;
    }
    setDocError(null);
    setDocFile(file);
  }

  function handleImageSelect(event: ChangeEvent<HTMLInputElement>) {
    const selected = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (selected.length === 0) return;

    const next: File[] = [...imageFiles];
    const problems: string[] = [];
    selected.forEach((file) => {
      if (next.length >= MAX_IMAGES) {
        problems.push(`一次最多选择 ${MAX_IMAGES} 张图片`);
        return;
      }
      if (!isAllowedImage(file)) {
        problems.push(`${file.name} 不是支持的图片格式（仅 PNG / JPEG / WEBP）`);
        return;
      }
      if (file.size > MAX_IMAGE_BYTES) {
        problems.push(`${file.name} 超过 10 MB`);
        return;
      }
      const duplicated = next.some((item) => item.name === file.name && item.size === file.size);
      if (duplicated) {
        problems.push(`${file.name} 已在待上传列表中`);
        return;
      }
      next.push(file);
    });

    setImageFiles(next);
    setImageError(problems.length > 0 ? problems[0] : null);
  }

  function removeImageFile(index: number) {
    setImageFiles((prev) => prev.filter((_, itemIndex) => itemIndex !== index));
    setImageError(null);
  }

  async function handleCopyImageRef(item: UploadedImageItem) {
    const alt = item.file_name.replace(/\.[^.]+$/, "");
    const ok = await copyText(`![${alt}](../images/${item.file_name})`);
    if (!ok) {
      toast.error("复制失败，请手动复制图片引用");
      return;
    }
    setCopiedImageId(item.image_id);
    window.setTimeout(() => setCopiedImageId((current) => (current === item.image_id ? null : current)), 1600);
    toast.success("已复制 Markdown 图片引用");
  }

  function handleSubmit() {
    setFormError(null);
    if (!docFile) {
      setDocError("请选择要上传的 Markdown 文件");
      return;
    }
    if (imageFiles.length > 0) {
      setFormError("还有未上传的图片：请先上传图片资产，或移除这些图片后再提交文档。");
      return;
    }
    setDocError(null);
    uploadMutation.mutate({ file: docFile, source_type: sourceType, force });
  }

  const busy = uploadMutation.isPending || imageMutation.isPending;

  return (
    <AppModal
      isOpen={isOpen}
      onClose={() => {
        if (busy) return;
        onClose();
      }}
      title="上传文档"
      description={`上传后同步进入切分与向量化流水线。当前账号：${user.tenant_id}（${user.username}）`}
      size="3xl"
      footer={
        <>
          <Button variant="secondary" size="sm" onClick={onClose} disabled={busy}>
            取消
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={handleSubmit}
            loading={uploadMutation.isPending}
            disabled={imageMutation.isPending}
            leftIcon={<Upload className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            {uploadMutation.isPending ? "上传并入库中…" : "上传并入库"}
          </Button>
        </>
      }
    >
      <div className="space-y-5 pb-2">
        <div className="grid gap-3.5 sm:grid-cols-2 sm:items-start">
          <SelectField
            id="upload-source-type"
            label="文档类型 source_type"
            options={sourceOptions}
            value={sourceType}
            disabled={busy}
            selectClassName="h-14"
            onChange={(event) => {
              setSourceType(event.target.value as SourceType);
              setFormError(null);
            }}
            hint={
              isPlatformAdmin
                ? "平台管理员只上传全局产品文档"
                : "租户管理员可上传本租户 SOP 与历史工单"
            }
          />
          <div className="space-y-1.5">
            <span className="block text-xs font-medium text-ink-2">入库选项</span>
            <label className="flex h-14 w-full cursor-pointer items-center gap-2.5 rounded-[14px] border border-line-strong bg-[#fbfbf9] px-3.5 py-1.5 transition-colors hover:border-selected-focus">
              <input
                type="checkbox"
                className="h-4 w-4 shrink-0 accent-[#62625b]"
                checked={force}
                disabled={busy}
                onChange={(event) => setForce(event.target.checked)}
              />
              <span className="min-w-0">
                <span className="block text-xs font-medium leading-[1.4] text-ink-2">
                  force · 强制重新入库
                </span>
                <span className="mt-0.5 block text-[10.5px] leading-5 text-ink-muted">
                  即使文档内容哈希未变化，也重新切分并向量化
                </span>
              </span>
            </label>
          </div>
        </div>

        <section className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-xs font-semibold text-ink">1. Markdown 文件</h3>
            <span className="text-[10.5px] text-ink-subtle">.md · 不超过 5 MB</span>
          </div>
          <input
            ref={docInputRef}
            id="upload-doc-file"
            type="file"
            accept=".md,text/markdown"
            className="sr-only"
            disabled={busy}
            onChange={handleDocSelect}
          />
          {docFile ? (
            <div className="flex items-center gap-3 rounded-[14px] border border-line-strong bg-[#fbfbf9] px-3.5 py-3">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-[10px] border border-line bg-panel text-ink">
                <FileText className="h-4 w-4" aria-hidden="true" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-semibold text-ink">{docFile.name}</p>
                <p className="mt-0.5 font-mono text-[10.5px] text-ink-muted">
                  {formatFileSize(docFile.size)} · Markdown
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-1.5">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={busy}
                  onClick={() => docInputRef.current?.click()}
                >
                  更换
                </Button>
                <Button
                  size="iconSm"
                  variant="ghost"
                  aria-label="移除已选文件"
                  disabled={busy}
                  onClick={() => {
                    setDocFile(null);
                    setDocError(null);
                    if (docInputRef.current) docInputRef.current.value = "";
                  }}
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </div>
          ) : (
            <button
              type="button"
              disabled={busy}
              onClick={() => docInputRef.current?.click()}
              className="flex w-full flex-col items-center justify-center gap-1.5 rounded-[16px] border border-dashed border-line-strong bg-[#fbfbf9] px-4 py-6 text-center transition-colors hover:border-selected-focus hover:bg-panel disabled:cursor-not-allowed disabled:opacity-60"
            >
              <span className="grid h-10 w-10 place-items-center rounded-[12px] border border-line bg-panel text-ink">
                <FileText className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="mt-1 text-xs font-semibold text-ink">选择 Markdown 文件</span>
              <span className="text-[10.5px] text-ink-muted">仅支持 .md，文件不超过 5 MB</span>
            </button>
          )}
          {docError ? (
            <p role="alert" className="text-[11px] font-medium leading-5 text-ink-2">
              {docError}
            </p>
          ) : null}
        </section>

        <section className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-xs font-semibold text-ink">
              2. 图片资产
              <span className="ml-1.5 font-normal text-ink-muted">选填 · 最多 10 张 · 每张不超过 10 MB</span>
            </h3>
            <span className="text-[10.5px] text-ink-subtle">PNG / JPEG / WEBP</span>
          </div>
          <input
            ref={imageInputRef}
            id="upload-image-files"
            type="file"
            accept="image/png,image/jpeg,image/webp"
            multiple
            className="sr-only"
            disabled={busy}
            onChange={handleImageSelect}
          />
          <div className="rounded-[16px] border border-dashed border-line-strong bg-[#fbfbf9] p-3.5">
            {imageFiles.length === 0 ? (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <span className="grid h-9 w-9 place-items-center rounded-[10px] border border-line bg-panel text-ink">
                    <ImagePlus className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="text-xs font-medium text-ink-2">先上传正文引用的图片</p>
                    <p className="mt-0.5 text-[10.5px] text-ink-muted">
                      同一内容按 sha256 自动复用已有 image_id
                    </p>
                  </div>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={busy}
                  onClick={() => imageInputRef.current?.click()}
                  leftIcon={<ImagePlus className="h-3.5 w-3.5" aria-hidden="true" />}
                >
                  选择图片
                </Button>
              </div>
            ) : (
              <div className="space-y-2.5">
                <ul className="space-y-1.5">
                  {imageFiles.map((file, index) => (
                    <li
                      key={`${file.name}-${file.size}-${index}`}
                      className="flex items-center gap-2.5 rounded-[11px] border border-line bg-panel px-3 py-2"
                    >
                      <ImagePlus className="h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
                      <span className="min-w-0 flex-1 truncate text-[11.5px] text-ink-2">
                        {file.name}
                      </span>
                      <span className="shrink-0 font-mono text-[10px] text-ink-muted">
                        {formatFileSize(file.size)}
                      </span>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => removeImageFile(index)}
                        aria-label={`移除 ${file.name}`}
                        className="grid h-6 w-6 shrink-0 place-items-center rounded-[7px] text-ink-muted transition-colors hover:bg-soft hover:text-ink disabled:opacity-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </li>
                  ))}
                </ul>
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={busy || imageFiles.length >= MAX_IMAGES}
                    onClick={() => imageInputRef.current?.click()}
                  >
                    继续选择
                  </Button>
                  <Button
                    size="sm"
                    variant="selected"
                    loading={imageMutation.isPending}
                    disabled={busy && !imageMutation.isPending}
                    onClick={() => imageMutation.mutate(imageFiles)}
                    leftIcon={<Upload className="h-3.5 w-3.5" aria-hidden="true" />}
                  >
                    {imageMutation.isPending ? "上传中…" : `上传图片资产（${imageFiles.length}）`}
                  </Button>
                </div>
              </div>
            )}
          </div>
          {imageError ? (
            <p role="alert" className="text-[11px] font-medium leading-5 text-ink-2">
              {imageError}
            </p>
          ) : null}

          {uploadedImages.length > 0 ? (
            <div className="space-y-1.5 rounded-[16px] border border-line bg-panel p-3">
              <p className="px-0.5 text-[11px] font-medium text-ink-muted">
                已上传图片 · {uploadedImages.length}
              </p>
              <ul className="space-y-1.5">
                {uploadedImages.map((item) => (
                  <li
                    key={item.image_id}
                    className="flex flex-wrap items-center gap-x-2.5 gap-y-1 rounded-[11px] border border-line bg-[#fbfbf9] px-3 py-2"
                  >
                    <span className="min-w-0 flex-1 truncate text-[11.5px] font-medium text-ink-2">
                      {item.file_name}
                    </span>
                    {item.duplicate ? <Badge tone="soft">复用已有</Badge> : <Badge tone="outline">新上传</Badge>}
                    <span className="font-mono text-[10px] text-ink-muted">
                      {formatFileSize(item.file_size)}
                    </span>
                    <span className="w-full truncate font-mono text-[10px] text-ink-subtle" title={item.image_id}>
                      {item.image_id} · {item.url}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleCopyImageRef(item)}
                      className="inline-flex items-center gap-1 rounded-[7px] border border-line-strong bg-panel px-2 py-1 text-[10px] text-ink-2 transition-colors hover:border-selected-focus hover:text-ink"
                    >
                      {copiedImageId === item.image_id ? (
                        <Check className="h-3 w-3" aria-hidden="true" />
                      ) : (
                        <Copy className="h-3 w-3" aria-hidden="true" />
                      )}
                      复制图片引用
                    </button>
                  </li>
                ))}
              </ul>
              <p className="px-0.5 text-[10.5px] leading-5 text-ink-muted">
                在 Markdown 正文中使用相对路径引用，例如{" "}
                <code className="font-mono text-ink-2">
                  ![说明](../images/{uploadedImages[0]?.file_name})
                </code>
              </p>
            </div>
          ) : null}
        </section>

        <section className="space-y-2">
          <h3 className="text-xs font-semibold text-ink">3. frontmatter 要求</h3>
          <MarkdownGuide sourceType={sourceType} tenantId={user.tenant_id} />
        </section>

        {formError ? (
          <Notice tone="error" compact>
            {formError}
          </Notice>
        ) : null}
      </div>
    </AppModal>
  );
}
