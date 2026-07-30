# -*- coding: utf-8 -*-
"""最小版本地素材库 MCP。"""

from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP


# 创建 MCP 服务。后面的 @mcp.tool() 都是在给这个服务注册工具。
mcp = FastMCP("Local Material MCP")

# 当前文件是 src/mcp_servers/material_server.py
# parents[2] 是项目根目录 multi-agent-learning-plan
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# 本地素材库目录
MATERIAL_DIR = PROJECT_ROOT / "knowledge_base" / "pending"


def _guess_title(content: str, file_path: Path) -> str:
    """从素材内容里简单提取标题。"""
    for line in content.splitlines():
        line = line.strip()

        if not line:
            continue

        if line.startswith("#"):
            return line.lstrip("#").strip()

        return line[:50]

    return file_path.stem


@mcp.tool()
def get_local_materials() -> list[dict]:
    """读取本地素材库中的所有文本素材。"""
    materials: list[dict] = []

    if not MATERIAL_DIR.exists():
        return materials

    for file_path in MATERIAL_DIR.glob("*"):
        if not file_path.is_file():
            continue

        if file_path.suffix.lower() not in {".md", ".txt"}:
            continue

        content = file_path.read_text(encoding="utf-8")
        materials.append(
            {
                "id": file_path.stem,
                "title": _guess_title(content, file_path),
                "file_name": file_path.name,
                "content": content,
                "word_count": len(content),
            }
        )

    return materials


if __name__ == "__main__":
    # stdio 是本地学习 MCP 最简单的启动方式。
    mcp.run()
