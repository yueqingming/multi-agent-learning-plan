"""审核结果数据模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


ReviewStatus = Literal["passed", "failed"]
NextStep = Literal["export", "rewrite", "stop"]


@dataclass
class ReviewResult:
    """审核 Agent 给出的结果。

    它告诉工作流：当前草稿是否通过，以及下一步该导出、改写还是停止。
    """

    status: ReviewStatus
    issues: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    next_step: NextStep = "export"

    def __post_init__(self) -> None:
        """保证审核状态和下一步动作是匹配的。"""
        if self.status == "passed" and self.next_step != "export":
            raise ValueError("审核通过时，next_step 应该是 export。")
        if self.status == "failed" and self.next_step == "export":
            raise ValueError("审核失败时，next_step 不能是 export。")
