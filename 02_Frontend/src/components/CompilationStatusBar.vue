<template>
  <Transition name="slide-up">
    <div v-if="activeTasks.length > 0" class="compilation-status-bar">
      <div class="status-content">
        <!-- 任务列表 -->
        <div class="tasks-list">
          <div
            v-for="task in activeTasks"
            :key="task.id"
            class="task-item"
            :class="{ 'completed': task.status === 'completed', 'failed': task.status === 'failed' }"
          >
            <!-- 文件图标和名称 -->
            <div class="task-info">
              <span class="file-icon">📄</span>
              <span class="file-name">{{ getFileName(task.source_file) }}</span>
              <span class="task-id">#{{ task.id }}</span>
            </div>

            <!-- 进度条 -->
            <div class="progress-section">
              <div class="progress-bar">
                <div
                  class="progress-fill"
                  :class="{ 'completed': task.status === 'completed', 'failed': task.status === 'failed' }"
                  :style="{ width: task.progress + '%' }"
                ></div>
              </div>
              <span class="progress-text">{{ task.progress }}%</span>
            </div>

            <!-- 状态描述 -->
            <div class="status-section">
              <span class="status-step">{{ task.current_step }}</span>
              <span
                class="status-badge"
                :class="task.status"
              >
                {{ getStatusText(task.status) }}
              </span>
            </div>

            <!-- 操作按钮 -->
            <button
              v-if="task.status === 'completed' || task.status === 'failed'"
              class="close-btn"
              @click="removeTask(task.id)"
            >
              ✕
            </button>
          </div>
        </div>

        <!-- 汇总信息 -->
        <div class="summary" v-if="activeTasks.length > 1">
          <span>共 {{ activeTasks.length }} 个任务</span>
          <span v-if="completedCount > 0" class="completed-count">
            {{ completedCount }} 个完成
          </span>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { getCompileTaskStatus, getActiveCompileTasks } from '../api.js'

const props = defineProps({
  // 外部传入的任务列表（由父组件管理）
  tasks: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['task-complete', 'task-failed', 'task-update', 'remove-task'])

// 本地任务状态
const localTasks = ref(new Map())
const pollingIntervals = ref(new Map())

// 合并外部任务和本地任务
const activeTasks = computed(() => {
  const allTasks = [...props.tasks]
  localTasks.value.forEach((task, id) => {
    if (!allTasks.find(t => t.id === id)) {
      allTasks.push(task)
    }
  })
  return allTasks
})

// 完成的任务数
const completedCount = computed(() => {
  return activeTasks.value.filter(t => t.status === 'completed').length
})

// 获取文件名（去除路径和扩展名）
const getFileName = (sourceFile) => {
  if (!sourceFile) return '未知文件'
  const name = sourceFile.split('/').pop().split('\\').pop()
  return name.replace(/\.[^/.]+$/, '') // 去除扩展名
}

// 获取状态文本
const getStatusText = (status) => {
  const statusMap = {
    'pending': '等待中',
    'processing': '编译中',
    'completed': '完成',
    'failed': '失败'
  }
  return statusMap[status] || status
}

// 添加新任务
const addTask = (task) => {
  localTasks.value.set(task.id, {
    ...task,
    progress: task.progress || 0,
    current_step: task.current_step || '等待开始...'
  })
  
  // 开始轮询
  startPolling(task.id)
}

// 开始轮询任务状态
const startPolling = (taskId) => {
  // 如果已经在轮询，先停止
  if (pollingIntervals.value.has(taskId)) {
    clearInterval(pollingIntervals.value.get(taskId))
  }
  
  // 立即查询一次
  pollTaskStatus(taskId)
  
  // 每2秒轮询一次
  const interval = setInterval(() => {
    pollTaskStatus(taskId)
  }, 2000)
  
  pollingIntervals.value.set(taskId, interval)
}

// 查询任务状态
const pollTaskStatus = async (taskId) => {
  try {
    const res = await getCompileTaskStatus(taskId)
    const task = res.data.data
    
    // 更新本地状态
    localTasks.value.set(taskId, {
      ...localTasks.value.get(taskId),
      ...task
    })
    
    // 通知父组件更新
    emit('task-update', task)
    
    // 检查是否完成或失败
    if (task.status === 'completed') {
      handleTaskComplete(taskId, task)
    } else if (task.status === 'failed') {
      handleTaskFailed(taskId, task)
    }
  } catch (err) {
    console.error(`查询任务 ${taskId} 状态失败:`, err)
  }
}

// 任务完成处理
const handleTaskComplete = (taskId, task) => {
  // 停止轮询
  if (pollingIntervals.value.has(taskId)) {
    clearInterval(pollingIntervals.value.get(taskId))
    pollingIntervals.value.delete(taskId)
  }
  
  // 通知父组件
  emit('task-complete', task)
  
  // 3秒后自动移除
  setTimeout(() => {
    removeTask(taskId)
  }, 3000)
}

// 任务失败处理
const handleTaskFailed = (taskId, task) => {
  // 停止轮询
  if (pollingIntervals.value.has(taskId)) {
    clearInterval(pollingIntervals.value.get(taskId))
    pollingIntervals.value.delete(taskId)
  }
  
  // 通知父组件
  emit('task-failed', task)
}

// 移除任务
const removeTask = (taskId) => {
  // 停止轮询
  if (pollingIntervals.value.has(taskId)) {
    clearInterval(pollingIntervals.value.get(taskId))
    pollingIntervals.value.delete(taskId)
  }
  
  // 从本地移除
  localTasks.value.delete(taskId)
  
  // 通知父组件
  emit('remove-task', taskId)
}

// 清理所有轮询
const cleanup = () => {
  pollingIntervals.value.forEach((interval) => {
    clearInterval(interval)
  })
  pollingIntervals.value.clear()
}

// 暴露方法给父组件
defineExpose({
  addTask,
  removeTask
})

// 组件卸载时清理
onUnmounted(() => {
  cleanup()
})
</script>

<style scoped>
.compilation-status-bar {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  background: var(--bg-secondary);
  border-top: 1px solid var(--border-color);
  box-shadow: 0 -4px 20px rgba(0, 0, 0, 0.3);
  z-index: 1000;
  padding: 12px 20px;
}

.status-content {
  max-width: 1400px;
  margin: 0 auto;
}

.tasks-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.task-item {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 12px;
  background: var(--bg-tertiary);
  border-radius: 8px;
  border: 1px solid var(--border-color);
  transition: all 0.3s ease;
}

.task-item.completed {
  border-color: #10b981;
  background: rgba(16, 185, 129, 0.1);
}

.task-item.failed {
  border-color: #ef4444;
  background: rgba(239, 68, 68, 0.1);
}

.task-info {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 200px;
}

.file-icon {
  font-size: 16px;
}

.file-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-primary);
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.task-id {
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg-secondary);
  padding: 2px 6px;
  border-radius: 4px;
}

