"""Markdown 导出器。

Day 8 目标：把 WorkflowState 里的草稿写成本地 Markdown 文件。

注意：
- MarkdownExporter 不是 Agent。
- 它不调用大模型，不读取素材，不审核内容。
- 它只负责把已经通过审核的 Draft 落到本地文件。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from src.models.artifact import Artifact
from src.models.draft import Draft
from src.models.state import WorkflowState


class MarkdownExporter:
    """把工作流结果导出为 Markdown 文件。"""

    def __init__(self, output_root: Path) -> None:
        """传入输出根目录，例如 outputs。"""
        self.output_root = Path(output_root)

    def export(self, state: WorkflowState) -> list[Artifact]:
        """导出工作流中的草稿，并返回产物列表。"""
        self._validate_state(state)

        output_dir = self._get_output_dir()
        output_dir.mkdir(parents=True, exist_ok=True)

        artifacts: list[Artifact] = []
        for draft in state.drafts:
            artifacts.append(self._export_draft(output_dir, draft))

        return artifacts

    def _validate_state(self, state: WorkflowState) -> None:
        """导出前做保护性检查。"""
        if not state.review_result:
            raise ValueError("没有审核结果，不能导出。")
        if state.review_result.status != "passed" or state.review_result.next_step != "export":
            raise ValueError("审核未通过，不能导出。")
        if not state.drafts:
            raise ValueError("没有可导出的草稿。")

    def _get_output_dir(self) -> Path:
        """按日期生成输出目录。"""
        return self.output_root / date.today().isoformat()

    def _export_draft(self, output_dir: Path, draft: Draft) -> Artifact:
        """导出单个 Draft。"""
        file_path = output_dir / self._filename_for_platform(draft.platform)
        file_path.write_text(self._render_markdown(draft), encoding="utf-8")

        return Artifact(
            type="markdown",
            path=file_path,
            description=self._description_for_platform(draft.platform),
        )

    def _render_markdown(self, draft: Draft) -> str:
        """把 Draft 转成最小 Markdown 文本。"""
        return f"# {draft.title}\n\n{draft.body}\n"

    def _filename_for_platform(self, platform: str) -> str:
        """根据平台决定文件名。"""
        if platform == "official_account":
            return "official_account.md"
        if platform == "channels":
            return "channels.md"
        return f"{platform}.md"

    def _description_for_platform(self, platform: str) -> str:
        """根据平台生成产物说明。"""
        if platform == "official_account":
            return "公众号文案"
        if platform == "channels":
            return "视频号文案"
        return f"{platform} 文案"
