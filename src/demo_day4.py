"""Day 4 演示：通过 MCP 读取素材，并使用 MaterialAgent 选择当天素材。"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any


# 让你可以直接用 `python src\demo_day4.py` 运行。
project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.agents.material_agent import MaterialAgent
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
    """通过 MCP 读取素材，并调用 MaterialAgent 选择一篇。"""
    materials = [to_material(item) for item in MaterialMcpClient(project_root).get_local_materials()]

    print(f"候选素材数量：{len(materials)}")
    if not materials:
        print("没有素材，请先把 .md 或 .txt 文件放进 knowledge_base/pending。")
        return

    try:
        llm_client = DeepSeekClient(Settings(project_root))
        selected = MaterialAgent(llm_client).select(materials)
    except RuntimeError as error:
        print(f"运行失败：{error}")
        return
    except ValueError as error:
        print(f"选择失败：{error}")
        return

    print(f"选中素材：{selected.id}")
    print(f"标题：{selected.title}")
    print(f"字数：{selected.word_count}")
    print(f"预览：{selected.preview(120)}")


if __name__ == "__main__":
    main()
