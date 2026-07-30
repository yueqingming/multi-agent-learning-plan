"""内容生成工作流。

Workflow 不是 Agent。
它不写提示词，不直接调用大模型，只负责安排步骤顺序，并把结果放进 WorkflowState。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from src.agents.copywriting_agent import CopywritingAgent
from src.agents.material_agent import MaterialAgent
from src.agents.review_agent import ReviewAgent
from src.exporters.markdown_exporter import MarkdownExporter
from src.mcp_clients.material_client import MaterialMcpClient
from src.models.material import Material
from src.models.state import WorkflowState


class ContentWorkflow:
    """公众号 + 视频号内容生成的最小工作流。"""

    def __init__(
        self,
        material_client: MaterialMcpClient,
        material_agent: MaterialAgent,
        copywriting_agent: CopywritingAgent,
        review_agent: ReviewAgent,
        markdown_exporter: Optional[MarkdownExporter] = None,
        max_rewrite_times: int = 2,
    ) -> None:
        """把工作流需要用到的工具和 Agent 传进来。"""
        self.material_client = material_client
        self.material_agent = material_agent
        self.copywriting_agent = copywriting_agent
        self.review_agent = review_agent
        self.markdown_exporter = markdown_exporter
        self.max_rewrite_times = max_rewrite_times

    def run(self) -> WorkflowState:
        """按固定顺序运行一次内容流程。"""
        state = WorkflowState()

        try:
            # 第一步：通过 MCP 工具读取素材，不再直接读取本地文件。
            state.materials = self._load_materials_from_mcp()
            if not state.materials:
                state.error_message = "没有读取到可用素材。"
                return state

            # 第二步：让素材 Agent 选择当天要处理的素材。
            state.selected_material = self.material_agent.select(state.materials)

            # 第三步：让文案 Agent 根据选中素材生成两份草稿。
            state.drafts = self.copywriting_agent.write(state.selected_material)

            # 第四步：让审核 Agent 审核原始素材和生成草稿。
            state.review_result = self.review_agent.review(
                state.selected_material,
                state.drafts,
            )

            # 第五步：如果审核要求改写，就让文案 Agent 根据审核意见最多改写几次。
            while self._should_rewrite(state):
                state.drafts = self.copywriting_agent.rewrite(
                    state.selected_material,
                    state.drafts,
                    state.review_result,
                )
                state.rewrite_count += 1
                state.review_result = self.review_agent.review(
                    state.selected_material,
                    state.drafts,
                )

            if state.review_result and state.review_result.next_step == "rewrite":
                state.error_message = "审核未通过，且已达到最大改写次数。"
                return state

            if state.review_result and state.review_result.next_step == "stop":
                state.error_message = "审核结果要求停止流程。"
                return state

            # 第六步：如果审核通过，并且配置了导出器，就导出 Markdown。
            if self._should_export(state):
                state.artifacts = self.markdown_exporter.export(state)

            return state
        except (RuntimeError, ValueError, ValueError) as error:
            # 把错误放进 state，不让程序直接崩掉。
            state.error_message = str(error)
            return state

    def _load_materials_from_mcp(self) -> list[Material]:
        """通过 MCP Client 获取素材，并转换成 Material 对象。"""
        material_items = self.material_client.get_local_materials()
        materials: list[Material] = []

        for item in material_items:
            materials.append(self._to_material(item))

        return materials

    def _to_material(self, item: dict[str, Any]) -> Material:
        """把 MCP 返回的字典转换成项目内部 Material 模型。"""
        material_id = str(item.get("id", "")).strip()
        title = str(item.get("title", "")).strip()
        content = str(item.get("content", "")).strip()
        file_name = str(item.get("file_name", "")).strip()

        return Material(
            id=material_id,
            type="text",
            title=title,
            content=content,
            source_path=Path("mcp://local-materials") / file_name,
            metadata={"source": "mcp", "raw": item},
        )

    def _should_export(self, state: WorkflowState) -> bool:
        """判断当前状态是否应该导出。"""
        if not self.markdown_exporter:
            return False
        if not state.review_result:
            return False
        return state.review_result.status == "passed" and state.review_result.next_step == "export"

    def _should_rewrite(self, state: WorkflowState) -> bool:
        """判断当前状态是否应该进入改写。"""
        if not state.selected_material or not state.review_result:
            return False
        if state.review_result.status != "failed":
            return False
        if state.review_result.next_step != "rewrite":
            return False
        return state.rewrite_count < self.max_rewrite_times
