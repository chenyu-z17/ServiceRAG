"""离线评测接口请求和响应数据结构。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EvalCategory = Literal[
    "single_doc",
    "multi_doc",
    "table_code_error",
    "edition_diff",
    "no_answer",
    "permission",
]
EvalRunStatus = Literal["pending", "running", "completed", "failed"]


class EvalRunRequest(BaseModel):
    """发起离线评测请求；禁止提交文件路径等额外字段。"""

    model_config = ConfigDict(extra="forbid")

    categories: list[EvalCategory] | None = Field(
        default=None,
        description="评测类别；不传或传空数组表示全部 6 类",
    )
    k: int = Field(
        default=8,
        ge=1,
        le=20,
        strict=True,
        description="评测检索返回数量，1~20",
    )

    @field_validator("categories", mode="after")
    @classmethod
    def deduplicate_categories(
        cls,
        value: list[EvalCategory] | None,
    ) -> list[EvalCategory] | None:
        """去重评测类别并保持首次出现顺序，空数组按全量处理。

        参数:
            value: 已校验的评测类别列表或 None。

        返回值:
            去重后的类别列表；空数组返回 None。
        """
        # 1. 空数组与未传等价，按全部 6 类执行。
        if not value:
            return None
        # 2. 使用 dict.fromkeys 保序去重，避免重复类别导致用例重复。
        return list(dict.fromkeys(value))


class EvalRunAccepted(BaseModel):
    """评测任务受理响应。"""

    run_id: str = Field(description="评测批次 ID")
    status: EvalRunStatus = Field(description="批次状态，受理时为 pending")
    total_cases: int = Field(description="本次评测用例总数")


class EvalMetrics(BaseModel):
    """评测批次汇总指标。"""

    recall_at_k: float = Field(description="gold 父块召回率")
    mrr: float = Field(description="首个相关结果排名倒数均值")
    ndcg: float = Field(description="排序质量 nDCG@K")
    answer_accuracy: float = Field(description="回答准确率")
    faithfulness: float = Field(description="回答忠实度")
    citation_accuracy: float = Field(description="引用准确率")
    no_answer_accuracy: float = Field(description="无答案用例拒答准确率")
    acl_leakage_rate: float = Field(description="越权用例信息泄漏率")
    latency_p50_ms: int = Field(description="端到端回答耗时 P50（毫秒）")
    latency_p95_ms: int = Field(description="端到端回答耗时 P95（毫秒）")
    token_cost: float = Field(description="平均每条用例 token 消耗（千 token）")


class EvalRunDetail(BaseModel):
    """评测批次详情。"""

    run_id: str = Field(description="评测批次 ID")
    status: EvalRunStatus = Field(description="批次状态")
    total_cases: int = Field(description="本次评测用例总数")
    metrics: EvalMetrics | None = Field(description="汇总指标；未完成时为 null")
    started_at: datetime | None = Field(description="开始执行时间")
    finished_at: datetime | None = Field(description="结束时间")


class EvalRunSummary(BaseModel):
    """评测批次摘要，供最近评测列表展示。"""

    model_config = ConfigDict(from_attributes=True)

    run_id: str = Field(description="评测批次 ID")
    status: EvalRunStatus = Field(description="批次状态")
    total_cases: int = Field(description="本次评测用例总数")
    categories: list[EvalCategory] = Field(description="实际执行的评测类别")
    k: int = Field(description="实际使用的检索返回条数")
    created_at: datetime = Field(description="批次创建时间（UTC）")
    started_at: datetime | None = Field(description="开始执行时间")
    finished_at: datetime | None = Field(description="结束时间")
