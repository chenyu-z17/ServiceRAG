import { useEffect, useState } from "react";
import type {
  TriggerIngestResponse,
  UploadDocumentResult,
} from "@/api/types";
import { IngestResultBadge, SourceBadge } from "@/components/ui/Badge";
import { AppModal } from "@/components/ui/AppModal";
import { Button } from "@/components/ui/Button";
import { Pager } from "@/components/ui/Pager";
import { INGEST_RESULT_STATUS_LABELS } from "@/lib/labels";

const RESULT_PAGE_SIZE = 5;

function StatTile({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-[13px] border border-line bg-[#fbfbf9] px-3 py-2.5">
      <p className="text-[10.5px] text-ink-muted">{label}</p>
      <p className="mt-0.5 font-mono text-[17px] font-semibold leading-6 text-ink">{value}</p>
    </div>
  );
}

export function IngestResultDialog({
  isOpen,
  onClose,
  uploadResult = null,
  triggerResult = null,
}: {
  isOpen: boolean;
  onClose: () => void;
  uploadResult?: UploadDocumentResult | null;
  triggerResult?: TriggerIngestResponse | null;
}) {
  const title = triggerResult ? "重新入库结果" : "文档上传结果";
  const [resultPage, setResultPage] = useState(1);

  useEffect(() => {
    setResultPage(1);
  }, [triggerResult]);

  const resultItems = triggerResult?.results ?? [];
  const totalResultPages = Math.max(1, Math.ceil(resultItems.length / RESULT_PAGE_SIZE));
  const safeResultPage = Math.min(Math.max(1, resultPage), totalResultPages);
  const pagedResults = resultItems.slice(
    (safeResultPage - 1) * RESULT_PAGE_SIZE,
    safeResultPage * RESULT_PAGE_SIZE,
  );

  return (
    <AppModal
      isOpen={isOpen}
      onClose={onClose}
      title={title}
      description={
        triggerResult
          ? `本次共处理 ${triggerResult.total} 篇文档`
          : uploadResult
            ? `文档 ${uploadResult.doc_id} 已同步完成入库`
            : undefined
      }
      size="2xl"
      footer={
        <Button variant="primary" size="sm" onClick={onClose}>
          完成
        </Button>
      }
    >
      <div className="space-y-4 pb-1">
        {uploadResult ? (
          <>
            <div className="rounded-[16px] border border-line bg-[#fbfbf9] p-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs font-semibold text-ink">{uploadResult.doc_id}</span>
                <SourceBadge type={uploadResult.source_type} />
                <span className="rounded-full border border-line bg-panel px-2 py-0.5 text-[10.5px] text-ink-muted">
                  {uploadResult.status === "indexed" ? "已入库" : "已跳过（内容未变化）"}
                </span>
              </div>
              <p className="mt-2 text-[10.5px] text-ink-muted">
                租户范围：<span className="font-mono text-ink-2">{uploadResult.tenant_scope}</span>
              </p>
              <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
                <StatTile label="父块" value={uploadResult.stats.parent_count} />
                <StatTile label="子块" value={uploadResult.stats.child_count} />
                <StatTile label="图片" value={uploadResult.stats.image_count} />
              </div>
            </div>
            <p className="text-[10.5px] leading-5 text-ink-subtle">
              当前为同步入库，接口返回即表示处理完成，不创建后台任务。
            </p>
          </>
        ) : null}

        {triggerResult ? (
          <>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              <StatTile label="处理总数" value={triggerResult.total} />
              <StatTile label="已重建" value={triggerResult.indexed} />
              <StatTile label="已跳过" value={triggerResult.skipped} />
              <StatTile label="失败" value={triggerResult.failed} />
            </div>
            <div className="overflow-hidden rounded-[16px] border border-line">
              <div className="overflow-x-auto">
                <table className="data-table min-w-[560px]">
                  <thead>
                    <tr>
                      <th>文档</th>
                      <th>结果</th>
                      <th>父块 / 子块</th>
                      <th>图片</th>
                      <th>错误信息</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pagedResults.map((item) => (
                      <tr key={item.doc_id}>
                        <td className="font-mono text-[11px] text-ink">{item.doc_id}</td>
                        <td>
                          <IngestResultBadge status={item.status} />
                        </td>
                        <td className="font-mono text-[11px]">
                          {item.parent_count} / {item.child_count}
                        </td>
                        <td className="font-mono text-[11px]">{item.image_count}</td>
                        <td className="max-w-[220px] text-[11px] text-ink-muted">
                          {item.error_message || "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {resultItems.length > 0 ? (
                <div className="border-t border-line bg-[#fbfbf9] px-4 py-3">
                  <Pager
                    page={safeResultPage}
                    pageSize={RESULT_PAGE_SIZE}
                    total={resultItems.length}
                    onChange={setResultPage}
                    itemLabel="篇"
                  />
                </div>
              ) : null}
            </div>
            <p className="text-[10.5px] leading-5 text-ink-subtle">
              “{INGEST_RESULT_STATUS_LABELS.indexed}”表示已重新切分并写入向量库；“{INGEST_RESULT_STATUS_LABELS.skipped}”表示文档内容哈希未变化且未开启 force。
            </p>
          </>
        ) : null}
      </div>
    </AppModal>
  );
}
