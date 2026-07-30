"""项目配置。

这个文件只保存普通配置。
真实 API Key 不写进代码仓库，优先从系统环境变量读取，也支持从本地 .env 文件读取。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional


class Settings:
    """项目配置对象。"""

    def __init__(self, project_root: Optional[Path] = None) -> None:
        self.project_root = Path(project_root) if project_root else Path(__file__).resolve().parents[2]
        self._load_env_file()

        self.deepseek_api_key_env = "DEEPSEEK_API_KEY"
        self.deepseek_base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        self.deepseek_model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

        self.pending_dir = self.project_root / "knowledge_base" / "pending"
        self.output_dir = self.project_root / "outputs"
        self.max_rewrite_times = int(os.getenv("MAX_REWRITE_TIMES", "2"))

    def _load_env_file(self) -> None:
        """读取项目根目录下的 .env 文件。

        这里用最小实现，不额外引入 python-dotenv。
        已经存在的系统环境变量优先级更高，不会被 .env 覆盖。
        """
        env_path = self.project_root / ".env"
        if not env_path.exists():
            return

        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")

            if key and key not in os.environ:
                os.environ[key] = value

    def get_deepseek_api_key(self) -> str:
        """从环境变量读取 DeepSeek API Key。"""
        api_key = os.getenv(self.deepseek_api_key_env)
        if not api_key:
            raise RuntimeError(
                f"没有找到环境变量 {self.deepseek_api_key_env}。"
                "请先复制 .env.example 为 .env，并填写你的 DeepSeek API Key。"
            )
        return api_key

    def has_deepseek_api_key(self) -> bool:
        """检查当前环境是否设置了 DeepSeek API Key。"""
        return bool(os.getenv(self.deepseek_api_key_env))
