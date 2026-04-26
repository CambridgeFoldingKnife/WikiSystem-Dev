"""
文件服务
处理文件上传、解析、删除等操作
"""

from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple, Optional
from config import Config
from dao.file_dao import FileDAO
from utils import sanitize_filename, estimate_tokens


class FileService:
    """文件服务类"""

    @staticmethod
    def save_uploaded_file(file, filename: str) -> Path:
        """保存上传的文件"""
        # 生成安全的文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = f"{Path(filename).stem}_{timestamp}{Path(filename).suffix}"
        file_path = Config.RAW_DIR / safe_name

        # 保存文件
        file.save(str(file_path))
        return file_path

    @staticmethod
    def extract_text(file_path: Path) -> str:
        """根据文件类型提取文本"""
        file_ext = file_path.suffix.lower()

        if file_ext == ".pdf":
            return FileService._extract_text_from_pdf(file_path)
        elif file_ext == ".docx":
            return FileService._extract_text_from_docx(file_path)
        elif file_ext in [".md", ".txt"]:
            return FileService._extract_text_from_md(file_path)
        else:
            raise Exception(f"不支持的文件格式: {file_ext}")

    @staticmethod
    def _extract_text_from_pdf(file_path: Path) -> str:
        """从 PDF 文件提取文本内容"""
        try:
            from PyPDF2 import PdfReader
            reader = PdfReader(str(file_path))
            text = ""
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            return text.strip()
        except Exception as e:
            raise Exception(f"PDF 解析失败: {str(e)}")

    @staticmethod
    def _extract_text_from_docx(file_path: Path) -> str:
        """从 DOCX 文件提取文本内容"""
        try:
            from docx import Document
            doc = Document(str(file_path))
            text = ""
            for para in doc.paragraphs:
                text += para.text + "\n"
            return text.strip()
        except Exception as e:
            raise Exception(f"DOCX 解析失败: {str(e)}")

    @staticmethod
    def _extract_text_from_md(file_path: Path) -> str:
        """从 Markdown 文件读取文本内容"""
        try:
            return FileDAO.read_text(file_path)
        except Exception as e:
            raise Exception(f"MD 读取失败: {str(e)}")

    @staticmethod
    def validate_file_extension(filename: str) -> Tuple[bool, str]:
        """验证文件扩展名是否支持"""
        file_ext = Path(filename).suffix.lower()
        if file_ext not in Config.ALLOWED_EXTENSIONS:
            return False, f"不支持的文件格式,仅支持: {', '.join(Config.ALLOWED_EXTENSIONS)}"
        return True, ""

    @staticmethod
    def get_text_analysis(text_content: str) -> Dict[str, Any]:
        """分析文本内容"""
        text_length = len(text_content)
        estimated_tokens = estimate_tokens(text_content)

        warning_msg = ""
        if estimated_tokens > 100000:
            warning_msg = f"警告: 文档过长(约{estimated_tokens} tokens)，将使用128k模型并可能截断处理"
        elif estimated_tokens > 6000:
            warning_msg = f"提示: 文档较长(约{estimated_tokens} tokens)，将使用更大的模型处理"

        return {
            "text_length": text_length,
            "estimated_tokens": estimated_tokens,
            "text_preview": text_content[:500],
            "warning": warning_msg
        }

    @staticmethod
    def get_all_files() -> Dict[str, list]:
        """获取所有目录的文件列表"""
        supported_exts = {".md", ".txt", ".pdf", ".docx", ".doc"}

        return {
            "raw": FileDAO.list_files(Config.RAW_DIR, supported_exts),
            "wiki": FileDAO.list_files(Config.WIKI_DIR, supported_exts),
            "output": FileDAO.list_files(Config.OUTPUT_DIR, supported_exts)
        }

    @staticmethod
    def get_file_content(directory: str, filename: str) -> Dict[str, Any]:
        """获取指定文件的内容"""
        file_path = FileDAO.get_file_path(directory, filename)
        if not file_path:
            raise Exception(f"无效的目录: {directory}")

        # 如果文件不存在且是wiki目录，尝试自动加.md后缀
        if not file_path.exists() and directory == 'wiki' and not filename.endswith('.md'):
            file_path = file_path.parent / f"{file_path.stem}.md"

        if not file_path.exists():
            raise Exception(f"文件不存在: {filename}")

        # 根据文件类型读取内容
        file_ext = file_path.suffix.lower()

        if file_ext == '.md' or file_ext == '.txt':
            content = FileDAO.read_text(file_path)
        elif file_ext == '.pdf':
            try:
                content = FileService._extract_text_from_pdf(file_path)
            except Exception as e:
                content = f"[PDF文件，内容提取失败: {str(e)}]"
        elif file_ext == '.docx':
            try:
                content = FileService._extract_text_from_docx(file_path)
            except Exception as e:
                content = f"[DOCX文件，内容提取失败: {str(e)}]"
        else:
            content = f"[不支持的文件格式: {file_ext}]"

        return {
            "filename": file_path.name,
            "content": content,
            "type": file_ext
        }

    @staticmethod
    def delete_file(directory: str, filename: str) -> bool:
        """删除指定目录的文件"""
        file_path = FileDAO.get_file_path(directory, filename)
        if not file_path:
            return False

        # 安全检查: 确保文件路径在目标目录内
        dir_mapping = {
            'raw': Config.RAW_DIR,
            'wiki': Config.WIKI_DIR,
            'output': Config.OUTPUT_DIR
        }
        target_dir = dir_mapping.get(directory)

        try:
            file_path.resolve().relative_to(target_dir.resolve())
        except ValueError:
            raise Exception("非法文件路径")

        return FileDAO.delete_file(file_path)
