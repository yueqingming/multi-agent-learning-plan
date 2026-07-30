"""模型 JSON 回复解析工具。"""

from __future__ import annotations

import json
import re
from typing import Any


def parse_json_object(response: str) -> dict[str, Any]:
    """把模型回复解析成 JSON 对象。

    大模型有时会返回纯 JSON、Markdown 代码块里的 JSON，
    或者在 JSON 前后带少量解释。这里做学习版兼容解析。
    """
    text = response.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    elif not text.startswith("{"):
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise ValueError(f"模型没有返回 JSON 对象：{response}")
        text = match.group(0)

    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"模型没有返回合法 JSON：{response}") from error

    if not isinstance(data, dict):
        raise ValueError(f"模型返回的 JSON 顶层必须是对象：{response}")

    return data
