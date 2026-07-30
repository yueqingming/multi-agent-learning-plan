"""审核智能体。

Day 6 目标：审核 CopywritingAgent 生成的草稿是否合格。

注意：
- ReviewAgent 是 Agent，会调用大模型。
- 它不读取素材，不选择素材，不生成文案。
- 它只负责给出审核结果和修改建议。
"""

from __future__ import annotations

import json
from typing import Any

from src.llm.deepseek import DeepSeekClient
from src.models.draft import Draft
from src.models.material import Material
from src.models.review import ReviewResult
from src.utils.json_parser import parse_json_object


class ReviewAgent:
    """负责审核草稿的 Agent。"""

    def __init__(self, llm_client: DeepSeekClient) -> None:
        """创建 Agent 时绑定一个大模型客户端。"""
        self.llm_client = llm_client

    def review(self, material: Material, drafts: list[Draft]) -> ReviewResult:
        """接收原始素材和草稿，返回审核结果。"""
        if not drafts:
            raise ValueError("没有可审核的草稿。")

        prompt = self._build_prompt(material, drafts)
        response = self._call_model(prompt)
        return self._parse_response(response)

    def _build_prompt(self, material: Material, drafts: list[Draft]) -> str:
        """把原始素材和草稿拼接成审核提示词。"""
        drafts_text = json.dumps(
            [self._draft_to_payload(draft) for draft in drafts],
            ensure_ascii=False,
            indent=2,
        )

        return f"""
你是一个内容审核智能体。

你的任务：
根据原始素材，审核生成的公众号文案和视频号文案是否合格。

审核标准：
1. 是否同时包含公众号草稿和视频号草稿。
2. 标题和正文是否为空。
3. 文案是否明显偏离原始素材。
4. 是否编造素材中没有的信息。
5. 是否有夸张、绝对化、误导性表达。
6. 公众号文案是否适合阅读。
7. 视频号文案是否更短、更口语、更直接。

原始素材：
- 素材 id：{material.id}
- 素材标题：{material.title}
- 素材正文：
{material.content}

待审核草稿 JSON：
{drafts_text}

请只返回 JSON，不要返回多余解释：
{{
  "status": "passed 或 failed",
  "issues": ["问题1", "问题2"],
  "suggestions": ["建议1", "建议2"],
  "next_step": "export 或 rewrite 或 stop"
}}
""".strip()

    def _call_model(self, prompt: str) -> str:
        """调用大模型并返回原始文本回复。"""
        return self.llm_client.chat(prompt)

    def _parse_response(self, response: str) -> ReviewResult:
        """把模型返回的 JSON 字符串转换成 ReviewResult。"""
        data = self._load_json(response)

        status = str(data.get("status", "")).strip()
        next_step = str(data.get("next_step", "")).strip()
        issues = self._to_string_list(data.get("issues", []))
        suggestions = self._to_string_list(data.get("suggestions", []))

        if status not in {"passed", "failed"}:
            raise ValueError(f"审核 status 只能是 passed 或 failed：{response}")
        if next_step not in {"export", "rewrite", "stop"}:
            raise ValueError(f"审核 next_step 只能是 export、rewrite 或 stop：{response}")

        return ReviewResult(
            status=status,
            issues=issues,
            suggestions=suggestions,
            next_step=next_step,
        )

    def _load_json(self, response: str) -> dict[str, Any]:
        """解析模型返回的 JSON。"""
        return parse_json_object(response)

    def _to_string_list(self, value: Any) -> list[str]:
        """把模型返回的列表安全转换成字符串列表。"""
        if not isinstance(value, list):
            return []
        return [str(item) for item in value if str(item).strip()]

    def _draft_to_payload(self, draft: Draft) -> dict[str, Any]:
        """把 Draft 转成适合放进提示词的字典。"""
        return {
            "platform": draft.platform,
            "format": draft.format,
            "title": draft.title,
            "body": draft.body,
            "metadata": draft.metadata,
        }
