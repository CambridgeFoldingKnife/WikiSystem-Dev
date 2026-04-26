"""
文件数据访问对象
处理文件的读写操作
"""

import json
from pathlib import Path
from typing import List, Optional, Dict, Any
from config import Config
from models import FileInfo
from utils import sanitize_filename


class FileDAO:
    """文件数据访问类"""

    @staticmethod
    def list_files(directory: Path, extensions: Optional[set] = None) -> List[str]:
        """列出目录下所有文件，可选按扩展名过滤"""
        if not directory.exists():
            return []

        files = []
        for file_path in directory.iterdir():
            if file_path.is_file():
                if extensions is None or file_path.suffix.lower() in extensions:
                    files.append(file_path.name)
        return sorted(files)

    @staticmethod
    def list_files_with_info(directory: Path, extensions: Optional[set] = None) -> List[FileInfo]:
        """列出目录下所有文件的详细信息"""
        if not directory.exists():
            return []

        files = []
        for file_path in directory.iterdir():
            if file_path.is_file():
                if extensions is None or file_path.suffix.lower() in extensions:
                    files.append(FileInfo.from_path(file_path))

        files.sort(key=lambda x: x.modified_time, reverse=True)
        return files

    @staticmethod
    def read_text(file_path: Path) -> str:
        """读取文本文件内容"""
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def write_text(file_path: Path, content: str):
        """写入文本文件"""
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

    @staticmethod
    def delete_file(file_path: Path) -> bool:
        """删除文件"""
        if file_path.exists():
            file_path.unlink()
            return True
        return False

    @staticmethod
    def exists(file_path: Path) -> bool:
        """检查文件是否存在"""
        return file_path.exists()

    @staticmethod
    def get_file_path(directory: str, filename: str) -> Optional[Path]:
        """根据目录类型和文件名获取完整路径"""
        dir_mapping = {
            'raw': Config.RAW_DIR,
            'wiki': Config.WIKI_DIR,
            'output': Config.OUTPUT_DIR
        }

        target_dir = dir_mapping.get(directory)
        if not target_dir:
            return None

        filename = sanitize_filename(filename)
        return target_dir / filename

    @staticmethod
    def read_json(file_path: Path) -> Optional[Dict[str, Any]]:
        """读取 JSON 文件"""
        if not file_path.exists():
            return None

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    @staticmethod
    def write_json(file_path: Path, data: Dict[str, Any]):
        """写入 JSON 文件"""
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
