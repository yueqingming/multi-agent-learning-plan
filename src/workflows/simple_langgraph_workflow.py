"""学习版 LangGraph 内容工作流。

这个文件故意写得短一点，方便你看懂 LangGraph 的核心：
1. 节点 node：每一步做什么。
2. 边 edge：固定下一步去哪。
3. 条件边 conditional edge：根据状态决定下一步去哪。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

# 让你可以直接运行这个文件。
project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project_root))

from src.agents.copywriting_agent import CopywritingAgent
from src.agents.material_agent import MaterialAgent
from src.agents.review_agent import ReviewAgent
from src.config.settings import Settings
from src.exporters.markdown_exporter import MarkdownExporter
from src.llm.deepseek import DeepSeekClient
from src.mcp_clients.material_client import MaterialMcpClient
from src.models.material import Material
from src.models.state import WorkflowState


class State(TypedDict, total=False):
    """LangGraph 共享状态。节点之间都读写这个字典。"""

    materials: list[Material]
    selected_material: Material
    drafts: list
    review_result: Any
    artifacts: list
    rewrite_count: int
    error_message: str


settings: Settings
material_client: MaterialMcpClient
material_agent: MaterialAgent
copywriting_agent: CopywritingAgent
review_agent: ReviewAgent
exporter: MarkdownExporter


def to_material(item: dict[str, Any]) -> Material:
    """把 MCP 返回的字典转成项目里的 Material 对象。"""
    return Material(
        id=str(item.get("id", "")),
        type="text",
        title=str(item.get("title", "")),
        content=str(item.get("content", "")),
        source_path=Path("mcp://local-materials") / str(item.get("file_name", "")),
        metadata={"source": "mcp", "raw": item},
    )


def read_materials_node(state: State) -> State:
    """节点 1：通过 MCP 读取素材。"""
    materials = [to_material(item) for item in material_client.get_local_materials()]
    if not materials:
        return {"error_message": "没有读取到素材。"}
    return {"materials": materials, "rewrite_count": 0}


def select_material_node(state: State) -> State:
    """节点 2：让素材 Agent 选择一篇素材。"""
    return {"selected_material": material_agent.select(state["materials"])}


def write_drafts_node(state: State) -> State:
    """节点 3：让文案 Agent 生成公众号和视频号草稿。"""
    return {"drafts": copywriting_agent.write(state["selected_material"])}


def review_node(state: State) -> State:
    """节点 4：让审核 Agent 判断是否通过。"""
    return {"review_result": review_agent.review(state["selected_material"], state["drafts"])}


def rewrite_node(state: State) -> State:
    """节点 5：审核不通过时，根据审核意见改写。"""
    return {
        "drafts": copywriting_agent.rewrite(
            state["selected_material"],
            state["drafts"],
            state["review_result"],
        ),
        "rewrite_count": state.get("rewrite_count", 0) + 1,
    }


def export_node(state: State) -> State:
    """节点 6：审核通过后导出 Markdown。"""
    workflow_state = WorkflowState(
        materials=state.get("materials", []),
        selected_material=state.get("selected_material"),
        drafts=state.get("drafts", []),
        review_result=state.get("review_result"),
        rewrite_count=state.get("rewrite_count", 0),
    )
    return {"artifacts": exporter.export(workflow_state)}


def route_after_read(state: State) -> str:
    """读取素材后：有错误就结束，否则去选择素材。"""
    if state.get("error_message"):
        return "end"
    return "select"


def route_after_review(state: State) -> str:
    """审核后：通过就导出，不通过就改写，超过次数就结束。"""
    review_result = state["review_result"]

    if review_result.next_step == "export":
        return "export"

    if review_result.next_step == "rewrite" and state.get("rewrite_count", 0) < settings.max_rewrite_times:
        return "rewrite"

    return "end"


def build_graph():
    """创建 LangGraph 状态图。"""
    graph = StateGraph(State)

    graph.add_node("read", read_materials_node)
    graph.add_node("select", select_material_node)
    graph.add_node("write", write_drafts_node)
    graph.add_node("review", review_node)
    graph.add_node("rewrite", rewrite_node)
    graph.add_node("export", export_node)

    graph.add_edge(START, "read")
    graph.add_conditional_edges("read", route_after_read, {"select": "select", "end": END})
    graph.add_edge("select", "write")
    graph.add_edge("write", "review")
    graph.add_conditional_edges("review", route_after_review, {"export": "export", "rewrite": "rewrite", "end": END})
    graph.add_edge("rewrite", "review")
    graph.add_edge("export", END)

    return graph.compile()


def main() -> None:
    """运行学习版 LangGraph 工作流。"""
    global settings, material_client, material_agent, copywriting_agent, review_agent, exporter

    settings = Settings(project_root)
    try:
        llm_client = DeepSeekClient(settings)
    except RuntimeError as error:
        print(f"运行失败：{error}")
        return

    material_client = MaterialMcpClient(settings.project_root)
    material_agent = MaterialAgent(llm_client)
    copywriting_agent = CopywritingAgent(llm_client)
    review_agent = ReviewAgent(llm_client)
    exporter = MarkdownExporter(settings.output_dir)

    app = build_graph()
    result = app.invoke({})

    if result.get("error_message"):
        print(f"工作流失败：{result['error_message']}")
        return

    print(f"候选素材数量：{len(result.get('materials', []))}")
    print(f"选中素材：{result['selected_material'].id}")
    print(f"生成草稿数量：{len(result.get('drafts', []))}")
    print(f"改写次数：{result.get('rewrite_count', 0)}")

    review_result = result.get("review_result")
    if review_result:
        print(f"审核状态：{review_result.status}")
        print(f"下一步：{review_result.next_step}")

    if result.get("artifacts"):
        print("已导出：")
        for artifact in result["artifacts"]:
            print(f"- {artifact.path}")


if __name__ == "__main__":
    main()

