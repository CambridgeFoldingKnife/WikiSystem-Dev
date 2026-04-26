"""
会话管理模块
纯内存存储，不持久化
对话要么变成Wiki，要么丢弃
"""

import time
from threading import Lock


class ChatSessionManager:
    """极简会话管理 - 纯内存，不持久化"""
    
    def __init__(self, max_history=10, timeout=1800):
        self.sessions = {}
        self.max_history = max_history
        self.timeout = timeout
        self.lock = Lock()
    
    def get_context(self, session_id):
        """获取会话上下文"""
        with self.lock:
            self._cleanup_expired()
            
            if session_id not in self.sessions:
                self.sessions[session_id] = {
                    "messages": [],
                    "last_active": time.time(),
                    "created_at": time.time()
                }
            
            self.sessions[session_id]["last_active"] = time.time()
            return self.sessions[session_id]["messages"]
    
    def add_message(self, session_id, role, content):
        """添加消息"""
        with self.lock:
            self._cleanup_expired()
            
            if session_id not in self.sessions:
                self.sessions[session_id] = {
                    "messages": [],
                    "last_active": time.time(),
                    "created_at": time.time()
                }
            
            self.sessions[session_id]["last_active"] = time.time()
            context = self.sessions[session_id]["messages"]
            context.append({
                "role": role,
                "content": content,
                "time": time.time()
            })
            
            # 只保留最近N轮
            if len(context) > self.max_history * 2:
                context = context[-self.max_history * 2:]
            
            self.sessions[session_id]["messages"] = context
    
    def clear_session(self, session_id):
        """清空会话（保存后调用）"""
        with self.lock:
            if session_id in self.sessions:
                del self.sessions[session_id]
    
    def get_full_session(self, session_id):
        """获取完整会话数据"""
        with self.lock:
            return self.sessions.get(session_id)
    
    def _cleanup_expired(self):
        """清理过期会话"""
        now = time.time()
        expired = [
            sid for sid, data in self.sessions.items()
            if now - data["last_active"] > self.timeout
        ]
        for sid in expired:
            del self.sessions[sid]
            print(f"[Session] 清理过期会话: {sid}")


# 全局实例
session_manager = ChatSessionManager()
