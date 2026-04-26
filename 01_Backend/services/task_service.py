"""
任务服务
管理异步编译任务
"""

import threading
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from config import Config
from models import Task, TaskStatus


class TaskService:
    """任务服务类"""

    _tasks: Dict[str, Task] = {}
    _lock = threading.Lock()

    @staticmethod
    def create_task(text_content: str, source_file: str = "") -> Task:
        """创建新的编译任务"""
        task_id = str(uuid.uuid4())[:8]  # 使用短ID便于显示

        task = Task(
            id=task_id,
            text_content=text_content,
            source_file=source_file
        )

        with TaskService._lock:
            TaskService._tasks[task_id] = task

        print(f"[Task] 创建编译任务: {task_id}")
        return task

    @staticmethod
    def update_task(task_id: str, **kwargs) -> bool:
        """更新任务状态"""
        with TaskService._lock:
            task = TaskService._tasks.get(task_id)
            if not task:
                return False

            task.update(**kwargs)
            status = kwargs.get("status", task.status)
            progress = kwargs.get("progress", task.progress)
            current_step = kwargs.get("current_step", task.current_step)

            print(f"[Task] {task_id}: {status} ({progress}%) - {current_step}")
            return True

    @staticmethod
    def get_task(task_id: str) -> Optional[Task]:
        """获取任务"""
        with TaskService._lock:
            return TaskService._tasks.get(task_id)

    @staticmethod
    def get_active_tasks() -> List[Dict[str, Any]]:
        """获取所有活跃任务 (pending 或 processing)"""
        with TaskService._lock:
            active = []
            for task_id, task in TaskService._tasks.items():
                if task.status in [TaskStatus.PENDING, TaskStatus.PROCESSING]:
                    active.append({
                        "id": task.id,
                        "status": task.status.value,
                        "progress": task.progress,
                        "current_step": task.current_step,
                        "source_file": task.source_file,
                        "created_at": task.created_at
                    })
            return active

    @staticmethod
    def cleanup_old_tasks():
        """清理过期的已完成任务"""
        with TaskService._lock:
            now = datetime.now()
            to_remove = []

            for task_id, task in TaskService._tasks.items():
                if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED]:
                    updated = datetime.fromisoformat(task.updated_at)
                    age = (now - updated).total_seconds() / 3600
                    if age > Config.TASK_MAX_AGE_HOURS:
                        to_remove.append(task_id)

            for task_id in to_remove:
                del TaskService._tasks[task_id]
                print(f"[Task] 清理过期任务: {task_id}")

    @staticmethod
    def get_task_status_dict(task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态字典"""
        task = TaskService.get_task(task_id)
        if task:
            return task.to_dict()
        return None
