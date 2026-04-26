"""
文件工具函数
"""

import re
from pathlib import Path


def sanitize_filename(name: str) -> str:
    """规范化文件名,移除非法字符"""
    # 移除 Windows 文件名非法字符
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    # 不再截断长度，保持原始文件名完整性
    name = name.strip()
    if not name:
        name = "untitled"
    return name


def extract_tags_from_content(content: str) -> list:
    """从 YAML Frontmatter 提取 tags"""
    try:
        # 匹配 YAML Frontmatter
        yaml_match = re.search(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
        if yaml_match:
            yaml_content = yaml_match.group(1)
            # 匹配 tags 行
            tags_match = re.search(r'tags:\s*\[(.*?)\]', yaml_content)
            if tags_match:
                tags_str = tags_match.group(1)
                # 解析 tags 列表
                tags = [t.strip().strip('"').strip("'") for t in tags_str.split(",")]
                return [t for t in tags if t]
    except Exception:
        pass
    return []


def extract_brief_description(content: str, max_length: int = 50) -> str:
    """提取简短描述 (从第一行非标题内容)"""
    try:
        # 移除 YAML Frontmatter
        content = re.sub(r'^---\s*\n.*?\n---\s*\n', '', content, flags=re.DOTALL)

        # 查找第一个非空、非标题的行
        lines = content.split('\n')
        for line in lines:
            line = line.strip()
            if line and not line.startswith('#') and not line.startswith('---'):
                # 清理 Markdown 标记
                line = re.sub(r'\[\[(.*?)\]\]', r'\1', line)  # 移除双向链接标记
                line = re.sub(r'[*_`]', '', line)  # 移除强调标记
                if len(line) > max_length:
                    line = line[:max_length] + "..."
                return line
    except Exception:
        pass
    return "暂无描述"
