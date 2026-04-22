"""
个人知识编译与智能关联网络系统 - 后端服务
基于 Flask 框架实现 RESTful API

复利工程标准: 系统提示词外置 + 自动维护索引和日志
"""

import os
import json
import re
import hashlib
from pathlib import Path
from datetime import datetime

from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from dotenv import load_dotenv
import requests

# 加载环境变量
load_dotenv()

# 导入系统提示词模块
from prompts import COMPILE_PROMPT, MAINTENANCE_RULES, get_compile_prompt

# 导入异步任务支持
import threading
import time
import uuid

# 初始化 Flask 应用
app = Flask(__name__)
# 配置 CORS,允许前端 localhost:3000 访问
CORS(app, resources={r"/api/*": {"origins": ["http://localhost:3000", "http://localhost:5173"]}})

# 获取项目根目录 (01_Backend 的上一级)
BASE_DIR = Path(__file__).resolve().parent.parent

# 定义核心目录
RAW_DIR = BASE_DIR / "raw"
WIKI_DIR = BASE_DIR / "wiki"
OUTPUT_DIR = BASE_DIR / "output"
DATA_DIR = BASE_DIR / "data"
GRAPH_FILE = DATA_DIR / "graph.json"

# 定义系统文件
INDEX_FILE = WIKI_DIR / "index.md"
SYSTEM_LOG_FILE = WIKI_DIR / "systemLog.md"

# ==================== 异步编译任务管理 ====================

# 任务存储 (内存中，重启后丢失)
# 生产环境建议使用 Redis 或数据库
_compile_tasks = {}
_compile_tasks_lock = threading.Lock()


def create_compile_task(text_content, source_file=""):
    """
    创建新的编译任务
    
    Returns:
        task_id: 任务唯一标识
    """
    task_id = str(uuid.uuid4())[:8]  # 使用短ID便于显示
    
    task = {
        "id": task_id,
        "status": "pending",  # pending / processing / completed / failed
        "progress": 0,
        "current_step": "等待开始...",
        "text_content": text_content,
        "source_file": source_file,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "result": None,
        "error": None
    }
    
    with _compile_tasks_lock:
        _compile_tasks[task_id] = task
    
    print(f"[Task] 创建编译任务: {task_id}")
    return task_id


def update_task_status(task_id, status=None, progress=None, current_step=None, result=None, error=None):
    """更新任务状态"""
    with _compile_tasks_lock:
        if task_id not in _compile_tasks:
            return False
        
        task = _compile_tasks[task_id]
        
        if status is not None:
            task["status"] = status
        if progress is not None:
            task["progress"] = progress
        if current_step is not None:
            task["current_step"] = current_step
        if result is not None:
            task["result"] = result
        if error is not None:
            task["error"] = error
        
        task["updated_at"] = datetime.now().isoformat()
        
        print(f"[Task] {task_id}: {status} ({progress}%) - {current_step}")
        return True


def get_task_status(task_id):
    """获取任务状态"""
    with _compile_tasks_lock:
        task = _compile_tasks.get(task_id)
        if task:
            # 返回副本，避免外部修改
            return {
                "id": task["id"],
                "status": task["status"],
                "progress": task["progress"],
                "current_step": task["current_step"],
                "created_at": task["created_at"],
                "updated_at": task["updated_at"],
                "result": task["result"],
                "error": task["error"]
            }
        return None


def get_active_tasks():
    """获取所有活跃任务 (pending 或 processing)"""
    with _compile_tasks_lock:
        active = []
        for task_id, task in _compile_tasks.items():
            if task["status"] in ["pending", "processing"]:
                active.append({
                    "id": task["id"],
                    "status": task["status"],
                    "progress": task["progress"],
                    "current_step": task["current_step"],
                    "source_file": task["source_file"],
                    "created_at": task["created_at"]
                })
        return active


def cleanup_old_tasks(max_age_hours=24):
    """清理过期的已完成任务"""
    with _compile_tasks_lock:
        now = datetime.now()
        to_remove = []
        
        for task_id, task in _compile_tasks.items():
            if task["status"] in ["completed", "failed"]:
                updated = datetime.fromisoformat(task["updated_at"])
                age = (now - updated).total_seconds() / 3600
                if age > max_age_hours:
                    to_remove.append(task_id)
        
        for task_id in to_remove:
            del _compile_tasks[task_id]
            print(f"[Task] 清理过期任务: {task_id}")


