"""
个人知识编译与智能关联网络系统 - 后端服务
基于 Flask 框架实现 RESTful API

复利工程标准: 系统提示词外置 + 自动维护索引和日志

【分层架构说明】
- app.py: 应用入口，负责初始化和启动
- config.py: 配置管理
- models/: 数据模型层 (Task, Graph, Node, Edge, FileInfo)
- dao/: 数据访问层 (FileDAO, GraphDAO, SystemDAO)
- services/: 业务逻辑层 (CompileService, GraphService, FileService, etc.)
- routes/: API路由层 (Controller)
- utils/: 工具函数
"""

from flask import Flask
from flask_cors import CORS

# 导入配置
from config import Config

# 导入服务
from services.system_service import SystemService

# 导入蓝图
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


def create_app():
    """应用工厂函数"""
    app = Flask(__name__)

    # 配置 CORS
    CORS(app, resources={r"/api/*": {"origins": Config.CORS_ORIGINS}})

    # 注册蓝图
    app.register_blueprint(upload_bp)
    app.register_blueprint(compile_bp)
    app.register_blueprint(graph_bp)
    app.register_blueprint(file_bp)
    app.register_blueprint(export_bp)
    app.register_blueprint(system_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(stream_bp)
    app.register_blueprint(api_config_bp)

    # 应用启动前确保目录和系统文件存在
    @app.before_request
    def before_request():
        SystemService.initialize()

    return app


# 创建应用实例
app = create_app()


if __name__ == "__main__":
    # 初始化系统
    SystemService.initialize()

    # 打印启动信息
    print("=" * 60)
    print("个人知识编译与智能关联网络系统 - 后端服务")
    print("=" * 60)
    print(f"项目根目录: {Config.BASE_DIR}")
    print(f"raw 目录: {Config.RAW_DIR}")
    print(f"wiki 目录: {Config.WIKI_DIR}")
    print(f"output 目录: {Config.OUTPUT_DIR}")
    print(f"data 目录: {Config.DATA_DIR}")
    print("=" * 60)
    print("【分层架构】")
    print("  config.py       - 配置管理")
    print("  models/         - 数据模型层")
    print("  dao/            - 数据访问层")
    print("  services/       - 业务逻辑层")
    print("  routes/         - API路由层")
    print("  utils/          - 工具函数")
    print("=" * 60)
    print("【复利工程标准】")
    print(f"  系统索引: {Config.INDEX_FILE}")
    print(f"  系统日志: {Config.SYSTEM_LOG_FILE}")
    print(f"  提示词目录: {Config.BASE_DIR / '01_Backend' / 'prompts'}")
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

    # 启动 Flask 开发服务器
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
