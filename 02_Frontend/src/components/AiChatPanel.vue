<template>
  <div class="ai-chat-panel">
    <div class="chat-header">
      <div class="header-left">
        <span class="ai-icon">✨</span>
        <h3 class="chat-title">AI 助手</h3>
      </div>
      <button class="close-btn" @click="$emit('close')" title="隐藏面板">×</button>
    </div>

    <div class="chat-messages custom-scrollbar" ref="messagesContainer">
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
          <p class="message-text" v-html="formatMessage(msg.content)"></p>
          
          <!-- 知识缺口操作按钮 -->
          <div v-if="msg.isKnowledgeGap && msg.actionButtons" class="message-actions">
            <button
              v-for="btn in msg.actionButtons"
              :key="btn.type"
              class="action-btn"
              :class="{ 'primary-btn': btn.primary, 'secondary-btn': btn.secondary }"
              @click="handleKnowledgeGapAction(msg, btn.type)"
            >
              {{ btn.label }}
            </button>
          </div>
          
          <!-- 导出结果下载按钮 -->
          <div v-if="msg.isExportResult && msg.exportData" class="export-result-box">
            <div class="export-info">
              <span class="export-icon">📄</span>
              <span class="export-filename">{{ msg.exportData.filename }}</span>
              <span class="export-meta">{{ msg.exportData.format.toUpperCase() }} · {{ msg.exportData.size }}</span>
            </div>
            <button 
              class="download-btn"
              @click="handleDownloadExport(msg.exportData.filename)"
            >
              <span>⬇️ 下载文件</span>
            </button>
          </div>
          
          <span class="message-time">{{ msg.time }}</span>
        </div>
      </div>
    </div>

    <div class="chat-input-area">
      <input
        v-model="userInput"
        class="chat-input"
        placeholder="输入指令或问题..."
        @keyup.enter="sendMessage"
        :disabled="isProcessing"
      />
      <!-- 终止按钮（流式生成时显示） -->
      <button 
        v-if="isStreaming"
        class="cancel-btn" 
        @click="cancelStreaming" 
        title="终止AI输出"
      >
        <span>■</span>
      </button>
      <!-- 发送按钮（非流式时显示） -->
      <button 
        v-else
        class="send-btn" 
        @click="sendMessage" 
        :disabled="!userInput.trim() || isProcessing"
      >
        <span>➤</span>
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, watch } from 'vue'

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
    default: 'AI 正在思考...'
  }
})

const emit = defineEmits(['close', 'send-message', 'cancel-streaming', 'knowledge-gap-action', 'download-export'])

const userInput = ref('')
const messages = ref([
  {
    role: 'ai',
    content: '你好！我是 AI 助手。你可以上传文件让我分析和编译，或者问我任何问题。',
    time: getCurrentTime()
  }
])
const messagesContainer = ref(null)

// 流式生成状态
const isStreaming = ref(false)

const isProcessing = computed(() => props.processing)
const processingText = computed(() => props.processingText)

