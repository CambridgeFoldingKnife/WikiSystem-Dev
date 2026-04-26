"""
任务模型
定义异步编译任务的数据结构
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Task:
    """编译任务数据类"""

    id: str
    status: TaskStatus = TaskStatus.PENDING
    progress: int = 0
    current_step: str = "等待开始..."
    text_content: str = ""
    source_file: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

    def to_dict(self, include_content: bool = False) -> Dict[str, Any]:
        """转换为字典"""
        result = {
            "id": self.id,
            "status": self.status.value,
            "progress": self.progress,
            "current_step": self.current_step,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "result": self.result,
            "error": self.error
        }
        if include_content:
            result["text_content"] = self.text_content
            result["source_file"] = self.source_file
        return result

    def update(self, **kwargs):
        """更新任务状态"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                if key == "status" and isinstance(value, str):
                    value = TaskStatus(value)
                setattr(self, key, value)
        self.updated_at = datetime.now().isoformat()
