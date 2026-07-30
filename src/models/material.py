"""素材数据模型。

Material 表示系统接收到的一份“原始素材”。
现在我们只支持文本素材，但保留 type 和 metadata 字段，方便以后扩展图片、音频、视频等素材。
"""

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal


# 当前阶段只实现 text。
# 以后如果支持视频，可以扩展为：Literal["text", "image", "audio", "video"]。
MaterialType = Literal["text"]


@dataclass
class Material:
    """一份待处理的素材。

    字段说明：
    - id：素材唯一标识，例如文件名 001。
    - type：素材类型；当前只支持 text。
    - title：素材标题。
    - content：素材正文；当前文本项目最重要的内容。
    - source_path：素材来源路径，方便后续追踪和移动文件。
    """

    id: str
    type: MaterialType
    title: str
    content: str
    source_path: Path
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """创建对象后做最基础的校验。

        这里不做复杂业务判断，只保证 Material 不是明显无效的数据。
        """
        self.id = self.id.strip()
        self.title = self.title.strip()
        self.content = self.content.strip()
        self.source_path = Path(self.source_path)

        if not self.id:
            raise ValueError("素材 id 不能为空。")
        if self.type != "text":
            raise ValueError("当前学习版只支持 text 类型素材。")
        if not self.title:
            raise ValueError("素材 title 不能为空。")
        if not self.content:
            raise ValueError("素材 content 不能为空。")

    @property
    def word_count(self) -> int:
        """返回一个简单的字数统计。

        中文场景下先按“去掉空白后的字符数”粗略计算，够第一版学习使用。
        """
        return len("".join(self.content.split()))

    def preview(self, limit: int = 80) -> str:
        """返回素材预览文本，方便打印和调试。"""
        text = self.content.replace("\n", " ").strip()
        if len(text) <= limit:
            return text
        return text[:limit].rstrip() + "..."

    def to_dict(self) -> dict[str, Any]:
        """转换成普通字典。

        后续写日志、导出 JSON、传给 Agent 时都会用到类似结构。
        """
        data = asdict(self)
        data["source_path"] = str(self.source_path)
        return data
