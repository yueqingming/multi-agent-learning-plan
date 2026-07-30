"""本地文本素材读取器。"""

from __future__ import annotations

from pathlib import Path

from src.models.material import Material


class TextReader:
    """读取本地 `.txt` 和 `.md` 文件，并转换成 Material。

    注意：TextReader 不是 Agent。
    它不调用大模型，不判断素材好坏，只负责把文件变成系统内部对象。
    """

    def __init__(self, pending_dir: Path) -> None:
        """传入待处理素材目录。"""
        self.pending_dir = Path(pending_dir)
        self.supported_suffixes = {".txt", ".md"}

    def read_all(self) -> list[Material]:
        """读取 pending 目录下所有可用文本素材。"""
        if not self.pending_dir.exists():
            return []

        materials: list[Material] = []
        for file_path in sorted(self.pending_dir.iterdir(), key=lambda path: path.name):
            if not self._is_supported_file(file_path):
                continue

            content = file_path.read_text(encoding="utf-8-sig").strip()
            if not content:
                continue

            materials.append(self._to_material(file_path, content))

        return materials

    def _is_supported_file(self, file_path: Path) -> bool:
        """判断文件是否是当前支持的文本素材。"""
        return file_path.is_file() and file_path.suffix.lower() in self.supported_suffixes

    def _to_material(self, file_path: Path, content: str) -> Material:
        """把单个文件内容转换成 Material 对象。"""
        return Material(
            id=file_path.stem,
            type="text",
            title=self._extract_title(file_path, content),
            content=content,
            source_path=file_path,
        )

    def _extract_title(self, file_path: Path, content: str) -> str:
        """提取素材标题。

        如果第一行是 Markdown 标题，例如 `# 标题`，就使用这一行。
        否则使用文件名作为标题。
        """
        first_line = content.splitlines()[0].strip()
        if first_line.startswith("#"):
            title = first_line.lstrip("#").strip()
            if title:
                return title
        return file_path.stem
