"""
Chat API路由
智能问答入口，支持知识库检索、保存确认、命令式输出、知识缺口检测
"""

from flask import request, jsonify
from routes import chat_bp
from services.session_manager import session_manager
from services.intent_analyzer import IntentAnalyzer
from services.chat_wiki_compiler import ChatWikiCompiler
from services.output_export_service import OutputExportService
from services.ai_service import AIService
from services.knowledge_gap_detector import KnowledgeGapDetector
from dao.graph_dao import GraphDAO


@chat_bp.route("/api/chat", methods=["POST"])
def chat():
    """
    智能问答入口
    
    流程：
    1. 意图分析
    2. 检索本地Wiki
    3. 知识缺口检测
    4. 决策：命令式输出？新知识？
    5. 生成回答
    6. 评估价值，决定是否询问保存
    
    Request: { "query": "...", "session_id": "..." }
    Response: {
        "type": "normal" | "tool_request" | "export" | "export_result" | "knowledge_gap",
        "content": "...",
        "tool": {...}  # 如果需要保存
    }
    """
    try:
        data = request.get_json()
        if not data or "query" not in data:
            return jsonify({"code": 1, "msg": "缺少 query 字段", "data": None}), 400

        query = data["query"]
        session_id = data.get("session_id", "default")

        if not query.strip():
            return jsonify({"code": 1, "msg": "查询内容不能为空", "data": None}), 400

        # 1. 意图分析
        intent = IntentAnalyzer.analyze_query(query)

        # 2. 添加到会话上下文
        session_manager.add_message(session_id, "user", query)

        # 3. 处理命令式输出
        if intent["is_export_command"]:
            return _handle_export_command(query, intent, session_id)

        # 4. 检索本地Wiki
        local_results = _search_wiki_for_query(query)

        # 5. 获取会话上下文
        context = session_manager.get_context(session_id)

        # 6. [知识缺口检测已禁用] - 后续实现
        # gap_info = KnowledgeGapDetector.analyze_knowledge_gap(
        #     query=query,
        #     context=context,
        #     session_id=session_id,
        #     existing_nodes=None  # 自动加载
        # )
        gap_info = {"gaps": [], "should_prompt": False}

        # 7. 生成回答
        response = _generate_response(query, intent, local_results, context)

        # 8. 添加到会话上下文
        session_manager.add_message(session_id, "ai", response)

        # 9. 评估保存价值 - 仅使用传统评分
        # 9.1 传统评分
        traditional_score, traditional_signals = IntentAnalyzer.evaluate_save_value(
            query, response, local_results, context
        )
        
        # [知识缺口评分已禁用] - 后续实现
        # 9.2 知识缺口评分（新增）
        # gap_score, gap_signals = IntentAnalyzer.evaluate_knowledge_gap_score(
        #     query, context, gap_info, local_results
        # )
        gap_score = 0
        gap_signals = []
        
        # 9.3 合并评分
        final_score = max(traditional_score, gap_score)
        final_signals = traditional_signals + gap_signals
        
        # 确定保存行为
        save_action = IntentAnalyzer.should_ask_save(final_score)

        # 10. 构建响应
        result = {
            "code": 0,
            "type": "normal",
            "content": response,
            "metadata": {
                "query_type": intent["query_type"],
                "entities": intent["entities"],
                "local_results_count": len(local_results),
                "value_signals": final_signals,
                "save_score": final_score,
                "traditional_score": traditional_score,
                "gap_score": gap_score
            }
        }

        # 11. 如果检测到知识缺口，添加缺口提示
        if gap_info.get("should_prompt") and gap_info.get("gaps"):
            result["type"] = "knowledge_gap"
            result["knowledge_gap"] = {
                "gaps": gap_info["gaps"],
                "suggested_query": gap_info["suggested_query"],
                "confidence": gap_info["confidence"]
            }

        # 12. 如果需要保存，添加tool请求
        if save_action == "ask":
            result["type"] = "tool_request"
            result["tool"] = _build_save_tool_request(query, response, context, intent["entities"])

        return jsonify(result)

    except Exception as e:
        return jsonify({"code": 1, "msg": f"对话失败: {str(e)}", "data": None}), 500