def run_compile_task(task_id, text_content, source_file):
    """
    在后台线程中执行编译任务
    """
    def task_worker():
        try:
            print(f"[Task] 开始执行编译任务: {task_id}")
            
            # 更新状态：开始分析
            update_task_status(
                task_id, 
                status="processing", 
                progress=10, 
                current_step="分析内容结构，识别核心概念..."
            )
            time.sleep(0.5)  # 短暂延迟让用户看到进度
            
            # 获取现有节点
            existing_graph = build_graph_from_wiki()
            
            # 更新状态：AI编译中
            update_task_status(
                task_id,
                progress=30,
                current_step="AI 正在原子化内容，拆分为单一概念节点..."
            )
            
            # 调用 Kimi API
            graph_data = call_kimi_api(text_content, existing_nodes=existing_graph.get("nodes", []))
            
            if "nodes" not in graph_data:
                raise Exception("API 返回数据格式不正确,缺少 nodes")
            
            # 记录分析信息
            analysis = graph_data.get("analysis", {})
            total_concepts = analysis.get("total_concepts", len(graph_data["nodes"]))
            
            # 更新状态：保存文件
            update_task_status(
                task_id,
                progress=60,
                current_step=f"生成 {total_concepts} 个概念节点文件..."
            )
            
            # 事务跟踪
            transaction_log = {
                "raw_file": RAW_DIR / source_file if source_file else None,
                "wiki_files_created": [],
                "backlinks_added": [],
                "index_updated": False,
                "log_appended": False
            }
            
            created_files = []
            new_nodes_info = []
            
            for node in graph_data["nodes"]:
                node_id = sanitize_filename(node.get("id", "untitled"))
                content = node.get("content", "")
                tags = extract_tags_from_content(content)
                
                file_path = WIKI_DIR / f"{node_id}.md"
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)
                
                transaction_log["wiki_files_created"].append(file_path)
                created_files.append(node_id)
                new_nodes_info.append({
                    "id": node_id,
                    "label": node.get("label", node_id),
                    "tags": tags
                })
                
                # 添加反向链接
                wikilinks = extract_wikilinks(content)
                target_ids = [link[0] for link in wikilinks]
                if target_ids:
                    add_backlinks(node_id, target_ids)
                    transaction_log["backlinks_added"].append({"source": node_id, "targets": target_ids})
            
            # 更新状态：重建图谱
            update_task_status(
                task_id,
                progress=75,
                current_step="重建知识图谱，解析双向链接..."
            )
            
            full_graph = build_graph_from_wiki()
            save_graph(full_graph)
            
            # 更新状态：更新索引
            update_task_status(
                task_id,
                progress=85,
                current_step="更新全局索引和系统日志..."
            )
            
            update_index_md(new_nodes=new_nodes_info)
            transaction_log["index_updated"] = True
            
            append_system_log("ingest", {
                "源文件": source_file or "未知",
                "生成节点": ", ".join(created_files),
                "节点数量": len(created_files),
                "新增连接": len(graph_data.get("new_links", []))
            })
            transaction_log["log_appended"] = True
            
            # 统计
            total_edges = len(full_graph["edges"])
            new_node_edges = sum(
                1 for e in full_graph["edges"]
                if e["source"] in created_files or e["target"] in created_files
            )
            
            # 完成任务
            update_task_status(
                task_id,
                status="completed",
                progress=100,
                current_step="编译完成！",
                result={
                    "nodes_count": len(graph_data["nodes"]),
                    "edges_count": new_node_edges,
                    "total_edges": total_edges,
                    "created_files": created_files,
                    "analysis": analysis
                }
            )
            
            print(f"[Task] 编译任务完成: {task_id}, 生成 {len(created_files)} 个节点")
            
        except Exception as e:
            error_msg = str(e)
            print(f"[Task] 编译任务失败: {task_id}, 错误: {error_msg}")
            
            # 回滚操作
            try:
                # 删除已创建的 wiki 文件
                for wiki_file in transaction_log.get("wiki_files_created", []):
                    if wiki_file.exists():
                        wiki_file.unlink()
                
                # 删除 raw 文件
                raw_file = transaction_log.get("raw_file")
                if raw_file and raw_file.exists():
                    raw_file.unlink()
                
                # 重建图谱
                full_graph = build_graph_from_wiki()
                save_graph(full_graph)
                
                # 记录错误日志
                append_system_log("error", {
                    "操作": "异步知识编译",
                    "源文件": source_file or "未知",
                    "错误信息": error_msg,
                    "状态": "❌ 失败(已回滚)"
                })
                
            except Exception as rollback_err:
                print(f"[Task] 回滚失败: {rollback_err}")
            
            # 更新任务状态为失败
            update_task_status(
                task_id,
                status="failed",
                progress=0,
                current_step="编译失败",
                error=error_msg
            )
    
    # 启动后台线程
    thread = threading.Thread(target=task_worker, daemon=True)
    thread.start()


def ensure_directories():
    """确保必要的目录存在,不存在则创建"""
    for directory in [RAW_DIR, WIKI_DIR, OUTPUT_DIR, DATA_DIR]:
        directory.mkdir(parents=True, exist_ok=True)


def load_graph():
    """加载图谱数据,如果文件不存在则返回空结构"""
    if GRAPH_FILE.exists():
        with open(GRAPH_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"nodes": [], "edges": []}


def save_graph(graph_data):
    """保存图谱数据到 graph.json"""
    with open(GRAPH_FILE, "w", encoding="utf-8") as f:
        json.dump(graph_data, f, ensure_ascii=False, indent=2)


def sanitize_filename(name):
    """规范化文件名,移除非法字符"""
    # 移除 Windows 文件名非法字符
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    # 限制长度
    name = name[:50].strip()
    if not name:
        name = "untitled"
    return name


def extract_wikilinks(content):
    """
    从 Markdown 内容中提取双向链接 [[...]]
    返回: [(链接目标, 显示文本), ...]
    """
    # 匹配 [[目标]] 或 [[目标|显示文本]] 格式
    pattern = r'\[\[([^\]|]+)(?:\|([^\]]+))?\]\]'
    matches = re.findall(pattern, content)
    # 返回 (目标, 显示文本) 元组列表
    return [(m[0].strip(), m[1].strip() if m[1] else m[0].strip()) for m in matches]


