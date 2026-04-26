"""
对话到Wiki节点的编译模块
将AI对话内容编译为原子化Wiki节点
"""

from typing import Dict, List, Optional
from datetime import datetime
from config import Config
from dao.graph_dao import GraphDAO
from dao.system_dao import SystemDAO
from services.ai_service import AIService


class ChatWikiCompiler:
    """对话Wiki编译器"""

    @staticmethod
    def compile_to_wiki_draft(
        query: str,
        response: str,
        context: List[Dict],
        suggested_nodes: Optional[List[str]] = None
    ) -> Dict:
        """
        将对话编译为Wiki节点草稿
        
        返回: {
            "nodes": [{"id": "...", "content": "...", "tags": []}],
            "suggested_connections": [...],
            "total_count": int
        }
        """
        # 1. 提取实体作为节点ID
        from services.intent_analyzer import IntentAnalyzer
        entities = IntentAnalyzer._extract_entities(query)

        # 2. 构建节点草稿
        nodes = ChatWikiCompiler._build_node_drafts(
            query, response, entities, suggested_nodes
        )

        # 3. 建议连接（查找Wiki库中的相关节点）
        suggested_connections = ChatWikiCompiler._find_suggested_connections(nodes)

        return {
            "nodes": nodes,
            "suggested_connections": suggested_connections,
            "total_count": len(nodes),
            "query": query
        }

    @staticmethod
    def _build_node_drafts(
        query: str,
        response: str,
        entities: List[str],
        suggested_nodes: Optional[List[str]] = None
    ) -> List[Dict]:
        """构建节点草稿内容"""
        nodes = []
        now = datetime.now()

        # 主节点：以查询主题命名
        main_title = entities[0] if entities else "未命名概念"
        main_content = ChatWikiCompiler._format_wiki_node(
            title=main_title,
            content=response,
            source="AI对话生成",
            date=now,
            tags=ChatWikiCompiler._extract_tags_from_query(query)
        )

        nodes.append({
            "id": ChatWikiCompiler._sanitize_id(main_title),
            "label": main_title,
            "content": main_content,
            "tags": ChatWikiCompiler._extract_tags_from_query(query)
        })

        # 如果涉及多个实体，考虑拆分
        if len(entities) >= 2:
            for entity in entities[1:]:
                # 检查response中是否有关于该实体的独立内容
                sub_content = ChatWikiCompiler._extract_entity_section(response, entity)
                if sub_content:
                    nodes.append({
                        "id": ChatWikiCompiler._sanitize_id(entity),
                        "label": entity,
                        "content": ChatWikiCompiler._format_wiki_node(
                            title=entity,
                            content=sub_content,
                            source="AI对话生成",
                            date=now,
                            tags=ChatWikiCompiler._extract_tags_from_query(query)
                        ),
                        "tags": ChatWikiCompiler._extract_tags_from_query(query)
                    })

        return nodes

    @staticmethod
    def _format_wiki_node(
        title: str,
        content: str,
        source: str,
        date: datetime,
        tags: List[str] = None
    ) -> str:
        """格式化Wiki节点内容"""
        tags_str = ", ".join(tags) if tags else "AI生成"

        wiki_content = f"""---
tags: [{tags_str}]
created_date: {date.strftime("%Y-%m-%d")}
source: {source}
---

# {title}

> 本内容通过AI对话生成，经用户确认后保存

{content}

---

## 来源

- 生成时间: {date.strftime("%Y-%m-%d %H:%M:%S")}
- 来源: AI智能问答
"""
        return wiki_content

    @staticmethod
    def _sanitize_id(name: str) -> str:
        """规范化节点ID"""
        from utils import sanitize_filename
        return sanitize_filename(name)

    @staticmethod
    def _extract_tags_from_query(query: str) -> List[str]:
        """从查询中提取标签"""
        # 简化实现：使用查询类型作为标签
        from services.intent_analyzer import IntentAnalyzer
        analysis = IntentAnalyzer.analyze_query(query)

        tags = []

        # 根据查询类型添加标签
        type_tags = {
            "comparison": ["对比", "分析"],
            "explanation": ["概念", "解释"],
            "guide": ["教程", "指南"],
            "analysis": ["分析", "原理"],
            "question": ["问答"]
        }

        tags.extend(type_tags.get(analysis["query_type"], ["问答"]))

        return tags

    @staticmethod
    def _extract_entity_section(content: str, entity: str) -> Optional[str]:
        """尝试从内容中提取特定实体的部分"""
        # 简化实现：检查内容中是否有以该实体开头的标题
        lines = content.split("\n")
        start_idx = None
        end_idx = None

        for i, line in enumerate(lines):
            if line.strip().startswith(f"##") and entity.lower() in line.lower():
                if start_idx is None:
                    start_idx = i
                elif end_idx is None:
                    end_idx = i
                    break

        if start_idx is not None:
            if end_idx is None:
                return "\n".join(lines[start_idx:])
            return "\n".join(lines[start_idx:end_idx])

        return None

    @staticmethod
    def _find_suggested_connections(nodes: List[Dict]) -> List[str]:
        """查找Wiki库中可能相关的节点"""
        from dao.graph_dao import GraphDAO

        existing_ids = GraphDAO.list_wiki_files()
        suggested = []

        for node in nodes:
            node_id = node["id"]
            # 查找相似ID
            for existing_id in existing_ids:
                if existing_id in ["index", "systemLog"]:
                    continue
                # 简单的相似度检查（实际应该使用向量检索）
                if ChatWikiCompiler._simple_similarity(node_id, existing_id) > 0.3:
                    suggested.append(existing_id)

        return list(set(suggested))[:5]  # 最多5个建议

    @staticmethod
    def _simple_similarity(s1: str, s2: str) -> float:
        """简单字符串相似度（Jaccard）"""
        set1 = set(s1)
        set2 = set(s2)
        intersection = set1 & set2
        union = set1 | set2
        if not union:
            return 0
        return len(intersection) / len(union)

    @staticmethod
    def save_draft_to_wiki(draft: Dict, edited_nodes: Optional[List[Dict]] = None) -> Dict:
        """
        将草稿保存到Wiki库
        
        Args:
            draft: 编译后的草稿
            edited_nodes: 用户编辑后的节点列表（如果为None则使用draft中的）
        
        Returns:
            保存结果
        """
        nodes_to_save = edited_nodes if edited_nodes else draft.get("nodes", [])

        created_files = []
        new_nodes_info = []

        for node in nodes_to_save:
            node_id = ChatWikiCompiler._sanitize_id(node["id"])
            content = node["content"]
            tags = node.get("tags", [])

            # 写入Wiki文件
            GraphDAO.write_wiki_file(node_id, content)
            created_files.append(node_id)
            new_nodes_info.append({
                "id": node_id,
                "label": node.get("label", node_id),
                "tags": tags
            })

            # 添加反向链接
            from utils import extract_wikilinks
            wikilinks = extract_wikilinks(content)
            target_ids = [link[0] for link in wikilinks]
            if target_ids:
                GraphDAO.add_backlinks(node_id, target_ids)

        # 重建图谱
        full_graph = GraphDAO.rebuild_and_save()

        # 更新索引
        SystemDAO.update_index_md(new_nodes=new_nodes_info)

        # 追加日志
        SystemDAO.append_system_log("ingest", {
            "源文件": "AI对话生成",
            "生成节点": ", ".join(created_files),
            "节点数量": len(created_files),
            "状态": "✅ 成功(用户确认)"
        })

        # 统计连接数
        edge_stats = sum(
            1 for e in full_graph.edges
            if e.source in created_files or e.target in created_files
        )

        return {
            "nodes_count": len(created_files),
            "edges_count": edge_stats,
            "total_edges": len(full_graph.edges),
            "created_files": created_files,
            "system_updated": True
        }
