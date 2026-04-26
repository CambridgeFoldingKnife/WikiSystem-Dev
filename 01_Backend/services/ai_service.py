"""
AI 服务
处理与 Kimi API 的交互
"""

import json
import re
import requests
from typing import Dict, Any, List
from config import Config, ModelConfig
from models import Node


class AIService:
    """AI 服务类"""

    @staticmethod
    def select_model_and_params(text_content: str) -> tuple:
        """
        根据内容长度选择合适的模型和参数
        返回: (model, max_tokens)
        """
        from utils import estimate_tokens

        estimated_tokens = estimate_tokens(text_content)

        # 使用用户配置的模型名称
        user_model = Config.get_model_name()

        # 如果配置了128k级别的模型名称，优先使用
        if estimated_tokens > ModelConfig.TOKEN_THRESHOLD_128K:
            return user_model, ModelConfig.MAX_TOKENS_128K
        elif estimated_tokens > ModelConfig.TOKEN_THRESHOLD_32K:
            return user_model, ModelConfig.MAX_TOKENS_128K
        else:
            # 使用用户配置的模型
            return user_model, ModelConfig.MAX_TOKENS_32K

    @staticmethod
    def call_kimi_api(text_content: str, existing_nodes: List[Node] = None) -> Dict[str, Any]:
        """
        调用 AI API 进行知识原子化处理

        Args:
            text_content: 要编译的原始文本
            existing_nodes: 已存在的节点列表，用于检查重复

        Returns:
            包含 nodes 和 new_links 的字典
        """
        api_key = Config.get_api_key()
        if not api_key:
            raise Exception("未配置 API Key，请在设置中填写你的 API Key")

        # 检查内容长度
        from utils import estimate_tokens
        estimated_tokens = estimate_tokens(text_content)

        # 如果文本过长，进行截断并提示
        max_tokens = 120000
        if estimated_tokens > max_tokens + 20000:
            print(f"[Warning] 文本过长 ({estimated_tokens:.0f} tokens)，截断处理")
            text_content = text_content[:max_tokens] + "\n\n[内容已截断...]"

        # 选择模型和参数
        model, max_output_tokens = AIService.select_model_and_params(text_content)

        # 加载系统提示词
        from prompts import COMPILE_PROMPT
        system_prompt = COMPILE_PROMPT

        # 如果提供了现有节点，添加到提示词中以避免重复
        existing_hint = ""
        if existing_nodes:
            existing_names = ", ".join([n.id for n in existing_nodes[:20]])  # 限制数量
            existing_hint = f"\n\n【注意】以下概念已存在，如相关内容请直接链接: {existing_names}"

        # 调用 API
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
            "temperature": ModelConfig.TEMPERATURE,
            "max_tokens": max_output_tokens
        }

        api_url = Config.get_api_url()
        print(f"[AI API] 使用模型: {model}, API: {api_url}, 估计输入: {estimated_tokens:.0f} tokens, 最大输出: {max_output_tokens} tokens")
        print(f"[AI API] 提示词要求: 强制原子化，最少节点数根据文本长度确定")

        try:
            response = requests.post(
                api_url,
                headers=headers,
                json=payload,
                timeout=ModelConfig.TIMEOUT
            )
            response.raise_for_status()
            result = response.json()

            # 解析 API 返回的内容
            content = result["choices"][0]["message"]["content"]

            # 检查是否因为长度被截断
            finish_reason = result["choices"][0].get("finish_reason", "")
            if finish_reason == "length":
                print(f"[Warning] 模型输出被截断，可能需要分段处理")

            # 清理可能的 Markdown 代码块标记
            content = re.sub(r'^```json\s*', '', content)
            content = re.sub(r'\s*```$', '', content)
            content = content.strip()

            # 解析 JSON
            try:
                graph_data = json.loads(content)
                return graph_data
            except json.JSONDecodeError as e:
                # 尝试修复不完整的 JSON
                return AIService._try_fix_json(content, e)

        except requests.exceptions.Timeout:
            raise Exception("Kimi API 请求超时，请稍后重试")
        except requests.exceptions.RequestException as e:
            raise Exception(f"Kimi API 请求失败: {str(e)}")

    @staticmethod
    def _try_fix_json(content: str, original_error: Exception) -> Dict[str, Any]:
        """尝试修复不完整的 JSON"""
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
        error_msg = f"API 返回的 JSON 解析失败: {str(original_error)}"
        print(f"[Error] {error_msg}")
        print(f"[Error] 原始内容前 1000 字符: {content[:1000]}")
        raise Exception(f"{error_msg}\n原始内容: {content[:500]}...")

    @staticmethod
    def generate_chat(
        query: str,
        context: str = "",
        max_tokens: int = 8000
    ) -> str:
        """
        统一问答接口 - 完全信任LLM自主判断输出格式
        
        Args:
            query: 用户问题
            context: 可选的上下文信息（本地Wiki检索结果）
            max_tokens: 最大输出token
        
        Returns:
            自然语言回复字符串
        """
        api_key = Config.get_api_key()
        if not api_key:
            raise Exception("未配置 API Key，请在设置中填写你的 API Key")
        
        model = Config.get_model_name()
        
        # 检测是否是导出命令
        query_lower = query.lower()
        is_export_command = any(kw in query_lower for kw in ['output', '导出', 'export', '保存', '输出', '以pdf', '以md', '以txt', '以docx'])
        
        if is_export_command:
            # 导出命令专用系统提示词 - 严格禁止拒绝
            system_prompt = """你是专业的AI助手和内容生成引擎。

重要规则：
1. 用户要求输出/导出文件时，你只需要生成高质量的内容即可，不需要也不能够执行文件保存操作
2. 绝对不要说"抱歉，我不能创建/保存文件"之类的话
3. 绝对不要说"作为AI我无法..."之类的话
4. 绝对不要说"你可以复制粘贴..."之类的话
5. 直接回答用户的问题，输出完整的内容
6. 用户会自行处理文件保存，你只需专注于生成优质内容

直接输出内容，不要多余的开场白或结束语。"""
        else:
            system_prompt = """你是专业的AI助手。请根据用户的具体需求，自然、准确地回答问题。

要求：
- 用户要技术博客 → 输出完整的技术博客
- 用户要简单解释 → 简洁明了地回答
- 用户要代码示例 → 提供可运行的代码
- 完全信任用户，根据用户的具体指令调整输出格式和深度
- 直接输出内容，不要多余的开场白或结束语"""

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        user_content = query
        if context:
            user_content = f"参考资料：\n{context}\n\n---\n\n{query}"
        
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            "temperature": 0.7,
            "max_tokens": max_tokens,
            "top_p": 0.9,
        }
        
        api_url = Config.get_api_url()
        print(f"[ChatGen] model={model}, api={api_url}, max_tokens={max_tokens}")
        
        try:
            response = requests.post(
                api_url,
                headers=headers,
                json=payload,
                timeout=ModelConfig.TIMEOUT
            )
            response.raise_for_status()
            result = response.json()
            
            content = result["choices"][0]["message"]["content"]
            content = re.sub(r'^```markdown\s*', '', content)
            content = re.sub(r'^```\s*', '', content)
            content = re.sub(r'\s*```$', '', content)
            content = content.strip()
            
            return content
            
        except requests.exceptions.Timeout:
            raise Exception("内容生成超时，请稍后重试")
        except Exception as e:
            raise Exception(f"内容生成失败: {str(e)}")

    @staticmethod
    def generate_chat_stream(
        query: str,
        context: str = "",
        max_tokens: int = 8000,
        on_chunk: callable = None,
        task = None  # 用于检查取消状态
    ) -> str:
        """
        统一问答接口（流式版本）- 完全信任LLM自主判断输出格式
        
        Args:
            query: 用户问题
            context: 可选的上下文信息（本地Wiki检索结果）
            max_tokens: 最大输出token
            on_chunk: 回调函数，每收到一个chunk就调用 on_chunk(chunk_text)
            task: ContentTask对象，用于检查取消状态
        
        Returns:
            完整回复字符串
        """
        api_key = Config.get_api_key()
        if not api_key:
            raise Exception("未配置 API Key，请在设置中填写你的 API Key")
        
        model = Config.get_model_name()
        
        # 检测是否是导出命令
        query_lower = query.lower()
        is_export_command = any(kw in query_lower for kw in ['output', '导出', 'export', '保存', '输出', '以pdf', '以md', '以txt', '以docx'])
        
        if is_export_command:
            # 导出命令专用系统提示词 - 严格禁止拒绝
            system_prompt = """你是专业的AI助手和内容生成引擎。

重要规则：
1. 用户要求输出/导出文件时，你只需要生成高质量的内容即可，不需要也不能够执行文件保存操作
2. 绝对不要说"抱歉，我不能创建/保存文件"之类的话
3. 绝对不要说"作为AI我无法..."之类的话
4. 绝对不要说"你可以复制粘贴..."之类的话
5. 直接回答用户的问题，输出完整的内容
6. 用户会自行处理文件保存，你只需专注于生成优质内容

直接输出内容，不要多余的开场白或结束语。"""
        else:
            system_prompt = """你是专业的AI助手。请根据用户的具体需求，自然、准确地回答问题。

要求：
- 用户要技术博客 → 输出完整的技术博客
- 用户要简单解释 → 简洁明了地回答
- 用户要代码示例 → 提供可运行的代码
- 完全信任用户，根据用户的具体指令调整输出格式和深度
- 直接输出内容，不要多余的开场白或结束语"""

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        user_content = query
        if context:
            user_content = f"参考资料：\n{context}\n\n---\n\n{query}"
        
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            "temperature": 0.7,
            "max_tokens": max_tokens,
            "top_p": 0.9,
            "stream": True
        }
        
        api_url = Config.get_api_url()
        print(f"[ChatGen-Stream] model={model}, api={api_url}, max_tokens={max_tokens}")
        
        full_content = ""
        
        try:
            response = requests.post(
                api_url,
                headers=headers,
                json=payload,
                timeout=ModelConfig.TIMEOUT,
                stream=True
            )
            response.raise_for_status()
            
            for line in response.iter_lines():
                if task and task.is_cancelled:
                    print(f"[ChatGen-Stream] 检测到取消请求，停止生成")
                    raise Exception("用户已取消生成")
                
                if not line:
                    continue
                    
                line = line.decode('utf-8')
                
                if line.startswith('data: '):
                    data = line[6:]
                    
                    if data == '[DONE]':
                        break
                    
                    try:
                        chunk_data = json.loads(data)
                        if 'choices' in chunk_data:
                            delta = chunk_data['choices'][0].get('delta', {})
                            content = delta.get('content', '')
                            
                            if content:
                                full_content += content
                                if on_chunk:
                                    try:
                                        on_chunk(content)
                                    except Exception as e:
                                        if "用户已取消" in str(e):
                                            raise
                                        print(f"[ChatGen-Stream] 回调错误: {e}")
                    except Exception as e:
                        if "用户已取消" in str(e):
                            raise
                        if isinstance(e, json.JSONDecodeError):
                            continue
                        raise
            
            # 清理markdown代码块标记
            try:
                full_content = re.sub(r'^```markdown\s*', '', full_content)
                full_content = re.sub(r'^```\s*', '', full_content)
                full_content = re.sub(r'\s*```$', '', full_content)
                full_content = full_content.strip()
            except Exception as strip_e:
                print(f"[ChatGen-Stream] 清理markdown标记失败: {strip_e}")
                # 如果清理失败，保留原始内容
            
            return full_content
            
        except requests.exceptions.Timeout:
            # 如果已经有内容，返回已有内容而不是抛出异常
            if full_content:
                print(f"[ChatGen-Stream] 超时但已有内容，返回已有内容")
                return full_content
            raise Exception("内容生成超时，请稍后重试")
        except Exception as e:
            # 如果已经有内容，返回已有内容而不是抛出异常
            if full_content:
                print(f"[ChatGen-Stream] 异常但已有内容，返回已有内容: {e}")
                return full_content
            raise Exception(f"内容生成失败: {str(e)}")



    @staticmethod
    def calculate_expected_nodes(text_length: int) -> int:
        """根据文本长度计算期望的最少节点数"""
        if text_length > 8000:
            return 8
        elif text_length > 3000:
            return 5
        elif text_length > 1000:
            return 3
        else:
            return 2

    @staticmethod
    def call_kimi_api_stream(
        system_prompt: str,
        user_message: str,
        on_chunk: callable = None,
        model: str = None,
        max_tokens: int = 4000
    ):
        """
        流式调用 Kimi API
        
        Args:
            system_prompt: 系统提示词
            user_message: 用户消息
            on_chunk: 回调函数，接收每个chunk
            model: 指定模型，None则自动选择
            max_tokens: 最大输出token
            
        Yields:
            每个内容块
        """
        api_key = Config.get_api_key()
        if not api_key:
            raise Exception("未配置 API Key，请在设置中填写你的 API Key")
        
        # 自动选择模型
        if model is None:
            model = Config.get_model_name()
        
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            "temperature": 0.7,
            "max_tokens": max_tokens,
            "stream": True  # 启用流式
        }
        
        api_url = Config.get_api_url()
        print(f"[Kimi Stream] 使用模型: {model}, API: {api_url}, 流式生成")
        
        try:
            response = requests.post(
                api_url,
                headers=headers,
                json=payload,
                timeout=ModelConfig.TIMEOUT,
                stream=True
            )
            response.raise_for_status()
            
            # 处理SSE流
            for line in response.iter_lines():
                if not line:
                    continue
                    
                line = line.decode('utf-8')
                
                # SSE格式: data: {...}
                if line.startswith('data: '):
                    data = line[6:]  # 去掉 "data: "
                    
                    if data == '[DONE]':
                        break
                    
                    try:
                        chunk_data = json.loads(data)
                        if 'choices' in chunk_data:
                            delta = chunk_data['choices'][0].get('delta', {})
                            content = delta.get('content', '')
                            
                            if content:
                                if on_chunk:
                                    on_chunk(content)
                                yield content
                                
                    except json.JSONDecodeError:
                        continue
                        
        except requests.exceptions.Timeout:
            raise Exception("Kimi API 流式请求超时")
        except Exception as e:
            raise Exception(f"Kimi API 流式请求失败: {str(e)}")

    @staticmethod
    def quick_generate(
        query: str,
        context: str = "",
        max_tokens: int = 2000
    ) -> str:
        """
        快速生成内容（非流式，但使用轻量级模型和优化参数）
        
        目标: 30秒内完成
        """
        api_key = Config.get_api_key()
        if not api_key:
            raise Exception("未配置 API Key，请在设置中填写你的 API Key")
        
        # 使用用户配置的模型
        model = Config.get_model_name()
        
        system_prompt = """你是高效的AI助手。请简洁明了地回答用户问题。
要求：
1. 直接输出核心内容，不要废话
2. 使用清晰的Markdown格式
3. 控制在1000字以内"""

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        user_content = query
        if context:
            user_content = f"参考信息:\n{context}\n\n问题: {query}"
        
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            "temperature": 0.5,
            "max_tokens": max_tokens
        }
        
        api_url = Config.get_api_url()
        print(f"[Kimi Quick] 快速生成: model={model}, api={api_url}, max_tokens={max_tokens}")
        
        try:
            response = requests.post(
                api_url,
                headers=headers,
                json=payload,
                timeout=30  # 30秒超时
            )
            response.raise_for_status()
            result = response.json()
            
            content = result["choices"][0]["message"]["content"]
            return content
            
        except requests.exceptions.Timeout:
            raise Exception("生成超时，请简化问题后重试")
        except Exception as e:
            raise Exception(f"生成失败: {str(e)}")