def build_graph_from_wiki():
    """
    从 wiki/ 目录下的所有 MD 文件构建图谱
    解析 [[...]] 双向链接作为 edges
    这是复利工程的核心：单一事实来源 (MD文件内容)
    """
    nodes = []
    edges = []
    node_ids = set()
    
    if not WIKI_DIR.exists():
        return {"nodes": nodes, "edges": edges}
    
    # 第一遍：收集所有节点
    for md_file in WIKI_DIR.glob("*.md"):
        node_id = md_file.stem
        node_ids.add(node_id)
        
        # 读取文件内容
        try:
            with open(md_file, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception:
            content = ""
        
        # 提取标签（第一行标题或文件名）
        title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
        label = title_match.group(1) if title_match else node_id
        
        nodes.append({
            "id": node_id,
            "label": label,
            "content": content,
            "type": "circle",
            "size": 50,
            "style": {}
        })
    
    # 第二遍：解析双向链接创建 edges
    for node in nodes:
        wikilinks = extract_wikilinks(node["content"])
        
        for target, display_text in wikilinks:
            # 只创建指向存在的文件的链接
            if target in node_ids:
                edges.append({
                    "source": node["id"],
                    "target": target,
                    "label": display_text if display_text != target else "关联"
                })
    
    return {"nodes": nodes, "edges": edges}


# ==================== 复利工程标准: 系统维护函数 ====================

def ensure_system_files():
    """
    确保系统文件存在 (index.md 和 systemLog.md)
    如果不存在则创建初始版本
    """
    # 创建 index.md
    if not INDEX_FILE.exists():
        initial_index = """---
tags: [索引, 导航]
created_date: {date}
updated_date: {date}
alias: [目录, 全局索引]
---

# 全局索引

> 本文件由系统自动维护，请勿手动修改

## 最近更新

_暂无内容_

## 按主题分类

### 未分类
_暂无内容_

## 统计

- 总节点数: 0
- 总连接数: 0
- 最后更新: {datetime}
""".format(date=datetime.now().strftime("%Y-%m-%d"), 
           datetime=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        
        with open(INDEX_FILE, "w", encoding="utf-8") as f:
            f.write(initial_index)
        print(f"[System] 创建 {INDEX_FILE}")

    # 创建 systemLog.md
    if not SYSTEM_LOG_FILE.exists():
        initial_log = """---
tags: [日志, 系统]
created_date: {date}
alias: [系统日志, 操作记录]
---

# 系统日志

> 本文件由系统自动维护，只追加、不修改、不删除历史记录

## 时间线

### {date}

#### {time} - 系统初始化
- **操作**: 系统启动
- **状态**: ✅ 成功
- **备注**: index.md 和 systemLog.md 已创建

""".format(date=datetime.now().strftime("%Y-%m-%d"),
           time=datetime.now().strftime("%H:%M:%S"))
        
        with open(SYSTEM_LOG_FILE, "w", encoding="utf-8") as f:
            f.write(initial_log)
        print(f"[System] 创建 {SYSTEM_LOG_FILE}")


def update_index_md(new_nodes=None, deleted_nodes=None):
    """
    更新全局索引文件 index.md
    
    Args:
        new_nodes: 新增的节点列表 [{"id": "", "label": "", "tags": []}]
        deleted_nodes: 删除的节点ID列表
    """
    try:
        ensure_system_files()
        
        # 重新构建整个索引 (简单但可靠的方法)
        graph_data = build_graph_from_wiki()
        
        # 按主题分类
        categories = {}
        uncategorized = []
        
        for node in graph_data["nodes"]:
            # 跳过系统文件
            if node["id"] in ["index", "systemLog"]:
                continue
                
            # 从 content 中提取 tags
            tags = extract_tags_from_content(node.get("content", ""))
            
            if tags:
                main_tag = tags[0]  # 使用第一个 tag 作为主分类
                if main_tag not in categories:
                    categories[main_tag] = []
                categories[main_tag].append(node)
            else:
                uncategorized.append(node)
        
        # 生成索引内容
        now = datetime.now()
        index_content = f"""---
tags: [索引, 导航]
created_date: {now.strftime("%Y-%m-%d")}
updated_date: {now.strftime("%Y-%m-%d")}
alias: [目录, 全局索引]
---

# 全局索引

> 本文件由系统自动维护，请勿手动修改
> 最后更新: {now.strftime("%Y-%m-%d %H:%M:%S")}

## 最近更新

"""
        
        # 添加最近更新的节点 (如果有)
        if new_nodes:
            for node in new_nodes:
                tags_str = ", ".join(node.get("tags", []))
                index_content += f"- [[{node['id']}]] - {now.strftime("%Y-%m-%d")} ({tags_str})\n"
        else:
            index_content += "_见下方分类_\n"
        
        index_content += "\n## 按主题分类\n"
        
        # 按分类添加节点
        for category, nodes in sorted(categories.items()):
            index_content += f"\n### {category}\n"
            for node in sorted(nodes, key=lambda x: x["id"]):
                # 提取简短描述 (第一行非标题内容)
                desc = extract_brief_description(node.get("content", ""))
                index_content += f"- [[{node['id']}]] - {desc}\n"
        
        # 未分类
        if uncategorized:
            index_content += "\n### 未分类\n"
            for node in sorted(uncategorized, key=lambda x: x["id"]):
                desc = extract_brief_description(node.get("content", ""))
                index_content += f"- [[{node['id']}]] - {desc}\n"
        
        # 统计信息
        index_content += f"""
## 统计

- 总节点数: {len(graph_data["nodes"])}
- 总连接数: {len(graph_data["edges"])}
- 最后更新: {now.strftime("%Y-%m-%d %H:%M:%S")}
"""
        
        # 写入文件
        with open(INDEX_FILE, "w", encoding="utf-8") as f:
            f.write(index_content)
        
        print(f"[Index] 已更新 {INDEX_FILE}")
        
    except Exception as e:
        print(f"[Index] 更新失败: {e}")


def append_system_log(operation_type, details):
    """
    追加系统日志
    
    Args:
        operation_type: 操作类型 (ingest/delete/query/maintain/error)
        details: 详情字典
    """
    try:
        ensure_system_files()
        
        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")
        
        # 读取现有内容
        with open(SYSTEM_LOG_FILE, "r", encoding="utf-8") as f:
            existing_content = f.read()
        
        # 构建日志条目
        operation_names = {
            "ingest": "知识摄入",
            "delete": "节点删除",
            "query": "图谱查询",
            "maintain": "系统维护",
            "error": "系统错误"
        }
        
        log_entry = f"""#### {time_str} - {operation_names.get(operation_type, operation_type)}
"""
        
        for key, value in details.items():
            log_entry += f"- **{key}**: {value}\n"
        
        log_entry += f"- **状态**: {details.get('status', '✅ 成功')}\n\n"
        
        # 插入到正确的日期位置
        if f"### {date_str}" in existing_content:
            # 在现有日期下追加
            existing_content = existing_content.replace(
                f"### {date_str}\n",
                f"### {date_str}\n\n{log_entry}"
            )
        else:
            # 创建新的日期标题
            new_section = f"""### {date_str}

{log_entry}"""
            # 插入到 ## 时间线 之后
            existing_content = existing_content.replace(
                "## 时间线\n",
                f"## 时间线\n\n{new_section}"
            )
        
        # 写入文件
        with open(SYSTEM_LOG_FILE, "w", encoding="utf-8") as f:
            f.write(existing_content)
        
        print(f"[Log] 已追加日志: {operation_type}")
        
    except Exception as e:
        print(f"[Log] 写入失败: {e}")


def extract_tags_from_content(content):
    """从 YAML Frontmatter 提取 tags"""
    try:
        # 匹配 YAML Frontmatter
        yaml_match = re.search(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
        if yaml_match:
            yaml_content = yaml_match.group(1)
            # 匹配 tags 行
            tags_match = re.search(r'tags:\s*\[(.*?)\]', yaml_content)
            if tags_match:
                tags_str = tags_match.group(1)
                # 解析 tags 列表
                tags = [t.strip().strip('"').strip("'") for t in tags_str.split(",")]
                return [t for t in tags if t]
    except Exception:
        pass
    return []


def extract_brief_description(content, max_length=50):
    """提取简短描述 (从第一行非标题内容)"""
    try:
        # 移除 YAML Frontmatter
        content = re.sub(r'^---\s*\n.*?\n---\s*\n', '', content, flags=re.DOTALL)
        
        # 查找第一个非空、非标题的行
        lines = content.split('\n')
        for line in lines:
            line = line.strip()
            if line and not line.startswith('#') and not line.startswith('---'):
                # 清理 Markdown 标记
                line = re.sub(r'\[\[(.*?)\]\]', r'\1', line)  # 移除双向链接标记
                line = re.sub(r'[*_`]', '', line)  # 移除强调标记
                if len(line) > max_length:
                    line = line[:max_length] + "..."
                return line
    except Exception:
        pass
    return "暂无描述"


def add_backlinks(source_id, target_ids):
    """
    添加反向链接
    当概念 A 链接到 B 时,确保 B 也链接回 A
    
    Args:
        source_id: 源概念 ID
        target_ids: 目标概念 ID 列表
    """
    try:
        for target_id in target_ids:
            target_file = WIKI_DIR / f"{target_id}.md"
            if target_file.exists():
                with open(target_file, "r", encoding="utf-8") as f:
                    content = f.read()
                
                # 检查是否已存在反向链接
                backlink_pattern = f"\\[\\[{re.escape(source_id)}\\]\\]"
                if not re.search(backlink_pattern, content):
                    # 在文件末尾添加反向链接
                    if not content.endswith('\n'):
                        content += '\n'
                    
                    content += f"\n## 相关概念\n\n- [[{source_id}]]\n"
                    
                    with open(target_file, "w", encoding="utf-8") as f:
                        f.write(content)
                    
                    print(f"[Backlink] {target_id} -> {source_id}")
        
    except Exception as e:
        print(f"[Backlink] 添加失败: {e}")


def extract_text_from_pdf(file_path):
    """从 PDF 文件提取文本内容"""
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(str(file_path))
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        return text.strip()
    except Exception as e:
        raise Exception(f"PDF 解析失败: {str(e)}")


def extract_text_from_docx(file_path):
    """从 DOCX 文件提取文本内容"""
    try:
        from docx import Document
        doc = Document(str(file_path))
        text = ""
        for para in doc.paragraphs:
            text += para.text + "\n"
        return text.strip()
    except Exception as e:
        raise Exception(f"DOCX 解析失败: {str(e)}")


def extract_text_from_md(file_path):
    """从 Markdown 文件读取文本内容"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception as e:
        raise Exception(f"MD 读取失败: {str(e)}")


def call_kimi_api(text_content, existing_nodes=None):
    """
    调用月之暗面 Kimi API 进行知识原子化处理
    
    Args:
        text_content: 要编译的原始文本
        existing_nodes: 已存在的节点列表，用于检查重复
    
    Returns:
        包含 nodes 和 new_links 的字典
    """
    api_key = os.getenv("KIMI_API_KEY")
    if not api_key:
        raise Exception("未配置 KIMI_API_KEY,请在 .env 文件中设置")

    # 【优化】检查内容长度，使用更强的模型确保原子化质量
    # 估算 token 数量（中文字符按 1:1，英文按 1:0.5）
    text_length = len(text_content)
    estimated_tokens = text_length * 0.8  # 粗略估计
    
    # 【优化】默认使用32k模型确保原子化质量，大文本使用128k
    if estimated_tokens > 100000:  # 超过 100k tokens
        model = "moonshot-v1-128k"  # 128k上下文，更强的理解能力
        max_tokens = 12000  # 增加输出长度以支持更多节点
    elif estimated_tokens > 30000:  # 超过 30k tokens
        model = "moonshot-v1-128k"
        max_tokens = 12000
    elif estimated_tokens > 6000:   # 超过 6k tokens
        model = "moonshot-v1-32k"   # 32k上下文，比8k更强的理解能力
        max_tokens = 8000
    else:
        # 【优化】即使是短文本也使用32k模型，确保原子化质量
        model = "moonshot-v1-32k"
        max_tokens = 6000
    
    # 如果文本过长，进行截断并提示
    if estimated_tokens > 120000:
        print(f"[Warning] 文本过长 ({estimated_tokens:.0f} tokens)，截断处理")
        # 保留前 100k tokens 的内容
        text_content = text_content[:120000] + "\n\n[内容已截断...]"

    # 使用外部提示词文件 (复利工程标准) - 已更新为强制原子化版本
    system_prompt = COMPILE_PROMPT
    
    # 如果提供了现有节点，添加到提示词中以避免重复
    existing_hint = ""
    if existing_nodes:
        existing_names = ", ".join([n["id"] for n in existing_nodes[:20]])  # 限制数量
        existing_hint = f"\n\n【注意】以下概念已存在，如相关内容请直接链接: {existing_names}"

    # 调用 Kimi API
    url = "https://api.moonshot.cn/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"请严格按照复利工程标准，将以下内容彻底原子化为多个单一概念节点:{existing_hint}\n\n{text_content}"}
        ],
        "temperature": 0.5,  # 【优化】增加温度，让模型更有创造性地拆分概念
        "max_tokens": max_tokens  # 设置最大输出 token 数
    }
    
    print(f"[Kimi API] 使用模型: {model}, 估计输入: {estimated_tokens:.0f} tokens, 最大输出: {max_tokens} tokens")
    print(f"[Kimi API] 提示词要求: 强制原子化，最少节点数根据文本长度确定")

    response = requests.post(url, headers=headers, json=payload, timeout=120)  # 【修复】增加超时时间
    response.raise_for_status()
    result = response.json()

    # 解析 API 返回的内容
    content = result["choices"][0]["message"]["content"]
    
    # 【修复】检查是否因为长度被截断
    finish_reason = result["choices"][0].get("finish_reason", "")
    if finish_reason == "length":
        print(f"[Warning] 模型输出被截断，可能需要分段处理")
    
    # 清理可能的 Markdown 代码块标记
    content = re.sub(r'^```json\s*', '', content)
    content = re.sub(r'\s*```$', '', content)
    content = content.strip()
    
    # 【修复】如果 JSON 不完整，尝试修复
    try:
        graph_data = json.loads(content)
        return graph_data
    except json.JSONDecodeError as e:
        # 尝试提取完整的 JSON 部分
        print(f"[Error] JSON 解析失败，尝试修复...")
        
        # 尝试找到最后一个完整的节点
        last_brace = content.rfind('}')
        if last_brace > 0:
            # 尝试截断到最后一个完整的对象
            truncated = content[:last_brace + 1]
            # 确保 JSON 结构完整
            if truncated.count('{') > truncated.count('}'):
                truncated += '}'
            if '"nodes"' in truncated and not truncated.strip().endswith('}'):
                truncated += '}'
            
            try:
                graph_data = json.loads(truncated)
                print(f"[Info] 成功修复 JSON，使用截断后的数据")
                return graph_data
            except:
                pass
        
        # 如果修复失败，记录详细错误
        error_msg = f"API 返回的 JSON 解析失败: {str(e)}"
        print(f"[Error] {error_msg}")
        print(f"[Error] 原始内容前 1000 字符: {content[:1000]}")
        raise Exception(f"{error_msg}\n原始内容: {content[:500]}...")


# ==================== API 路由 ====================

@app.route("/api/upload", methods=["POST"])
def upload_file():
    """
    文件上传与解析接口
    支持 .md, .txt, .pdf, .docx 格式
    """
    try:
        # 检查是否有文件
        if "file" not in request.files:
            return jsonify({"code": 1, "msg": "未找到上传文件", "data": None}), 400

        file = request.files["file"]
        if file.filename == "":
            return jsonify({"code": 1, "msg": "未选择文件", "data": None}), 400

        # 获取文件扩展名
        file_ext = Path(file.filename).suffix.lower()
        allowed_extensions = {".md", ".txt", ".pdf", ".docx"}

        if file_ext not in allowed_extensions:
            return jsonify({
                "code": 1,
                "msg": f"不支持的文件格式,仅支持: {', '.join(allowed_extensions)}",
                "data": None
            }), 400

        # 生成安全的文件名 (使用原文件名 + 时间戳避免冲突)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = f"{Path(file.filename).stem}_{timestamp}{file_ext}"
        file_path = RAW_DIR / safe_name

        # 保存文件
        file.save(str(file_path))

        # 根据文件类型提取文本
        if file_ext == ".pdf":
            text_content = extract_text_from_pdf(file_path)
        elif file_ext == ".docx":
            text_content = extract_text_from_docx(file_path)
        else:  # .md 或 .txt
            text_content = extract_text_from_md(file_path)

        # 【修复】检查文本长度
        text_length = len(text_content)
        estimated_tokens = int(text_length * 0.8)
        
        warning_msg = ""
        if estimated_tokens > 100000:
            warning_msg = f"警告: 文档过长(约{estimated_tokens} tokens)，将使用128k模型并可能截断处理"
            print(f"[Upload Warning] {warning_msg}")
        elif estimated_tokens > 6000:
            warning_msg = f"提示: 文档较长(约{estimated_tokens} tokens)，将使用更大的模型处理"
            print(f"[Upload Info] {warning_msg}")

        return jsonify({
            "code": 0,
            "msg": f"文件上传并解析成功{' - ' + warning_msg if warning_msg else ''}",
            "data": {
                "filename": safe_name,
                "text_length": text_length,
                "estimated_tokens": estimated_tokens,
                "text_preview": text_content[:500],  # 返回前 500 字符预览
                "text_content": text_content,  # 返回完整文本用于编译
                "warning": warning_msg
            }
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"上传处理失败: {str(e)}", "data": None}), 500


@app.route("/api/compile", methods=["POST"])
def compile_knowledge():
    """
    知识编译接口 (复利工程标准 + 事务支持)
    接收文本内容,调用 Kimi API 进行原子化处理,
    生成 wiki 文件,然后从 MD 文件中的 [[...]] 自动构建图谱
    
    【事务机制】
    - 编译成功: raw文件保留, wiki文件创建, 系统文件更新
    - 编译失败: raw文件自动删除(回滚), 错误记录到日志
    
    后处理步骤:
    1. 添加反向链接
    2. 更新 index.md
    3. 追加 systemLog.md
    """
    # 【事务】跟踪需要回滚的操作
    transaction_log = {
        "raw_file": None,
        "wiki_files_created": [],
        "backlinks_added": [],
        "index_updated": False,
        "log_appended": False
    }
    
    try:
        data = request.get_json()
        if not data or "text" not in data:
            return jsonify({"code": 1, "msg": "缺少 text 字段", "data": None}), 400

        text_content = data["text"]
        if not text_content.strip():
            return jsonify({"code": 1, "msg": "文本内容不能为空", "data": None}), 400

        # 【事务】记录源文件路径
        source_file = data.get("source_file", "")
        if source_file:
            transaction_log["raw_file"] = RAW_DIR / source_file
            print(f"[Transaction] 源文件: {source_file}")

        # 获取现有节点，避免重复创建
        existing_graph = build_graph_from_wiki()
        
        # 调用 Kimi API 进行知识编译
        graph_data = call_kimi_api(text_content, existing_nodes=existing_graph.get("nodes", []))

        # 验证返回数据格式 (新版包含 analysis 和 nodes)
        if "nodes" not in graph_data:
            raise Exception("API 返回数据格式不正确,缺少 nodes")
        
        # 【优化】记录分析信息
        analysis = graph_data.get("analysis", {})
        total_concepts = analysis.get("total_concepts", len(graph_data["nodes"]))
        core_concepts = analysis.get("core_concepts", [])
        
        print(f"[Compile] 概念分析: {total_concepts} 个概念")
        print(f"[Compile] 核心概念: {', '.join(core_concepts[:5])}")
        
        # 【优化】验证节点数量是否符合复利工程标准
        text_length = len(text_content)
        expected_min_nodes = 2
        if text_length > 1000:
            expected_min_nodes = 3
        if text_length > 3000:
            expected_min_nodes = 5
        if text_length > 8000:
            expected_min_nodes = 8
        
        actual_nodes = len(graph_data["nodes"])
        if actual_nodes < expected_min_nodes:
            print(f"[Warning] 节点数量不足: 实际 {actual_nodes} 个，期望至少 {expected_min_nodes} 个")
            print(f"[Warning] 可能是原子化不够彻底，但仍继续处理")

        # 保存 wiki 文件
        created_files = []
        new_nodes_info = []
        
        for node in graph_data["nodes"]:
            node_id = sanitize_filename(node.get("id", "untitled"))
            content = node.get("content", "")
            
            # 提取标签用于索引
            tags = extract_tags_from_content(content)

            # 写入 .md 文件到 wiki/ 目录
            file_path = WIKI_DIR / f"{node_id}.md"
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)

            # 【事务】记录创建的wiki文件
            transaction_log["wiki_files_created"].append(file_path)
            
            created_files.append(node_id)
            new_nodes_info.append({
                "id": node_id,
                "label": node.get("label", node_id),
                "tags": tags
            })
            
            # 【复利工程标准】添加反向链接
            # 从 content 中提取链接目标
            wikilinks = extract_wikilinks(content)
            target_ids = [link[0] for link in wikilinks]
            if target_ids:
                add_backlinks(node_id, target_ids)
                transaction_log["backlinks_added"].append({"source": node_id, "targets": target_ids})

        # 【复利工程标准】从所有 MD 文件重新构建图谱
        # edges 从 [[...]] 双向链接自动解析,不再依赖 API 返回
        full_graph = build_graph_from_wiki()
        save_graph(full_graph)

        # 【复利工程标准】更新全局索引
        update_index_md(new_nodes=new_nodes_info)
        transaction_log["index_updated"] = True

        # 【复利工程标准】追加系统日志
        append_system_log("ingest", {
            "源文件": source_file or "未知",
            "生成节点": ", ".join(created_files),
            "节点数量": len(created_files),
            "新增连接": len(graph_data.get("new_links", []))
        })
        transaction_log["log_appended"] = True

        # 【事务】编译成功，标记为已提交
        print(f"[Transaction] ✅ 编译成功，事务已提交")
        print(f"[Transaction]   - 创建 {len(created_files)} 个 wiki 文件")
        print(f"[Transaction]   - 源文件保留: {source_file or 'N/A'}")

        # 统计本次创建的节点的连接数
        total_edges = len(full_graph["edges"])
        new_node_edges = sum(
            1 for e in full_graph["edges"]
            if e["source"] in created_files or e["target"] in created_files
        )

        return jsonify({
            "code": 0,
            "msg": "知识编译成功",
            "data": {
                "nodes_count": actual_nodes,
                "expected_min_nodes": expected_min_nodes,
                "edges_count": new_node_edges,
                "total_edges": total_edges,
                "created_files": created_files,
                "analysis": {
                    "total_concepts": total_concepts,
                    "core_concepts": core_concepts,
                    "structure": analysis.get("structure", "")
                },
                "system_updated": True,
                "transaction_committed": True,
                "note": f"原子化完成: {actual_nodes} 个概念节点; edges 从 [[...]] 双向链接自动解析; index.md 和 systemLog.md 已更新"
            }
        })

    except Exception as e:
        error_msg = str(e)
        print(f"[Transaction] ❌ 编译失败，开始回滚...")
        print(f"[Transaction] 错误: {error_msg}")
        
        # 【事务】回滚操作
        rollback_errors = []
        
        # 1. 删除已创建的 wiki 文件
        for wiki_file in transaction_log["wiki_files_created"]:
            try:
                if wiki_file.exists():
                    wiki_file.unlink()
                    print(f"[Transaction] 回滚: 删除 wiki 文件 {wiki_file.name}")
            except Exception as rollback_err:
                rollback_errors.append(f"删除 {wiki_file.name} 失败: {rollback_err}")
        
        # 2. 删除 raw 文件（如果存在）
        if transaction_log["raw_file"] and transaction_log["raw_file"].exists():
            try:
                transaction_log["raw_file"].unlink()
                print(f"[Transaction] 回滚: 删除 raw 文件 {transaction_log['raw_file'].name}")
            except Exception as rollback_err:
                rollback_errors.append(f"删除 raw 文件失败: {rollback_err}")
        
        # 3. 重建图谱（移除已删除的文件）
        try:
            full_graph = build_graph_from_wiki()
            save_graph(full_graph)
            print(f"[Transaction] 回滚: 图谱已重建")
        except Exception as rollback_err:
            rollback_errors.append(f"重建图谱失败: {rollback_err}")
        
        # 4. 更新索引（可选，因为 wiki 文件已删除）
        if transaction_log["index_updated"]:
            try:
                update_index_md()
                print(f"[Transaction] 回滚: 索引已更新")
            except Exception as rollback_err:
                rollback_errors.append(f"更新索引失败: {rollback_err}")
        
        # 记录错误日志
        log_details = {
            "操作": "知识编译",
            "源文件": source_file or "未知",
            "错误信息": error_msg,
            "状态": "❌ 失败(已回滚)"
        }
        if rollback_errors:
            log_details["回滚错误"] = "; ".join(rollback_errors)
        
        append_system_log("error", log_details)
        
        rollback_status = "(已自动清理上传文件)" if transaction_log["raw_file"] else ""
        return jsonify({
            "code": 1, 
            "msg": f"知识编译失败{rollback_status}: {error_msg}", 
            "data": {
                "error": error_msg,
                "transaction_rolled_back": True,
                "rollback_errors": rollback_errors if rollback_errors else None,
                "note": "请检查文档格式后重新上传"
            }
        }), 500


# ==================== 异步编译 API ====================

@app.route("/api/compile/async", methods=["POST"])
def compile_async():
    """
    异步编译接口
    创建编译任务后立即返回，在后台执行编译
    
    Request: { text, source_file }
    Response: { task_id, status: "pending" }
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
        task_id = create_compile_task(text_content, source_file)
        
        # 启动后台线程执行编译
        run_compile_task(task_id, text_content, source_file)
        
        return jsonify({
            "code": 0,
            "msg": "编译任务已创建",
            "data": {
                "task_id": task_id,
                "status": "pending",
                "progress": 0,
                "current_step": "等待开始...",
                "note": "请使用 /api/compile/status/{task_id} 查询进度"
            }
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"创建编译任务失败: {str(e)}", "data": None}), 500


@app.route("/api/compile/status/<task_id>", methods=["GET"])
def get_compile_status(task_id):
    """
    获取编译任务状态
    
    Response: { task_id, status, progress, current_step, result, error }
    """
    try:
        task = get_task_status(task_id)
        
        if not task:
            return jsonify({
                "code": 1,
                "msg": "任务不存在",
                "data": None
            }), 404
        
        return jsonify({
            "code": 0,
            "msg": "success",
            "data": task
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取任务状态失败: {str(e)}", "data": None}), 500


@app.route("/api/compile/active", methods=["GET"])
def get_active_compile_tasks():
    """
    获取所有活跃的编译任务
    
    Response: [{ task_id, status, progress, current_step, source_file }]
    """
    try:
        active_tasks = get_active_tasks()
        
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


# ==================== 图谱 API ====================

@app.route("/api/graph", methods=["GET"])
def get_graph():
    """
    获取知识图谱数据
    【复利工程标准】从 wiki/ MD 文件实时解析 [[...]] 双向链接构建图谱
    单一事实来源: MD 文件内容
    """
    try:
        # 从 MD 文件实时构建图谱（解析 [[...]] 语法）
        graph_data = build_graph_from_wiki()
        
        # 同时保存到 graph.json 作为缓存（可选）
        save_graph(graph_data)
        
        return jsonify({
            "code": 0,
            "msg": "success",
            "data": graph_data
        })
    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取图谱失败: {str(e)}", "data": None}), 500


@app.route("/api/files", methods=["GET"])
def get_all_files():
    """
    获取 raw、wiki、output 三个目录的文件列表
    """
    try:
        def list_dir_files(directory, extensions=None):
            """列出目录下所有文件，可选按扩展名过滤"""
            if not directory.exists():
                return []
            files = []
            for file_path in directory.iterdir():
                if file_path.is_file():
                    if extensions is None or file_path.suffix.lower() in extensions:
                        files.append(file_path.name)
            return sorted(files)

        # 支持的文件格式
        supported_exts = {".md", ".txt", ".pdf", ".docx", ".doc"}
        
        return jsonify({
            "code": 0,
            "msg": "success",
            "data": {
                "raw": list_dir_files(RAW_DIR, supported_exts),
                "wiki": list_dir_files(WIKI_DIR, supported_exts),
                "output": list_dir_files(OUTPUT_DIR, supported_exts)
            }
        })
    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取文件列表失败: {str(e)}", "data": None}), 500


@app.route("/api/wiki/list", methods=["GET"])
def get_wiki_list():
    """
    获取 wiki 目录下所有 MD 文件列表
    """
    try:
        if not WIKI_DIR.exists():
            return jsonify({"code": 0, "msg": "success", "data": []})

        md_files = []
        for file_path in WIKI_DIR.glob("*.md"):
            md_files.append({
                "filename": file_path.name,
                "id": file_path.stem,
                "size": file_path.stat().st_size,
                "modified_time": datetime.fromtimestamp(
                    file_path.stat().st_mtime
                ).strftime("%Y-%m-%d %H:%M:%S")
            })

        md_files.sort(key=lambda x: x["modified_time"], reverse=True)

        return jsonify({
            "code": 0,
            "msg": "success",
            "data": md_files
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取文件列表失败: {str(e)}", "data": None}), 500


@app.route("/api/file/content", methods=["GET"])
def get_file_content():
    """
    获取指定文件的内容
    支持从 raw、wiki、output 目录读取
    支持 .md, .txt 等文本格式
    """
    try:
        directory = request.args.get('dir', 'wiki')
        filename = request.args.get('filename', '')
        
        if not filename:
            return jsonify({
                "code": 1,
                "msg": "缺少 filename 参数",
                "data": None
            }), 400
        
        # 安全处理
        filename = sanitize_filename(filename)
        
        # 确定目录
        dir_mapping = {
            'raw': RAW_DIR,
            'wiki': WIKI_DIR,
            'output': OUTPUT_DIR
        }
        
        target_dir = dir_mapping.get(directory, WIKI_DIR)
        file_path = target_dir / filename
        
        # 如果文件不存在且是wiki目录，尝试自动加.md后缀
        if not file_path.exists() and directory == 'wiki' and not filename.endswith('.md'):
            file_path = target_dir / f"{filename}.md"
        
        if not file_path.exists():
            return jsonify({
                "code": 1,
                "msg": f"文件不存在: {filename}",
                "data": None
            }), 404
        
        # 根据文件类型读取内容
        file_ext = file_path.suffix.lower()
        
        if file_ext == '.md' or file_ext == '.txt':
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
        elif file_ext == '.pdf':
            try:
                content = extract_text_from_pdf(file_path)
            except Exception as e:
                content = f"[PDF文件，内容提取失败: {str(e)}]"
        elif file_ext == '.docx':
            try:
                content = extract_text_from_docx(file_path)
            except Exception as e:
                content = f"[DOCX文件，内容提取失败: {str(e)}]"
        else:
            content = f"[不支持的文件格式: {file_ext}]"
        
        return jsonify({
            "code": 0,
            "msg": "success",
            "data": {
                "filename": file_path.name,
                "content": content,
                "type": file_ext
            }
        })
        
    except Exception as e:
        return jsonify({"code": 1, "msg": f"读取文件失败: {str(e)}", "data": None}), 500


@app.route("/api/wiki/content/<filename>", methods=["GET"])
def get_wiki_content(filename):
    """
    获取指定 MD 文件的内容 (兼容旧接口)
    """
    try:
        filename = sanitize_filename(filename)
        if not filename.endswith(".md"):
            filename += ".md"

        file_path = WIKI_DIR / filename

        if not file_path.exists():
            return jsonify({
                "code": 1,
                "msg": f"文件不存在: {filename}",
                "data": None
            }), 404

        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        return jsonify({
            "code": 0,
            "msg": "success",
            "data": {
                "filename": filename,
                "content": content
            }
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"读取文件失败: {str(e)}", "data": None}), 500


@app.route("/api/export", methods=["POST"])
def export_knowledge():
    """
    导出选中的知识点
    接收节点 ID 列表,合并内容生成汇总文件
    """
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
            # 尝试在 wiki 目录中查找对应文件
            file_path = WIKI_DIR / f"{node_id}.md"
            if file_path.exists():
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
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
        export_path = OUTPUT_DIR / export_filename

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


@app.route("/api/download/<filename>", methods=["GET"])
def download_file(filename):
    """
    下载导出文件
    """
    try:
        file_path = OUTPUT_DIR / filename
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


@app.route("/api/wiki/<filename>", methods=["DELETE"])
def delete_wiki_file(filename):
    """
    删除 wiki 文章 (复利工程标准)
    删除后自动重建图谱、更新索引、追加日志
    """
    try:
        filename = sanitize_filename(filename)
        if not filename.endswith(".md"):
            filename += ".md"

        file_path = WIKI_DIR / filename

        if not file_path.exists():
            return jsonify({
                "code": 1,
                "msg": f"文件不存在: {filename}",
                "data": None
            }), 404

        # 获取删除前的图谱信息
        old_graph = build_graph_from_wiki()
        old_node_count = len(old_graph["nodes"])
        old_edge_count = len(old_graph["edges"])

        # 删除文件
        file_path.unlink()

        # 【复利工程标准】删除后重建图谱
        # 从剩余的 MD 文件重新解析 [[...]] 双向链接
        full_graph = build_graph_from_wiki()
        save_graph(full_graph)

        # 【复利工程标准】更新全局索引
        deleted_node_id = filename.replace(".md", "")
        update_index_md(deleted_nodes=[deleted_node_id])

        # 【复利工程标准】追加系统日志
        append_system_log("delete", {
            "删除节点": deleted_node_id,
            "原节点数": old_node_count,
            "剩余节点": len(full_graph["nodes"]),
            "影响连接": old_edge_count - len(full_graph["edges"]),
            "状态": "✅ 成功"
        })

        return jsonify({
            "code": 0,
            "msg": "删除成功",
            "data": {
                "deleted_file": filename,
                "remaining_nodes": len(full_graph["nodes"]),
                "remaining_edges": len(full_graph["edges"]),
                "system_updated": True,
                "note": "图谱已重建; index.md 和 systemLog.md 已更新"
            }
        })

    except Exception as e:
        # 记录错误日志
        append_system_log("error", {
            "操作": "节点删除",
            "目标文件": filename,
            "错误信息": str(e),
            "状态": "❌ 失败"
        })
        return jsonify({"code": 1, "msg": f"删除失败: {str(e)}", "data": None}), 500


@app.route("/api/files/<directory>/<filename>", methods=["DELETE"])
def delete_file(directory, filename):
    """
    删除 raw 或 output 目录下的文件
    注意: 删除这些文件不影响知识图谱(只有 wiki/ 文件影响图谱)
    """
    try:
        # 验证目录参数
        if directory not in ['raw', 'output']:
            return jsonify({
                "code": 1,
                "msg": "只能删除 raw 或 output 目录的文件",
                "data": None
            }), 400

        # 安全检查文件名
        filename = sanitize_filename(filename)
        if not filename or filename in ['.', '..']:
            return jsonify({
                "code": 1,
                "msg": "无效的文件名",
                "data": None
            }), 400

        # 确定目标目录
        target_dir = RAW_DIR if directory == 'raw' else OUTPUT_DIR
        file_path = target_dir / filename

        # 安全检查: 确保文件路径在目标目录内(防止目录遍历攻击)
        try:
            file_path.resolve().relative_to(target_dir.resolve())
        except ValueError:
            return jsonify({
                "code": 1,
                "msg": "非法文件路径",
                "data": None
            }), 403

        if not file_path.exists():
            return jsonify({
                "code": 1,
                "msg": f"文件不存在: {filename}",
                "data": None
            }), 404

        # 删除文件
        file_path.unlink()

        # 【复利工程标准】追加系统日志
        append_system_log("delete", {
            "删除文件": filename,
            "目录": directory,
            "备注": "不影响知识图谱",
            "状态": "✅ 成功"
        })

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
        # 记录错误日志
        append_system_log("error", {
            "操作": "文件删除",
            "目标文件": filename,
            "目录": directory,
            "错误信息": str(e),
            "状态": "❌ 失败"
        })
        return jsonify({"code": 1, "msg": f"删除失败: {str(e)}", "data": None}), 500


@app.route("/api/health", methods=["GET"])
def health_check():
    """健康检查接口"""
    return jsonify({
        "code": 0,
        "msg": "服务运行正常",
        "data": {
            "status": "healthy",
            "timestamp": datetime.now().isoformat()
        }
    })


# 应用启动前确保目录存在
@app.before_request
def before_request():
    """每次请求前检查并确保目录存在"""
    ensure_directories()
    ensure_system_files()  # 【复利工程标准】确保系统文件存在


if __name__ == "__main__":
    # 启动时确保目录存在
    ensure_directories()
    print("=" * 50)
    print("个人知识编译与智能关联网络系统 - 后端服务")
    print("=" * 50)
    print(f"项目根目录: {BASE_DIR}")
    print(f"raw 目录: {RAW_DIR}")
    print(f"wiki 目录: {WIKI_DIR}")
    print(f"output 目录: {OUTPUT_DIR}")
    print(f"data 目录: {DATA_DIR}")
    print("=" * 50)
    print("【复利工程标准】")
    print(f"  系统索引: {INDEX_FILE}")
    print(f"  系统日志: {SYSTEM_LOG_FILE}")
    print(f"  提示词目录: {Path(__file__).parent / 'prompts'}")
    print("=" * 50)
    print("服务启动: http://localhost:5000")
    print("API 文档:")
    print("  POST /api/upload      - 文件上传与解析")
    print("  POST /api/compile     - 知识编译 (Kimi API)")
    print("  GET  /api/graph       - 获取图谱数据 (实时解析 [[...]])")
    print("  GET  /api/files       - 获取文件列表")
    print("  GET  /api/file/content - 获取文件内容")
    print("  DELETE /api/wiki/<filename> - 删除 wiki 文章 (自动重建图谱)")
    print("  DELETE /api/files/<dir>/<filename> - 删除 raw/output 文件 (不影响图谱)")
    print("  POST /api/export      - 导出知识点")
    print("  GET  /api/health      - 健康检查")
    print("=" * 50)
    print("【复利工程标准】知识图谱只由 wiki/ 目录的 MD 文件决定")
    print("              raw/ 和 output/ 文件的增删不影响节点连接")
    print("=" * 50)

    # 启动 Flask 开发服务器
    app.run(host="0.0.0.0", port=5000, debug=True)
