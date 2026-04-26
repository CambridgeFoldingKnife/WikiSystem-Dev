"""
文件模型
定义文件信息的数据结构
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Any


@dataclass
class FileInfo:
    """文件信息"""

    filename: str
    file_id: str = ""
    size: int = 0
    modified_time: str = ""
    content: str = ""
    file_type: str = ""

    def __post_init__(self):
        if not self.file_id:
            self.file_id = self.filename

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "filename": self.filename,
            "id": self.file_id,
            "size": self.size,
            "modified_time": self.modified_time,
            "content": self.content,
            "type": self.file_type
        }

    @classmethod
    def from_path(cls, file_path) -> "FileInfo":
        """从路径创建文件信息"""
        stat = file_path.stat()
        return cls(
            filename=file_path.name,
            file_id=file_path.stem,
            size=stat.st_size,
            modified_time=datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            file_type=file_path.suffix.lower()
        )
