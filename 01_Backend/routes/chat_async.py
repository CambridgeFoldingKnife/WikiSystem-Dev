"""
Chat异步API路由
提供高性能异步内容生成接口
"""

from flask import request, jsonify
from routes import chat_bp
from services.async_content_service import async_content_service, TaskStatus
from services.intent_analyzer import IntentAnalyzer
from services.session_manager import session_manager


@chat_bp.route("/api/chat/async/ping", methods=["GET"])
def ping_async():
    """测试端点"""
    return jsonify({
        "code": 0,
        "msg": "异步服务正常",
        "data": {
            "tasks_count": len(async_content_service.tasks),
            "queue_size": async_content_service.task_queue.qsize()
        }
    })


@chat_bp.route("/api/chat/async", methods=["POST"])
def create_async_chat():
    """
    创建异步内容生成任务
    """
    import time
    start_time = time.time()
    
    try:
        print(f"[ChatAsync] 开始处理请求...")
        data = request.get_json()
        if not data or "query" not in data:
            return jsonify({"code": 1, "msg": "缺少 query 字段", "data": None}), 400

        query = data["query"]
        session_id = data.get("session_id", "default")
        print(f"[ChatAsync] query长度: {len(query)}, session_id: {session_id}")

        if not query.strip():
            return jsonify({"code": 1, "msg": "查询内容不能为空", "data": None}), 400

        # 改进版意图分析 - 更智能地检测导出命令、URL编译和格式
        query_lower = query.lower()
        
        # 1. 优先检测URL编译意图
        intent = IntentAnalyzer.analyze_query(query)
        
        # 如果是URL编译意图，直接返回
        if intent.get("is_url_compile"):
            print(f"[ChatAsync] 检测到URL编译意图: {intent.get('url')}")
            task = async_content_service.create_task(query, intent, session_id)
            
            return jsonify({
                "code": 0,
                "msg": "URL编译任务已创建",
                "data": {
                    "task_id": task.id,
                    "status": task.status.value,
                    "progress": task.progress,
                    "current_step": task.current_step,
                    "stream_url": f"/api/stream/{task.id}",
                    "is_export": False,
                    "export_format": None,
                    "is_url_compile": True,
                    "url": intent.get("url")
                }
            })
        
        # 2. 检测导出关键词 - 要求明确的文件导出意图
        # 必须同时满足：(a)有输出/导出动词 (b)有文件格式或output目录引用
        export_verbs = ["导出", "输出", "保存到", "export", "output", "save to"]
        has_export_verb = any(kw in query_lower for kw in export_verbs)
        
        # 检测文件格式关键词
        format_keywords = [".md", "md格式", "markdown", ".txt", "txt格式", "文本格式",
                          ".pdf", "pdf格式", ".docx", "docx格式", "word格式"]
        has_format = any(kw in query_lower for kw in format_keywords)
        
        # 检测output目录引用（支持错别字：再output中 -> 到output中）
        import re
        output_patterns = [
            r'output[\s/\\]',           # output/ 或 output\ 或 output空格
            r'output文件夹',
            r'output目录',
            r'output中',                  # 在output中、到output中
            r'[到在进].*?output',         # 到output、在output、进output
        ]
        has_output_dir = any(re.search(p, query_lower) for p in output_patterns)
        
        # 必须同时满足：有导出动词 + (有格式 或 有output目录引用)
        is_export = has_export_verb and (has_format or has_output_dir)
        
        print(f"[ChatAsync] 导出检测: has_export_verb={has_export_verb}, has_format={has_format}, has_output_dir={has_output_dir}, is_export={is_export}")
        print(f"[ChatAsync] query_lower={query_lower}")
        
        # 3. 检测格式 - 更全面的匹配
        export_format = "md"  # 默认md
        if ".md" in query_lower or "md格式" in query_lower or "markdown" in query_lower:
            export_format = "md"
        elif ".txt" in query_lower or "txt格式" in query_lower or "文本" in query_lower:
            export_format = "txt"
        elif ".pdf" in query_lower or "pdf格式" in query_lower:
            export_format = "pdf"
        elif ".docx" in query_lower or "docx" in query_lower or "word" in query_lower:
            export_format = "docx"
        
        # 覆盖intent中的导出信息（chat_async的逻辑更详细）
        intent["is_export_command"] = is_export
        intent["export_format"] = export_format
        
        print(f"[ChatAsync] 意图分析耗时: {(time.time()-start_time)*1000:.2f}ms")
        
        # 创建异步任务（简化版，暂时不添加到会话）
        task = async_content_service.create_task(query, intent, session_id)
        print(f"[ChatAsync] 任务创建耗时: {(time.time()-start_time)*1000:.2f}ms")

        return jsonify({
            "code": 0,
            "msg": "任务已创建",
            "data": {
                "task_id": task.id,
                "status": task.status.value,
                "progress": task.progress,
                "current_step": task.current_step,
                "stream_url": f"/api/stream/{task.id}",
                "is_export": intent.get("is_export_command", False),
                "export_format": intent.get("export_format")
            }
        })

    except Exception as e:
        print(f"[ChatAsync] 错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"code": 1, "msg": f"创建任务失败: {str(e)}", "data": None}), 500


@chat_bp.route("/api/chat/async/<task_id>", methods=["GET"])
def get_async_task_status(task_id):
    """
    获取异步任务状态 (轮询方式)
    
    Response: {
        "code": 0,
        "data": {
            "id": "...",
            "status": "...",
            "progress": 50,
            "current_step": "...",
            "content": "...",  # 已生成的内容
            "result": {...}   # 完成时的结果(导出文件等)
            "knowledge_gap": {...}  # 知识缺口信息（如果有）
        }
    }
    """
    try:
        status = async_content_service.get_task_status(task_id)
        
        if not status:
            return jsonify({"code": 1, "msg": "任务不存在", "data": None}), 404

        # 添加知识缺口信息
        task = async_content_service.get_task(task_id)
        if task and hasattr(task, 'knowledge_gap') and task.knowledge_gap:
            status['knowledge_gap'] = task.knowledge_gap

        return jsonify({
            "code": 0,
            "msg": "success",
            "data": status
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取状态失败: {str(e)}", "data": None}), 500


@chat_bp.route("/api/chat/async/<task_id>/cancel", methods=["POST"])
def cancel_async_task(task_id):
    """取消异步任务"""
    try:
        success = async_content_service.cancel_task(task_id)
        
        if success:
            return jsonify({
                "code": 0,
                "msg": "任务已取消"
            })
        else:
            return jsonify({
                "code": 1,
                "msg": "任务无法取消(可能已完成或不存在)"
            }), 400

    except Exception as e:
        return jsonify({"code": 1, "msg": f"取消失败: {str(e)}", "data": None}), 500


@chat_bp.route("/api/chat/async/active", methods=["GET"])
def get_active_tasks():
    """获取所有活跃任务"""
    try:
        active_tasks = []
        for task_id, task in async_content_service.tasks.items():
            if task.status in [TaskStatus.PENDING, TaskStatus.PROCESSING, TaskStatus.STREAMING]:
                active_tasks.append({
                    "id": task.id,
                    "status": task.status.value,
                    "progress": task.progress,
                    "current_step": task.current_step,
                    "query": task.query[:50] + "..." if len(task.query) > 50 else task.query
                })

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
