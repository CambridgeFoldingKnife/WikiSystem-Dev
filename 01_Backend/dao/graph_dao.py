"""
图谱数据访问对象
处理图谱数据的持久化
"""

import re
from pathlib import Path
from typing import Dict, Any, List
from config import Config
from models import Graph, Node, Edge
from dao.file_dao import FileDAO
from utils import extract_wikilinks


class GraphDAO:
    """图谱数据访问类"""

    @staticmethod
    def load_graph() -> Graph:
        """加载图谱数据,如果文件不存在则返回空结构"""
        data = FileDAO.read_json(Config.GRAPH_FILE)
        if data:
            return Graph.from_dict(data)
        return Graph()

    @staticmethod
    def save_graph(graph: Graph):
        """保存图谱数据到 graph.json"""
        FileDAO.write_json(Config.GRAPH_FILE, graph.to_dict())

    @staticmethod
    def build_graph_from_wiki() -> Graph:
        """
        从 wiki/ 目录下的所有 MD 文件构建图谱
        解析 [[...]] 双向链接作为 edges
        这是复利工程的核心：单一事实来源 (MD文件内容)
        
        ⚠️ 特殊处理: systemLog是孤立节点，不建立任何连接
        """
        nodes = []
        edges = []
        node_ids = set()

        if not Config.WIKI_DIR.exists():
            return Graph(nodes=nodes, edges=edges)

        # 第一遍：收集所有节点
        for md_file in Config.WIKI_DIR.glob("*.md"):
            node_id = md_file.stem
            node_ids.add(node_id)

            # 读取文件内容
            try:
                content = FileDAO.read_text(md_file)
            except Exception:
                content = ""

            # 提取标签（第一行标题或文件名）
            title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
            label = title_match.group(1) if title_match else node_id

            nodes.append(Node(
                id=node_id,
                label=label,
                content=content
            ))

        # 第二遍：解析双向链接创建 edges
        for node in nodes:
            # systemLog作为孤立节点，不参与任何连接
            if node.id == "systemLog":
                continue
            
            wikilinks = extract_wikilinks(node.content)

            for target, display_text in wikilinks:
                # 只创建指向存在的文件的链接
                # 跳过指向systemLog的链接（孤立节点）
                if target in node_ids and target != "systemLog":
                    edges.append(Edge(
                        source=node.id,
                        target=target,
                        label=display_text if display_text != target else "关联"
                    ))

        return Graph(nodes=nodes, edges=edges)

    @staticmethod
    def rebuild_and_save() -> Graph:
        """从 wiki 目录重建图谱并保存"""
        graph = GraphDAO.build_graph_from_wiki()
        GraphDAO.save_graph(graph)
        return graph

    @staticmethod
    def get_wiki_file_path(node_id: str) -> Path:
        """获取 wiki 文件路径"""
        return Config.WIKI_DIR / f"{node_id}.md"

    @staticmethod
    def write_wiki_file(node_id: str, content: str):
        """写入 wiki 文件"""
        file_path = GraphDAO.get_wiki_file_path(node_id)
        FileDAO.write_text(file_path, content)

    @staticmethod
    def read_wiki_file(node_id: str) -> str:
        """读取 wiki 文件内容"""
        file_path = GraphDAO.get_wiki_file_path(node_id)
        if file_path.exists():
            return FileDAO.read_text(file_path)
        return ""

    @staticmethod
    def delete_wiki_file(node_id: str) -> bool:
        """删除 wiki 文件"""
        file_path = GraphDAO.get_wiki_file_path(node_id)
        return FileDAO.delete_file(file_path)

    @staticmethod
    def list_wiki_files() -> List[str]:
        """列出所有 wiki 文件"""
        if not Config.WIKI_DIR.exists():
            return []

        files = []
        for md_file in Config.WIKI_DIR.glob("*.md"):
            files.append(md_file.stem)
        return sorted(files)

    @staticmethod
    def add_backlinks(source_id: str, target_ids: List[str]):
        """
        添加反向链接
        当概念 A 链接到 B 时,确保 B 也链接回 A
        
        ⚠️ 重要: systemLog是孤立节点，不参与任何反向链接
        """
        try:
            # systemLog作为孤立节点，不添加任何反向链接
            if source_id == "systemLog":
                print(f"[Backlink] 跳过: systemLog是孤立节点，不建立连接")
                return
            
            for target_id in target_ids:
                # 跳过systemLog，它作为孤立节点环绕在云团四周
                if target_id == "systemLog":
                    print(f"[Backlink] 跳过: 不链接到孤立节点systemLog")
                    continue
                
                target_file = GraphDAO.get_wiki_file_path(target_id)
                if target_file.exists():
                    content = FileDAO.read_text(target_file)

                    # 检查是否已存在反向链接
                    backlink_pattern = f"\\[\\[{re.escape(source_id)}\\]\\]"
                    if not re.search(backlink_pattern, content):
                        # 在文件末尾添加反向链接
                        if not content.endswith('\n'):
                            content += '\n'

                        content += f"\n## 相关概念\n\n- [[{source_id}]]\n"

                        FileDAO.write_text(target_file, content)
                        print(f"[Backlink] {target_id} -> {source_id}")

        except Exception as e:
            print(f"[Backlink] 添加失败: {e}")
