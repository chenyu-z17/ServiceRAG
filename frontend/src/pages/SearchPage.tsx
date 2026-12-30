import { useState } from "react";
import type { FormEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import { ArrowRight, ExternalLink, FileSearch, Search } from "lucide-react";
import { getErrorMessage } from "@/api/errors";
import { searchApi } from "@/api/search";
import type { SearchRequest, SearchResponse } from "@/api/types";
import { SourceBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { PageContainer, PageHeader } from "@/components/ui/PageLayout";
import { Pager } from "@/components/ui/Pager";
import {
  buildParentContentLayout,
  parentImageKey,
} from "@/components/search/ParentContentWithImages";
import { AnswerContent } from "@/components/workspace/AnswerContent";
import { ProtectedImage } from "@/components/ui/ProtectedImage";
import { ScopeChip } from "@/components/ui/ScopeChip";
import { SelectField } from "@/components/ui/SelectField";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/StateViews";
import { TextField } from "@/components/ui/TextField";
import { useRequiredUser } from "@/hooks/useRequiredUser";
import { editionLabel } from "@/lib/labels";

const K_OPTIONS = [3, 5, 8, 10, 15, 20].map((value) => ({
  value: String(value),
  label: `Top ${value}`,
}));

const RESULTS_PAGE_SIZE = 5;

const EXAMPLE_QUERIES = [
  "应用运行次数达到上限 429 怎么处理？",
  "知识库混合检索与重排序如何配置？",
  "工作流 code 节点异常怎么排查？",
  "Langfuse 追踪数据没有上报",
];

export function SearchPage() {
  const user = useRequiredUser();
  const [query, setQuery] = useState("");
  const [k, setK] = useState(8);
  const [resultsPage, setResultsPage] = useState(1);
  const [formError, setFormError] = useState<string | null>(null);

  const searchMutation = useMutation<SearchResponse, Error, SearchRequest>({
    mutationFn: (payload) => searchApi.search(payload),
  });

  function executeSearch(text: string, nextK = k) {
    const trimmed = text.trim();
    if (!trimmed) {
      setFormError("请输入要检索的问题或关键词");
      return;
    }
    if (trimmed.length > 2000) {
      setFormError("检索问题不能超过 2000 个字符");
      return;
    }
    setFormError(null);
    setResultsPage(1);
    searchMutation.mutate({ query: trimmed, k: nextK });
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    executeSearch(query);
  }

  const response = searchMutation.data;
  const loading = searchMutation.isPending;
  const totalResults = response?.results.length ?? 0;
  const totalResultPages = Math.max(1, Math.ceil(totalResults / RESULTS_PAGE_SIZE));
  const safeResultsPage = Math.min(Math.max(1, resultsPage), totalResultPages);
  const pagedResults = response
    ? response.results.slice(
        (safeResultsPage - 1) * RESULTS_PAGE_SIZE,
        safeResultsPage * RESULTS_PAGE_SIZE,
      )
    : [];

  // 1. 预先匹配每条父块的图片占位符，并收集已内联展示的图片。
  const matchedImageKeys = new Set<string>();
  if (response) {
    response.results.forEach((item) => {
      const layout = buildParentContentLayout(item.content, response.images, item.parent_id);
      layout.matchedKeys.forEach((key) => matchedImageKeys.add(key));
    });
  }

  // 2. 未匹配到父块占位符的图片仍保留在底部“其他相关图片”区域。
  const leftoverImages = response
    ? response.images.filter((image) => !matchedImageKeys.has(parentImageKey(image)))
    : [];

  return (
    <div className="h-full overflow-y-auto">
      <PageContainer wide>
        <PageHeader
          title="检索调试"
          description="跳过生成阶段，直接观察混合检索与重排后的父块、命中子块和相关图片。结果严格按当前账号的租户、角色与版本过滤。"
          actions={<ScopeChip user={user} />}
        />

        <form
          onSubmit={handleSubmit}
          className="surface-card mb-5 p-4 sm:p-5"
          aria-label="检索表单"
        >
          <div className="grid gap-3.5 sm:grid-cols-[minmax(0,1fr)_150px_auto] sm:items-start">
            <TextField
              id="search-query"
              label="检索问题"
              labelExtra={`${query.length}/2000`}
              placeholder="输入问题或关键词，例如：应用运行次数达到上限 429 怎么处理？"
              value={query}
              maxLength={2000}
              disabled={loading}
              startIcon={<Search aria-hidden="true" />}
              error={formError}
              onChange={(event) => {
                setQuery(event.target.value);
                if (formError) setFormError(null);
              }}
            />
            <SelectField
              id="search-k"
              label="返回条数 k"
              options={K_OPTIONS}
              value={String(k)}
              disabled={loading}
              hint="服务端允许 1~20"
              onChange={(event) => setK(Number(event.target.value))}
            />
            <Button
              type="submit"
              variant="primary"
              size="md"
              loading={loading}
              rightIcon={<ArrowRight className="h-4 w-4" aria-hidden="true" />}
              className="mt-[22px] h-11 w-full sm:w-auto"
            >
              {loading ? "检索中…" : "开始检索"}
            </Button>
          </div>
        </form>

        {!response && !loading ? (
          <div className="surface-card p-5 sm:p-7">
            <div className="max-w-[620px]">
              <span className="grid h-11 w-11 place-items-center rounded-[14px] border border-line bg-soft text-ink">
                <FileSearch className="h-5 w-5" aria-hidden="true" />
              </span>
              <h2 className="mt-4 text-xl font-bold tracking-[-0.03em] text-ink">
                用一个问题验证召回质量
              </h2>
              <p className="mt-2 text-[13px] leading-6 text-ink-muted">
                输入问题后，可以查看每条结果的父块内容、实际命中的子块文本、相似度分数以及命中的图片。试试下面的示例：
              </p>
            </div>
            <div className="mt-5 grid gap-2.5 sm:grid-cols-2">
              {EXAMPLE_QUERIES.map((example) => (
                <button
                  key={example}
                  type="button"
                  disabled={loading}
                  onClick={() => {
                    setQuery(example);
                    executeSearch(example);
                  }}
                  className="group flex items-center justify-between gap-3 rounded-[15px] border border-line-strong bg-[#fbfbf9] px-3.5 py-3 text-left text-[12.5px] leading-6 text-ink-2 transition-colors hover:border-selected-focus hover:bg-panel hover:text-ink disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <span>{example}</span>
                  <ArrowRight
                    className="h-3.5 w-3.5 shrink-0 text-ink-subtle transition-transform group-hover:translate-x-0.5 group-hover:text-ink"
                    aria-hidden="true"
                  />
                </button>
              ))}
            </div>
          </div>
        ) : null}

        {loading ? <LoadingState label="正在检索并重排…" className="surface-card" /> : null}

        {searchMutation.isError && !loading ? (
          <ErrorState
            title="检索失败"
            message={getErrorMessage(searchMutation.error)}
            onRetry={() => executeSearch(query)}
          />
        ) : null}

        {response && !loading && !searchMutation.isError ? (
          <section aria-label="检索结果">
            <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2 px-0.5">
              <div className="min-w-0">
                <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">
                  「{response.query}」命中 {response.results.length} 条
                </h2>
                <p className="mt-0.5 truncate font-mono text-[10.5px] text-ink-subtle">
                  trace_id · {response.trace_id}
                </p>
              </div>
              <span className="rounded-full border border-line bg-panel px-2.5 py-1 font-mono text-[10.5px] text-ink-muted">
                k = {searchMutation.variables?.k ?? k}
              </span>
            </div>

            {response.results.length === 0 ? (
              <EmptyState
                icon={<FileSearch />}
                title="没有命中可访问的知识片段"
                description="当前账号的租户、角色与版本范围内没有找到相关内容。可以换一种问法、补充版本信息，或确认文档是否已入库并授予当前角色访问权限。"
                action={
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      setQuery("");
                      setResultsPage(1);
                      searchMutation.reset();
                    }}
                  >
                    清空重新检索
                  </Button>
                }
              />
            ) : (
              <>
                <ol className="space-y-3.5">
                  {pagedResults.map((item, index) => {
                    const absoluteIndex =
                      (safeResultsPage - 1) * RESULTS_PAGE_SIZE + index;
                    return (
                      <li
                        key={`${item.parent_id}-${item.child_id}-${absoluteIndex}`}
                        className="surface-card overflow-hidden"
                      >
                        <div className="border-b border-line bg-[#fbfbf9] px-4 py-3 sm:px-5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="inline-flex h-6 min-w-8 items-center justify-center rounded-[8px] border border-line-strong bg-panel px-2 font-mono text-[11px] font-semibold text-ink">
                              #{absoluteIndex + 1}
                            </span>
                        <SourceBadge type={item.source_type} />
                        <span className="rounded-full border border-line bg-panel px-2 py-0.5 text-[10px] text-ink-muted">
                          {editionLabel(item.edition)}
                        </span>
                        {item.topic ? (
                          <span className="rounded-full border border-line bg-panel px-2 py-0.5 text-[10px] text-ink-muted">
                            {item.topic}
                          </span>
                        ) : null}
                        <span
                          title="重排后的相似度分数，仅用于同一查询内比较"
                          className="ml-auto rounded-[8px] border border-line-strong bg-panel px-2 py-1 font-mono text-[10.5px] text-ink-2"
                        >
                          score {item.score.toFixed(4)}
                        </span>
                      </div>
                      <h3 className="mt-2.5 text-[15px] font-semibold leading-6 tracking-[-0.02em] text-ink">
                        {item.title}
                      </h3>
                      {item.heading_path.length > 0 ? (
                        <p className="mt-1 text-[11px] leading-5 text-ink-muted">
                          {item.heading_path.join(" / ")}
                        </p>
                      ) : null}
                    </div>

                    <div className="space-y-3.5 px-4 py-4 sm:px-5">
                      <div>
                        <p className="mb-1 text-[10.5px] font-medium text-ink-muted">父块内容</p>
                        <AnswerContent
                          content={item.content}
                          citations={[]}
                          images={response.images}
                          parentId={item.parent_id}
                        />
                      </div>

                      <details className="group rounded-[13px] border border-line bg-[#f7f7f4]">
                        <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-3 py-2.5 text-[11.5px] font-medium text-ink-2 transition-colors hover:text-ink [&::-webkit-details-marker]:hidden">
                          <span>命中子块 child_text</span>
                          <span className="font-mono text-[10px] text-ink-subtle group-open:hidden">
                            展开
                          </span>
                          <span className="hidden font-mono text-[10px] text-ink-subtle group-open:inline">
                            收起
                          </span>
                        </summary>
                        <div className="border-t border-line px-3 py-3">
                          <p className="whitespace-pre-wrap break-words font-mono text-[11.5px] leading-6 text-ink-2">
                            {item.child_text}
                          </p>
                        </div>
                      </details>

                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-line pt-3 font-mono text-[10px] text-ink-subtle">
                        <span title={item.doc_id}>doc · {item.doc_id}</span>
                        <span title={item.parent_id}>parent · {item.parent_id}</span>
                        <span title={item.child_id}>child · {item.child_id}</span>
                      </div>

                      {item.source_url ? (
                        <a
                          href={item.source_url}
                          target="_blank"
                          rel="noreferrer noopener"
                          className="inline-flex items-center gap-1 text-[11.5px] font-medium text-ink-2 underline decoration-line-strong underline-offset-4 transition-colors hover:text-ink hover:decoration-ink"
                        >
                          打开原文
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                      ) : null}
                    </div>
                      </li>
                    );
                  })}
                </ol>
                <div className="mt-4 surface-card px-4 py-3">
                  <Pager
                    page={safeResultsPage}
                    pageSize={RESULTS_PAGE_SIZE}
                    total={totalResults}
                    onChange={setResultsPage}
                    itemLabel="条"
                  />
                </div>
              </>
            )}

            {leftoverImages.length > 0 ? (
              <section aria-label="其他相关图片" className="mt-6">
                <h2 className="mb-3 text-sm font-semibold tracking-[-0.01em] text-ink">
                  其他相关图片 · {leftoverImages.length}
                </h2>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {leftoverImages.map((image) => (
                    <figure key={image.image_id} className="surface-card min-w-0 p-2.5">
                      <ProtectedImage
                        image={image}
                        className="h-40 w-full bg-mist"
                      />
                      <figcaption className="px-1 pb-0.5 pt-2">
                        <p className="truncate text-[11.5px] font-medium text-ink-2">
                          {image.alt || image.caption || image.image_id}
                        </p>
                        {image.caption && image.alt ? (
                          <p className="mt-0.5 truncate text-[10.5px] text-ink-muted">
                            {image.caption}
                          </p>
                        ) : null}
                      </figcaption>
                    </figure>
                  ))}
                </div>
              </section>
            ) : null}

            <Notice tone="info" compact className="mt-5">
              检索分数由 Milvus 混合检索与重排模型给出，仅用于同一查询内排序；不同查询之间的分数不可直接比较。
            </Notice>
          </section>
        ) : null}
      </PageContainer>
    </div>
  );
}
