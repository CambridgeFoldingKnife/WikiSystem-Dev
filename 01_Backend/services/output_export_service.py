"""
文件导出服务
支持将内容输出为 txt, md, pdf, docx 四种格式
"""

import io
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
from config import Config


class OutputExportService:
    """文件导出服务"""

    @staticmethod
    def export_content(
        content: str,
        filename: str,
        file_format: str = "md",
        title: str = ""
    ) -> Dict[str, Any]:
        """
        将内容导出为指定格式文件

        Args:
            content: 文件内容
            filename: 文件名（不含扩展名）
            file_format: 输出格式 (txt, md, pdf, docx)
            title: 文档标题

        Returns:
            {"filename": str, "filepath": str, "format": str, "size": int}
        """
        print(f"[Export] 开始导出: filename={filename}, format={file_format}")
        
        # 确保输出目录存在
        Config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        print(f"[Export] 输出目录: {Config.OUTPUT_DIR}, 存在={Config.OUTPUT_DIR.exists()}")
        
        # 清理文件名
        from utils import sanitize_filename
        safe_filename = sanitize_filename(filename)
        print(f"[Export] 清理后文件名: {safe_filename}")

        # 直接使用传入的文件名（async_content_service已添加时间戳，不再重复添加）
        output_name = safe_filename

        try:
            if file_format == "txt":
                filepath = OutputExportService._export_txt(content, output_name, title)
            elif file_format == "md":
                filepath = OutputExportService._export_md(content, output_name, title)
            elif file_format == "pdf":
                filepath = OutputExportService._export_pdf(content, output_name, title)
            elif file_format == "docx":
                filepath = OutputExportService._export_docx(content, output_name, title)
            else:
                raise Exception(f"不支持的格式: {file_format}")

            # 验证文件是否真正创建
            if not filepath.exists():
                raise Exception(f"文件创建失败: {filepath}")
            
            file_size = filepath.stat().st_size
            print(f"[Export] 导出成功: {filepath.name}, 大小={file_size} bytes")

            return {
                "filename": filepath.name,
                "filepath": str(filepath),
                "format": file_format,
                "size": file_size
            }
        except Exception as e:
            print(f"[Export] 导出失败: {e}")
            raise

    @staticmethod
    def _export_txt(content: str, filename: str, title: str = "") -> Path:
        """导出为TXT"""
        output_filename = f"{filename}.txt"
        filepath = Config.OUTPUT_DIR / output_filename

        txt_content = ""
        if title:
            txt_content += f"{title}\n{'=' * len(title)}\n\n"

        txt_content += f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        txt_content += "-" * 40 + "\n\n"
        # 清理Markdown标记
        import re
        clean_content = re.sub(r'#{1,6}\s+', '', content)
        clean_content = re.sub(r'\*\*([^*]+)\*\*', r'\1', clean_content)
        clean_content = re.sub(r'\*([^*]+)\*', r'\1', clean_content)
        clean_content = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', clean_content)
        clean_content = re.sub(r'```[\s\S]*?```', '', clean_content)
        clean_content = re.sub(r'`([^`]+)`', r'\1', clean_content)
        txt_content += clean_content

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(txt_content)

        return filepath

    @staticmethod
    def _export_md(content: str, filename: str, title: str = "") -> Path:
        """导出为Markdown"""
        output_filename = f"{filename}.md"
        filepath = Config.OUTPUT_DIR / output_filename

        md_content = f"""---
title: "{title}"
export_date: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
source: "AI智能问答"
---

# {title}

> 生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

---

{content}
"""
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(md_content)

        return filepath

    @staticmethod
    def _setup_gtk3_path():
        """设置 GTK3 本地依赖路径（支持开发和打包环境）"""
        import os
        import sys

        # 避免重复设置
        if os.environ.get('GTK3_PATH_SET'):
            return True

        # 获取项目根目录
        if getattr(sys, 'frozen', False):
            # PyInstaller 打包后的环境
            base_path = Path(sys._MEIPASS) if hasattr(sys, '_MEIPASS') else Path(sys.executable).parent
        else:
            # 开发环境：从当前文件向上找项目根目录
            current_file = Path(__file__).resolve()
            # 假设路径是: 01_Backend/services/output_export_service.py
            base_path = current_file.parent.parent.parent

        # 可能的 GTK3 路径列表
        possible_paths = [
            base_path / "dependencies" / "gtk3" / "bin",
            base_path / "gtk3" / "bin",
        ]

        for gtk3_bin in possible_paths:
            if gtk3_bin.exists():
                bin_path = str(gtk3_bin)
                # 添加到 PATH
                current_path = os.environ.get("PATH", "")
                if bin_path not in current_path:
                    os.environ["PATH"] = bin_path + os.pathsep + current_path

                # 设置 weasyprint 专用环境变量
                os.environ["WEASYPRINT_DLL_DIRECTORIES"] = bin_path
                os.environ["GTK3_PATH_SET"] = "1"

                print(f"[GTK3] 已加载本地依赖: {gtk3_bin}")
                return True

        print(f"[GTK3] 警告: 未找到本地 GTK3 依赖，尝试使用系统 GTK3")
        return False

    @staticmethod
    def _export_pdf(content: str, filename: str, title: str = "") -> Path:
        """导出为PDF（使用 weasyprint，支持完整 Markdown）"""

        # 先设置 GTK3 路径
        OutputExportService._setup_gtk3_path()

        try:
            import markdown
            from weasyprint import HTML
            from weasyprint.text.fonts import FontConfiguration
        except ImportError as e:
            raise Exception(f"PDF导出需要安装依赖: pip install weasyprint markdown Pygments ({e})")

        output_filename = f"{filename}.pdf"
        filepath = Config.OUTPUT_DIR / output_filename

        # Markdown 转 HTML（支持代码高亮、表格）
        md = markdown.Markdown(extensions=[
            'tables',           # 表格支持
            'fenced_code',      # 代码块
            'codehilite',       # 代码高亮
            'toc',              # 目录
            'nl2br',            # 换行符转 <br>
        ])

        html_body = md.convert(content)

        # 生成目录
        toc_html = ""
        if md.toc:
            toc_html = f'<div class="toc"><h2>目录</h2>{md.toc}</div>'

        # 构建完整 HTML
        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{title or "导出文档"}</title>
    <style>
        @page {{
            size: A4;
            margin: 2.5cm 2cm;
            @top-center {{
                content: "{title or '导出文档'}";
                font-size: 9pt;
                color: #666;
            }}
            @bottom-center {{
                content: "第 " counter(page) " 页 / 共 " counter(pages) " 页";
                font-size: 9pt;
                color: #666;
            }}
        }}

        body {{
            font-family: "Microsoft YaHei", "SimHei", "Noto Sans CJK SC", sans-serif;
            font-size: 11pt;
            line-height: 1.8;
            color: #333;
        }}

        /* 标题样式 */
        h1 {{
            font-size: 22pt;
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
            margin-top: 30px;
        }}

        h2 {{
            font-size: 16pt;
            color: #34495e;
            border-left: 4px solid #3498db;
            padding-left: 12px;
            margin-top: 25px;
        }}

        h3 {{
            font-size: 13pt;
            color: #555;
            margin-top: 20px;
        }}

        /* 代码块样式 */
        pre {{
            background: #f8f9fa;
            border: 1px solid #e9ecef;
            border-radius: 6px;
            padding: 15px;
            overflow-x: auto;
            font-family: "Consolas", "Monaco", "Courier New", monospace;
            font-size: 10pt;
            line-height: 1.5;
        }}

        code {{
            font-family: "Consolas", "Monaco", "Courier New", monospace;
            background: #f1f3f4;
            padding: 2px 6px;
            border-radius: 3px;
            font-size: 10pt;
        }}

        pre code {{
            background: none;
            padding: 0;
        }}

        /* 代码高亮 */
        .codehilite {{
            background: #f8f9fa;
            border-radius: 6px;
            padding: 15px;
        }}

        .codehilite .k {{ color: #0033b3; font-weight: bold; }}  /* 关键字 */
        .codehilite .s {{ color: #067d17; }}  /* 字符串 */
        .codehilite .c {{ color: #8c8c8c; font-style: italic; }}  /* 注释 */
        .codehilite .n {{ color: #871094; }}  /* 数字 */
        .codehilite .o {{ color: #0033b3; }}  /* 运算符 */
        .codehilite .p {{ color: #333; }}  /* 标点 */

        /* 表格样式 */
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
            font-size: 10pt;
        }}

        th, td {{
            border: 1px solid #ddd;
            padding: 10px;
            text-align: left;
        }}

        th {{
            background: #f8f9fa;
            font-weight: bold;
            color: #2c3e50;
        }}

        tr:nth-child(even) {{
            background: #fafafa;
        }}

        /* 列表样式 */
        ul, ol {{
            padding-left: 25px;
        }}

        li {{
            margin: 5px 0;
        }}

        /* 引用块 */
        blockquote {{
            border-left: 4px solid #3498db;
            margin: 15px 0;
            padding: 10px 20px;
            background: #f8f9fa;
            color: #555;
        }}

        /* 目录样式 */
        .toc {{
            background: #f8f9fa;
            border: 1px solid #e9ecef;
            border-radius: 6px;
            padding: 20px;
            margin-bottom: 30px;
        }}

        .toc h2 {{
            margin-top: 0;
            border: none;
            padding-left: 0;
        }}

        .toc ul {{
            list-style: none;
            padding-left: 0;
        }}

        .toc li {{
            margin: 8px 0;
        }}

        .toc a {{
            color: #3498db;
            text-decoration: none;
        }}

        /* 元数据 */
        .meta {{
            color: #888;
            font-size: 10pt;
            text-align: center;
            margin-bottom: 30px;
            padding-bottom: 20px;
            border-bottom: 1px solid #eee;
        }}

        /* 图片 */
        img {{
            max-width: 100%;
            height: auto;
            display: block;
            margin: 15px auto;
        }}

        /* 分页控制 */
        h1, h2, h3 {{
            page-break-after: avoid;
        }}

        pre, table, blockquote {{
            page-break-inside: avoid;
        }}
    </style>
</head>
<body>
    <h1 style="text-align: center; border: none;">{title or "导出文档"}</h1>
    <div class="meta">生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>

    {toc_html}

    {html_body}
</body>
</html>
"""

        # 使用 weasyprint 生成 PDF
        font_config = FontConfiguration()
        HTML(string=html_content).write_pdf(
            str(filepath),
            font_config=font_config
        )

        print(f"[PDF] 导出成功: {filepath}")
        return filepath

    @staticmethod
    def _export_docx(content: str, filename: str, title: str = "") -> Path:
        """导出为Word文档"""
        try:
            from docx import Document
            from docx.shared import Pt, Cm, RGBColor
            from docx.enum.text import WD_ALIGN_PARAGRAPH
        except ImportError:
            raise Exception("Word导出需要安装python-docx: pip install python-docx")

        output_filename = f"{filename}.docx"
        filepath = Config.OUTPUT_DIR / output_filename

        doc = Document()

        # 设置默认字体
        style = doc.styles['Normal']
        font = style.font
        font.name = '宋体'
        font.size = Pt(11)

        # 设置中文字体
        from docx.oxml.ns import qn
        style.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')

        # 标题
        if title:
            heading = doc.add_heading(title, level=0)
            heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in heading.runs:
                run.font.name = '黑体'
                run.font.color.rgb = RGBColor(0x33, 0x33, 0x33)

        # 元数据段落
        meta = doc.add_paragraph()
        meta.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = meta.add_run(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

        doc.add_paragraph()  # 空行

        # 解析并添加内容
        paragraphs = content.split("\n")
        for line in paragraphs:
            line = line.strip()
            if not line:
                doc.add_paragraph()
                continue

            if line.startswith("###"):
                p = doc.add_heading(line[3:].strip(), level=3)
            elif line.startswith("##"):
                p = doc.add_heading(line[2:].strip(), level=2)
            elif line.startswith("#"):
                p = doc.add_heading(line[1:].strip(), level=1)
            elif line.startswith("- ") or line.startswith("* "):
                p = doc.add_paragraph(line[2:], style='List Bullet')
            elif line.startswith("|"):
                # 简单表格处理（Word中表格较复杂，这里简化为文本）
                cells = [c.strip() for c in line.split("|") if c.strip()]
                if cells and not all(c.startswith("-") for c in cells):
                    p = doc.add_paragraph("  ".join(cells))
                    p.paragraph_format.space_before = Pt(2)
                    p.paragraph_format.space_after = Pt(2)
            elif line.startswith("```"):
                continue
            else:
                clean_line = OutputExportService._clean_markdown(line)
                if clean_line:
                    p = doc.add_paragraph(clean_line)

        doc.save(str(filepath))
        return filepath

    @staticmethod
    def _clean_markdown(text: str) -> str:
        """清理Markdown标记"""
        # 加粗/斜体
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
        text = re.sub(r'\*([^*]+)\*', r'\1', text)
        text = re.sub(r'__([^_]+)__', r'\1', text)
        text = re.sub(r'_([^_]+)_', r'\1', text)
        # 链接
        text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
        # 行内代码
        text = re.sub(r'`([^`]+)`', r'\1', text)
        # 图片
        text = re.sub(r'!\[([^\]]*)\]\([^\)]+\)', r'[图片: \1]', text)
        return text
