"""
API路由层 (Controller Layer)
定义所有API端点
"""

from flask import Blueprint

# 创建蓝图
upload_bp = Blueprint('upload', __name__)
compile_bp = Blueprint('compile', __name__)
graph_bp = Blueprint('graph', __name__)
file_bp = Blueprint('file', __name__)
export_bp = Blueprint('export', __name__)
system_bp = Blueprint('system', __name__)
chat_bp = Blueprint('chat', __name__)
stream_bp = Blueprint('stream', __name__)
api_config_bp = Blueprint('api_config', __name__)

# 导入路由定义
from . import upload, compile, graph, file, export, system, chat, stream, chat_async, api_config

__all__ = [
    'upload_bp',
    'compile_bp',
    'graph_bp',
    'file_bp',
    'export_bp',
    'system_bp',
    'chat_bp',
    'stream_bp',
    'api_config_bp'
]
