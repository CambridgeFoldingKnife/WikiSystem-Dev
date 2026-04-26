"""
Prompts 模块 - 系统提示词管理

提供加载和管理系统提示词的功能
"""

import os
from pathlib import Path

# 获取 prompts 目录路径
PROMPTS_DIR = Path(__file__).parent


def load_prompt(filename: str) -> str:
    """
    加载提示词文件
    
    Args:
        filename: 提示词文件名 (如 "compile_prompt.md")
    
    Returns:
        提示词内容字符串
    
    Raises:
        FileNotFoundError: 文件不存在时
    """
    file_path = PROMPTS_DIR / filename
    
    if not file_path.exists():
        raise FileNotFoundError(f"提示词文件不存在: {file_path}")
    
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


def get_compile_prompt() -> str:
    """获取知识编译提示词"""
    return load_prompt("compile_prompt.md")


def get_maintenance_rules() -> str:
    """获取维护规则提示词"""
    return load_prompt("maintenance_rules.md")


# 预加载提示词（可选，提高性能）
COMPILE_PROMPT = get_compile_prompt()
MAINTENANCE_RULES = get_maintenance_rules()