.progress-section {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 12px;
}

.progress-bar {
  flex: 1;
  height: 6px;
  background: var(--bg-secondary);
  border-radius: 3px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #3b82f6, #8b5cf6);
  border-radius: 3px;
  transition: width 0.3s ease;
  position: relative;
  overflow: hidden;
}

.progress-fill::after {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(255, 255, 255, 0.3),
    transparent
  );
  animation: shimmer 1.5s infinite;
}

.progress-fill.completed {
  background: linear-gradient(90deg, #10b981, #34d399);
}

.progress-fill.completed::after {
  display: none;
}

.progress-fill.failed {
  background: linear-gradient(90deg, #ef4444, #f87171);
}

.progress-fill.failed::after {
  display: none;
}

@keyframes shimmer {
  0% {
    transform: translateX(-100%);
  }
  100% {
    transform: translateX(100%);
  }
}

.progress-text {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  min-width: 36px;
  text-align: right;
}

.status-section {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 280px;
}

.status-step {
  font-size: 12px;
  color: var(--text-secondary);
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.status-badge {
  font-size: 11px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 12px;
  text-transform: uppercase;
}

.status-badge.pending {
  background: var(--bg-secondary);
  color: var(--text-muted);
}

.status-badge.processing {
  background: rgba(59, 130, 246, 0.2);
  color: #3b82f6;
}

.status-badge.completed {
  background: rgba(16, 185, 129, 0.2);
  color: #10b981;
}

.status-badge.failed {
  background: rgba(239, 68, 68, 0.2);
  color: #ef4444;
}

.close-btn {
  width: 24px;
  height: 24px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  transition: all 0.2s;
}

.close-btn:hover {
  background: var(--bg-secondary);
  color: var(--text-primary);
}

.summary {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--border-color);
  font-size: 12px;
  color: var(--text-muted);
}

.completed-count {
  color: #10b981;
  font-weight: 500;
}

/* 过渡动画 */
.slide-up-enter-active,
.slide-up-leave-active {
  transition: transform 0.3s ease, opacity 0.3s ease;
}

.slide-up-enter-from,
.slide-up-leave-to {
  transform: translateY(100%);
  opacity: 0;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .compilation-status-bar {
    padding: 8px 12px;
  }

  .task-item {
    flex-wrap: wrap;
    gap: 8px;
  }

  .task-info {
    min-width: auto;
    flex: 1;
  }

  .progress-section {
    width: 100%;
    order: 3;
  }

  .status-section {
    min-width: auto;
    order: 2;
  }
}
</style>
