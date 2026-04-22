<template>
  <Transition name="fade-up">
    <div v-if="visible" class="ai-chat-panel">
      <div class="chat-header">
        <div class="header-left">
          <span class="ai-icon">✨</span>
          <h3 class="chat-title">AI 编译器</h3>
        </div>
        <button class="close-btn" @click="$emit('close')">×</button>
      </div>

      <div class="chat-messages custom-scrollbar">
        <div
          v-for="(msg, index) in messages"
          :key="index"
          class="message-item"
          :class="msg.role"
        >
          <div class="message-avatar">
            <span v-if="msg.role === 'ai'">✨</span>
            <span v-else>👤</span>
          </div>
          <div class="message-content">
            <p class="message-text">{{ msg.content }}</p>
            <span class="message-time">{{ msg.time }}</span>
          </div>
        </div>

        <div v-if="isProcessing" class="message-item ai">
          <div class="message-avatar">✨</div>
          <div class="message-content">
            <div class="typing-indicator">
              <span class="dot"></span>
              <span class="dot"></span>
              <span class="dot"></span>
            </div>
            <p class="message-text">{{ processingText }}</p>
          </div>
        </div>
      </div>

      <div class="chat-input-area">
        <input
          v-model="userInput"
          class="chat-input"
          placeholder="输入指令或问题..."
          @keyup.enter="sendMessage"
        />
        <button class="send-btn" @click="sendMessage" :disabled="!userInput.trim()">
          <span>➤</span>
        </button>
      </div>
    </div>
  </Transition>
</template>

<script setup>
import { ref, computed, nextTick } from 'vue'

const props = defineProps({
  visible: {
    type: Boolean,
    default: true
  },
  processing: {
    type: Boolean,
    default: false
  },
  processingText: {
    type: String,
    default: 'AI 正在思考/编译...'
  }
})

const emit = defineEmits(['close', 'send-message'])

const userInput = ref('')
const messages = ref([
  {
    role: 'ai',
    content: '你好！我是 AI 编译器。你可以上传文件让我分析和编译，或者问我任何问题。',
    time: getCurrentTime()
  }
])

const isProcessing = computed(() => props.processing)
const processingText = computed(() => props.processingText)

function getCurrentTime() {
  return new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

function addMessage(role, content) {
  messages.value.push({
    role,
    content,
    time: getCurrentTime()
  })
}

function sendMessage() {
  const text = userInput.value.trim()
  if (!text) return

  addMessage('user', text)
  emit('send-message', text)
  userInput.value = ''
}

defineExpose({ addMessage })
</script>

<style scoped>
.ai-chat-panel {
  position: fixed;
  bottom: 100px;
  right: 32px;
  width: 360px;
  height: 480px;
  background-color: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  box-shadow: 0 8px 40px rgba(0, 0, 0, 0.4);
  z-index: 998;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  background-color: var(--bg-primary);
  border-bottom: 1px solid var(--border-color);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ai-icon {
  font-size: 16px;
}

.chat-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.close-btn {
  background: none;
  border: none;
  color: var(--text-muted);
  font-size: 20px;
  cursor: pointer;
  padding: 2px 8px;
  border-radius: 4px;
  transition: color 0.2s;
}

.close-btn:hover {
  color: var(--text-primary);
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.message-item {
  display: flex;
  gap: 10px;
  max-width: 90%;
}

.message-item.user {
  align-self: flex-end;
  flex-direction: row-reverse;
}

.message-avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background-color: var(--bg-tertiary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  flex-shrink: 0;
}

.message-content {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.message-text {
  padding: 10px 14px;
  border-radius: 12px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--text-secondary);
}

.message-item.ai .message-text {
  background-color: var(--bg-tertiary);
  border-bottom-left-radius: 4px;
}

.message-item.user .message-text {
  background-color: var(--accent-bg);
  border-bottom-right-radius: 4px;
  color: var(--text-primary);
}

.message-time {
  font-size: 10px;
  color: var(--text-muted);
}

.message-item.user .message-time {
  text-align: right;
}

.typing-indicator {
  display: flex;
  gap: 4px;
  margin-bottom: 6px;
}

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: var(--accent-color);
  animation: bounce 1.4s infinite ease-in-out;
}

.dot:nth-child(1) { animation-delay: -0.32s; }
.dot:nth-child(2) { animation-delay: -0.16s; }

.chat-input-area {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  background-color: var(--bg-primary);
  border-top: 1px solid var(--border-color);
}

.chat-input {
  flex: 1;
  background-color: var(--bg-tertiary);
  border: 1px solid var(--border-color);
  border-radius: 20px;
  padding: 8px 16px;
  color: var(--text-primary);
  font-size: 13px;
  outline: none;
  transition: border-color 0.2s;
}

.chat-input:focus {
  border-color: var(--accent-color);
}

.send-btn {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background-color: var(--accent-color);
  border: none;
  color: #fff;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.send-btn:hover:not(:disabled) {
  transform: scale(1.05);
}

.send-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.custom-scrollbar::-webkit-scrollbar {
  width: 4px;
}

.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}

.custom-scrollbar::-webkit-scrollbar-thumb {
  background: var(--bg-tertiary);
  border-radius: 2px;
}

.fade-up-enter-active,
.fade-up-leave-active {
  transition: all 0.3s ease;
}

.fade-up-enter-from,
.fade-up-leave-to {
  opacity: 0;
  transform: translateY(20px);
}

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); }
  40% { transform: scale(1); }
}
</style>
