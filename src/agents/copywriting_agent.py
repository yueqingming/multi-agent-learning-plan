"""文案生成智能体。

Day 5 目标：把一篇选中的 Material，生成公众号和视频号两份 Draft。

注意：
- CopywritingAgent 是 Agent，会调用大模型。
- 它不读取文件，素材读取由工作流通过 MCP Client 完成。
- 它不选择素材，选择素材是 MaterialAgent 的职责。
- 它不审核文案，审核是后续 ReviewAgent 的职责。
"""

from __future__ import annotations

import json
from typing import Any

from src.llm.deepseek import DeepSeekClient
from src.models.draft import Draft
from src.models.material import Material
from src.models.review import ReviewResult
from src.utils.json_parser import parse_json_object


class CopywritingAgent:
    """负责生成平台文案草稿的 Agent。"""

    def __init__(self, llm_client: DeepSeekClient) -> None:
        """创建 Agent 时绑定一个大模型客户端。"""
        self.llm_client = llm_client

    def write(self, material: Material) -> list[Draft]:
        """接收一篇素材，返回公众号和视频号两份草稿。"""
        prompt = self._build_prompt(material)
        response = self._call_model(prompt)
        return self._parse_response(response)

    def rewrite(
        self,
        material: Material,
        drafts: list[Draft],
        review_result: ReviewResult,
    ) -> list[Draft]:
        """根据审核意见改写草稿。"""
        prompt = self._build_rewrite_prompt(material, drafts, review_result)
        response = self._call_model(prompt)
        return self._parse_response(response)

    def _build_prompt(self, material: Material) -> str:
        """把 Material 拼接成给大模型看的提示词。"""
        return f"""
你是一个文案生成智能体。

你的任务：
根据下面这篇素材，生成两份不同平台风格的文案草稿：
1. 公众号文案
2. 视频号文案

公众号文案要求：
- 更完整，更适合阅读。
- 可以有小标题。
- 语气稳定，不要标题党。
- 不要编造素材中没有的信息。

视频号文案要求：
- 更短，更口语。
- 开头直接一点。
- 适合复制到视频号发布框。
- 不要写镜头脚本，不要生成视频说明。

素材信息：
- 素材 id：{material.id}
- 素材类型：{material.type}
- 素材标题：{material.title}
- 素材正文：
{material.content}

请只返回 JSON，不要返回多余解释：
{{
  "drafts": [
    {{
      "platform": "official_account",
      "format": "text",
      "title": "公众号标题",
      "body": "公众号正文",
      "metadata": {{
        "summary": "公众号摘要"
      }}
    }},
    {{
      "platform": "channels",
      "format": "text",
      "title": "视频号标题",
      "body": "视频号正文",
      "metadata": {{
        "hook": "开头钩子",
        "hashtags": ["话题1", "话题2"]
      }}
    }}
  ]
}}
""".strip()

    def _build_rewrite_prompt(
        self,
        material: Material,
        drafts: list[Draft],
        review_result: ReviewResult,
    ) -> str:
        """把原草稿和审核意见拼接成改写提示词。"""
        drafts_text = json.dumps(
            [self._draft_to_payload(draft) for draft in drafts],
            ensure_ascii=False,
            indent=2,
        )
        issues_text = "\n".join(f"- {issue}" for issue in review_result.issues) or "无"
        suggestions_text = "\n".join(f"- {item}" for item in review_result.suggestions) or "无"

        return f"""
你是一个文案改写智能体。

你的任务：
根据审核意见，重新生成公众号和视频号两份文案草稿。

要求：
1. 保留原始素材事实，不要编造。
2. 修复审核问题。
3. 仍然返回公众号和视频号两份 Draft。

原始素材：
- 素材 id：{material.id}
- 素材标题：{material.title}
- 素材正文：
{material.content}

原草稿 JSON：
{drafts_text}

审核问题：
{issues_text}

修改建议：
{suggestions_text}

请只返回 JSON，不要返回多余解释：
{{
  "drafts": [
    {{
      "platform": "official_account",
      "format": "text",
      "title": "公众号标题",
      "body": "公众号正文",
      "metadata": {{
        "summary": "公众号摘要"
      }}
    }},
    {{
      "platform": "channels",
      "format": "text",
      "title": "视频号标题",
      "body": "视频号正文",
      "metadata": {{
        "hook": "开头钩子",
        "hashtags": ["话题1", "话题2"]
      }}
    }}
  ]
}}
""".strip()

    def _call_model(self, prompt: str) -> str:
        """调用大模型并返回原始文本回复。"""
        return self.llm_client.chat(prompt)

    def _parse_response(self, response: str) -> list[Draft]:
        """把模型返回的 JSON 字符串转换成 Draft 对象列表。"""
        data = self._load_json(response)
        raw_drafts = data.get("drafts")

        if not isinstance(raw_drafts, list):
            raise ValueError(f"模型返回结果缺少 drafts 列表：{response}")

        drafts: list[Draft] = []
        for item in raw_drafts:
            if not isinstance(item, dict):
                raise ValueError(f"drafts 中存在非对象数据：{item}")
            drafts.append(self._to_draft(item))

        if len(drafts) != 2:
            raise ValueError(f"模型应该返回 2 份草稿，实际返回 {len(drafts)} 份。")

        return drafts

    def _load_json(self, response: str) -> dict[str, Any]:
        """解析模型返回的 JSON。

        使用统一 JSON 解析工具，兼容 Markdown 代码块里的 JSON。
        """
        return parse_json_object(response)

    def _to_draft(self, item: dict[str, Any]) -> Draft:
        """把单个 JSON 对象转换成 Draft。"""
        metadata = item.get("metadata", {})
        if not isinstance(metadata, dict):
            metadata = {}

        return Draft(
            platform=item.get("platform"),
            format=item.get("format"),
            title=str(item.get("title", "")),
            body=str(item.get("body", "")),
            metadata=metadata,
        )

    def _draft_to_payload(self, draft: Draft) -> dict[str, Any]:
        """把 Draft 转成适合放进提示词的字典。"""
        return {
            "platform": draft.platform,
            "format": draft.format,
            "title": draft.title,
            "body": draft.body,
            "metadata": draft.metadata,
        }

