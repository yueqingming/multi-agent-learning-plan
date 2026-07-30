"""Day 6 演示：通过 MCP 读取素材，并使用 ReviewAgent 审核生成草稿。"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any


# 让你可以直接用 `python src\demo_day6.py` 运行。
project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.agents.copywriting_agent import CopywritingAgent
from src.agents.material_agent import MaterialAgent
from src.agents.review_agent import ReviewAgent
from src.config.settings import Settings
from src.llm.deepseek import DeepSeekClient
from src.mcp_clients.material_client import MaterialMcpClient
from src.models.material import Material


def to_material(item: dict[str, Any]) -> Material:
    """把 MCP 返回的素材字典转换成 Material。"""
    return Material(
        id=str(item.get("id", "")),
        type="text",
        title=str(item.get("title", "")),
        content=str(item.get("content", "")),
        source_path=Path("mcp://local-materials") / str(item.get("file_name", "")),
        metadata={"source": "mcp", "raw": item},
    )


def main() -> None:
    """完整演示到审核为止，不做导出。"""
    materials = [to_material(item) for item in MaterialMcpClient(project_root).get_local_materials()]

    print(f"候选素材数量：{len(materials)}")
    if not materials:
        print("没有素材，请先把 .md 或 .txt 文件放进 knowledge_base/pending。")
        return

    try:
        llm_client = DeepSeekClient(Settings(project_root))
        selected_material = MaterialAgent(llm_client).select(materials)
        drafts = CopywritingAgent(llm_client).write(selected_material)
        review_result = ReviewAgent(llm_client).review(selected_material, drafts)
    except RuntimeError as error:
        print(f"运行失败：{error}")
        return
    except ValueError as error:
        print(f"处理失败：{error}")
        return

    print(f"选中素材：{selected_material.id}")
    print(f"生成草稿数量：{len(drafts)}")
    print(f"审核状态：{review_result.status}")
    print(f"下一步：{review_result.next_step}")

    if review_result.issues:
        print("问题：")
        for issue in review_result.issues:
            print(f"- {issue}")
    else:
        print("问题：无")

    if review_result.suggestions:
        print("建议：")
        for suggestion in review_result.suggestions:
            print(f"- {suggestion}")
    else:
        print("建议：无")


if __name__ == "__main__":
    main()
