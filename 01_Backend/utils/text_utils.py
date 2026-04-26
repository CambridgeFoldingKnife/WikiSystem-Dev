"""
文本工具函数
"""

import re


def extract_wikilinks(content: str) -> list:
    """
    从 Markdown 内容中提取双向链接 [[...]]
    返回: [(链接目标, 显示文本), ...]
    """
    # 匹配 [[目标]] 或 [[目标|显示文本]] 格式
    pattern = r'\[\[[^\]|]+(?:\|[^\]]+)?\]\]'
    matches = re.findall(pattern, content)

    result = []
    for match in matches:
        # 去除 [[ 和 ]]
        inner = match[2:-2]
        if '|' in inner:
            target, display = inner.split('|', 1)
            result.append((target.strip(), display.strip()))
        else:
            target = inner.strip()
            result.append((target, target))

    return result


def estimate_tokens(text: str) -> int:
    """
    估算文本的 token 数量
    中文字符按 1:1，英文按 1:0.5 粗略估计
    """
    text_length = len(text)
    return int(text_length * 0.8)


def extract_title_from_md(content: str) -> str:
    """从 Markdown 内容中提取标题"""
    title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
    if title_match:
        return title_match.group(1).strip()
    return ""
