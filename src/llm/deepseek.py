"""DeepSeek 最小调用客户端。

这个文件不是 Agent。
它只负责把消息发给 DeepSeek API，并把模型回复取回来。
"""


import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.config.settings import Settings


class DeepSeekClient:
    """DeepSeek API 的最小封装。"""

    def __init__(self, settings: Settings) -> None:
        """创建客户端时传入配置对象。"""
        self.settings = settings
        self.api_key = settings.get_deepseek_api_key()
        self.chat_url = f"{settings.deepseek_base_url.rstrip('/')}/chat/completions"

    def chat(self, user_message: str) -> str:
        """发送一条用户消息，并返回模型文本回复。"""
        payload = {
            "model": self.settings.deepseek_model,
            "messages": [
                {"role": "user", "content": user_message},
            ],
        }
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(
            self.chat_url,
            data=data,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=60) as response:
                response_data = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            detail = error.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"DeepSeek API 请求失败：HTTP {error.code} {detail}") from error
        except URLError as error:
            raise RuntimeError(f"DeepSeek API 网络连接失败：{error.reason}") from error

        return self._extract_message(response_data)

    def _extract_message(self, response_data: dict[str, Any]) -> str:
        """从 DeepSeek 返回结果中取出正文。"""
        try:
            return str(response_data["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as error:
            raise RuntimeError(f"DeepSeek API 返回格式异常：{response_data}") from error
