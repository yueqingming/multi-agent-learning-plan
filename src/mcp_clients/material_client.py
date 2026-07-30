# -*- coding: utf-8 -*-
"""本地素材库 MCP 客户端。

职责边界：
- 只负责连接 MCP Server。
- 只负责调用 MCP 工具。
- 不负责选择素材、不负责生成文案、不负责审核。
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class MaterialMcpClient:
    """本地素材库 MCP 客户端。"""

    def __init__(self, project_root: Path) -> None:
        """创建客户端时只记录项目目录和 MCP 服务文件位置。"""
        self.project_root = Path(project_root)
        self.server_file = self.project_root / "src" / "mcp_servers" / "material_server.py"

    def get_local_materials(self) -> list[dict[str, Any]]:
        """同步调用：读取 MCP 服务返回的本地素材。"""
        return asyncio.run(self._get_local_materials())

    async def _get_local_materials(self) -> list[dict[str, Any]]:
        """异步调用：真正连接 MCP Server 并调用工具。"""
        server_params = StdioServerParameters(
            # 使用当前 Python 解释器启动 MCP Server，避免环境不一致。
            command=sys.executable,
            args=[str(self.server_file)],
            cwd=str(self.project_root),
        )

        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool("get_local_materials", {})
                return self._parse_materials_result(result)

    def _parse_materials_result(self, result: Any) -> list[dict[str, Any]]:
        """从 MCP 工具返回结果里解析素材列表。"""
        structured = getattr(result, "structuredContent", None)
        if isinstance(structured, dict):
            materials = structured.get("result")
            if isinstance(materials, list):
                return materials

        # 兜底兼容：部分 SDK/工具返回会把 JSON 放进文本内容里。
        for item in getattr(result, "content", []):
            text = getattr(item, "text", "")
            if not text:
                continue

            data = json.loads(text)
            if isinstance(data, list):
                return data
            if isinstance(data, dict) and isinstance(data.get("result"), list):
                return data["result"]

        return []
