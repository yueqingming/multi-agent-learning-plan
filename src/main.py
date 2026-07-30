"""项目正式入口。

运行方式：
- python src\main.py check-config
- python src\main.py run
"""

from __future__ import annotations

import sys
from pathlib import Path


# 让你可以直接用 `python src\main.py` 运行。
project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.agents.copywriting_agent import CopywritingAgent
from src.agents.material_agent import MaterialAgent
from src.agents.review_agent import ReviewAgent
from src.config.settings import Settings
from src.exporters.markdown_exporter import MarkdownExporter
from src.llm.deepseek import DeepSeekClient
from src.mcp_clients.material_client import MaterialMcpClient
from src.workflows.langgraph_content_workflow import LangGraphContentWorkflow

def run(settings: Settings) -> None:
    """运行完整内容工作流。"""
    try:
        llm_client = DeepSeekClient(settings)
    except RuntimeError as error:
        print(f"运行失败：{error}")
        return

    workflow = LangGraphContentWorkflow(
        material_client=MaterialMcpClient(settings.project_root),
        material_agent=MaterialAgent(llm_client),
        copywriting_agent=CopywritingAgent(llm_client),
        review_agent=ReviewAgent(llm_client),
        markdown_exporter=MarkdownExporter(settings.output_dir),
        max_rewrite_times=settings.max_rewrite_times,
    )
    state = workflow.run()

    if state.error_message:
        print(f"工作流失败：{state.error_message}")
        return

    print(f"候选素材数量：{len(state.materials)}")
    print(f"选中素材：{state.selected_material.id if state.selected_material else '无'}")
    print(f"生成草稿数量：{len(state.drafts)}")
    print(f"改写次数：{state.rewrite_count}")

    if state.review_result:
        print(f"审核状态：{state.review_result.status}")
        print(f"下一步：{state.review_result.next_step}")

    if state.artifacts:
        print("已导出：")
        for artifact in state.artifacts:
            print(f"- {artifact.path}")
    else:
        print("没有导出文件。")


def main() -> None:
    """根据命令运行配置检查或完整流程。"""
    settings = Settings(project_root)
    command = sys.argv[1] if len(sys.argv) > 1 else "run"

    if command == "check-config":
        check_config(settings)
        return
    if command == "run":
        run(settings)
        return

    print("未知命令。可用命令：check-config / run")


if __name__ == "__main__":
    main()


