"""
异步内容生成服务
解决AI生成缓慢问题，实现：
1. 异步任务队列
2. 实时进度推送 (SSE)
3. 流式内容生成
4. 任务状态管理
"""

import threading
import uuid
import time
import queue
from datetime import datetime
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum

# 导入 session_manager 用于保存对话
from services.session_manager import session_manager


class TaskStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    STREAMING = "streaming"  # 流式生成中
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ContentTask:
    """内容生成任务"""
    id: str
    query: str
    intent: Dict
    session_id: str
    status: TaskStatus = TaskStatus.PENDING
    progress: int = 0  # 0-100
    current_step: str = "等待开始..."
    content: str = ""  # 累积的内容
    chunks: List[str] = field(default_factory=list)  # 流式块
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    error: Optional[str] = None
    result: Optional[Dict] = None
    
    # 知识缺口检测（新增）
    gap_info: Optional[Dict] = None
    knowledge_gap: Optional[Dict] = None
    
    # 取消标志（用于中断流式生成）
    is_cancelled: bool = False
    
    # 回调函数
    progress_callbacks: List[Callable] = field(default_factory=list)
    chunk_callbacks: List[Callable] = field(default_factory=list)
    complete_callbacks: List[Callable] = field(default_factory=list)


class AsyncContentService:
    """异步内容生成服务"""
    
    def __init__(self, max_workers=3):
        self.tasks: Dict[str, ContentTask] = {}
        self.task_queue = queue.Queue()
        self.lock = threading.Lock()
        self.max_workers = max_workers
        self._shutdown = False
        
        # 启动工作线程
        self._start_workers()
    
    def _start_workers(self):
        """启动工作线程池"""
        for i in range(self.max_workers):
            thread = threading.Thread(target=self._worker_loop, daemon=True)
            thread.start()
            print(f"[AsyncContent] 工作线程 {i+1} 已启动")
    
    def _worker_loop(self):
        """工作线程主循环"""
        while not self._shutdown:
            try:
                task = self.task_queue.get(timeout=1)
                if task is None:
                    continue
                self._process_task(task)
            except queue.Empty:
                continue
            except Exception as e:
                print(f"[AsyncContent] 工作线程错误: {e}")
    
    def create_task(self, query: str, intent: Dict, session_id: str) -> ContentTask:
        """创建新任务"""
        task_id = f"content_{uuid.uuid4().hex[:8]}"
        
        task = ContentTask(
            id=task_id,
            query=query,
            intent=intent,
            session_id=session_id
        )
        
        with self.lock:
            self.tasks[task_id] = task
        
        # 加入队列
        self.task_queue.put(task)
        print(f"[AsyncContent] 创建任务: {task_id}, 队列长度: {self.task_queue.qsize()}")
        
        return task
    
    def _process_task(self, task: ContentTask):
        """处理任务 - 保证导出逻辑始终执行"""
        content = None
        generation_error = None
        
        try:
            # 检测是否是URL编译意图
            if task.intent.get("is_url_compile"):
                self._update_task(task, status=TaskStatus.PROCESSING, progress=10, 
                                current_step="正在分析问题...")
                self._process_url_compile(task)
                return
            
            self._update_task(task, status=TaskStatus.PROCESSING, progress=10, 
                            current_step="正在分析问题...")
            
            # 1. 检索本地Wiki (20%)
            self._update_task(task, progress=20, current_step="检索知识库...")
            from routes.chat import _search_wiki_for_query
            local_results = _search_wiki_for_query(task.query)
            
            # 2. 立即开始流式生成内容 (优先保证用户看到AI回答)
            self._update_task(task, status=TaskStatus.STREAMING, progress=30, 
                            current_step="AI正在生成内容...")
            
            # 4. 流式生成内容 (30% -> 85%)
            print(f"[AsyncContent] 开始流式生成...")
            try:
                content = self._stream_generate(task, local_results)
                print(f"[AsyncContent] 流式生成返回, content长度={len(content) if content else 0}")
            except Exception as gen_e:
                print(f"[AsyncContent] 流式生成异常: {gen_e}")
                generation_error = gen_e
                # 如果on_chunk已经累积了内容，使用task.content
                if task.content:
                    content = task.content
                    print(f"[AsyncContent] 使用task.content作为备选, 长度={len(content)}")
            
            # 4.5 将AI回复保存到session（如果失败不影响主流程）
            if content:
                try:
                    session_manager.add_message(task.session_id, "ai", content)
                except Exception as e:
                    print(f"[AsyncContent] 保存session失败（不影响主流程）: {e}")
            
            # 6. 【关键】如果是导出命令，执行导出 - 这部分必须执行
            is_export_cmd = task.intent.get("is_export_command", False)
            print(f"[AsyncContent] === 检查导出: is_export_command={is_export_cmd}, intent keys={list(task.intent.keys())}")
            
            if is_export_cmd and content:
                print(f"[AsyncContent] >>> 开始导出文件...")
                self._update_task(task, progress=90, current_step="正在导出文件...")
                try:
                    export_result = self._export_content(task, content)
                    task.result = export_result
                    print(f"[AsyncContent] >>> 导出完成: {export_result}")
                except Exception as export_e:
                    print(f"[AsyncContent] >>> 导出失败: {export_e}")
                    import traceback
                    traceback.print_exc()
                    task.result = {"error": f"导出失败: {str(export_e)}"}
            elif is_export_cmd and not content:
                print(f"[AsyncContent] >>> 导出命令但内容为空，跳过导出")
            
            # 7. 处理完成 (100%)
            if content:
                self._update_task(task, status=TaskStatus.COMPLETED, progress=100, 
                                current_step="生成完成", content=content)
                print(f"[AsyncContent] 任务完成: {task.id}")
            elif generation_error:
                self._update_task(task, status=TaskStatus.FAILED, progress=0, 
                                current_step=f"生成失败: {str(generation_error)}",
                                error=str(generation_error))
                print(f"[AsyncContent] 任务失败: {task.id}")
            
        except Exception as e:
            print(f"[AsyncContent] !!! 顶层异常捕获: {e}")
            import traceback
            traceback.print_exc()
            if task.is_cancelled:
                self._update_task(task, status=TaskStatus.CANCELLED, 
                                current_step="用户取消")
            else:
                # 即使发生异常，如果有内容也要尝试导出
                if content:
                    print(f"[AsyncContent] 顶层异常但有内容，尝试导出...")
                    try:
                        is_export_cmd = task.intent.get("is_export_command", False)
                        if is_export_cmd:
                            print(f"[AsyncContent] 顶层异常时执行导出...")
                            export_result = self._export_content(task, content)
                            task.result = export_result
                    except Exception as export_e:
                        print(f"[AsyncContent] 顶层异常时导出失败: {export_e}")
                    
                    self._update_task(task, status=TaskStatus.COMPLETED, progress=100, 
                                    current_step="生成完成（部分）", content=content)
                else:
                    self._update_task(task, status=TaskStatus.FAILED, 
                                    current_step=f"生成失败: {str(e)}",
                                    error=str(e))
    
    def _process_url_compile(self, task: ContentTask):
        """
        处理URL编译任务 - 使用LLM Function Calling方式
        
        不再使用复杂爬虫，而是让LLM通过工具函数自己获取网页内容
        """
        url = task.intent.get("url")
        if not url:
            raise Exception("未检测到有效的URL")
        
        self._update_task(task, progress=10, current_step="AI正在分析URL...")
        
        # 使用支持Function Calling的方式让LLM处理URL
        self._update_task(task, status=TaskStatus.STREAMING, progress=20, 
                        current_step="AI正在获取网页内容...")
        
        # 调用LLM，让它使用工具获取网页并编译
        result = self._compile_url_with_llm(task, url)
        
        if not result.get("success"):
            raise Exception(result.get("error", "URL编译失败"))
        
        # 更新任务完成
        self._update_task(task, status=TaskStatus.COMPLETED, progress=100, 
                        current_step="URL编译完成", 
                        content=result.get("content", ""))
        task.result = result.get("result", {})
        
        print(f"[AsyncContent] URL编译任务完成: {task.id}")
    
    def _compile_url_with_llm(self, task: ContentTask, url: str) -> dict:
        """
        使用LLM处理URL编译 - 使用 Jina AI Reader 获取网页内容
        
        流程：
        1. 使用 Jina AI Reader 获取网页内容
        2. 保存原文到 raw/
        3. 调用LLM编译原文到 wiki/
        """
        from services.ai_service import AIService
        from services.web_fetcher import fetch_webpage
        from config import Config
        from datetime import datetime
        from urllib.parse import urlparse
        
        try:
            # 第一步：使用 Jina AI Reader 获取网页内容
            self._update_task(task, progress=20, current_step="正在获取网页内容...")
            
            print(f"[AsyncContent] 使用Jina AI Reader获取URL: {url}")
            
            raw_content = fetch_webpage(url)
            
            # 检查是否获取成功
            if raw_content.startswith("[错误]"):
                return {
                    "success": False,
                    "error": f"无法获取网页内容: {raw_content}"
                }
            
            if not raw_content or len(raw_content) < 100:
                return {
                    "success": False,
                    "error": "获取到的网页内容太短，可能页面无法访问或需要登录"
                }
            
            print(f"[AsyncContent] 网页获取成功: {len(raw_content)} 字符")
            
            print(f"[AsyncContent] LLM返回原文: {len(raw_content)} 字符")
            self._update_task(task, progress=50, current_step="保存原文到raw目录...")
            
            # 生成文件名
            domain = urlparse(url).netloc.replace('www.', '').split('.')[0]
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # 保存原文到 raw
            raw_filename = f"{domain}_article_{timestamp}.md"
            raw_path = Config.RAW_DIR / raw_filename
            Config.RAW_DIR.mkdir(parents=True, exist_ok=True)
            
            with open(raw_path, "w", encoding="utf-8") as f:
                f.write(f"# 来源: {url}\n\n> 爬取时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n> 获取方式: Jina AI Reader\n\n---\n\n{raw_content}\n")
            
            print(f"[AsyncContent] 原文已保存: {raw_filename}")
            self._update_task(task, progress=60, current_step="AI正在编译Wiki知识节点...")
            
            # 第二步：调用LLM编译原文
            content_to_compile = raw_content[:12000]  # 限制长度避免token超限
            
            compile_prompt = f"""请将以下文章内容编译为Wiki知识节点格式。

原文URL: {url}

原文内容:
---
{content_to_compile}
---

要求：
1. 提取核心概念和知识点
2. 生成结构化的Markdown内容
3. 包含标题、正文、关键术语解释
4. 内容精炼，去除冗余信息
5. 适当使用标题层级（## ###）组织内容

请直接返回编译后的Wiki内容："""

            compiled_content = AIService.generate_chat(
                query=compile_prompt,
                context="",
                max_tokens=8000
            )
            
            self._update_task(task, progress=85, current_step="保存编译内容到wiki目录...")
            
            # 保存编译内容到 wiki
            wiki_filename = f"{domain}_compiled_{timestamp}.md"
            wiki_path = Config.WIKI_DIR / wiki_filename
            Config.WIKI_DIR.mkdir(parents=True, exist_ok=True)
            
            with open(wiki_path, "w", encoding="utf-8") as f:
                f.write(compiled_content)
            
            print(f"[AsyncContent] 编译完成: raw={raw_filename}, wiki={wiki_filename}")
            
            return {
                "success": True,
                "content": compiled_content,
                "result": {
                    "type": "url_compile",
                    "raw_file": raw_filename,
                    "raw_path": str(raw_path),
                    "wiki_file": wiki_filename,
                    "wiki_path": str(wiki_path),
                    "source_url": url,
                    "title": f"{domain} 文章编译"
                }
            }
            
        except Exception as e:
            print(f"[AsyncContent] URL编译失败: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": f"编译失败: {str(e)}"
            }
    
    def _stream_generate(self, task: ContentTask, local_results: List) -> str:
        """生成内容（流式版本 - 边生成边推送到SSE）"""
        from services.ai_service import AIService
        
        # 构建上下文
        context = ""
        if local_results:
            context_parts = []
            for result in local_results[:3]:
                context_parts.append(f"【{result['title']}】\n{result['content'][:300]}")
            context = "\n\n".join(context_parts)
        
        self._update_task(task, progress=50, current_step="AI正在流式生成内容...")
        
        full_content = ""
        chunk_count = [0]  # 用于定期检查取消状态
        
        def on_chunk(chunk: str):
            """每个chunk到达时的回调"""
            nonlocal full_content
            full_content += chunk
            chunk_count[0] += 1
            
            # 直接更新task.content，SSE轮询会自动检测到变化并推送
            with self.lock:
                task.content = full_content
            
            # 更新进度 (50% -> 90%)
            chars_generated = len(full_content)
            # 假设最多8000字符，映射到50-90%进度
            progress = min(90, 50 + int(chars_generated / 8000 * 40))
            with self.lock:
                task.progress = progress
                task.updated_at = datetime.now().isoformat()
        
        try:
            # 统一使用chat流式接口，完全信任LLM自主判断输出格式
            print(f"[AsyncContent] 开始调用 generate_chat_stream...")
            stream_content = AIService.generate_chat_stream(
                query=task.query,
                context=context,
                max_tokens=8000,
                on_chunk=on_chunk,
                task=task  # 传入task用于检查取消
            )
            print(f"[AsyncContent] generate_chat_stream 返回, content长度={len(stream_content) if stream_content else 0}")
            
            # 优先使用stream_content，如果为空则使用task.content（on_chunk累积的）
            final_content = stream_content or task.content or ""
            print(f"[AsyncContent] 最终返回内容长度: {len(final_content)}")
            return final_content
            
        except Exception as e:
            print(f"[AsyncContent] generate_chat_stream 异常: {e}")
            if "用户已取消" in str(e):
                print(f"[AsyncContent] 内容生成被用户取消")
                raise
            # 关键修复：即使异常，只要有内容就返回，不抛出异常
            if task.content:
                print(f"[AsyncContent] 异常但有内容，返回task.content, 长度={len(task.content)}")
                return task.content
            print(f"[AsyncContent] 异常且无内容，重新抛出")
            raise
    
    def _on_chunk(self, task: ContentTask, chunk: str, content_parts: List, progress_base: int):
        """处理流式块"""
        content_parts.append(chunk)
        task.chunks.append(chunk)
        task.content = "".join(content_parts)
        
        # 更新进度
        progress = min(90, progress_base + int(len(content_parts) / 10))
        self._update_task(task, progress=progress)
        
        # 触发回调
        for callback in task.chunk_callbacks:
            try:
                callback(task.id, chunk, task.content)
            except Exception as e:
                print(f"[AsyncContent] 块回调错误: {e}")
    
    def _export_content(self, task: ContentTask, content: str) -> Dict:
        """导出内容到文件 - 统一时间戳命名 + 清理无效内容"""
        print(f"[AsyncContent] _export_content 被调用")
        from services.output_export_service import OutputExportService
        from datetime import datetime
        import re
        
        export_format = task.intent.get("export_format", "md")
        
        # 1. 清理内容：移除AI拒绝/道歉类语句
        content = self._clean_export_content(content)
        
        # 2. 统一使用"导出文档_时间戳"格式作为文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        final_filename = f"导出文档_{timestamp}"
        
        print(f"[AsyncContent] 导出参数: filename={final_filename}, format={export_format}, content长度={len(content)}")
        
        result = OutputExportService.export_content(
            content=content,
            filename=final_filename,
            file_format=export_format,
            title=timestamp
        )
        print(f"[AsyncContent] _export_content 返回: {result}")
        return result
    
    def _clean_export_content(self, content: str) -> str:
        """清理导出内容中的无效语句和AI拒绝语"""
        import re
        
        # 【第一层】完整段落删除 - 匹配多行拒绝内容
        refusal_blocks = [
            # 匹配"抱歉...不能创建/保存...但可以提供/建议复制..."整段
            r'(抱歉|很抱歉|对不起)[^，,。\.]*，?[^，,。\.]*(创建|保存|输出|生成)[^。\.]*?文件[^。\.]*[。\.]?\s*(但[^。\.]*[，,]?|你可以[^。\.]*|你可以[^。\.]*|请[^。\.]*)[^。\.]*[。\.]?\s*[^。\.]*复制[^。\.]*',
            r'(抱歉|很抱歉|对不起)[^，,。\.]*，?[^，,。\.]*(创建|保存|输出|生成)[^。\.]*?文件[^。\.]*[。\.]?\s*但[^。\.]*(提供|给出)[^。\.]*[，,]?\s*[^。\.]*复制[^。\.]*',
        ]
        
        cleaned = content
        for pattern in refusal_blocks:
            cleaned = re.sub(pattern, '', cleaned, flags=re.DOTALL | re.IGNORECASE)
        
        # 【第二层】单行拒绝语句
        refusal_lines = [
            r'(抱歉|很抱歉|对不起)，?[我I]?[不能无法不]\s*(直接)?(创建|保存|输出|生成|提供)(或|和)?(创建|保存)?[^。\.]*文件[^。\.]*',
            r'(抱歉|很抱歉|对不起)，?[我I]?暂时(不能|无法|不会|不支持)(输出|保存|生成|创建)[^。\.]*',
            r'(抱歉|很抱歉|对不起)，?(作为|身为)?AI[^。\.]*(不能|无法|不(能|会|支持))[^。\.]*(创建|保存|输出|生成|提供)[^。\.]*文件[^。\.]*',
            r'(抱歉|很抱歉|对不起)，?[我I]?[不能无法](直接)?(以|输出|生成|保存)[^。\.]*(pdf|PDF|md|MD|txt|TXT|docx|DOCX|word|WORD)[^。\.]*格式[^。\.]*',
            r'作为AI[^，,。\.]*(不能|无法|不(能|会|支持))[^，,。\.]*(创建|保存|输出|生成|提供)[^。\.]*文件[^。\.]*',
            r'我(只|仅)是一个[^，,。\.]*，?[^，,。\.]*(不能|无法)[^，,。\.]*(创建|保存|输出)[^。\.]*',
        ]
        
        # 按行处理拒绝语句
        lines = cleaned.split('\n')
        filtered_lines = []
        for line in lines:
            line_stripped = line.strip()
            is_refusal = False
            for pattern in refusal_lines:
                if re.search(pattern, line_stripped, re.IGNORECASE):
                    is_refusal = True
                    break
            if not is_refusal:
                filtered_lines.append(line)
        
        cleaned = '\n'.join(filtered_lines)
        
        # 【第三层】建议性/说明性语句
        suggestion_patterns = [
            r'你可以?将其?复制[^。\.]*',
            r'您可以?将其?复制[^。\.]*',
            r'建议[^。\.]*复制[^。\.]*',
            r'请[^。\.]*复制[^。\.]*',
            r'然后[^。\.]*保存[^。\.]*为[^。\.]*(PDF|pdf|PDF格式|pdf格式)',
            r'然后[^。\.]*粘贴[^。\.]*',
            r'然后[^。\.]*打开[^。\.]*',
            r'但(是)?可以[^。\.]*(提供|给出)[^。\.]*(介绍|内容|文本)[^。\.]*',
            r'但(是)?可以[^。\.]*将其?复制[^。\.]*',
            r'但(我|是)可以[^。\.]*(提供|给出)[^。\.]*',
        ]
        
        lines = cleaned.split('\n')
        filtered_lines = []
        for line in lines:
            line_stripped = line.strip()
            is_suggestion = False
            for pattern in suggestion_patterns:
                if re.search(pattern, line_stripped, re.IGNORECASE):
                    is_suggestion = True
                    break
            if not is_suggestion:
                filtered_lines.append(line)
        
        cleaned = '\n'.join(filtered_lines)
        
        # 【第四层】清理多余格式
        # 移除多余的空行（保留最多1个）
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        
        # 移除首尾空白
        cleaned = cleaned.strip()
        
        # 移除开头/结尾的时间戳
        cleaned = re.sub(r'^\d{8}\s*_?\s*\d{6}\s*', '', cleaned)
        cleaned = re.sub(r'\s*\d{8}\s*_?\s*\d{6}\s*$', '', cleaned)
        
        # 移除"好的"、"没问题"等前缀（如果后面跟着正文）
        cleaned = re.sub(r'^(好的|没问题|收到|明白了|OK|ok)[，,。\.]?\s*', '', cleaned, flags=re.IGNORECASE)
        
        print(f"[AsyncContent] 内容清理: 原始{len(content)}字符 → 清理后{len(cleaned)}字符")
        return cleaned
    
    def _detect_knowledge_gap_fast(self, task: ContentTask):
        """
        快速知识缺口检测（在后台线程执行，不阻塞AI回答）
        
        简化逻辑：
        1. 只提取当前查询中的关键概念
        2. 只检查全局索引（文件名）是否存在
        3. 不存在则标记为缺口
        """
        try:
            from dao.graph_dao import GraphDAO
            import re
            
            query = task.query
            print(f"[AsyncContent] 快速知识缺口检测开始: {query[:40]}...")
            
            # 1. 快速提取关键概念（简化版）
            concepts = []
            
            # 提取引号内容
            quoted = re.findall(r'["\']([^"\']+)["\']', query)
            concepts.extend([q for q in quoted if 3 <= len(q) <= 30])
            
            # 提取英文技术词（2-15个字母）
            tech_terms = re.findall(r'\b[a-zA-Z]{2,15}\b', query)
            concepts.extend([t for t in tech_terms if t.lower() not in {
                'the', 'and', 'for', 'are', 'but', 'not', 'you', 'can', 'how', 'what', 'why',
                'this', 'that', 'with', 'have', 'from', 'they', 'will', 'would', 'there', 'their'
            }])
            
            # 提取中文词组（3-10字）
            chinese_phrases = re.findall(r'[\u4e00-\u9fa5]{3,10}', query)
            concepts.extend(chinese_phrases)
            
            # 去重
            concepts = list(set(concepts))
            print(f"[AsyncContent] 提取到 {len(concepts)} 个概念: {concepts[:5]}")
            
            if not concepts:
                task.gap_info = {"gaps": [], "should_prompt": False}
                return
            
            # 2. 获取全局索引（只获取文件名列表，快速）
            existing_nodes = GraphDAO.list_wiki_files()
            existing_nodes_lower = [n.lower() for n in existing_nodes if n not in ['index', 'systemLog']]
            
            # 3. 快速检测缺口（只查文件名匹配）
            gaps = []
            for concept in concepts[:10]:  # 最多检查10个概念
                concept_lower = concept.lower()
                # 检查是否在现有节点中
                is_existing = any(
                    concept_lower in node or node in concept_lower
                    for node in existing_nodes_lower
                )
                
                if not is_existing:
                    # 简单计算优先级
                    priority = 2
                    if len(concept) >= 6:
                        priority += 1
                    if any(s in concept for s in ['技术', '原理', '方法', '框架', '算法']):
                        priority += 1
                    
                    gaps.append({
                        "concept": concept,
                        "mention_count": 1,  # 快速检测中默认为1次
                        "priority": min(priority, 5),
                        "reason": f"Wiki库中未找到「{concept}」相关节点",
                        "related_nodes": []  # 快速检测不包含相关节点
                    })
            
            # 4. 判断是否应该提示（只要有1个缺口且优先级>=2）
            should_prompt = len(gaps) > 0 and any(g["priority"] >= 2 for g in gaps)
            
            # 5. 存储结果
            task.gap_info = {
                "gaps": gaps[:3],  # 最多3个
                "suggested_query": gaps[0]["concept"] if gaps else "",
                "confidence": gaps[0]["priority"] / 5.0 if gaps else 0,
                "should_prompt": should_prompt
            }
            
            print(f"[AsyncContent] 快速检测完成 - 缺口: {len(gaps)}, 提示: {should_prompt}")
            
        except Exception as e:
            print(f"[AsyncContent] 快速知识缺口检测失败: {e}")
            # 失败时不影响主流程
            task.gap_info = {"gaps": [], "should_prompt": False}
    
    def _update_task(self, task: ContentTask, **kwargs):
        """更新任务状态"""
        with self.lock:
            for key, value in kwargs.items():
                if hasattr(task, key):
                    setattr(task, key, value)
            task.updated_at = datetime.now().isoformat()
        
        # 触发进度回调
        if "progress" in kwargs or "status" in kwargs:
            for callback in task.progress_callbacks:
                try:
                    callback(task.id, task.progress, task.status.value, task.current_step)
                except Exception as e:
                    print(f"[AsyncContent] 进度回调错误: {e}")
        
        # 触发完成回调
        if task.status == TaskStatus.COMPLETED:
            for callback in task.complete_callbacks:
                try:
                    callback(task.id, task.content, task.result)
                except Exception as e:
                    print(f"[AsyncContent] 完成回调错误: {e}")
    
    def get_task(self, task_id: str) -> Optional[ContentTask]:
        """获取任务"""
        with self.lock:
            return self.tasks.get(task_id)
    
    def get_task_status(self, task_id: str) -> Optional[Dict]:
        """获取任务状态"""
        task = self.get_task(task_id)
        if not task:
            return None
        
        status = {
            "id": task.id,
            "status": task.status.value,
            "progress": task.progress,
            "current_step": task.current_step,
            "content": task.content,
            "error": task.error,
            "result": task.result
        }
        
        # 添加知识缺口信息（如果有）
        if hasattr(task, 'knowledge_gap') and task.knowledge_gap:
            status['knowledge_gap'] = task.knowledge_gap
        
        return status
    
    def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        task = self.get_task(task_id)
        if task and task.status in [TaskStatus.PENDING, TaskStatus.PROCESSING, TaskStatus.STREAMING]:
            # 设置取消标志，流式生成时会检查这个标志
            with self.lock:
                task.is_cancelled = True
            self._update_task(task, status=TaskStatus.CANCELLED, 
                            current_step="用户取消")
            return True
        return False
    
    def register_progress_callback(self, task_id: str, callback: Callable):
        """注册进度回调"""
        task = self.get_task(task_id)
        if task:
            task.progress_callbacks.append(callback)
    
    def register_chunk_callback(self, task_id: str, callback: Callable):
        """注册流式块回调"""
        task = self.get_task(task_id)
        if task:
            task.chunk_callbacks.append(callback)
    
    def cleanup_old_tasks(self, max_age_hours: int = 1):
        """清理过期任务"""
        now = datetime.now()
        to_remove = []
        
        with self.lock:
            for task_id, task in self.tasks.items():
                if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
                    updated = datetime.fromisoformat(task.updated_at)
                    age = (now - updated).total_seconds() / 3600
                    if age > max_age_hours:
                        to_remove.append(task_id)
            
            for task_id in to_remove:
                del self.tasks[task_id]
                print(f"[AsyncContent] 清理过期任务: {task_id}")


# 全局实例
async_content_service = AsyncContentService(max_workers=2)
