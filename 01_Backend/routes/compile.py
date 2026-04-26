"""
知识编译路由
"""

from flask import request, jsonify
from routes import compile_bp
from services.compile_service import CompileService


@compile_bp.route("/api/compile", methods=["POST"])
def compile_knowledge():
    """
    知识编译接口 (同步)
    接收文本内容,调用 Kimi API 进行原子化处理
    """
    try:
        data = request.get_json()
        if not data or "text" not in data:
            return jsonify({"code": 1, "msg": "缺少 text 字段", "data": None}), 400

        text_content = data["text"]
        if not text_content.strip():
            return jsonify({"code": 1, "msg": "文本内容不能为空", "data": None}), 400

        source_file = data.get("source_file", "")

        # 执行编译
        result = CompileService.compile_sync(text_content, source_file)

        return jsonify({
            "code": 0,
            "msg": "知识编译成功",
            "data": result
        })

    except Exception as e:
        return jsonify({
            "code": 1,
            "msg": f"知识编译失败: {str(e)}",
            "data": None
        }), 500


@compile_bp.route("/api/compile/async", methods=["POST"])
def compile_async():
    """
    异步编译接口
    创建编译任务后立即返回
    """
    try:
        data = request.get_json()
        if not data or "text" not in data:
            return jsonify({"code": 1, "msg": "缺少 text 字段", "data": None}), 400

        text_content = data["text"]
        if not text_content.strip():
            return jsonify({"code": 1, "msg": "文本内容不能为空", "data": None}), 400

        source_file = data.get("source_file", "")

        # 创建任务
        task = CompileService.compile_async(text_content, source_file)

        return jsonify({
            "code": 0,
            "msg": "编译任务已创建",
            "data": {
                "task_id": task.id,
                "status": task.status.value,
                "progress": task.progress,
                "current_step": task.current_step,
                "note": "请使用 /api/compile/status/{task_id} 查询进度"
            }
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"创建编译任务失败: {str(e)}", "data": None}), 500


@compile_bp.route("/api/compile/status/<task_id>", methods=["GET"])
def get_compile_status(task_id):
    """获取编译任务状态"""
    try:
        task_status = CompileService.get_task_status(task_id)

        if not task_status:
            return jsonify({
                "code": 1,
                "msg": "任务不存在",
                "data": None
            }), 404

        return jsonify({
            "code": 0,
            "msg": "success",
            "data": task_status
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取任务状态失败: {str(e)}", "data": None}), 500


@compile_bp.route("/api/compile/active", methods=["GET"])
def get_active_compile_tasks():
    """获取所有活跃的编译任务"""
    try:
        active_tasks = CompileService.get_active_tasks()

        return jsonify({
            "code": 0,
            "msg": "success",
            "data": {
                "tasks": active_tasks,
                "count": len(active_tasks)
            }
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取活跃任务失败: {str(e)}", "data": None}), 500
