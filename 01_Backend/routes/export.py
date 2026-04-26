"""
导出下载路由
"""

from datetime import datetime
from flask import request, jsonify, send_file
from routes import export_bp
from config import Config
from dao.graph_dao import GraphDAO


@export_bp.route("/api/export", methods=["POST"])
def export_knowledge():
    """导出选中的知识点"""
    try:
        data = request.get_json()
        if not data or "node_ids" not in data:
            return jsonify({"code": 1, "msg": "缺少 node_ids 字段", "data": None}), 400

        node_ids = data["node_ids"]
        if not isinstance(node_ids, list) or len(node_ids) == 0:
            return jsonify({"code": 1, "msg": "node_ids 必须是非空列表", "data": None}), 400

        # 合并选中的知识点内容
        merged_content = f"# 知识导出汇总\n\n"
        merged_content += f"导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        merged_content += f"知识点数量: {len(node_ids)}\n\n"
        merged_content += "---\n\n"

        exported_count = 0
        for node_id in node_ids:
            content = GraphDAO.read_wiki_file(node_id)
            if content:
                merged_content += content
                merged_content += "\n\n---\n\n"
                exported_count += 1

        if exported_count == 0:
            return jsonify({
                "code": 1,
                "msg": "未找到任何有效的知识点文件",
                "data": None
            }), 404

        # 生成导出文件
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        export_filename = f"knowledge_export_{timestamp}.md"
        export_path = Config.OUTPUT_DIR / export_filename

        with open(export_path, "w", encoding="utf-8") as f:
            f.write(merged_content)

        return jsonify({
            "code": 0,
            "msg": "导出成功",
            "data": {
                "filename": export_filename,
                "exported_count": exported_count,
                "download_url": f"/api/download/{export_filename}"
            }
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"导出失败: {str(e)}", "data": None}), 500


@export_bp.route("/api/download/<filename>", methods=["GET"])
def download_file(filename):
    """下载导出文件"""
    try:
        file_path = Config.OUTPUT_DIR / filename
        if not file_path.exists():
            return jsonify({
                "code": 1,
                "msg": "文件不存在",
                "data": None
            }), 404

        return send_file(
            str(file_path),
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        return jsonify({"code": 1, "msg": f"下载失败: {str(e)}", "data": None}), 500
