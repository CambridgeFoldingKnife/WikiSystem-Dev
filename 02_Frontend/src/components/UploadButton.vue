<template>
  <Transition name="fade">
    <div class="upload-modal" v-if="showModal" @click.self="close">
      <div class="upload-card">
        <div class="card-header">
          <h3 class="card-title">上传文件</h3>
          <button class="close-btn" @click="close">×</button>
        </div>

        <div
          class="drop-zone"
          :class="{ 'drag-over': isDragOver }"
          @dragover.prevent="isDragOver = true"
          @dragleave="isDragOver = false"
          @drop.prevent="handleDrop"
          @click="triggerFileInput"
        >
          <div class="drop-icon">📁</div>
          <p class="drop-text">拖拽文件到此处，或点击选择</p>
          <input
            ref="fileInput"
            type="file"
            class="hidden-input"
            @change="handleFileSelect"
            accept=".md,.txt,.pdf,.doc,.docx"
          />
        </div>

        <div v-if="selectedFile" class="selected-file">
          <span class="file-name">{{ selectedFile.name }}</span>
          <span class="file-size">{{ formatFileSize(selectedFile.size) }}</span>
        </div>

        <div v-if="uploading" class="upload-progress">
          <div class="progress-bar">
            <div class="progress-fill" :style="{ width: progress + '%' }"></div>
          </div>
          <span class="progress-text">{{ uploadMessage }}</span>
        </div>

        <div class="card-actions">
          <button class="btn btn-secondary" @click="close">取消</button>
          <button
            class="btn btn-primary"
            :disabled="!selectedFile || uploading"
            @click="handleUpload"
          >
            {{ uploading ? '处理中...' : '上传并编译' }}
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup>
import { ref } from 'vue'
import { uploadFile, createCompileTask } from '../api.js'

const emit = defineEmits(['close', 'upload-success'])

const showModal = ref(true)
const fileInput = ref(null)
const selectedFile = ref(null)
const isDragOver = ref(false)
const uploading = ref(false)
const progress = ref(0)
const uploadMessage = ref('')

const close = () => {
  showModal.value = false
  emit('close')
}

const triggerFileInput = () => {
  fileInput.value?.click()
}

const handleFileSelect = (e) => {
  const files = e.target.files
  if (files.length > 0) {
    selectedFile.value = files[0]
  }
}

const handleDrop = (e) => {
  isDragOver.value = false
  const files = e.dataTransfer.files
  if (files.length > 0) {
    selectedFile.value = files[0]
  }
}

const formatFileSize = (bytes) => {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

const handleUpload = async () => {
  if (!selectedFile.value) return

  uploading.value = true
  progress.value = 0
  uploadMessage.value = '正在上传文件...'

  try {
    // 1. 上传文件
    const uploadRes = await uploadFile(selectedFile.value)
    progress.value = 50
    
    // 获取上传后的完整文本内容和文件名
    const textContent = uploadRes.data.data.text_content
    const filename = uploadRes.data.data.filename
    
    // 2. 创建异步编译任务
    uploadMessage.value = '创建编译任务...'
    const taskRes = await createCompileTask(textContent, filename)
    const taskData = taskRes.data.data
    
    progress.value = 100
    uploadMessage.value = '任务已创建！'
    
    // 3. 立即关闭上传框，通知父组件
    setTimeout(() => {
      emit('upload-success', { 
        text: textContent, 
        filename,
        taskId: taskData.task_id  // 传递任务ID
      })
      
      // 重置状态并关闭
      selectedFile.value = null
      uploading.value = false
      close()
    }, 500)
    
  } catch (err) {
    console.error('Upload failed:', err)
    const errorMsg = err.response?.data?.msg || '上传失败'
    uploadMessage.value = errorMsg
    uploading.value = false
    
    // 3秒后自动关闭
    setTimeout(() => {
      close()
    }, 3000)
  }
}
</script>

<style scoped>
.upload-modal {
  position: fixed;
  inset: 0;
  background-color: rgba(0, 0, 0, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  backdrop-filter: blur(4px);
}

.upload-card {
  background-color: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 24px;
  width: 90%;
  max-width: 480px;
  box-shadow: 0 0 30px rgba(0, 0, 0, 0.5);
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-primary);
}

.close-btn {
  background: none;
  border: none;
  color: var(--text-muted);
  font-size: 24px;
  cursor: pointer;
  padding: 4px 8px;
  transition: color 0.2s;
}

.close-btn:hover {
  color: var(--text-primary);
}

.drop-zone {
  border: 2px dashed var(--border-color);
  border-radius: 8px;
  padding: 40px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s;
}

.drop-zone.drag-over {
  border-color: var(--accent-color);
  background-color: var(--accent-bg);
}

.drop-zone:hover {
  border-color: var(--accent-color);
}

.drop-icon {
  font-size: 48px;
  margin-bottom: 12px;
}

.drop-text {
  font-size: 14px;
  color: var(--text-secondary);
}

.hidden-input {
  display: none;
}

.selected-file {
  margin-top: 16px;
  padding: 12px;
  background-color: var(--bg-tertiary);
  border-radius: 6px;
  display: flex;
  justify-content: space-between;
  font-size: 13px;
}

.file-name {
  color: var(--text-primary);
  font-weight: 500;
}

.file-size {
  color: var(--text-muted);
}

.upload-progress {
  margin-top: 16px;
}

.progress-bar {
  height: 4px;
  background-color: var(--bg-tertiary);
  border-radius: 2px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background-color: var(--accent-color);
  transition: width 0.3s ease;
}

.progress-text {
  display: block;
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-muted);
  text-align: center;
}

.card-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 20px;
}

.btn {
  padding: 8px 16px;
  border-radius: 6px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
  border: none;
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-secondary {
  background-color: var(--bg-tertiary);
  color: var(--text-secondary);
}

.btn-secondary:hover:not(:disabled) {
  background-color: var(--border-color);
}

.btn-primary {
  background-color: var(--accent-color);
  color: #fff;
}

.btn-primary:hover:not(:disabled) {
  filter: brightness(1.1);
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
