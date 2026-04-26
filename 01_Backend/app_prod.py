"""
个人知识编译与智能关联网络系统 - 生产环境入口
用于 PyInstaller 打包后的生产环境运行
"""

import sys
import os
from pathlib import Path

# 确保当前目录在 sys.path 中 (PyInstaller 打包后需要)
current_dir = Path(__file__).parent.resolve()
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from flask import Flask, send_from_directory, send_file
from flask_cors import CORS

from config import Config
from services.system_service import SystemService

from routes import (
    upload_bp,
    compile_bp,
    graph_bp,
    file_bp,
    export_bp,
    system_bp,
    chat_bp,
    stream_bp,
    api_config_bp
)


def get_resource_path(relative_path):
    """获取资源文件路径，兼容 PyInstaller 打包后运行"""
    if getattr(sys, 'frozen', False):
        base_path = Path(sys._MEIPASS)
    else:
        base_path = Path(__file__).parent
    return base_path / relative_path


def create_app():
    """应用工厂函数"""
    app = Flask(
        __name__,
        static_folder=str(get_resource_path('dist')),
        static_url_path=''
    )

    CORS(app)

    # 注册 API 蓝图
    app.register_blueprint(upload_bp)
    app.register_blueprint(compile_bp)
    app.register_blueprint(graph_bp)
    app.register_blueprint(file_bp)
    app.register_blueprint(export_bp)
    app.register_blueprint(system_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(stream_bp)
    app.register_blueprint(api_config_bp)

    @app.before_request
    def before_request():
        SystemService.initialize()

    # 静态文件服务（Flask 会自动优先匹配蓝图路由）
    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def serve_frontend(path):
        if path and path != 'index.html':
            try:
                return send_from_directory(app.static_folder, path)
            except Exception:
                pass
        return send_from_directory(app.static_folder, 'index.html')

    return app


if __name__ == "__main__":
    SystemService.initialize()

    print("=" * 60)
    print("个人知识编译与智能关联网络系统")
    print("=" * 60)
    print(f"项目根目录: {Config.BASE_DIR}")
    print(f"raw 目录: {Config.RAW_DIR}")
    print(f"wiki 目录: {Config.WIKI_DIR}")
    print(f"output 目录: {Config.OUTPUT_DIR}")
    print(f"data 目录: {Config.DATA_DIR}")
    print("=" * 60)
    print("API 端点:")
    print("  POST /api/upload           - 文件上传与解析")
    print("  POST /api/compile          - 知识编译 (同步)")
    print("  POST /api/compile/async    - 知识编译 (异步)")
    print("  GET  /api/compile/status/<id> - 查询编译任务状态")
    print("  GET  /api/compile/active   - 获取活跃任务")
    print("  GET  /api/graph            - 获取知识图谱")
    print("  GET  /api/wiki/list        - 获取 Wiki 文件列表")
    print("  GET  /api/wiki/content/<f> - 获取 Wiki 文件内容")
    print("  DELETE /api/wiki/<f>       - 删除 Wiki 文件")
    print("  GET  /api/files            - 获取所有文件列表")
    print("  GET  /api/file/content     - 获取文件内容")
    print("  DELETE /api/files/<d>/<f>  - 删除文件")
    print("  POST /api/export           - 导出知识点")
    print("  GET  /api/download/<f>     - 下载导出文件")
    print("  POST /api/chat             - 智能问答(支持保存确认/命令式输出)")
    print("  POST /api/chat/confirm_save - 确认保存到Wiki")
    print("  GET  /api/chat/draft       - 获取Wiki草稿")
    print("  GET/DEL /api/chat/session  - 会话管理")
    print("  GET  /api/health           - 健康检查")
    print("=" * 60)
    print(f"服务启动: http://{Config.HOST}:{Config.PORT}")
    print("=" * 60)

    app = create_app()
    app.run(host=Config.HOST, port=Config.PORT, debug=False)
