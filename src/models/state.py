"""工作流共享状态模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .artifact import Artifact
from .draft import Draft
from .material import Material
from .review import ReviewResult


@dataclass
class WorkflowState:
    """多个 Agent 之间共享的状态。

    多 Agent 项目里，Agent 之间不要随便传零散字符串。
    更规矩的方式是：每个节点读取和更新同一个 WorkflowState。
    """

    materials: list[Material] = field(default_factory=list)
    selected_material: Optional[Material] = None
    drafts: list[Draft] = field(default_factory=list)
    review_result: Optional[ReviewResult] = None
    artifacts: list[Artifact] = field(default_factory=list)
    rewrite_count: int = 0
    error_message: Optional[str] = None