function getCurrentTime() {
  return new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

function formatMessage(content) {
  // 简单的换行符转换为HTML
  return content.replace(/\n/g, '<br>')
}

// 流式消息追踪
const streamingMessages = ref(new Map())

// 开始流式生成
function startStreaming() {
  isStreaming.value = true
}

// 终止流式生成
function cancelStreaming() {
  emit('cancel-streaming')
  isStreaming.value = false
}

// 完成流式生成
function finishStreaming() {
  isStreaming.value = false
}

function addMessage(role, content) {
  messages.value.push({
    role,
    content,
    time: getCurrentTime()
  })
  scrollToBottom()
}

// 追加流式内容到指定消息
function appendStreamingContent(msgId, chunk) {
  const msg = messages.value.find(m => m.id === msgId)
  if (msg) {
    msg.content += chunk
    scrollToBottom()
  }
}

// 添加流式消息（返回消息ID）
function addStreamingMessage() {
  const id = Date.now()
  const msg = {
    id,
    role: 'ai',
    content: '',
    time: getCurrentTime(),
    isStreaming: true
  }
  messages.value.push(msg)
  streamingMessages.value.set(id, msg)
  scrollToBottom()
  return id
}

// 完成流式消息
function finishStreamingMessage(msgId) {
  const msg = messages.value.find(m => m.id === msgId)
  if (msg) {
    msg.isStreaming = false
  }
  streamingMessages.value.delete(msgId)
}

// 添加知识缺口提示消息
function addKnowledgeGapMessage(gapInfo) {
  const topGap = gapInfo.gaps[0]
  
  let content = `💡 检测到知识缺口提醒：\n`
  
  // 根据提及次数显示不同的文案
  const mentionCount = topGap.mention_count || 1
  if (mentionCount === 1) {
    content += `你刚刚讨论了「${topGap.concept}」这个概念，但你的 Wiki 中还没有这个知识点。\n`
  } else {
    content += `你多次讨论了「${topGap.concept}」这个概念（提及 ${mentionCount} 次），但你的 Wiki 中还没有这个知识点。\n`
  }
  
  if (topGap.related_nodes && topGap.related_nodes.length > 0) {
    content += `\n与以下现有知识点相关：\n`
    topGap.related_nodes.forEach(node => {
      content += `• [[${node}]]\n`
    })
  }
  
  content += `\n建议创建「${topGap.concept}」节点，是否保存？`
  
  const msg = {
    role: 'ai',
    content: content,
    time: getCurrentTime(),
    isKnowledgeGap: true,
    gapInfo: gapInfo,
    actionButtons: [
      { label: '保存为 Wiki 节点', type: 'save', primary: true },
      { label: '忽略', type: 'cancel', secondary: true }
    ]
  }
  
  messages.value.push(msg)
  scrollToBottom()
}

// 移除消息
function removeMessage(msgId) {
  const index = messages.value.findIndex(m => m.id === msgId)
  if (index > -1) {
    messages.value.splice(index, 1)
  }
}

// 滚动到底部
function scrollToBottom() {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

function sendMessage() {
  const text = userInput.value.trim()
  if (!text || isProcessing.value) return

  addMessage('user', text)
  emit('send-message', text)
  userInput.value = ''
}

// 监听visible变化，当显示时滚动到底部
watch(() => props.visible, (newVal) => {
  if (newVal) {
    scrollToBottom()
  }
})

// 处理知识缺口操作按钮点击
async function handleKnowledgeGapAction(msg, actionType) {
  if (actionType === 'save') {
    const gapConcept = msg.gapInfo.suggested_query
    emit('knowledge-gap-action', {
      concept: gapConcept,
      decision: 'save',
      gapInfo: msg.gapInfo
    })
    
    // 更新按钮状态
    msg.actionButtons = [{ label: '已保存', type: 'saved', disabled: true }]
  } else if (actionType === 'cancel') {
    emit('knowledge-gap-action', {
      concept: msg.gapInfo.suggested_query,
      decision: 'cancel',
      gapInfo: msg.gapInfo
    })
    
    // 更新按钮状态
    msg.actionButtons = [{ label: '已忽略', type: 'cancelled', disabled: true }]
  }
}

// 处理导出结果下载
function handleDownloadExport(filename) {
  emit('download-export', filename)
}

// 添加导出结果消息
function addExportResultMessage(content, exportData) {
  const msg = {
    role: 'ai',
    content: content,
    time: getCurrentTime(),
    isExportResult: true,
    exportData: exportData
  }
  messages.value.push(msg)
  scrollToBottom()
}

defineExpose({
  addMessage,
  removeMessage,
  addStreamingMessage,
  appendStreamingContent,
  finishStreamingMessage,
  addKnowledgeGapMessage,
  addExportResultMessage,
  startStreaming,
  finishStreaming
})
</script>

<style scoped>
.ai-chat-panel {
  width: 100%;
  height: 100%;
  background-color: var(--bg-secondary);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  background-color: var(--bg-primary);
  border-bottom: 1px solid var(--border-color);
  flex-shrink: 0;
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
  line-height: 1;
}

.close-btn:hover {
  color: var(--text-primary);
  background-color: var(--bg-tertiary);
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 0;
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
  word-break: break-word;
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
  flex-shrink: 0;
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

.chat-input:disabled {
  opacity: 0.5;
  cursor: not-allowed;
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
  flex-shrink: 0;
}

.send-btn:hover:not(:disabled) {
  transform: scale(1.05);
}

.send-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.cancel-btn {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background-color: var(--danger-color, #e74c3c);
  border: none;
  color: #fff;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
  flex-shrink: 0;
  font-size: 10px;
}

.cancel-btn:hover {
  background-color: var(--danger-hover, #c0392b);
  transform: scale(1.05);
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

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); }
  40% { transform: scale(1); }
}

/* 知识缺口操作按钮样式 */
.message-actions {
  display: flex;
  gap: 8px;
  margin-top: 8px;
}

/* 导出结果框样式 */
.export-result-box {
  margin-top: 12px;
  padding: 12px;
  background: linear-gradient(135deg, var(--accent-bg, rgba(74, 158, 255, 0.1)) 0%, var(--bg-tertiary) 100%);
  border: 1px solid var(--accent-color, #4A90E2);
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.export-info {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.export-icon {
  font-size: 18px;
}

.export-filename {
  font-weight: 600;
  color: var(--text-primary);
  font-size: 13px;
}

.export-meta {
  color: var(--text-muted);
  font-size: 11px;
  background: var(--bg-secondary);
  padding: 2px 8px;
  border-radius: 4px;
}

.download-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 16px;
  background: var(--accent-color, #4A90E2);
  color: white;
  border: none;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.download-btn:hover {
  opacity: 0.9;
  transform: translateY(-1px);
  box-shadow: 0 2px 8px rgba(74, 158, 255, 0.3);
}

.action-btn {
  padding: 6px 14px;
  border-radius: 16px;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  border: none;
  outline: none;
}

.primary-btn {
  background-color: var(--accent-color, #4A90E2);
  color: #fff;
}

.primary-btn:hover:not(:disabled) {
  background-color: var(--accent-hover, #3A7BC8);
  transform: translateY(-1px);
}

.secondary-btn {
  background-color: var(--bg-tertiary, #f0f0f0);
  color: var(--text-secondary, #666);
  border: 1px solid var(--border-color, #ddd);
}

.secondary-btn:hover:not(:disabled) {
  background-color: var(--bg-secondary, #e0e0e0);
}

.action-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  transform: none !important;
}
</style>