"""
系统服务
处理系统初始化、维护等操作
"""

from config import Config, ensure_directories
from dao.system_dao import SystemDAO


class SystemService:
    """系统服务类"""

    @staticmethod
    def initialize():
        """初始化系统"""
        # 确保目录存在
        ensure_directories()

        # 确保系统文件存在
        SystemDAO.ensure_system_files()

    @staticmethod
    def get_system_status():
        """获取系统状态"""
        from datetime import datetime
        from dao.graph_dao import GraphDAO

        graph = GraphDAO.build_graph_from_wiki()

        return {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "nodes_count": len(graph.nodes),
            "edges_count": len(graph.edges),
            "index_file": str(Config.INDEX_FILE),
            "log_file": str(Config.SYSTEM_LOG_FILE)
        }
