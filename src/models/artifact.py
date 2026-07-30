"""最终产物数据模型。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal


# 当前阶段最终产物只做 Markdown 文件。
ArtifactType = Literal["markdown"]


@dataclass
class Artifact:
    """最终导出的结果文件。

    Artifact 不是草稿，而是已经落到本地的文件。
    例如：outputs/日期/official_account.md。
    """

    type: ArtifactType
    path: Path
    description: str

    def __post_init__(self) -> None:
        """只做最基础的数据清理和校验。"""
        self.path = Path(self.path)
        self.description = self.description.strip()

        if self.type != "markdown":
            raise ValueError("当前学习版只支持 markdown 产物。")
        if not self.description:
            raise ValueError("产物 description 不能为空。")
