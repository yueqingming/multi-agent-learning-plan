"""草稿数据模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


# 当前阶段只输出文本草稿。
DraftFormat = Literal["text"]

# 当前项目先支持两个平台：公众号和视频号。
DraftPlatform = Literal["official_account", "channels"]


@dataclass
class Draft:
    """Agent 生成的内容草稿。

    Draft 是中间结果，不是最终文件。
    例如：公众号文案草稿、视频号文案草稿。
    """

    platform: DraftPlatform
    format: DraftFormat
    title: str
    body: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """只做最基础的数据清理和校验。"""
        self.title = self.title.strip()
        self.body = self.body.strip()

        if self.format != "text":
            raise ValueError("当前学习版只支持 text 格式草稿。")
        if not self.title:
            raise ValueError("草稿 title 不能为空。")
        if not self.body:
            raise ValueError("草稿 body 不能为空。")
