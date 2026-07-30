"""素材选择智能体。

Day 4 目标：从工作流传入的素材列表中，选择最适合今天发布的一篇。

注意：
- MaterialAgent 是 Agent，会调用大模型。
- MaterialAgent 不读取文件，素材读取由工作流通过 MCP Client 完成。
- MaterialAgent 不生成文案，生成文案是后续 CopywritingAgent 的职责。
"""

from __future__ import annotations

import json
from typing import Any

from src.llm.deepseek import DeepSeekClient
from src.models.material import Material
from src.utils.json_parser import parse_json_object


class MaterialAgent:
    """负责选择当天素材的 Agent。"""

    def __init__(self, llm_client: DeepSeekClient) -> None:
        """创建 Agent 时绑定一个大模型客户端。"""
        self.llm_client = llm_client

    def select(self, materials: list[Material]) -> Material:
        """从多个素材中选择一篇最适合今天发布的素材。"""
        if not materials:
            raise ValueError("没有可选择的素材。")

        prompt = self._build_prompt(materials)
        response = self.llm_client.chat(prompt)
        selected_id = self._parse_selected_material_id(response)

        for material in materials:
            if material.id == selected_id:
                return material

        raise ValueError(f"模型返回的素材 id 不存在：{selected_id}")

    def _build_prompt(self, materials: list[Material]) -> str:
        """把素材列表整理成 JSON，并构造给大模型的提示词。"""
        payload = self._build_materials_payload(materials)
        payload_text = json.dumps(payload, ensure_ascii=False, indent=2)

        return f"""
你是一个素材选择智能体。

你的任务：
从下面的候选素材中，选择最适合今天生成公众号文案和视频号文案的一篇。

选择标准：
1. 信息完整，时间、事件、主体尽量清楚。
2. 适合写成公众号长文。
3. 也适合改写成视频号短文。
4. 不要选择信息太碎、太短、太模糊的素材。

候选素材 JSON：
{payload_text}

请只返回 JSON，不要返回多余解释：
{{
  "selected_material_id": "这里填写被选中素材的 id",
  "reason": "这里填写选择理由"
}}
""".strip()

    def _build_materials_payload(self, materials: list[Material]) -> list[dict[str, Any]]:
        """把 Material 对象转换成适合发给大模型的 JSON 结构。"""
        payload: list[dict[str, Any]] = []

        for material in materials:
            payload.append(
                {
                    "id": material.id,
                    "type": material.type,
                    "title": material.title,
                    "word_count": material.word_count,
                    # 只给模型看正文预览，避免一次传太长。
                    # 后面真正写文案时，再把完整素材交给文案 Agent。
                    "content_preview": material.preview(500),
                    "source_path": str(material.source_path),
                }
            )

        return payload

    def _parse_selected_material_id(self, response: str) -> str:
        """从模型返回的 JSON 中取出 selected_material_id。"""
        data = parse_json_object(response)

        selected_id = str(data.get("selected_material_id", "")).strip()
        if not selected_id:
            raise ValueError(f"模型返回结果缺少 selected_material_id：{response}")

        return selected_id

