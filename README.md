# 📚 星云个人知识编译与智能关联网络系统

> 基于复利工程标准的智能知识管理系统 —— 将零散信息转化为结构化的可复利知识资产

<p align="center">
  <img src="https://img.shields.io/badge/Vue-3.4.27-4FC08D?logo=vue.js" alt="Vue">
  <img src="https://img.shields.io/badge/Flask-3.0.0-000000?logo=flask" alt="Flask">
  <img src="https://img.shields.io/badge/AI-多模型兼容-FF6B6B" alt="AI">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python" alt="Python">
</p>

## 🌟 核心特性

| 特性 | 描述 |
|------|------|
| **🤖 AI 知识编译** | 基于 AI 大模型将文档自动原子化为单一概念节点 |
| **🔗 双向链接** | 支持 `[[概念名]]` 语法构建知识图谱 |
| **📊 可视化图谱** | 使用 D3.js 和 AntV G6 交互式展示知识关联网络 |
| **🔄 自动维护** | 系统自动更新索引和日志，无需人工干预 |
| **💬 AI 对话** | 基于知识库内容的智能问答，支持流式输出 |
| **📤 知识导出** | 支持多节点合并导出为 Markdown / PDF |
| **⚡ 异步编译** | 大文件后台处理，不阻塞前端操作 |
| **🛡️ 事务回滚** | 编译失败自动清理，保证数据一致性 |
| **🌐 多模型兼容** | 支持 Kimi、OpenAI、智谱、通义等 OpenAI 格式 API |
| **⚙️ 前端配置** | 支持通过前端设置界面动态配置 API Key 和模型 |

## 📁 项目结构

```
WikiSystem-Dev/
├── 📂 01_Backend/           # Flask 后端服务
│   ├── app.py               # 主应用入口（开发环境）
│   ├── app_prod.py          # 生产环境入口
│   ├── config.py            # 配置管理（运行时 API 配置）
│   ├── requirements.txt     # Python 依赖
│   ├── .env.example         # 环境变量模板
│   │
│   ├── 📂 routes/           # API 路由
│   │   ├── api_config.py    # API 配置管理
│   │   ├── chat.py          # AI 对话接口
│   │   ├── chat_async.py    # 异步对话接口
│   │   ├── compile.py       # 知识编译接口
│   │   ├── export.py        # 文档导出接口
│   │   ├── file.py          # 文件管理接口
│   │   ├── graph.py         # 知识图谱接口
│   │   ├── stream.py        # 流式输出接口
│   │   ├── system.py        # 系统管理接口
│   │   └── upload.py        # 文件上传接口
│   │
│   ├── 📂 services/         # 业务逻辑
│   │   ├── ai_service.py          # AI 模型调用服务
│   │   ├── chat_wiki_compiler.py  # 对话式知识编译
│   │   ├── compile_service.py     # 编译服务
│   │   ├── graph_service.py       # 图谱生成服务
│   │   ├── output_export_service.py # 导出服务（MD/PDF）
│   │   ├── session_manager.py     # 会话管理
│   │   └── ...
│   │
│   ├── 📂 dao/              # 数据访问层
│   └── 📂 prompts/          # AI 提示词配置
│
├── 📂 02_Frontend/          # Vue 3 前端应用
│   ├── src/
│   │   ├── components/      # Vue 组件
│   │   │   ├── AiChatPanel.vue        # AI 对话面板（流式）
│   │   │   ├── CompilationStatusBar.vue # 编译状态栏
│   │   │   ├── FileTree.vue           # 文件树管理
│   │   │   ├── FloatingUploadBtn.vue  # 悬浮上传按钮
│   │   │   ├── GraphView.vue          # 知识图谱可视化
│   │   │   ├── PreviewPanel.vue       # Markdown 预览
│   │   │   ├── SettingsDialog.vue     # 系统设置对话框
│   │   │   └── UploadButton.vue       # 上传按钮
│   │   ├── utils/
│   │   │   └── theme.js               # 主题切换
│   │   ├── api.js           # API 接口封装
│   │   └── main.js          # 入口文件
│   ├── package.json
│   └── vite.config.js
│
├── 📂 raw/                  # 原始文档存储
├── 📂 wiki/                 # 原子化知识节点 (Markdown)
│   ├── index.md             # 自动维护的全局索引
│   └── systemLog.md         # 系统操作日志
├── 📂 output/               # 导出文件目录（MD / PDF）
├── 📂 data/                 # 数据文件
│   ├── api_config.json      # 运行时 API 配置（敏感，不提交）
│   └── graph.json           # 图谱缓存
├── 📂 docs/                 # 项目文档
├── 📂 dependencies/         # 系统依赖（GTK3 等）
├── build.bat                # Windows 打包脚本
├── build.spec               # PyInstaller 配置
└── .gitignore               # Git 忽略配置
```

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone <your-repo-url>
cd WikiSystem-Dev
```

### 2. 后端配置

```bash
# 进入后端目录
cd 01_Backend

# 创建虚拟环境
python -m venv .venv

# 激活虚拟环境 (Windows)
.venv\Scripts\activate

