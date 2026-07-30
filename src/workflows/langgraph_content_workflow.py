"""LangGraph 版内容生成工作流。

这个文件把原来手写的 if/while 工作流，改成 LangGraph 的“节点 + 条件边”。

职责边界：
- Workflow 负责调度步骤。
- Agent 负责调用大模型完成智能判断或生成。
- MCP Client 负责调用 MCP 工具读取素材。
- Exporter 负责把审核通过的结果写到本地。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from src.agents.copywriting_agent import CopywritingAgent
from src.agents.material_agent import MaterialAgent
from src.agents.review_agent import ReviewAgent
from src.exporters.markdown_exporter import MarkdownExporter
from src.mcp_clients.material_client import MaterialMcpClient
from src.models.artifact import Artifact
from src.models.draft import Draft
from src.models.material import Material
from src.models.review import ReviewResult
from src.models.state import WorkflowState


class ContentGraphState(TypedDict, total=False):
    """LangGraph 内部使用的状态字典。

    LangGraph 更习惯每个节点返回 dict，所以这里不用 dataclass。
    运行结束后，再转换回项目已有的 WorkflowState。
    """

    materials: list[Material]
    selected_material: Optional[Material]
    drafts: list[Draft]
    review_result: Optional[ReviewResult]
    artifacts: list[Artifact]
    rewrite_count: int
    error_message: Optional[str]


class LangGraphContentWorkflow:
    """公众号 + 视频号内容生成的 LangGraph 工作流。"""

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
        self.graph = self._build_graph()

    def run(self) -> WorkflowState:
        """运行一次 LangGraph 工作流，并返回统一的 WorkflowState。"""
        initial_state: ContentGraphState = {
            "materials": [],
            "selected_material": None,
            "drafts": [],
            "review_result": None,
            "artifacts": [],
            "rewrite_count": 0,
            "error_message": None,
        }

        try:
            result = self.graph.invoke(
                initial_state,
                config={"recursion_limit": self.max_rewrite_times * 3 + 10},
            )
            return self._to_workflow_state(result)
        except (RuntimeError, ValueError) as error:
            state = WorkflowState()
            state.error_message = str(error)
            return state

    def _build_graph(self):
        """构建 LangGraph 状态图。"""
        graph = StateGraph(ContentGraphState)

        graph.add_node("read_materials", self._read_materials_node)
        graph.add_node("select_material", self._select_material_node)
        graph.add_node("write_drafts", self._write_drafts_node)
        graph.add_node("review", self._review_node)
        graph.add_node("rewrite_drafts", self._rewrite_drafts_node)
        graph.add_node("export", self._export_node)
        graph.add_node("mark_rewrite_failed", self._mark_rewrite_failed_node)
        graph.add_node("mark_stopped", self._mark_stopped_node)

        graph.add_edge(START, "read_materials")
        graph.add_conditional_edges(
            "read_materials",
            self._route_after_read_materials,
            {
                "select_material": "select_material",
                "end": END,
            },
        )
        graph.add_edge("select_material", "write_drafts")
        graph.add_edge("write_drafts", "review")
        graph.add_conditional_edges(
            "review",
            self._route_after_review,
            {
                "rewrite_drafts": "rewrite_drafts",
                "export": "export",
                "mark_rewrite_failed": "mark_rewrite_failed",
                "mark_stopped": "mark_stopped",
                "end": END,
            },
        )
        graph.add_edge("rewrite_drafts", "review")
        graph.add_edge("export", END)
        graph.add_edge("mark_rewrite_failed", END)
        graph.add_edge("mark_stopped", END)

        return graph.compile()

    def _read_materials_node(self, state: ContentGraphState) -> dict[str, Any]:
        """节点 1：通过 MCP 工具读取素材。"""
        materials = self._load_materials_from_mcp()
        if not materials:
            return {"materials": [], "error_message": "没有读取到可用素材。"}
        return {"materials": materials}

    def _select_material_node(self, state: ContentGraphState) -> dict[str, Any]:
        """节点 2：让 MaterialAgent 选择当天素材。"""
        materials = state.get("materials", [])
        selected_material = self.material_agent.select(materials)
        return {"selected_material": selected_material}

    def _write_drafts_node(self, state: ContentGraphState) -> dict[str, Any]:
        """节点 3：让 CopywritingAgent 生成公众号和视频号草稿。"""
        selected_material = state.get("selected_material")
        if not selected_material:
            raise ValueError("没有选中素材，不能生成文案。")
        return {"drafts": self.copywriting_agent.write(selected_material)}

    def _review_node(self, state: ContentGraphState) -> dict[str, Any]:
        """节点 4：让 ReviewAgent 审核草稿。"""
        selected_material = state.get("selected_material")
        drafts = state.get("drafts", [])
        if not selected_material:
            raise ValueError("没有选中素材，不能审核。")
        if not drafts:
            raise ValueError("没有生成草稿，不能审核。")
        return {"review_result": self.review_agent.review(selected_material, drafts)}

    def _rewrite_drafts_node(self, state: ContentGraphState) -> dict[str, Any]:
        """节点 5：审核失败时，根据审核意见改写草稿。"""
        selected_material = state.get("selected_material")
        drafts = state.get("drafts", [])
        review_result = state.get("review_result")
        if not selected_material:
            raise ValueError("没有选中素材，不能改写。")
        if not review_result:
            raise ValueError("没有审核结果，不能改写。")

        return {
            "drafts": self.copywriting_agent.rewrite(selected_material, drafts, review_result),
            "rewrite_count": state.get("rewrite_count", 0) + 1,
        }

    def _export_node(self, state: ContentGraphState) -> dict[str, Any]:
        """节点 6：审核通过后导出 Markdown。"""
        if not self.markdown_exporter:
            return {}
        workflow_state = self._to_workflow_state(state)
        return {"artifacts": self.markdown_exporter.export(workflow_state)}

    def _mark_rewrite_failed_node(self, state: ContentGraphState) -> dict[str, Any]:
        """节点：达到最大改写次数后结束流程。"""
        return {"error_message": "审核未通过，且已达到最大改写次数。"}

    def _mark_stopped_node(self, state: ContentGraphState) -> dict[str, Any]:
        """节点：审核结果要求停止时结束流程。"""
        return {"error_message": "审核结果要求停止流程。"}

    def _route_after_read_materials(self, state: ContentGraphState) -> str:
        """读取素材后决定下一步。"""
        if state.get("error_message"):
            return "end"
        if not state.get("materials"):
            return "end"
        return "select_material"

    def _route_after_review(self, state: ContentGraphState) -> str:
        """审核后根据状态决定导出、改写、停止或结束。"""
        review_result = state.get("review_result")
        if not review_result:
            return "end"

        if review_result.status == "failed" and review_result.next_step == "rewrite":
            if state.get("rewrite_count", 0) < self.max_rewrite_times:
                return "rewrite_drafts"
            return "mark_rewrite_failed"

        if review_result.status == "failed" and review_result.next_step == "stop":
            return "mark_stopped"

        if review_result.status == "passed" and review_result.next_step == "export":
            if self.markdown_exporter:
                return "export"
            return "end"

        return "end"

    def _load_materials_from_mcp(self) -> list[Material]:
        """通过 MCP Client 获取素材，并转换成 Material 对象。"""
        material_items = self.material_client.get_local_materials()
        return [self._to_material(item) for item in material_items]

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

    def _to_workflow_state(self, state: ContentGraphState) -> WorkflowState:
        """把 LangGraph 的 dict 状态转换成项目统一的 WorkflowState。"""
        return WorkflowState(
            materials=state.get("materials", []),
            selected_material=state.get("selected_material"),
            drafts=state.get("drafts", []),
            review_result=state.get("review_result"),
            artifacts=state.get("artifacts", []),
            rewrite_count=state.get("rewrite_count", 0),
            error_message=state.get("error_message"),
        )