@chat_bp.route("/api/chat/confirm_save", methods=["POST"])
def confirm_save():
    """
    用户确认保存到Wiki
    
    Request: {
        "session_id": "...",
        "decision": "save" | "edit" | "cancel",
        "edited_nodes": [...]  # 如果decision="edit"
    }
    """
    try:
        data = request.get_json()
        if not data or "session_id" not in data or "decision" not in data:
            return jsonify({"code": 1, "msg": "缺少必要参数", "data": None}), 400

        session_id = data["session_id"]
        decision = data["decision"]
        edited_nodes = data.get("edited_nodes")

        if decision == "cancel":
            session_manager.clear_session(session_id)
            return jsonify({
                "code": 0,
                "status": "cancelled",
                "msg": "已取消保存"
            })

        if decision == "edit":
            # 返回草稿供编辑
            context = session_manager.get_context(session_id)
            last_user_msg = next((m for m in reversed(context) if m["role"] == "user"), None)
            last_ai_msg = next((m for m in reversed(context) if m["role"] == "ai"), None)

            if not last_user_msg or not last_ai_msg:
                return jsonify({"code": 1, "msg": "找不到对话内容", "data": None}), 400

            draft = ChatWikiCompiler.compile_to_wiki_draft(
                query=last_user_msg["content"],
                response=last_ai_msg["content"],
                context=context
            )

            return jsonify({
                "code": 0,
                "status": "edit_mode",
                "data": draft
            })

        if decision == "save":
            # 从会话中获取最近的对话
            context = session_manager.get_context(session_id)
            last_user_msg = next((m for m in reversed(context) if m["role"] == "user"), None)
            last_ai_msg = next((m for m in reversed(context) if m["role"] == "ai"), None)

            if not last_user_msg or not last_ai_msg:
                return jsonify({"code": 1, "msg": "找不到对话内容", "data": None}), 400

            # 编译草稿
            draft = ChatWikiCompiler.compile_to_wiki_draft(
                query=last_user_msg["content"],
                response=last_ai_msg["content"],
                context=context
            )

            # 保存到Wiki
            save_result = ChatWikiCompiler.save_draft_to_wiki(draft, edited_nodes)

            # 清空会话
            session_manager.clear_session(session_id)

            return jsonify({
                "code": 0,
                "status": "saved",
                "data": save_result,
                "msg": f"已保存{save_result['nodes_count']}个节点到Wiki库"
            })

        return jsonify({"code": 1, "msg": "无效的决策类型", "data": None}), 400

    except Exception as e:
        return jsonify({"code": 1, "msg": f"保存失败: {str(e)}", "data": None}), 500


