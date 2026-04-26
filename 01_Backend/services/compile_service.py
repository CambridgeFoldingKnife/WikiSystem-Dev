"""
编译服务
处理知识编译的核心业务逻辑
"""

import threading
import time
from typing import Dict, Any, Optional
from pathlib import Path
from config import Config
from models import Task, TaskStatus
from services.task_service import TaskService
from services.ai_service import AIService
from services.graph_service import GraphService
from services.system_service import SystemService
from dao.graph_dao import GraphDAO
from dao.system_dao import SystemDAO


class CompileService:
    """编译服务类"""

    @staticmethod
    def compile_sync(text_content: str, source_file: str = "") -> Dict[str, Any]:
        """
        同步知识编译
        【事务机制】编译失败时自动回滚
        """
        # 事务跟踪
        transaction_log = {
            "raw_file": Config.RAW_DIR / source_file if source_file else None,
            "wiki_files_created": [],
            "backlinks_added": [],
            "index_updated": False,
            "log_appended": False
        }

        try:
            # 获取现有节点
            existing_graph = GraphDAO.build_graph_from_wiki()

            # 调用 Kimi API
            graph_data = AIService.call_kimi_api(
                text_content,
                existing_nodes=existing_graph.nodes
            )

            # 验证返回数据格式
            if "nodes" not in graph_data:
                raise Exception("API 返回数据格式不正确,缺少 nodes")

            # 分析信息
            analysis = graph_data.get("analysis", {})
            total_concepts = analysis.get("total_concepts", len(graph_data["nodes"]))
            core_concepts = analysis.get("core_concepts", [])

            print(f"[Compile] 概念分析: {total_concepts} 个概念")
            print(f"[Compile] 核心概念: {', '.join(core_concepts[:5])}")

            # 验证节点数量
            text_length = len(text_content)
            expected_min_nodes = AIService.calculate_expected_nodes(text_length)
            actual_nodes = len(graph_data["nodes"])

            if actual_nodes < expected_min_nodes:
                print(f"[Warning] 节点数量不足: 实际 {actual_nodes} 个，期望至少 {expected_min_nodes} 个")

            # 创建节点
            result = GraphService.create_nodes_from_api_result(graph_data, source_file)
            created_files = result["created_files"]
            new_nodes_info = result["new_nodes_info"]

            # 记录事务
            for node_id in created_files:
                transaction_log["wiki_files_created"].append(Config.WIKI_DIR / f"{node_id}.md")

            # 重建图谱
            full_graph = GraphDAO.rebuild_and_save()

            # 更新索引
            SystemDAO.update_index_md(new_nodes=new_nodes_info)
            transaction_log["index_updated"] = True

            # 追加日志
            SystemDAO.append_system_log("ingest", {
                "源文件": source_file or "未知",
                "生成节点": ", ".join(created_files),
                "节点数量": len(created_files),
                "新增连接": len(graph_data.get("new_links", []))
            })
            transaction_log["log_appended"] = True

            # 统计连接数
            edge_stats = GraphService.get_nodes_edge_count(created_files, full_graph)

            print(f"[Transaction] ✅ 编译成功，事务已提交")

            return {
                "nodes_count": actual_nodes,
                "expected_min_nodes": expected_min_nodes,
                "edges_count": edge_stats["new_node_edges"],
                "total_edges": edge_stats["total_edges"],
                "created_files": created_files,
                "analysis": {
                    "total_concepts": total_concepts,
                    "core_concepts": core_concepts,
                    "structure": analysis.get("structure", "")
                },
                "system_updated": True,
                "transaction_committed": True
            }

        except Exception as e:
            error_msg = str(e)
            print(f"[Transaction] ❌ 编译失败，开始回滚...")

            # 回滚操作
            CompileService._rollback(transaction_log, error_msg, source_file)
            raise Exception(f"编译失败: {error_msg}")

    @staticmethod
    def _rollback(transaction_log: Dict[str, Any], error_msg: str, source_file: str):
        """执行回滚操作"""
        rollback_errors = []

        # 1. 删除已创建的 wiki 文件
        for wiki_file in transaction_log.get("wiki_files_created", []):
            try:
                if wiki_file.exists():
                    wiki_file.unlink()
                    print(f"[Transaction] 回滚: 删除 wiki 文件 {wiki_file.name}")
            except Exception as rollback_err:
                rollback_errors.append(f"删除 {wiki_file.name} 失败: {rollback_err}")

        # 2. 删除 raw 文件
        if transaction_log["raw_file"] and transaction_log["raw_file"].exists():
            try:
                transaction_log["raw_file"].unlink()
                print(f"[Transaction] 回滚: 删除 raw 文件 {transaction_log['raw_file'].name}")
            except Exception as rollback_err:
                rollback_errors.append(f"删除 raw 文件失败: {rollback_err}")

        # 3. 重建图谱
        try:
            GraphDAO.rebuild_and_save()
            print(f"[Transaction] 回滚: 图谱已重建")
        except Exception as rollback_err:
            rollback_errors.append(f"重建图谱失败: {rollback_err}")

        # 4. 更新索引
        if transaction_log["index_updated"]:
            try:
                SystemDAO.update_index_md()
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

        SystemDAO.append_system_log("error", log_details)

    @staticmethod
    def compile_async(text_content: str, source_file: str = "") -> Task:
        """创建异步编译任务"""
        task = TaskService.create_task(text_content, source_file)
        CompileService._run_async_task(task.id, text_content, source_file)
        return task

    @staticmethod
    def _run_async_task(task_id: str, text_content: str, source_file: str):
        """在后台线程中执行编译任务"""
        def task_worker():
            try:
                print(f"[Task] 开始执行编译任务: {task_id}")

                # 更新状态：开始分析
                TaskService.update_task(
                    task_id,
                    status=TaskStatus.PROCESSING,
                    progress=10,
                    current_step="分析内容结构，识别核心概念..."
                )
                time.sleep(0.5)

                # 获取现有节点
                existing_graph = GraphDAO.build_graph_from_wiki()

                # 更新状态：AI编译中
                TaskService.update_task(
                    task_id,
                    progress=30,
                    current_step="AI 正在原子化内容，拆分为单一概念节点..."
                )

                # 调用 Kimi API
                graph_data = AIService.call_kimi_api(text_content, existing_nodes=existing_graph.nodes)

                if "nodes" not in graph_data:
                    raise Exception("API 返回数据格式不正确,缺少 nodes")

                analysis = graph_data.get("analysis", {})
                total_concepts = analysis.get("total_concepts", len(graph_data["nodes"]))

                # 更新状态：保存文件
                TaskService.update_task(
                    task_id,
                    progress=60,
                    current_step=f"生成 {total_concepts} 个概念节点文件..."
                )

                # 事务跟踪
                transaction_log = {
                    "raw_file": Config.RAW_DIR / source_file if source_file else None,
                    "wiki_files_created": [],
                    "backlinks_added": [],
                    "index_updated": False,
                    "log_appended": False
                }

                # 创建节点
                result = GraphService.create_nodes_from_api_result(graph_data, source_file)
                created_files = result["created_files"]
                new_nodes_info = result["new_nodes_info"]

                for node_id in created_files:
                    transaction_log["wiki_files_created"].append(Config.WIKI_DIR / f"{node_id}.md")

                # 更新状态：重建图谱
                TaskService.update_task(
                    task_id,
                    progress=75,
                    current_step="重建知识图谱，解析双向链接..."
                )

                full_graph = GraphDAO.rebuild_and_save()

                # 更新状态：更新索引
                TaskService.update_task(
                    task_id,
                    progress=85,
                    current_step="更新全局索引和系统日志..."
                )

                SystemDAO.update_index_md(new_nodes=new_nodes_info)
                transaction_log["index_updated"] = True

                SystemDAO.append_system_log("ingest", {
                    "源文件": source_file or "未知",
                    "生成节点": ", ".join(created_files),
                    "节点数量": len(created_files),
                    "新增连接": len(graph_data.get("new_links", []))
                })
                transaction_log["log_appended"] = True

                # 统计
                edge_stats = GraphService.get_nodes_edge_count(created_files, full_graph)

                # 完成任务
                TaskService.update_task(
                    task_id,
                    status=TaskStatus.COMPLETED,
                    progress=100,
                    current_step="编译完成！",
                    result={
                        "nodes_count": len(graph_data["nodes"]),
                        "edges_count": edge_stats["new_node_edges"],
                        "total_edges": edge_stats["total_edges"],
                        "created_files": created_files,
                        "analysis": analysis
                    }
                )

                print(f"[Task] 编译任务完成: {task_id}, 生成 {len(created_files)} 个节点")

            except Exception as e:
                error_msg = str(e)
                print(f"[Task] 编译任务失败: {task_id}, 错误: {error_msg}")

                # 回滚操作
                CompileService._rollback(transaction_log, error_msg, source_file)

                # 更新任务状态为失败
                TaskService.update_task(
                    task_id,
                    status=TaskStatus.FAILED,
                    progress=0,
                    current_step="编译失败",
                    error=error_msg
                )

        # 启动后台线程
        thread = threading.Thread(target=task_worker, daemon=True)
        thread.start()

    @staticmethod
    def get_task_status(task_id: str) -> Optional[Dict[str, Any]]:
        """获取编译任务状态"""
        return TaskService.get_task_status_dict(task_id)

    @staticmethod
    def get_active_tasks() -> list:
        """获取所有活跃的编译任务"""
        return TaskService.get_active_tasks()
