"""
配置管理模块
集中管理所有配置项和环境变量
"""

import sys
import os
import json
from pathlib import Path
from dotenv import load_dotenv


def get_base_dir():
    """获取基础目录路径，兼容 PyInstaller 打包环境"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后，返回 exe 所在目录
        return Path(sys.executable).parent
    else:
        # 开发环境，返回 01_Backend 的上一级（项目根目录）
        return Path(__file__).resolve().parent.parent


# 项目根目录
BASE_DIR = get_base_dir()

# 加载环境变量（从 exe 所在目录或项目根目录加载）
env_file = BASE_DIR / '.env'
if env_file.exists():
    load_dotenv(env_file)
else:
    # 开发环境下尝试从 01_Backend 加载
    dev_env_file = Path(__file__).parent / '.env'
    if dev_env_file.exists():
        load_dotenv(dev_env_file)


class Config:
    """应用配置类"""

    # 项目根目录
    BASE_DIR = BASE_DIR

    # 核心目录
    RAW_DIR = BASE_DIR / "raw"
    WIKI_DIR = BASE_DIR / "wiki"
    OUTPUT_DIR = BASE_DIR / "output"
    DATA_DIR = BASE_DIR / "data"
    GRAPH_FILE = DATA_DIR / "graph.json"

    # 系统文件
    INDEX_FILE = WIKI_DIR / "index.md"
    SYSTEM_LOG_FILE = WIKI_DIR / "systemLog.md"

    # API 配置 - 从环境变量加载默认值
    KIMI_API_KEY = os.getenv("KIMI_API_KEY")
    KIMI_API_URL = os.getenv("KIMI_API_URL", "https://api.moonshot.cn/v1/chat/completions")

    # CORS 配置
    CORS_ORIGINS = ["http://localhost:3000", "http://localhost:5173"]

    # 服务器配置
    HOST = "0.0.0.0"
    PORT = 5000
    DEBUG = True

    # 任务配置
    TASK_MAX_AGE_HOURS = 24

    # 支持的文件格式
    ALLOWED_EXTENSIONS = {".md", ".txt", ".pdf", ".docx"}

    # ============ 运行时 API 配置（可由前端动态设置） ============
    # 配置文件路径
    _API_CONFIG_FILE = DATA_DIR / "api_config.json"

    # 运行时 API 配置缓存
    _runtime_api_config = None

    @classmethod
    def get_api_config(cls):
        """获取当前 API 配置（优先使用运行时配置，回退到环境变量）"""
        if cls._runtime_api_config is not None:
            return cls._runtime_api_config

        # 尝试从文件加载
        if cls._API_CONFIG_FILE.exists():
            try:
                with open(cls._API_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                cls._runtime_api_config = config
                return config
            except Exception:
                pass

        # 回退到默认配置
        return {
            "api_key": cls.KIMI_API_KEY or "",
            "api_base_url": cls.KIMI_API_URL,
            "model_name": "moonshot-v1-32k"
        }

    @classmethod
    def set_api_config(cls, api_key, api_base_url, model_name):
        """设置运行时 API 配置并持久化到文件"""
        config = {
            "api_key": api_key,
            "api_base_url": api_base_url,
            "model_name": model_name
        }
        cls._runtime_api_config = config

        # 持久化到文件
        try:
            cls.DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(cls._API_CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[Config] 保存 API 配置失败: {e}")

        return config

    @classmethod
    def get_api_key(cls):
        """获取当前 API Key"""
        return cls.get_api_config().get("api_key", "")

    @classmethod
    def get_api_url(cls):
        """获取当前 API Base URL（自动补全 /chat/completions 路径）"""
        url = cls.get_api_config().get("api_base_url", cls.KIMI_API_URL)
        # 如果 URL 不以 /chat/completions 结尾，自动追加
        if not url.endswith('/chat/completions'):
            url = url.rstrip('/') + '/chat/completions'
        return url

    @classmethod
    def get_model_name(cls):
        """获取当前模型名称"""
        return cls.get_api_config().get("model_name", "moonshot-v1-32k")


class ModelConfig:
    """AI模型配置"""

    # 模型选择阈值
    TOKEN_THRESHOLD_128K = 100000
    TOKEN_THRESHOLD_32K = 6000

    # 模型名称（保留作为默认值参考）
    MODEL_128K = "moonshot-v1-128k"
    MODEL_32K = "moonshot-v1-32k"

    # 最大输出token
    MAX_TOKENS_128K = 12000
    MAX_TOKENS_32K = 8000
    MAX_TOKENS_DEFAULT = 6000

    # 温度参数
    TEMPERATURE = 0.5

    # 超时时间（秒）
    TIMEOUT = 300  # 5分钟，给AI生成足够时间


def ensure_directories():
    """确保必要的目录存在,不存在则创建"""
    for directory in [Config.RAW_DIR, Config.WIKI_DIR, Config.OUTPUT_DIR, Config.DATA_DIR]:
        directory.mkdir(parents=True, exist_ok=True)
