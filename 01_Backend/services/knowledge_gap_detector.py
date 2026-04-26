"""
知识缺口检测模块
检测用户对话中反复提及但Wiki库中不存在的概念，实现复利知识积累
"""

import re
from typing import Dict, List, Tuple, Optional
from collections import Counter
from dao.graph_dao import GraphDAO


class KnowledgeGapDetector:
    """知识缺口检测器"""

    # 高价值概念信号词
    CONCEPT_SIGNALS = [
        "什么", "如何", "为什么", "区别", "比较", "对比",
        "原理", "机制", "方法", "流程", "步骤", "设计",
        "架构", "模式", "策略", "技巧", "优化", "分析"
    ]

    # 停用词（避免误提取）
    STOPWORDS = {
        "这个", "那个", "一个", "一些", "很多", "非常", "真的",
        "可以", "需要", "应该", "可能", "没有", "是不是",
        "什么", "怎么", "如何", "为什么", "哪里", "谁",
        "的", "了", "在", "是", "有", "和", "与", "或",
        "但", "而", "及", "则", "却", "吗", "呢", "吧",
        "啊", "哦", "嗯", "呀", "哈", "哎", "唉", "哇"
    }

    # 对话追踪缓存（会话级别）
    _session_concepts = {}

    @staticmethod
    def analyze_knowledge_gap(
        query: str,
        context: List[Dict],
        session_id: str = "default",
        existing_nodes: List[str] = None
    ) -> Dict:
        """
        分析对话中的知识缺口
        
        Args:
            query: 当前用户提问
            context: 对话历史
            session_id: 会话ID
            existing_nodes: 现有Wiki节点列表（None则自动加载）
        
        Returns: {
            "gaps": [
                {
                    "concept": "概念名称",
                    "mention_count": 出现次数,
                    "related_nodes": ["相关现有节点"],
                    "priority": 优先级(1-5),
                    "reason": "推荐理由"
                }
            ],
            "suggested_query": "建议的查询/节点标题",
            "confidence": 置信度(0-1),
            "should_prompt": 是否应该提示用户
        }
        """
        # 1. 提取当前对话的概念
        current_concepts = KnowledgeGapDetector._extract_concepts(query)
        
        # 2. 追踪会话中的概念频率
        concept_frequency = KnowledgeGapDetector._track_concepts(
            session_id, current_concepts, context
        )
        
        # 3. 获取现有Wiki节点
        if existing_nodes is None:
            existing_nodes = GraphDAO.list_wiki_files()
        
        # 4. 检测缺口
        gaps = KnowledgeGapDetector._detect_gaps(
            concept_frequency, existing_nodes, context
        )
        
        # 5. 计算是否应该提示
        should_prompt = KnowledgeGapDetector._should_prompt_user(gaps, context)
        
        return {
            "gaps": gaps,
            "suggested_query": gaps[0]["concept"] if gaps else "",
            "confidence": gaps[0]["priority"] / 5.0 if gaps else 0,
            "should_prompt": should_prompt,
            "concept_frequency": concept_frequency
        }

    @staticmethod
    def _extract_concepts(text: str) -> List[str]:
        """
        从文本中提取关键概念
        
        优化策略：
        1. 提取引号/书名号内容（高价值）
        2. 提取英文技术名词（如Vue, React, Python）
        3. 提取"XX技术"/"XX框架"/"XX原理"等组合词
        4. 提取中文词组并过滤
        5. 扫描全文而不仅是前300字符
        """
        concepts = []
        text_for_analysis = text[:1000]  # 增加到1000字符以获取更多概念
        
        # 提取引号内容（用户强调的概念）
        # 匹配单引号或双引号括起来的内容
        quoted = re.findall(r'["\']([^"\']+)["\']', text)
        concepts.extend([q for q in quoted if len(q) >= 3 and len(q) <= 50])
        
        # 提取书名号（书籍/文章）
        book_titles = re.findall(r'《([^》]+)》', text)
        concepts.extend(book_titles)
        
        # 提取英文技术名词（2个字母以上，包括小写）
        # 如: vue, react, python, api, http
        tech_terms = re.findall(r'\b[a-zA-Z]{2,}(?:\.[a-zA-Z]+)*\b', text_for_analysis)
        # 过滤常见非技术词
        common_words = {'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'can', 'had', 'her', 'was', 'one', 'our', 'out', 'day', 'get', 'has', 'him', 'his', 'how', 'its', 'may', 'new', 'now', 'old', 'see', 'two', 'way', 'who', 'boy', 'did', 'she', 'use', 'her', 'been', 'have', 'said', 'time', 'than', 'them', 'into', 'just', 'like', 'over', 'also', 'back', 'only', 'know', 'take', 'year', 'good', 'some', 'come', 'make', 'well', 'were', 'what', 'your'}
        tech_terms = [t for t in tech_terms if t.lower() not in common_words and len(t) <= 20]
        concepts.extend(tech_terms)
        
        # 提取技术组合词：XX技术/XX框架/XX原理/XX方法/XX模式
        tech_patterns = re.findall(r'[\u4e00-\u9fa5]{2,6}(?:技术|框架|原理|机制|方法|模式|算法|协议|组件|工具|平台|系统|语言|库|引擎|服务)', text_for_analysis)
        concepts.extend(tech_patterns)
        
        # 提取中文词组（3-10个字，增加到10字）
        chinese_phrases = re.findall(r'[\u4e00-\u9fa5]{3,10}', text_for_analysis)
        
        # 过滤停用词和常见词
        filtered_phrases = []
        for phrase in chinese_phrases:
            # 跳过纯停用词组合
            if phrase in KnowledgeGapDetector.STOPWORDS:
                continue
            # 跳过太短或太长的
            if len(phrase) < 3 or len(phrase) > 12:
                continue
            # 跳过纯数字
            if re.match(r'^[\d一二三四五六七八九十百千万]+$', phrase):
                continue
            filtered_phrases.append(phrase)
        
        concepts.extend(filtered_phrases)
        
        # 去重（保持大小写敏感以区分专有名词）
        unique_concepts = []
        seen = set()
        for c in concepts:
            lower_c = c.lower()
            if lower_c not in seen and len(c) >= 2:
                seen.add(lower_c)
                unique_concepts.append(c)
        
        return unique_concepts[:15]  # 增加到15个

    @staticmethod
    def _track_concepts(
        session_id: str,
        current_concepts: List[str],
        context: List[Dict]
    ) -> Dict[str, int]:
        """
        追踪会话中的概念频率
        
        Returns: {概念: 出现次数}
        """
        # 初始化会话追踪
        if session_id not in KnowledgeGapDetector._session_concepts:
            KnowledgeGapDetector._session_concepts[session_id] = Counter()
        
        frequency = KnowledgeGapDetector._session_concepts[session_id]
        
        # 添加当前查询的概念
        for concept in current_concepts:
            frequency[concept] += 1
        
        # 扫描历史对话中的概念
        for msg in context:
            if msg.get("role") == "user":
                msg_concepts = KnowledgeGapDetector._extract_concepts(msg["content"])
                for concept in msg_concepts:
                    frequency[concept] += 1
        
        return dict(frequency)

    @staticmethod
    def _detect_gaps(
        concept_frequency: Dict[str, int],
        existing_nodes: List[str],
        context: List[Dict]
    ) -> List[Dict]:
        """
        检测Wiki中不存在的概念（知识缺口）
        
        Returns: 缺口列表，按优先级排序
        """
        gaps = []
        
        # 获取节点内容缓存（用于关联分析）
        node_content_cache = {}
        
        for concept, count in concept_frequency.items():
            # 优化：单次深度对话中的新概念也可触发（降低阈值到1次）
            # 但要求概念长度足够（≥3字）且不是停用词
            if count < 1:
                continue
            
            # 过滤太短的词（少于3个字符通常不够具体）
            if len(concept) < 3:
                continue
            
            # 检查是否存在对应节点
            is_existing = False
            for node_id in existing_nodes:
                if node_id in ["index", "systemLog"]:
                    continue
                
                # 精确匹配或高度相似
                if concept.lower() in node_id.lower() or node_id.lower() in concept.lower():
                    is_existing = True
                    break
                
                # 检查内容是否相关
                if node_id not in node_content_cache:
                    content = GraphDAO.read_wiki_file(node_id)
                    node_content_cache[node_id] = content
                
                if node_content_cache[node_id] and concept in node_content_cache[node_id]:
                    # 概念在内容中被提及，但不一定是节点本身
                    pass
            
            if is_existing:
                continue
            
            # 找到相关节点
            related = KnowledgeGapDetector._find_related_nodes(
                concept, existing_nodes, node_content_cache
            )
            
            # 计算优先级
            priority = KnowledgeGapDetector._calculate_priority(
                concept, count, related
            )
            
            # 生成推荐理由
            reason = KnowledgeGapDetector._generate_reason(
                concept, count, related
            )
            
            gaps.append({
                "concept": concept,
                "mention_count": count,
                "related_nodes": related[:3],  # 最多3个相关节点
                "priority": priority,
                "reason": reason
            })
        
        # 按优先级降序排序
        gaps.sort(key=lambda x: x["priority"], reverse=True)
        
        return gaps[:3]  # 最多返回3个缺口

    @staticmethod
    def _find_related_nodes(
        concept: str,
        existing_nodes: List[str],
        content_cache: Dict[str, str]
    ) -> List[str]:
        """查找与概念相关的现有节点"""
        related = []
        
        for node_id in existing_nodes:
            if node_id in ["index", "systemLog"]:
                continue
            
            # 检查内容相关性
            content = content_cache.get(node_id, "")
            if not content:
                continue
            
            # 简单关键词匹配
            if concept in content:
                related.append(node_id)
                continue
            
            # 检查标题相关性
            if any(word in node_id for word in KnowledgeGapDetector._split_concept(concept)):
                related.append(node_id)
        
        return related

    @staticmethod
    def _calculate_priority(
        concept: str,
        mention_count: int,
        related_nodes: List[str]
    ) -> int:
        """
        计算概念优先级 (1-5)
        
        优化：降低阈值，让单次深度对话中的新概念也能触发提示
        """
        priority = 2  # 基础分提高到2，确保单次提到也有机会触发
        
        # 提及次数加分（降低门槛）
        if mention_count >= 4:
            priority += 2
        elif mention_count >= 2:
            priority += 1
        
        # 相关节点加分（说明是知识网络的一部分）
        if len(related_nodes) >= 2:
            priority += 1
        elif len(related_nodes) >= 1:
            priority += 0.5
        
        # 检查是否包含高价值信号词（重要加分项）
        if any(signal in concept for signal in KnowledgeGapDetector.CONCEPT_SIGNALS):
            priority += 1  # 提高权重
        
        # 概念长度（较长的概念通常更有价值）
        if len(concept) >= 6:
            priority += 1
        elif len(concept) >= 4:
            priority += 0.5
        
        # 英文技术名词加分
        if re.match(r'^[A-Z][a-zA-Z]+$', concept):
            priority += 0.5
        
        return min(int(priority), 5)

    @staticmethod
    def _generate_reason(
        concept: str,
        mention_count: int,
        related_nodes: List[str]
    ) -> str:
        """生成推荐理由"""
        reasons = []
        
        if mention_count >= 3:
            reasons.append(f"你在对话中{mention_count}次提到")
        
        if related_nodes:
            related_str = "、".join(related_nodes[:2])
            reasons.append(f"与现有知识点「{related_str}」相关")
        
        if len(concept) >= 4:
            reasons.append("这是一个值得记录的知识概念")
        
        if not reasons:
            return "这个概念可能对知识库有价值"
        
        return "，".join(reasons)

    @staticmethod
    def _split_concept(concept: str) -> List[str]:
        """将概念拆分为关键词"""
        # 简单按字拆分，实际可以使用分词库
        return [concept[i:i+2] for i in range(0, len(concept), 2)]

    @staticmethod
    def _should_prompt_user(gaps: List[Dict], context: List[Dict]) -> bool:
        """
        判断是否应该提示用户
        
        优化后条件（更容易触发）：
        1. 有至少1个缺口（priority >= 2即可）
        2. 只要有1轮用户对话即可（深度对话中随时可触发）
        3. 非空对话
        """
        if not gaps:
            return False
        
        # 检查是否有足够优先级的缺口（降低到2）
        valid_priority = any(gap["priority"] >= 2 for gap in gaps)
        if not valid_priority:
            return False
        
        # 只要有用户对话即可（不再限制轮次）
        user_messages = [m for m in context if m.get("role") == "user"]
        if len(user_messages) < 1:
            return False
        
        return True

    @staticmethod
    def clear_session(session_id: str):
        """清空会话追踪"""
        if session_id in KnowledgeGapDetector._session_concepts:
            del KnowledgeGapDetector._session_concepts[session_id]

    @staticmethod
    def get_session_stats(session_id: str) -> Dict:
        """获取会话统计信息"""
        if session_id not in KnowledgeGapDetector._session_concepts:
            return {"total_concepts": 0, "top_concepts": []}
        
        frequency = KnowledgeGapDetector._session_concepts[session_id]
        return {
            "total_concepts": len(frequency),
            "top_concepts": frequency.most_common(5)
        }
