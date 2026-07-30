"""Day 7 演示：通过 MCP 读取素材，并运行 LangGraph 内容工作流。"""

from __future__ import annotations

import sys
from pathlib import Path


# 让你可以直接用 `python src\demo_day7.py` 运行。
project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.agents.copywriting_agent import CopywritingAgent
from src.agents.material_agent import MaterialAgent
from src.agents.review_agent import ReviewAgent
from src.config.settings import Settings
from src.llm.deepseek import DeepSeekClient
from src.mcp_clients.material_client import MaterialMcpClient
from src.workflows.langgraph_content_workflow import LangGraphContentWorkflow


def main() -> None:
    """创建 MCP Client、Agent 和工作流，然后运行一次。"""
    settings = Settings(project_root)

    try:
        llm_client = DeepSeekClient(settings)
    except RuntimeError as error:
        print(f"运行失败：{error}")
        return

    workflow = LangGraphContentWorkflow(
        material_client=MaterialMcpClient(project_root),
        material_agent=MaterialAgent(llm_client),
        copywriting_agent=CopywritingAgent(llm_client),
        review_agent=ReviewAgent(llm_client),
    )
    state = workflow.run()

    if state.error_message:
        print(f"工作流失败：{state.error_message}")
        return

    print(f"候选素材数量：{len(state.materials)}")
    print(f"选中素材：{state.selected_material.id if state.selected_material else '无'}")
    print(f"生成草稿数量：{len(state.drafts)}")

    if state.review_result:
        print(f"审核状态：{state.review_result.status}")
        print(f"下一步：{state.review_result.next_step}")

        if state.review_result.issues:
            print("问题：")
            for issue in state.review_result.issues:
                print(f"- {issue}")
        else:
            print("问题：无")

        if state.review_result.suggestions:
            print("建议：")
            for suggestion in state.review_result.suggestions:
                print(f"- {suggestion}")
        else:
            print("建议：无")


if __name__ == "__main__":
    main()