@chat_bp.route("/api/chat/draft", methods=["GET"])
def get_chat_draft():
    """
    获取当前会话的Wiki草稿（用于预览编辑）
    
    Request: { "session_id": "..." }
    """
    try:
        session_id = request.args.get('session_id', 'default')
        context = session_manager.get_context(session_id)

        last_user_msg = next((m for m in reversed(context) if m["role"] == "user"), None)
        last_ai_msg = next((m for m in reversed(context) if m["role"] == "ai"), None)

        if not last_user_msg or not last_ai_msg:
            return jsonify({"code": 1, "msg": "暂无可保存的内容", "data": None}), 400

        draft = ChatWikiCompiler.compile_to_wiki_draft(
            query=last_user_msg["content"],
            response=last_ai_msg["content"],
            context=context
        )

        return jsonify({
            "code": 0,
            "data": draft
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取草稿失败: {str(e)}", "data": None}), 500


@chat_bp.route("/api/chat/session", methods=["GET"])
def get_session_info():
    """获取当前会话信息"""
    try:
        session_id = request.args.get('session_id', 'default')
        session = session_manager.get_full_session(session_id)

        if not session:
            return jsonify({
                "code": 0,
                "data": {
                    "session_id": session_id,
                    "message_count": 0,
                    "messages": []
                }
            })

        return jsonify({
            "code": 0,
            "data": {
                "session_id": session_id,
                "message_count": len(session["messages"]),
                "created_at": session.get("created_at"),
                "last_active": session.get("last_active"),
                "messages": session["messages"]
            }
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取会话失败: {str(e)}", "data": None}), 500


@chat_bp.route("/api/chat/session", methods=["DELETE"])
def clear_session():
    """清空当前会话"""
    try:
        session_id = request.args.get('session_id', 'default')
        session_manager.clear_session(session_id)
        KnowledgeGapDetector.clear_session(session_id)

        return jsonify({
            "code": 0,
            "msg": "会话已清空"
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"清空会话失败: {str(e)}", "data": None}), 500


@chat_bp.route("/api/chat/knowledge_gap", methods=["POST"])
def handle_knowledge_gap():
    """
    处理知识缺口保存请求
    
    Request: {
        "session_id": "...",
        "gap_concept": "...",
        "decision": "save" | "edit" | "cancel"
    }
    """
    try:
        data = request.get_json()
        if not data or "session_id" not in data or "gap_concept" not in data:
            return jsonify({"code": 1, "msg": "缺少必要参数", "data": None}), 400

        session_id = data["session_id"]
        gap_concept = data["gap_concept"]
        decision = data.get("decision", "save")

        if decision == "cancel":
            return jsonify({
                "code": 0,
                "status": "cancelled",
                "msg": "已忽略该知识缺口"
            })

        if decision == "save":
            # 从会话中获取最近的对话
            context = session_manager.get_context(session_id)
            last_user_msg = next((m for m in reversed(context) if m["role"] == "user"), None)
            last_ai_msg = next((m for m in reversed(context) if m["role"] == "ai"), None)

            if not last_user_msg or not last_ai_msg:
                return jsonify({"code": 1, "msg": "找不到对话内容", "data": None}), 400

            # 使用缺口概念作为节点标题编译草稿
            draft = ChatWikiCompiler.compile_to_wiki_draft(
                query=last_user_msg["content"],
                response=last_ai_msg["content"],
                context=context,
                suggested_nodes=[gap_concept]
            )

            # 保存到Wiki
            save_result = ChatWikiCompiler.save_draft_to_wiki(draft)

            # 清空会话追踪
            KnowledgeGapDetector.clear_session(session_id)

            return jsonify({
                "code": 0,
                "status": "saved",
                "data": save_result,
                "msg": f"已创建节点「{gap_concept}」并保存到Wiki库"
            })

        if decision == "edit":
            # 返回草稿供编辑
            context = session_manager.get_context(session_id)
            last_user_msg = next((m for m in reversed(context) if m["role"] == "user"), None)
            last_ai_msg = next((m for m in reversed(context) if m["role"] == "ai"), None)

            if not last_user_msg or not last_ai_msg:
                return jsonify({"code": 1, "msg": "找不到对话内容", "data": None}), 400

            draft = ChatWikiCompiler.compile_to_wiki_draft(
                query=last_user_msg["content"],
                response=last_ai_msg["content"],
                context=context,
                suggested_nodes=[gap_concept]
            )

            return jsonify({
                "code": 0,
                "status": "edit_mode",
                "data": draft
            })

        return jsonify({"code": 1, "msg": "无效的决策类型", "data": None}), 400

    except Exception as e:
        return jsonify({"code": 1, "msg": f"知识缺口处理失败: {str(e)}", "data": None}), 500


@chat_bp.route("/api/chat/gap_stats", methods=["GET"])
def get_gap_stats():
    """获取当前会话的知识缺口统计"""
    try:
        session_id = request.args.get('session_id', 'default')
        stats = KnowledgeGapDetector.get_session_stats(session_id)

        return jsonify({
            "code": 0,
            "data": stats
        })

    except Exception as e:
        return jsonify({"code": 1, "msg": f"获取统计失败: {str(e)}", "data": None}), 500


# ==================== 内部辅助函数 ====================

def _handle_export_command(query, intent, session_id):
    """处理命令式输出请求"""
    print(f"[Chat Export] 处理命令式导出: query={query[:50]}...")
    
    try:
        # 1. 检索本地Wiki
        local_results = _search_wiki_for_query(query)
        print(f"[Chat Export] 检索到 {len(local_results)} 个本地结果")

        # 2. 获取会话上下文
        context = session_manager.get_context(session_id)

        # 3. 生成内容
        content = _generate_response(query, intent, local_results, context)
        print(f"[Chat Export] 内容生成完成, 长度={len(content)}")

        # 4. 添加到会话上下文
        session_manager.add_message(session_id, "ai", content)

        # 5. 导出文件
        from services.intent_analyzer import IntentAnalyzer
        entities = intent.get("entities", [])
        title = entities[0] if entities else "导出文档"
        export_format = intent.get("export_format", "md")
        
        print(f"[Chat Export] 开始导出: title={title}, format={export_format}")

        export_result = OutputExportService.export_content(
            content=content,
            filename=title,
            file_format=export_format,
            title=title
        )
        
        print(f"[Chat Export] 导出成功: {export_result['filename']}")

        return jsonify({
            "code": 0,
            "type": "export_result",
            "content": content,
            "data": {
                "filename": export_result["filename"],
                "format": export_result["format"],
                "size": export_result["size"],
                "download_url": f"/api/download/{export_result['filename']}"
            },
            "metadata": {
                "query_type": intent["query_type"],
                "entities": intent["entities"],
                "local_results_count": len(local_results)
            }
        })
    except Exception as e:
        print(f"[Chat Export] 导出失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "code": 1,
            "msg": f"导出失败: {str(e)}",
            "data": None
        }), 500


def _search_wiki_for_query(query):
    """
    检索本地Wiki库
    返回相关节点列表
    """
    try:
        from utils import extract_wikilinks
        from utils.file_utils import sanitize_filename

        # 从查询中提取关键词
        import re
        keywords = re.findall(r'[\u4e00-\u9fa5]{2,}|[A-Za-z]{3,}', query)

        # 获取所有Wiki文件
        wiki_files = GraphDAO.list_wiki_files()

        results = []
        for file_id in wiki_files:
            if file_id in ["index", "systemLog"]:
                continue

            # 简单关键词匹配
            content = GraphDAO.read_wiki_file(file_id)
            if not content:
                continue

            score = 0
            for kw in keywords:
                if kw.lower() in content.lower() or kw.lower() in file_id.lower():
                    score += 1

            if score > 0:
                results.append({
                    "id": file_id,
                    "title": file_id,
                    "content": content[:500],  # 只取前500字符
                    "score": score
                })

        # 按分数排序
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:5]  # 最多返回5个

    except Exception as e:
        print(f"[Chat Search] 检索失败: {e}")
        return []


def _generate_response(query, intent, local_results, context):
    """
    生成AI回答 - 根据意图类型自适应响应风格
    """
    try:
        # 构建用户消息
        user_message = query

        # 如果有本地搜索结果，添加到上下文中
        if local_results:
            context_parts = []
            for result in local_results[:3]:  # 最多使用3个
                context_parts.append(f"【相关知识点: {result['title']}】\n{result['content']}")

            context_str = "\n\n".join(context_parts)
            user_message = f"""请参考以下已有知识，回答问题：

{context_str}

---

问题: {query}"""

        # 如果有会话上下文，添加到消息中
        if len(context) > 2:
            # 取最近3轮对话
            recent_context = context[-6:]  # 3轮 = 6条消息
            context_str = "\n".join([
                f"{'用户' if m['role'] == 'user' else 'AI'}: {m['content'][:100]}..."
                for m in recent_context
            ])
            user_message = f"""对话历史：
{context_str}

---

{user_message}"""

        # 统一使用chat接口，完全信任LLM自主判断输出格式
        response = AIService.generate_chat(
            query=user_message,
            context="",
            max_tokens=8000
        )

        return response

    except Exception as e:
        print(f"[Chat Generate] 生成回答失败: {e}")
        return f"抱歉，生成回答时出现错误: {str(e)}"


def _get_tokens_for_intent(query_type: str) -> int:
    """根据意图类型设置合适的token上限 - 已废弃，保留兼容"""
    token_limits = {
        "casual": 1000,
        "question": 3000,
        "explanation": 4000,
        "analysis": 5000,
        "comparison": 4000,
        "guide": 5000,
    }
    return token_limits.get(query_type, 3000)


def _build_save_tool_request(query, response, context, entities):
    """构建保存工具请求"""
    # 提取建议的节点ID
    suggested_nodes = entities if entities else ["未命名概念"]

    return {
        "name": "save_to_wiki",
        "description": "将本次对话内容编译保存到Wiki库",
        "args": {
            "query": query,
            "suggested_nodes": suggested_nodes,
            "estimated_count": min(len(suggested_nodes), 3),
            "value_signals": ["结构化输出", "新知识"]
        },
        "buttons": [
            {"label": "保存到Wiki", "value": "save", "primary": True},
            {"label": "编辑后保存", "value": "edit"},
            {"label": "不保存", "value": "cancel", "secondary": True}
        ],
        "timeout": 300  # 5分钟
    }