# 激活虚拟环境 (Mac/Linux)
# source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量（可选，也可通过前端设置界面配置）
copy .env.example .env
# 编辑 .env 文件，填写你的 API Key
```

### 3. 前端配置

```bash
# 进入前端目录
cd 02_Frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

### 4. 启动服务

```bash
# 后端服务 (端口 5000)
cd 01_Backend
python app.py

# 前端服务 (端口 5173) - 在另一个终端
cd 02_Frontend
npm run dev
```

访问 **http://localhost:5173** 开始使用！

## 🔧 环境变量配置

在 `01_Backend/.env` 文件中配置以下变量：

```env
# AI API Key（可选，可通过前端设置界面配置）
# 如果在前端设置中填写了 API Key，则优先使用前端配置
KIMI_API_KEY=sk-your-api-key-here

# AI API Base URL（可选，可通过前端设置界面配置）
# 默认值: https://api.moonshot.cn/v1/chat/completions
# 兼容 OpenAI 格式的 API 均可使用，如:
#   OpenAI: https://api.openai.com/v1/chat/completions
#   智谱:   https://open.bigmodel.cn/api/paas/v4/chat/completions
#   通义:   https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions
KIMI_API_URL=https://api.moonshot.cn/v1/chat/completions
```

> ⚠️ **重要**: 不要将 `.env` 和 `data/api_config.json` 文件提交到 Git！项目已配置 `.gitignore` 自动忽略这些敏感文件。
>
> 💡 **提示**: 你可以通过前端界面右上角的 **设置** 按钮动态配置 API Key、Base URL 和模型名称，配置会自动保存。

## 📖 使用指南

### 知识摄入流程

1. **上传文档** - 支持 `.md`, `.txt`, `.pdf`, `.docx` 格式
2. **AI 编译** - 系统自动将文档原子化为概念节点，生成双向链接
3. **查看图谱** - 在可视化界面浏览知识关联网络
4. **智能对话** - 基于知识库内容进行流式问答
5. **导出知识** - 选择节点导出为 Markdown 或 PDF 文件

### 复利工程标准

本系统遵循复利工程标准设计：

- **单一事实来源**: 所有知识节点存储为 Markdown 文件
- **双向链接**: `[[概念名]]` 语法自动构建关联
- **自动维护**: 系统自动更新 `index.md` 和 `systemLog.md`
- **事务支持**: 编译失败自动回滚，保证数据一致性
- **图谱更新策略**: 增量编译与全量更新相结合

### API 接口

| 接口 | 方法 | 描述 |
|------|------|------|
| `/api/upload` | POST | 文件上传与解析 |
| `/api/compile` | POST | 同步知识编译 |
| `/api/compile/async` | POST | 异步知识编译 |
| `/api/compile/status/<id>` | GET | 查询编译任务状态 |
| `/api/graph` | GET | 获取知识图谱数据 |
| `/api/wiki/list` | GET | 获取知识节点列表 |
| `/api/wiki/read` | POST | 读取节点内容 |
| `/api/export` | POST | 导出知识节点（MD / PDF） |
| `/api/chat` | POST | AI 对话（非流式） |
| `/api/chat/stream` | POST | AI 对话（流式输出） |
| `/api/config` | GET/POST | 运行时 API 配置管理 |
| `/api/system` | GET | 系统状态信息 |

## 🛠️ 技术栈

### 前端
- **Vue 3** - 渐进式 JavaScript 框架
- **Vite** - 下一代前端构建工具
- **D3.js** - 力导向图数据可视化
- **AntV G6** - 图可视化引擎
- **Marked** - Markdown 解析器
- **Highlight.js** - 代码高亮
- **Axios** - HTTP 客户端

### 后端
- **Flask 3.0** - Python Web 框架
- **Flask-CORS** - 跨域支持
- **多模型兼容** - Kimi / OpenAI / 智谱 / 通义等
- **PyPDF2** - PDF 解析
- **python-docx** - Word 文档解析
- **ReportLab** - PDF 导出

### 打包部署
- **PyInstaller** - Python 应用打包
- **Inno Setup** - Windows 安装程序制作

## 📸 功能预览

<p align="center">
  <i>知识图谱可视化 - 展示概念间的关联关系</i>
</p>

<p align="center">
  <i>AI 对话面板 - 基于知识库的流式智能问答</i>
</p>

<p align="center">
  <i>文件管理 - 原始文档与知识节点的统一管理</i>
</p>

<p align="center">
  <i>系统设置 - 动态配置 API Key 与模型</i>
</p>

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request！

1. Fork 本仓库
2. 创建你的功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

## 📝 许可证

本项目采用 [MIT](LICENSE) 许可证。

## 🙏 致谢

- [Andrej Karpathy](https://karpathy.ai/) - LLM 个人知识库方法论
- [月之暗面](https://www.moonshot.cn/) - Kimi 大语言模型
- [OpenAI](https://openai.com/) - GPT 系列模型与 API 标准
- [Vue.js Team](https://vuejs.org/) - 优秀的前端框架
- [Flask Team](https://flask.palletsprojects.com/) - 轻量级 Python Web 框架
- [AntV](https://g6.antv.antgroup.com/) - 图可视化引擎

---

<p align="center">
  用 ❤️ 构建 | 让知识复利增长
</p>
