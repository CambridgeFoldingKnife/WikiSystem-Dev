"""
文件操作路由
"""

from flask import request, jsonify
from routes import file_bp
from services.file_service import FileService


@file_bp.route("/api/files", methods=["GET"])
def get_all_files():
    """获取 raw、wiki、output 三个目录的文件列表"""
    try:
        files = FileService.get_all_files()

        return jsonify({
            "code": 0,
            "msg": "success",
            "data": files
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取文件列表失败: {str(e)}", "data": None}), 500


@file_bp.route("/api/file/content", methods=["GET"])
def get_file_content():
    """获取指定文件的内容"""
    try:
        directory = request.args.get('dir', 'wiki')
        filename = request.args.get('filename', '')

        if not filename:
            return jsonify({
                "code": 1,
                "msg": "缺少 filename 参数",
                "data": None
            }), 400

        result = FileService.get_file_content(directory, filename)

        return jsonify({
            "code": 0,
            "msg": "success",
            "data": result
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"读取文件失败: {str(e)}", "data": None}), 500


@file_bp.route("/api/files/<directory>/<filename>", methods=["DELETE"])
def delete_file(directory, filename):
    """删除 raw 或 output 目录下的文件"""
    try:
        # 验证目录参数
        if directory not in ['raw', 'output']:
            return jsonify({
                "code": 1,
                "msg": "只能删除 raw 或 output 目录的文件",
                "data": None
            }), 400

        # 删除文件
        success = FileService.delete_file(directory, filename)

        if not success:
            return jsonify({
                "code": 1,
                "msg": f"文件不存在: {filename}",
                "data": None
            }), 404

        return jsonify({
            "code": 0,
            "msg": "删除成功",
            "data": {
                "deleted_file": filename,
                "directory": directory,
                "note": "不影响知识图谱"
            }
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"删除失败: {str(e)}", "data": None}), 500
