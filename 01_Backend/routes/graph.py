"""
图谱路由
"""

from flask import jsonify
from routes import graph_bp
from services.graph_service import GraphService


@graph_bp.route("/api/graph", methods=["GET"])
def get_graph():
    """获取知识图谱数据"""
    try:
        graph = GraphService.get_graph()

        return jsonify({
            "code": 0,
            "msg": "success",
            "data": graph.to_dict()
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取图谱失败: {str(e)}", "data": None}), 500


@graph_bp.route("/api/wiki/list", methods=["GET"])
def get_wiki_list():
    """获取 wiki 目录下所有 MD 文件列表"""
    try:
        files = GraphService.get_wiki_list()

        return jsonify({
            "code": 0,
            "msg": "success",
            "data": files
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取文件列表失败: {str(e)}", "data": None}), 500


@graph_bp.route("/api/wiki/content/<filename>", methods=["GET"])
def get_wiki_content(filename):
    """获取指定 MD 文件的内容 (兼容旧接口)"""
    try:
        content = GraphService.get_wiki_content(filename)

        if not content:
            return jsonify({
                "code": 1,
                "msg": f"文件不存在: {filename}",
                "data": None
            }), 404

        return jsonify({
            "code": 0,
            "msg": "success",
            "data": {
                "filename": filename,
                "content": content
            }
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"读取文件失败: {str(e)}", "data": None}), 500


@graph_bp.route("/api/wiki/<filename>", methods=["DELETE"])
def delete_wiki_file(filename):
    """删除 wiki 文章"""
    try:
        result = GraphService.delete_wiki_file(filename)

        return jsonify({
            "code": 0,
            "msg": "删除成功",
            "data": result
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"删除失败: {str(e)}", "data": None}), 500
