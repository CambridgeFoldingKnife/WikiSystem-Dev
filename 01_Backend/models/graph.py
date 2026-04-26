"""
图谱模型
定义知识图谱的数据结构
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional


@dataclass
class Node:
    """图谱节点"""

    id: str
    label: str
    content: str = ""
    node_type: str = "circle"
    size: int = 50
    style: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "label": self.label,
            "content": self.content,
            "type": self.node_type,
            "size": self.size,
            "style": self.style
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Node":
        """从字典创建"""
        return cls(
            id=data["id"],
            label=data.get("label", data["id"]),
            content=data.get("content", ""),
            node_type=data.get("type", "circle"),
            size=data.get("size", 50),
            style=data.get("style", {})
        )


@dataclass
class Edge:
    """图谱边"""

    source: str
    target: str
    label: str = "关联"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "source": self.source,
            "target": self.target,
            "label": self.label
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Edge":
        """从字典创建"""
        return cls(
            source=data["source"],
            target=data["target"],
            label=data.get("label", "关联")
        )


@dataclass
class Graph:
    """知识图谱"""

    nodes: List[Node] = field(default_factory=list)
    edges: List[Edge] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "nodes": [node.to_dict() for node in self.nodes],
            "edges": [edge.to_dict() for edge in self.edges]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Graph":
        """从字典创建"""
        return cls(
            nodes=[Node.from_dict(n) for n in data.get("nodes", [])],
            edges=[Edge.from_dict(e) for e in data.get("edges", [])]
        )

    def get_node_ids(self) -> set:
        """获取所有节点ID"""
        return {node.id for node in self.nodes}

    def get_node(self, node_id: str) -> Optional[Node]:
        """根据ID获取节点"""
        for node in self.nodes:
            if node.id == node_id:
                return node
        return None

    def add_node(self, node: Node):
        """添加节点"""
        self.nodes.append(node)

    def add_edge(self, edge: Edge):
        """添加边"""
        self.edges.append(edge)

    def remove_node(self, node_id: str) -> bool:
        """删除节点及其相关边"""
        node = self.get_node(node_id)
        if not node:
            return False

        self.nodes.remove(node)
        self.edges = [e for e in self.edges if e.source != node_id and e.target != node_id]
        return True
