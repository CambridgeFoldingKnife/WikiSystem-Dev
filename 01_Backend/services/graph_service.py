"""
图谱服务
处理知识图谱的构建、查询和维护
"""

from typing import Dict, Any, List, Optional
from models import Graph, Node
from dao.graph_dao import GraphDAO
from dao.file_dao import FileDAO
from dao.system_dao import SystemDAO
from utils import extract_tags_from_content, extract_wikilinks


class GraphService:
    """图谱服务类"""

    @staticmethod
    def get_graph() -> Graph:
        """获取知识图谱（实时构建）"""
        return GraphDAO.build_graph_from_wiki()

    @staticmethod
    def rebuild_graph() -> Graph:
        """重建并保存图谱"""
        return GraphDAO.rebuild_and_save()

    @staticmethod
    def get_wiki_list() -> List[Dict[str, Any]]:
        """获取 wiki 文件列表"""
        from dao.file_dao import FileDAO
        from config import Config

        files = FileDAO.list_files_with_info(Config.WIKI_DIR, {".md"})
        return [file_info.to_dict() for file_info in files]

    @staticmethod
    def get_wiki_content(filename: str) -> str:
        """获取 wiki 文件内容"""
        from utils import sanitize_filename

        filename = sanitize_filename(filename)
        if not filename.endswith(".md"):
            filename += ".md"

        return GraphDAO.read_wiki_file(filename.replace(".md", ""))

    @staticmethod
    def delete_wiki_file(filename: str) -> Dict[str, Any]:
        """
        删除 wiki 文章
        删除后自动重建图谱、更新索引、追加日志
        """
        from utils import sanitize_filename
        from config import Config

        filename = sanitize_filename(filename)
        if not filename.endswith(".md"):
            filename += ".md"

        file_path = Config.WIKI_DIR / filename

        if not file_path.exists():
            raise Exception(f"文件不存在: {filename}")

        # 获取删除前的图谱信息
        old_graph = GraphDAO.build_graph_from_wiki()
        old_node_count = len(old_graph.nodes)
        old_edge_count = len(old_graph.edges)

        # 删除文件
        deleted_node_id = filename.replace(".md", "")
        GraphDAO.delete_wiki_file(deleted_node_id)

        # 重建图谱
        full_graph = GraphDAO.rebuild_and_save()

        # 更新索引
        SystemDAO.update_index_md(deleted_nodes=[deleted_node_id])

        # 追加日志
        SystemDAO.append_system_log("delete", {
            "删除节点": deleted_node_id,
            "原节点数": old_node_count,
            "剩余节点": len(full_graph.nodes),
            "影响连接": old_edge_count - len(full_graph.edges),
            "状态": "✅ 成功"
        })

        return {
            "deleted_file": filename,
            "remaining_nodes": len(full_graph.nodes),
            "remaining_edges": len(full_graph.edges),
            "system_updated": True
        }

    @staticmethod
    def create_nodes_from_api_result(graph_data: Dict[str, Any], source_file: str = "") -> Dict[str, Any]:
        """
        从 API 结果创建节点
        返回创建的文件列表和节点信息
        """
        from utils import sanitize_filename

        created_files = []
        new_nodes_info = []

        for node_data in graph_data.get("nodes", []):
            node_id = sanitize_filename(node_data.get("id", "untitled"))
            content = node_data.get("content", "")

            # 提取标签用于索引
            tags = extract_tags_from_content(content)

            # 写入文件
            GraphDAO.write_wiki_file(node_id, content)

            created_files.append(node_id)
            new_nodes_info.append({
                "id": node_id,
                "label": node_data.get("label", node_id),
                "tags": tags
            })

            # 添加反向链接
            wikilinks = extract_wikilinks(content)
            target_ids = [link[0] for link in wikilinks]
            if target_ids:
                GraphDAO.add_backlinks(node_id, target_ids)

        return {
            "created_files": created_files,
            "new_nodes_info": new_nodes_info
        }

    @staticmethod
    def get_nodes_edge_count(node_ids: List[str], graph: Graph = None) -> Dict[str, int]:
        """获取指定节点的连接数"""
        if graph is None:
            graph = GraphDAO.build_graph_from_wiki()

        total_edges = len(graph.edges)
        node_edge_count = sum(
            1 for e in graph.edges
            if e.source in node_ids or e.target in node_ids
        )

        return {
            "new_node_edges": node_edge_count,
            "total_edges": total_edges
        }
