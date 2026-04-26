"""
系统文件数据访问对象
处理 index.md 和 systemLog.md 的读写
"""

import re
from datetime import datetime
from typing import List, Dict, Any, Optional
from config import Config
from dao.file_dao import FileDAO
from utils import extract_tags_from_content, extract_brief_description


class SystemDAO:
    """系统文件数据访问类"""

    @staticmethod
    def ensure_system_files():
        """
        确保系统文件存在 (index.md 和 systemLog.md)
        如果不存在则创建初始版本
        """
        SystemDAO._ensure_index_file()
        SystemDAO._ensure_system_log_file()

    @staticmethod
    def _ensure_index_file():
        """创建 index.md 如果不存在"""
        if Config.INDEX_FILE.exists():
            return

        now = datetime.now()
        initial_index = f"""---
tags: [索引, 导航]
created_date: {now.strftime("%Y-%m-%d")}
updated_date: {now.strftime("%Y-%m-%d")}
alias: [目录, 全局索引]
---

# 全局索引

> 本文件由系统自动维护，请勿手动修改

## 最近更新

_暂无内容_

## 按主题分类

### 未分类
_暂无内容_

## 统计

- 总节点数: 0
- 总连接数: 0
- 最后更新: {now.strftime("%Y-%m-%d %H:%M:%S")}
"""

        FileDAO.write_text(Config.INDEX_FILE, initial_index)
        print(f"[System] 创建 {Config.INDEX_FILE}")

    @staticmethod
    def _ensure_system_log_file():
        """创建 systemLog.md 如果不存在"""
        if Config.SYSTEM_LOG_FILE.exists():
            return

        now = datetime.now()
        initial_log = f"""---
tags: [日志, 系统]
created_date: {now.strftime("%Y-%m-%d")}
alias: [系统日志, 操作记录]
---

# 系统日志

> 本文件由系统自动维护，只追加、不修改、不删除历史记录
> 
> 💡 systemLog是**孤立节点**，不与任何概念建立连接，环绕在主知识云团四周

## 时间线

### {now.strftime("%Y-%m-%d")}

#### {now.strftime("%H:%M:%S")} - 系统初始化
- **操作**: 系统启动
- **状态**: ✅ 成功
- **备注**: index.md 和 systemLog.md 已创建

"""

        FileDAO.write_text(Config.SYSTEM_LOG_FILE, initial_log)
        print(f"[System] 创建 {Config.SYSTEM_LOG_FILE}")

    @staticmethod
    def update_index_md(new_nodes: Optional[List[Dict[str, Any]]] = None,
                        deleted_nodes: Optional[List[str]] = None):
        """
        更新全局索引文件 index.md

        Args:
            new_nodes: 新增的节点列表 [{"id": "", "label": "", "tags": []}]
            deleted_nodes: 删除的节点ID列表
        """
        try:
            from dao.graph_dao import GraphDAO

            SystemDAO.ensure_system_files()

            # 重新构建整个索引 (简单但可靠的方法)
            graph = GraphDAO.build_graph_from_wiki()

            # 按主题分类
            categories = {}
            uncategorized = []

            for node in graph.nodes:
                # 跳过系统文件
                if node.id in ["index", "systemLog"]:
                    continue

                # 从 content 中提取 tags
                tags = extract_tags_from_content(node.content)

                if tags:
                    main_tag = tags[0]  # 使用第一个 tag 作为主分类
                    if main_tag not in categories:
                        categories[main_tag] = []
                    categories[main_tag].append(node)
                else:
                    uncategorized.append(node)

            # 生成索引内容
            now = datetime.now()
            index_content = f"""---
tags: [索引, 导航]
created_date: {now.strftime("%Y-%m-%d")}
updated_date: {now.strftime("%Y-%m-%d")}
alias: [目录, 全局索引]
---

# 全局索引

> 本文件由系统自动维护，请勿手动修改
> 最后更新: {now.strftime("%Y-%m-%d %H:%M:%S")}

## 最近更新

"""

            # 添加最近更新的节点 (如果有)
            if new_nodes:
                for node in new_nodes:
                    tags_str = ", ".join(node.get("tags", []))
                    index_content += f"- [[{node['id']}]] - {now.strftime("%Y-%m-%d")} ({tags_str})\n"
            else:
                index_content += "_见下方分类_\n"

            index_content += "\n## 按主题分类\n"

            # 按分类添加节点
            for category, nodes in sorted(categories.items()):
                index_content += f"\n### {category}\n"
                for node in sorted(nodes, key=lambda x: x.id):
                    # 提取简短描述 (第一行非标题内容)
                    desc = extract_brief_description(node.content)
                    index_content += f"- [[{node.id}]] - {desc}\n"

            # 未分类
            if uncategorized:
                index_content += "\n### 未分类\n"
                for node in sorted(uncategorized, key=lambda x: x.id):
                    desc = extract_brief_description(node.content)
                    index_content += f"- [[{node.id}]] - {desc}\n"

            # 统计信息
            index_content += f"""
## 统计

- 总节点数: {len(graph.nodes)}
- 总连接数: {len(graph.edges)}
- 最后更新: {now.strftime("%Y-%m-%d %H:%M:%S")}
"""

            # 写入文件
            FileDAO.write_text(Config.INDEX_FILE, index_content)
            print(f"[Index] 已更新 {Config.INDEX_FILE}")

        except Exception as e:
            print(f"[Index] 更新失败: {e}")

    @staticmethod
    def append_system_log(operation_type: str, details: Dict[str, Any]):
        """
        追加系统日志

        Args:
            operation_type: 操作类型 (ingest/delete/query/maintain/error)
            details: 详情字典
        """
        try:
            SystemDAO.ensure_system_files()

            now = datetime.now()
            date_str = now.strftime("%Y-%m-%d")
            time_str = now.strftime("%H:%M:%S")

            # 读取现有内容
            existing_content = FileDAO.read_text(Config.SYSTEM_LOG_FILE)

            # 构建日志条目
            operation_names = {
                "ingest": "知识摄入",
                "delete": "节点删除",
                "query": "图谱查询",
                "maintain": "系统维护",
                "error": "系统错误"
            }

            log_entry = f"#### {time_str} - {operation_names.get(operation_type, operation_type)}\n"

            for key, value in details.items():
                log_entry += f"- **{key}**: {value}\n"

            if "status" not in details:
                log_entry += f"- **状态**: ✅ 成功\n"

            log_entry += "\n"

            # 插入到正确的日期位置
            if f"### {date_str}" in existing_content:
                # 在现有日期下追加
                existing_content = existing_content.replace(
                    f"### {date_str}\n",
                    f"### {date_str}\n\n{log_entry}"
                )
            else:
                # 创建新的日期标题
                new_section = f"""### {date_str}

{log_entry}"""
                # 插入到 ## 时间线 之后
                existing_content = existing_content.replace(
                    "## 时间线\n",
                    f"## 时间线\n\n{new_section}"
                )

            # 写入文件
            FileDAO.write_text(Config.SYSTEM_LOG_FILE, existing_content)
            print(f"[Log] 已追加日志: {operation_type}")

        except Exception as e:
            print(f"[Log] 写入失败: {e}")
