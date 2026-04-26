"""
意图分析和价值评估模块
分析用户提问类型、检测知识缺口、评估是否值得保存到Wiki
"""

import re
from typing import Dict, List, Tuple
from urllib.parse import urlparse


class IntentAnalyzer:
    """意图分析器"""

    # 命令式输出关键词
    EXPORT_COMMANDS = {
        "输出": ["输出", "导出", "生成文件", "保存到"],
        "文件格式": {
            "txt": [".txt", "txt文件", "纯文本"],
            "md": [".md", "markdown", "md文件"],
            "pdf": [".pdf", "pdf文件", "PDF"],
            "docx": [".docx", "docx文件", "word", "Word文档"]
        }
    }

    # URL爬取编译关键词
    URL_COMPILE_KEYWORDS = [
        "爬取", "抓取", "添加进", "添加到", "收藏", "编译这篇文章",
        "保存这篇文章", "收录", "获取这篇文章", "抓取这篇文章"
    ]

    # 高价值信号关键词
    HIGH_VALUE_KEYWORDS = [
        "对比", "比较", "总结", "归纳", "分析", "指南", "完整",
        "全面", "教程", "详解", "深入", "原理", "实现", "设计",
        "架构", "模式", "最佳实践", "优缺点", "区别", "联系",
        "以.md总结", "以.md输出", "生成文档", "做张表", "列表",
        "表格", "PPT", "幻灯片", "流程图", "图表"
    ]

    # 追问关键词
    FOLLOW_UP_KEYWORDS = ["那", "还有", "如果", "但是", "为什么", "如何", "那么", "接着", "继续"]

    @staticmethod
    def analyze_query(query: str) -> Dict:
        """
        分析用户查询的意图
        
        返回: {
            "query_type": "question" | "comparison" | "explanation" | "guide" | "export" | "url_compile" | "casual",
            "entities": [...],
            "format_request": None | "md" | "txt" | "pdf" | "docx",
            "is_export_command": bool,
            "export_format": None | str,
            "is_url_compile": bool,
            "url": None | str,
            "confidence": float
        }
        """
        query_lower = query.lower()

        # 检测URL编译意图（优先级最高）
        is_url_compile, url = IntentAnalyzer._detect_url_compile(query)
        if is_url_compile:
            return {
                "query_type": "url_compile",
                "entities": [url] if url else [],
                "format_request": None,
                "is_export_command": False,
                "export_format": None,
                "is_url_compile": True,
                "url": url,
                "confidence": 0.9
            }

        # 检测是否是命令式输出
        is_export, export_format = IntentAnalyzer._detect_export_command(query)

        # 检测查询类型
        query_type = IntentAnalyzer._detect_query_type(query)

        # 提取实体（简化版：提取引号/书名号/关键名词）
        entities = IntentAnalyzer._extract_entities(query)

        return {
            "query_type": query_type,
            "entities": entities,
            "format_request": export_format if is_export else None,
            "is_export_command": is_export,
            "export_format": export_format,
            "is_url_compile": False,
            "url": None,
            "confidence": 0.8
        }

    @staticmethod
    def _detect_export_command(query: str) -> Tuple[bool, str]:
        """检测是否是命令式输出"""
        query_lower = query.lower()

        # 检查是否包含输出/导出关键词
        has_export = any(kw in query_lower for kw in IntentAnalyzer.EXPORT_COMMANDS["输出"])
        if not has_export:
            return False, None

        # 检测请求的文件格式
        for fmt, keywords in IntentAnalyzer.EXPORT_COMMANDS["文件格式"].items():
            if any(kw in query_lower for kw in keywords):
                return True, fmt

        # 有输出命令但没指定格式，默认md
        return True, "md"

    @staticmethod
    def _detect_url_compile(query: str) -> Tuple[bool, str]:
        """
        检测是否是URL编译意图
        
        匹配模式:
        - "将 https://xxx 添加到我的wiki"
        - "爬取 www.xxx.com 这篇文章"
        - 包含 http/https URL + 编译/爬取/添加等关键词
        
        返回: (is_url_compile, url_or_none)
        """
        # 1. 检测URL - 只匹配ASCII URL字符，避免吞入中文
        # 使用 re.ASCII 确保 \w 只匹配 a-zA-Z0-9_
        url_pattern = r'https?://[\w\-._~:/?#\[\]@!$&\'()*+,;=%]+'
        
        found_urls = re.findall(url_pattern, query, re.IGNORECASE | re.ASCII)
        
        if not found_urls:
            return False, None
        
        # 取第一个URL
        url = found_urls[0]
        
        # 清理URL末尾的标点（不包括URL合法字符）
        url = re.sub(r'[.,;:!?)\]}]+$', '', url)
        
        # 验证URL格式是否合理（至少包含域名）
        try:
            parsed = urlparse(url)
            if not parsed.netloc or '.' not in parsed.netloc:
                return False, None
        except:
            return False, None
        
        # 2. 检测是否包含编译/爬取/添加等关键词
        has_compile_keyword = any(kw in query for kw in IntentAnalyzer.URL_COMPILE_KEYWORDS)
        
        # 3. 或者包含 wiki/知识库/收藏/保存 等关键词
        wiki_keywords = ["wiki", "知识库", "收藏", "保存", "编译", "收录"]
        has_wiki_keyword = any(kw in query.lower() for kw in wiki_keywords)
        
        if has_compile_keyword or has_wiki_keyword:
            return True, url
        
        # 如果只包含URL但没有明确意图关键词，也可能是编译意图
        return True, url

    @staticmethod
    def _detect_query_type(query: str) -> str:
        """检测查询类型"""
        query_lower = query.lower()

        if any(kw in query_lower for kw in ["对比", "比较", "区别", "差异"]):
            return "comparison"

        if any(kw in query_lower for kw in ["解释", "什么是", "概念", "定义"]):
            return "explanation"

        if any(kw in query_lower for kw in ["教程", "指南", "步骤", "如何", "方法"]):
            return "guide"

        if any(kw in query_lower for kw in ["分析", "原理", "为什么"]):
            return "analysis"

        if any(kw in query_lower for kw in ["你好", "谢谢", "在吗", "再见"]):
            return "casual"

        return "question"

    @staticmethod
    def _extract_entities(query: str) -> List[str]:
        """提取查询中的关键实体 - 智能过滤命令词"""
        entities = []

        # 提取双引号内容（最高优先级）
        quoted = re.findall(r'"([^"]+)"', query)
        entities.extend(quoted)

        # 提取书名号内容
        book_titles = re.findall(r'《([^》]+)》', query)
        entities.extend(book_titles)

        # 提取英文专有名词（大写字母开头的单词）
        short_query = query[:200]
        english_names = re.findall(r'[A-Z][a-zA-Z]{2,}', short_query)
        entities.extend(english_names)

        # 【关键修复】先清洗命令词，再提取中文主题词
        # 命令词模式（用于从查询中移除）
        command_patterns = [
            r'output', r'导出', r'输出', r'export', r'保存', r'存储', r'下载',
            r'格式', r'md', r'pdf', r'txt', r'docx', r'markdown', r'word',
            r'一篇', r'一份', r'一个', r'这个', r'那个',
            r'以', r'为', r'到', r'在', r'从', r'由', r'向', r'对',
            r'内容', r'报告', r'文档', r'文件', r'文章',
        ]
        
        # 清洗查询：移除命令词
        cleaned_query = short_query
        for pattern in command_patterns:
            cleaned_query = re.sub(pattern, '', cleaned_query, flags=re.IGNORECASE)
        
        # 从清洗后的查询中提取连续的中文词（2-10个字）
        chinese_words = re.findall(r'[\u4e00-\u9fa5]{2,10}', cleaned_query)
        entities.extend(chinese_words)

        # 去重并保持顺序
        seen = set()
        unique_entities = []
        for e in entities:
            e_lower = e.strip().lower()
            if e_lower and e_lower not in seen:
                seen.add(e_lower)
                unique_entities.append(e.strip())

        return unique_entities[:3]  # 最多3个实体

    @staticmethod
    def evaluate_save_value(query: str, response: str, local_results: List = None, context: List = None) -> Tuple[int, List[str]]:
        """
        评估对话内容的保存价值

        返回: (分数, 信号列表)
        """
        score = 0
        signals = []

        # 信号1: 明确的结构化请求 (30分)
        if any(kw in query.lower() for kw in IntentAnalyzer.HIGH_VALUE_KEYWORDS):
            score += 30
            signals.append("结构化输出")

        # 信号2: 知识缺口 (25分)
        if local_results is None or len(local_results) == 0:
            score += 25
            signals.append("新知识")

        # 信号3: 生成内容的质量 (20分)
        if IntentAnalyzer._has_structure(response):
            score += 20
            signals.append("内容结构化")

        # 信号4: 涉及多个概念 (15分)
        entities = IntentAnalyzer._extract_entities(query)
        if len(entities) >= 2:
            score += 15
            signals.append("多概念关联")

        # 信号5: 长度指标 (10分)
        if len(response) > 500:
            score += 10
            signals.append("内容丰富")

        # 信号6: 多轮追问 (10分)
        if context and len(context) > 4:
            follow_up_count = IntentAnalyzer._count_follow_ups(context)
            if follow_up_count >= 2:
                score += 10
                signals.append(f"深度探讨({follow_up_count}轮)")

        return score, signals

    @staticmethod
    def _has_structure(content: str) -> bool:
        """检测内容是否有结构化特征"""
        structure_markers = [
            r'#{1,3}\s+',          # Markdown标题
            r'-\s+|\*\s+|\d+\.\s+',  # 列表
            r'\|.*\|',               # 表格
            r'```',                  # 代码块
            r'---+',                 # 分割线
        ]
        for pattern in structure_markers:
            if re.search(pattern, content):
                return True
        return False

    @staticmethod
    def _count_follow_ups(context: List[Dict]) -> int:
        """统计追问次数"""
        count = 0
        for msg in context:
            if msg.get("role") == "user":
                if any(kw in msg["content"] for kw in IntentAnalyzer.FOLLOW_UP_KEYWORDS):
                    count += 1
        return count

    @staticmethod
    def should_ask_save(score: int) -> str:
        """
        根据分数决定保存行为

        返回: "ask" | "silent" | "no"
        """
        if score >= 60:
            return "ask"      # 明确询问
        elif score >= 40:
            return "silent"   # 静默提示（小按钮）
        else:
            return "no"       # 不询问

    @staticmethod
    def evaluate_knowledge_gap_score(
        query: str,
        context: List[Dict],
        gap_info: Dict,
        local_results: List = None
    ) -> Tuple[int, List[str]]:
        """
        评估知识缺口的保存价值（新增评分方法）
        
        专门针对知识缺口检测结果的评分，阈值更低
        
        Args:
            query: 当前用户提问
            context: 对话历史
            gap_info: 知识缺口检测结果
            local_results: 本地Wiki检索结果
        
        Returns: (分数, 信号列表)
        """
        score = 0
        signals = []
        
        if not gap_info or not gap_info.get("gaps"):
            return score, signals
        
        # 获取最高优先级的缺口
        top_gap = gap_info["gaps"][0]
        
        # 信号1: 概念重复提及 (35分)
        mention_count = top_gap.get("mention_count", 0)
        if mention_count >= 5:
            score += 35
            signals.append(f"高频提及({mention_count}次)")
        elif mention_count >= 3:
            score += 30
            signals.append(f"多次提及({mention_count}次)")
        elif mention_count >= 2:
            score += 20
            signals.append(f"重复提及({mention_count}次)")
        
        # 信号2: 优先级加成 (20分)
        priority = top_gap.get("priority", 0)
        if priority >= 4:
            score += 20
            signals.append("高优先级缺口")
        elif priority >= 3:
            score += 15
            signals.append("中优先级缺口")
        
        # 信号3: 关联现有知识网络 (20分)
        related_nodes = top_gap.get("related_nodes", [])
        if len(related_nodes) >= 2:
            score += 20
            signals.append("关联多个现有节点")
        elif len(related_nodes) >= 1:
            score += 10
            signals.append("关联现有知识点")
        
        # 信号4: 对话深度 (15分)
        user_messages = [m for m in context if m.get("role") == "user"]
        if len(user_messages) >= 4:
            score += 15
            signals.append(f"深度对话({len(user_messages)}轮)")
        elif len(user_messages) >= 2:
            score += 10
            signals.append(f"多轮探讨({len(user_messages)}轮)")
        
        # 信号5: 知识缺口置信度 (10分)
        confidence = gap_info.get("confidence", 0)
        if confidence >= 0.8:
            score += 10
            signals.append("高置信度")
        elif confidence >= 0.6:
            score += 5
        
        return score, signals
