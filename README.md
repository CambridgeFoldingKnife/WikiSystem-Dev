# 📚 个人知识编译与智能关联网络系统

> 基于复利工程标准的智能知识管理系统 —— 将零散信息转化为结构化的可复利知识资产

<p align="center">
  <img src="https://img.shields.io/badge/Vue-3.4.27-4FC08D?logo=vue.js" alt="Vue">
  <img src="https://img.shields.io/badge/Flask-3.0.0-000000?logo=flask" alt="Flask">
  <img src="https://img.shields.io/badge/Kimi-AI-FF6B6B" alt="Kimi AI">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python" alt="Python">
</p>

## 🌟 核心特性

| 特性 | 描述 |
|------|------|
| **🤖 AI 知识编译** | 基于 Kimi API 将文档自动原子化为单一概念节点 |
| **🔗 双向链接** | 支持 `[[概念名]]` 语法构建知识图谱 |
| **📊 可视化图谱** | 使用 D3.js 交互式展示知识关联网络 |
| **🔄 自动维护** | 系统自动更新索引和日志，无需人工干预 |
| **💬 AI 对话** | 基于知识库内容的智能问答 |
| **📤 知识导出** | 支持多节点合并导出为 Markdown |
| **⚡ 异步编译** | 大文件后台处理，不阻塞前端操作 |
| **🛡️ 事务回滚** | 编译失败自动清理，保证数据一致性 |

## 📁 项目结构

```
WikiSystem-Dev/
├── 📂 01_Backend/           # Flask 后端服务
│   ├── app.py               # 主应用入口
│   ├── requirements.txt     # Python 依赖
│   ├── .env.example         # 环境变量模板
│   └── prompts/             # AI 提示词配置
│       ├── compile_prompt.md
│       └── maintenance_rules.md
│
├── 📂 02_Frontend/          # Vue 3 前端应用
│   ├── src/
│   │   ├── components/      # Vue 组件
│   │   │   ├── GraphView.vue      # 知识图谱可视化
│   │   │   ├── AiChatPanel.vue    # AI 对话面板
│   │   │   ├── FileTree.vue       # 文件树管理
│   │   │   ├── PreviewPanel.vue   # Markdown 预览
│   │   │   └── CompilationStatusBar.vue  # 编译状态
│   │   ├── api.js           # API 接口封装
│   │   └── main.js          # 入口文件
│   ├── package.json
│   └── vite.config.js
│
├── 📂 raw/                  # 原始文档存储
├── 📂 wiki/                 # 原子化知识节点 (Markdown)
│   ├── index.md             # 自动维护的全局索引
│   └── systemLog.md         # 系统操作日志
├── 📂 output/               # 导出文件目录
├── 📂 data/                 # 数据文件
│   └── graph.json           # 图谱缓存
├── 📂 docs/                 # 项目文档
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

# 配置环境变量
copy .env.example .env
# 编辑 .env 文件，填入你的 Kimi API Key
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

访问 http://localhost:5173 开始使用！

## 🔧 环境变量配置

在 `01_Backend/.env` 文件中配置以下变量：

```env
# 必填: 月之暗面 Kimi API Key
# 获取地址: https://platform.moonshot.cn/
KIMI_API_KEY=sk-your-api-key-here
```

> ⚠️ **重要**: 不要将 `.env` 文件提交到 Git！项目已配置 `.gitignore` 自动忽略该文件。

## 📖 使用指南

### 知识摄入流程

1. **上传文档** - 支持 `.md`, `.txt`, `.pdf`, `.docx` 格式
2. **AI 编译** - 系统自动将文档原子化为概念节点
3. **查看图谱** - 在可视化界面浏览知识关联
4. **智能对话** - 基于知识库内容进行问答

### 复利工程标准

本系统遵循复利工程标准设计：

- **单一事实来源**: 所有知识节点存储为 Markdown 文件
- **双向链接**: `[[概念名]]` 语法自动构建关联
- **自动维护**: 系统自动更新 `index.md` 和 `systemLog.md`
- **事务支持**: 编译失败自动回滚，保证数据一致性

### API 接口

| 接口 | 方法 | 描述 |
|------|------|------|
| `/api/upload` | POST | 文件上传与解析 |
| `/api/compile` | POST | 同步知识编译 |
| `/api/compile/async` | POST | 异步知识编译 |
| `/api/compile/status/<id>` | GET | 查询编译任务状态 |
| `/api/graph` | GET | 获取知识图谱数据 |
| `/api/wiki/list` | GET | 获取知识节点列表 |
| `/api/export` | POST | 导出知识节点 |

## 🛠️ 技术栈

### 前端
- **Vue 3** - 渐进式 JavaScript 框架
- **Vite** - 下一代前端构建工具
- **D3.js** - 数据可视化库
- **Marked** - Markdown 解析器
- **Highlight.js** - 代码高亮
- **Axios** - HTTP 客户端

### 后端
- **Flask** - Python Web 框架
- **Flask-CORS** - 跨域支持
- **Kimi API** - 月之暗面大模型接口
- **PyPDF2** - PDF 解析
- **python-docx** - Word 文档解析

## 📸 功能预览

<p align="center">
  <i>知识图谱可视化 - 展示概念间的关联关系</i>
</p>

<p align="center">
  <i>AI 对话面板 - 基于知识库的智能问答</i>
</p>

<p align="center">
  <i>文件管理 - 原始文档与知识节点的统一管理</i>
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
- [Vue.js Team](https://vuejs.org/) - 优秀的前端框架
- [Flask Team](https://flask.palletsprojects.com/) - 轻量级 Python Web 框架

---

<p align="center">
  用 ❤️ 构建 | 让知识复利增长
</p>
