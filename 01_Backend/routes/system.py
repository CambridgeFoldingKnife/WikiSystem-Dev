"""
系统路由
"""

from flask import jsonify
from routes import system_bp
from services.system_service import SystemService


@system_bp.route("/api/health", methods=["GET"])
def health_check():
    """健康检查接口"""
    try:
        status = SystemService.get_system_status()

        return jsonify({
            "code": 0,
            "msg": "服务运行正常",
            "data": status
        })
    except Exception as e:
        return jsonify({
            "code": 1,
            "msg": f"健康检查失败: {str(e)}",
            "data": {"status": "unhealthy"}
        }), 500
