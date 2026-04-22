<template>
  <div class="app-container">
    <header class="top-bar">
      <div class="left-section">
        <div class="window-controls">
          <div class="control-dot red"></div>
          <div class="control-dot yellow"></div>
          <div class="control-dot green"></div>
        </div>
        <div class="breadcrumb">
          <span class="breadcrumb-icon" @click="toggleSidebar">☰</span>
          <span class="breadcrumb-text">{{ currentBreadcrumb }}</span>
        </div>
      </div>
      <div class="right-section">
        <button
          class="theme-toggle-btn"
          @click="toggleTheme"
          :title="`当前: ${THEME_CONFIG[currentTheme].name}，点击切换到${THEME_CONFIG[THEME_CONFIG[currentTheme].next].name}`"
          :class="{ 'cyberpunk-btn': currentTheme === 'cyberpunk' }"
        >
          <span class="theme-icon">{{ THEME_CONFIG[currentTheme].icon }}</span>
        </button>
        <button class="ai-trigger-btn" @click="toggleAiChat">
          <span class="ai-trigger-icon">✨</span>
          <span class="ai-trigger-text">AI 编译器</span>
          <span v-if="isCompiling" class="compiling-dot"></span>
        </button>
        <div class="sync-status">
          <span class="status-icon synced">●</span>
          <span class="status-text">{{ syncStatus }}</span>
        </div>
      </div>
    </header>

    <main class="main-layout">
      <aside
        class="sidebar"
        :class="{ 'sidebar-hidden': !showSidebar }"
      >
        <FileTree
          ref="fileTreeRef"
          @file-select="handleFileSelect"
          @upload-click="showUpload = true"
          @refresh="handleRefresh"
          @file-deleted="handleFileDeleted"
        />
      </aside>

      <section class="graph-section">
        <GraphView
          @node-click="handleNodeClick"
          ref="graphRef"
        />
      </section>

      <Transition name="slide-right">
        <aside
          v-show="showPreview"
          class="preview-panel"
          :style="{ width: previewWidth + 'px' }"
        >
          <div
            class="resize-handle"
            @mousedown="startResize"
            title="拖动调整宽度"
          ></div>
          <PreviewPanel
            :file-content="currentContent"
            :file-name="currentFileName"
            @close="showPreview = false"
            @export="handleExport"
          />
        </aside>
      </Transition>
    </main>

    <UploadButton
      v-if="showUpload"
      @close="showUpload = false"
      @upload-success="handleUploadSuccess"
    />

    <FloatingUploadBtn @click="showUpload = true" />

    <AiChatPanel
      v-if="showAiChat"
      :visible="showAiChat"
      :processing="isCompiling"
      :processing-text="compilingText"
      @close="showAiChat = false"
      @send-message="handleAiMessage"
      ref="aiChatRef"
    />

    <!-- 异步编译状态条 -->
    <CompilationStatusBar
      ref="statusBarRef"
      :tasks="compileTasks"
      @task-complete="handleTaskComplete"
      @task-failed="handleTaskFailed"
      @task-update="handleTaskUpdate"
      @remove-task="handleRemoveTask"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import FileTree from './components/FileTree.vue'
import GraphView from './components/GraphView.vue'
import PreviewPanel from './components/PreviewPanel.vue'
import UploadButton from './components/UploadButton.vue'
import FloatingUploadBtn from './components/FloatingUploadBtn.vue'
import AiChatPanel from './components/AiChatPanel.vue'
import CompilationStatusBar from './components/CompilationStatusBar.vue'
import { getWikiContent, getFileContent, exportContent, uploadFile, compileFile, createCompileTask } from './api.js'
import { ThemeManager, THEME_CONFIG } from './utils/theme.js'

const showSidebar = ref(true)
const showPreview = ref(false)
const showUpload = ref(false)
const showAiChat = ref(false)
const currentFileName = ref('')
const currentContent = ref('')
const isCompiling = ref(false)
const compilingText = ref('AI 正在思考/编译...')
const lastUploadedText = ref('')
const lastUploadedFile = ref('')  // 【事务】记录上传的文件名，用于失败时回滚
const currentTheme = ref('dark')

// 预览面板宽度管理
const PREVIEW_MIN_WIDTH = 300
const PREVIEW_DEFAULT_WIDTH = 400
const previewWidth = ref(PREVIEW_DEFAULT_WIDTH)
const isResizing = ref(false)

const graphRef = ref(null)
const aiChatRef = ref(null)
const fileTreeRef = ref(null)
const statusBarRef = ref(null)

// 异步编译任务管理
const compileTasks = ref([])

// 初始化主题
onMounted(() => {
  ThemeManager.init()
  currentTheme.value = ThemeManager.getTheme()
})

// 切换主题
const toggleTheme = () => {
  currentTheme.value = ThemeManager.toggleTheme()
}

const currentBreadcrumb = computed(() => {
  return currentFileName.value ? `Nebula / Vault / ${currentFileName.value}` : 'Nebula / Vault'
})

const toggleSidebar = () => {
  showSidebar.value = !showSidebar.value
}

const toggleAiChat = () => {
  showAiChat.value = !showAiChat.value
}

// 复利工程标准: 刷新文件树和图谱
const handleRefresh = async () => {
  // 刷新文件树
  if (fileTreeRef.value) {
    await fileTreeRef.value.loadFileTree()
  }
  // 刷新图谱
  if (graphRef.value) {
    graphRef.value.refreshGraph()
  }
  // AI 面板提示
  if (aiChatRef.value) {
    aiChatRef.value.addMessage('ai', '文件树和知识图谱已刷新。')
  }
}

// 复利工程标准: 处理文件删除
const handleFileDeleted = async (data) => {
  const { file, remainingNodes, remainingEdges, note } = data

  console.log(`Deleted: ${file.name} from ${file.dir}`, data)

  // 如果当前预览的是被删除的文件，关闭预览
  if (currentFileName.value === file.name) {
    showPreview.value = false
    currentFileName.value = ''
    currentContent.value = ''
  }

  // 刷新文件树
  if (fileTreeRef.value) {
    await fileTreeRef.value.loadFileTree()
  }

  // 只有 wiki 文件删除才需要刷新图谱
  if (file.dir === 'wiki' && graphRef.value) {
    graphRef.value.refreshGraph()
  }

  // AI 面板提示
  if (aiChatRef.value) {
    let message = `已删除 "${file.name}" (${file.dir})`

    if (file.dir === 'wiki' && remainingNodes !== undefined) {
      message += `\n知识图谱已自动重建。\n剩余节点: ${remainingNodes}, 连接: ${remainingEdges}`
    } else if (note) {
      message += `\n${note}`
    }

    aiChatRef.value.addMessage('ai', message)
  }
}

const handleFileSelect = async (file) => {
  currentFileName.value = file.name
  try {
    // 使用新的 getFileContent API，支持任意目录和格式
    const dir = file.dir || 'wiki'
    const res = await getFileContent(dir, file.name)
    currentContent.value = res.data.data.content
    showPreview.value = true
  } catch (err) {
    currentContent.value = '# 暂无内容\n\n该文件暂无详细内容。'
    showPreview.value = true
  }
}

const handleNodeClick = async (nodeData) => {
  currentFileName.value = nodeData.label || nodeData.name
  try {
    const res = await getWikiContent(nodeData.id)
    currentContent.value = res.data.data.content
  } catch (err) {
    currentContent.value = `# ${nodeData.label || nodeData.name}\n\n暂无详细内容。`
  }
  showPreview.value = true
}

const handleExport = async (filename) => {
  try {
    const res = await exportContent(filename)
    const blob = new Blob([res.data])
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    window.URL.revokeObjectURL(url)
  } catch (err) {
    console.error('Export failed:', err)
  }
}

const handleUploadSuccess = async (data) => {
  showUpload.value = false
  
  // 【异步编译】处理上传成功，创建异步编译任务
  if (typeof data === 'object' && data !== null) {
    const text = data.text
    const filename = data.filename
    
    if (text) {
      lastUploadedText.value = text
    }
    if (filename) {
      lastUploadedFile.value = filename
    }
    
    try {
      // 创建异步编译任务
      const res = await createCompileTask(text, filename)
      const taskData = res.data.data
      
      // 添加到任务列表
      compileTasks.value.push({
        id: taskData.task_id,
        status: 'pending',
        progress: 0,
        current_step: '等待开始...',
        source_file: filename
      })
      
      // 通知状态条组件开始轮询
      if (statusBarRef.value) {
        statusBarRef.value.addTask({
          id: taskData.task_id,
          status: 'pending',
          progress: 0,
          current_step: '等待开始...',
          source_file: filename
        })
      }
      
      // AI面板提示
      if (aiChatRef.value) {
        aiChatRef.value.addMessage('ai', `📤 已创建编译任务 #${taskData.task_id}，正在后台处理...\n您可以继续其他操作。`)
      }
      
    } catch (err) {
      console.error('创建编译任务失败:', err)
      if (aiChatRef.value) {
        aiChatRef.value.addMessage('ai', `❌ 创建编译任务失败: ${err.message}`)
      }
    }
  }
}

// 显示编译分析信息
const showCompileAnalysis = (data) => {
  if (!aiChatRef.value || !data) return
  
  let message = '📊 编译分析\n\n'
  
  if (data.analysis) {
    message += `概念识别: ${data.analysis.total_concepts} 个\n`
    if (data.analysis.core_concepts && data.analysis.core_concepts.length > 0) {
      message += `核心概念: ${data.analysis.core_concepts.slice(0, 5).join(', ')}\n`
    }
    if (data.analysis.structure) {
      message += `结构类型: ${data.analysis.structure}\n`
    }
    message += '\n'
  }
  
  message += `生成节点: ${data.nodes_count} 个`
  if (data.expected_min_nodes) {
    message += ` (期望至少 ${data.expected_min_nodes} 个)`
  }
  message += '\n'
  message += `连接关系: ${data.edges_count} 个\n`
  
  if (data.created_files && data.created_files.length > 0) {
    message += `\n📄 创建的文件:\n`
    data.created_files.forEach(file => {
      message += `- ${file}\n`
    })
  }
  
  aiChatRef.value.addMessage('ai', message)
}

const handleAiMessage = async (message) => {
  const lowerMsg = message.toLowerCase()

  if (lowerMsg.includes('编译') || lowerMsg.includes('compile')) {
    isCompiling.value = true
    compilingText.value = 'AI 正在思考/编译...'

    if (aiChatRef.value) {
      aiChatRef.value.addMessage('ai', '收到，开始编译知识库...')
    }

    try {
      // 优先使用最近上传的文本，否则提示用户上传
      const textToCompile = lastUploadedText.value || currentContent.value
      if (!textToCompile) {
        if (aiChatRef.value) {
          aiChatRef.value.addMessage('ai', '暂无可编译的文本内容，请先上传文件。')
        }
        isCompiling.value = false
        return
      }
      
      // 【事务】传递 source_file 用于失败时回滚
      const sourceFile = lastUploadedFile.value || ''
      const compileRes = await compileFile(textToCompile, sourceFile)
      isCompiling.value = false
      compilingText.value = '编译完成！'

      if (graphRef.value) {
        graphRef.value.refreshGraph()
      }

      if (aiChatRef.value) {
        aiChatRef.value.addMessage('ai', '编译完成！知识图谱已更新，请在图谱中查看。')
        // 显示详细的编译分析
        if (compileRes.data && compileRes.data.data) {
          showCompileAnalysis(compileRes.data.data)
        }
      }
    } catch (err) {
      isCompiling.value = false
      const errorMsg = err.response?.data?.msg || err.message
      const errorData = err.response?.data?.data
      
      if (aiChatRef.value) {
        let message = `编译失败: ${errorMsg}`
        
        // 【事务】如果已回滚，提示用户重新上传
        if (errorData?.transaction_rolled_back) {
          message += '\n\n已自动清理上传的文件，请检查文档格式后重新上传。'
          // 清除上次上传的记录
          lastUploadedFile.value = ''
          lastUploadedText.value = ''
        }
        
        aiChatRef.value.addMessage('ai', message)
      }
    }
  } else if (lowerMsg.includes('上传') || lowerMsg.includes('upload')) {
    showUpload.value = true
    if (aiChatRef.value) {
      aiChatRef.value.addMessage('ai', '已打开上传窗口，请选择要上传的文件。')
    }
  } else {
    if (aiChatRef.value) {
      aiChatRef.value.addMessage('ai', '你可以说"编译知识库"或"上传文件"来执行操作。')
    }
  }
}

// ==================== 异步编译任务处理 ====================

// 任务完成处理
const handleTaskComplete = (task) => {
  console.log(`[Task] 编译完成: ${task.id}`, task.result)
  
  // 刷新图谱
  if (graphRef.value) {
    graphRef.value.refreshGraph()
  }
  
  // 刷新文件树
  if (fileTreeRef.value) {
    fileTreeRef.value.loadFileTree()
  }
  
  // AI面板提示
  if (aiChatRef.value && task.result) {
    let message = `✅ 编译任务 #${task.id} 完成！\n\n`
    message += `生成节点: ${task.result.nodes_count} 个\n`
    message += `连接关系: ${task.result.edges_count} 个\n`
    
    if (task.result.created_files && task.result.created_files.length > 0) {
      message += `\n📄 创建的文件:\n`
      task.result.created_files.slice(0, 5).forEach(file => {
        message += `- ${file}\n`
      })
      if (task.result.created_files.length > 5) {
        message += `- ... 等共 ${task.result.created_files.length} 个文件`
      }
    }
    
    aiChatRef.value.addMessage('ai', message)
  }
}

// 任务失败处理
const handleTaskFailed = (task) => {
  console.error(`[Task] 编译失败: ${task.id}`, task.error)
  
  if (aiChatRef.value) {
    aiChatRef.value.addMessage('ai', `❌ 编译任务 #${task.id} 失败: ${task.error || '未知错误'}\n文件已自动清理，请检查格式后重新上传。`)
  }
}

// 任务更新处理
const handleTaskUpdate = (task) => {
  // 更新本地任务列表
  const index = compileTasks.value.findIndex(t => t.id === task.id)
  if (index !== -1) {
    compileTasks.value[index] = { ...compileTasks.value[index], ...task }
  }
}

// 移除任务
const handleRemoveTask = (taskId) => {
  const index = compileTasks.value.findIndex(t => t.id === taskId)
  if (index !== -1) {
    compileTasks.value.splice(index, 1)
  }
}

// ============ 预览面板拖拽调整大小 ============
const startResize = (e) => {
  isResizing.value = true
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'

  const startX = e.clientX
  const startWidth = previewWidth.value

  const handleMouseMove = (e) => {
    if (!isResizing.value) return

    const deltaX = startX - e.clientX
    let newWidth = startWidth + deltaX

    // 限制最小宽度
    newWidth = Math.max(newWidth, PREVIEW_MIN_WIDTH)

    // 限制最大宽度为屏幕宽度的50%
    const maxWidth = window.innerWidth * 0.5
    newWidth = Math.min(newWidth, maxWidth)

    previewWidth.value = newWidth
  }

  const handleMouseUp = () => {
    isResizing.value = false
    document.body.style.cursor = ''
    document.body.style.userSelect = ''
    document.removeEventListener('mousemove', handleMouseMove)
    document.removeEventListener('mouseup', handleMouseUp)
  }

  document.addEventListener('mousemove', handleMouseMove)
  document.addEventListener('mouseup', handleMouseUp)
}
</script>

<style scoped>
.app-container {
  width: 100vw;
  height: 100vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.top-bar {
  height: 40px;
  background-color: var(--bg-primary);
  border-bottom: 1px solid var(--border-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px;
  flex-shrink: 0;
}

.left-section {
  display: flex;
  align-items: center;
  gap: 12px;
}

.window-controls {
  display: flex;
  gap: 8px;
}

.control-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
}

.control-dot.red { background-color: rgba(239, 68, 68, 0.5); }
.control-dot.yellow { background-color: rgba(234, 179, 8, 0.5); }
.control-dot.green { background-color: rgba(34, 197, 94, 0.5); }

.breadcrumb {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--text-muted);
  font-family: monospace;
}

.breadcrumb-icon {
  cursor: pointer;
  font-size: 16px;
  transition: color 0.2s;
}

.breadcrumb-icon:hover {
  color: var(--text-primary);
}

.right-section {
  display: flex;
  align-items: center;
  gap: 16px;
}

.theme-toggle-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  background-color: var(--bg-tertiary);
  border: 1px solid var(--border-color);
  border-radius: 50%;
  cursor: pointer;
  transition: all 0.2s ease;
  font-size: 14px;
}

.theme-toggle-btn:hover {
  background-color: var(--accent-bg);
  border-color: var(--accent-color);
  transform: scale(1.1);
}

/* 赛博朋克主题按钮 - 克制风格 */
.theme-toggle-btn.cyberpunk-btn {
  background: rgba(59, 158, 255, 0.1);
  border-color: rgba(59, 158, 255, 0.3);
  transition: all 0.2s ease-out;
}

.theme-toggle-btn.cyberpunk-btn:hover {
  background: rgba(59, 158, 255, 0.15);
  border-color: rgba(59, 158, 255, 0.5);
  transform: scale(1.1);
}

.theme-icon {
  line-height: 1;
}

.ai-trigger-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  background-color: var(--bg-tertiary);
  border: 1px solid var(--border-color);
  border-radius: 16px;
  padding: 4px 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.ai-trigger-btn:hover {
  background-color: var(--accent-bg);
  border-color: var(--accent-color);
}

.ai-trigger-icon {
  font-size: 14px;
}

.ai-trigger-text {
  font-size: 12px;
  color: var(--text-secondary);
}

.compiling-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: var(--accent-color);
  animation: pulse 1.5s infinite;
}

.sync-status {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 1px;
  color: var(--text-muted);
}

.status-icon.synced {
  color: var(--accent-color);
  font-size: 8px;
}

.main-layout {
  flex: 1;
  display: flex;
  overflow: hidden;
}

.sidebar {
  width: 20%;
  min-width: 200px;
  background-color: var(--bg-secondary);
  border-right: 1px solid var(--border-color);
  overflow: hidden;
  transition: width 0.3s ease, opacity 0.3s ease;
}

.sidebar-hidden {
  width: 0;
  opacity: 0;
  pointer-events: none;
}

.graph-section {
  flex: 1;
  min-width: 0;
  position: relative;
  height: 100%;
  display: flex;
}

.preview-panel {
  position: relative;
  min-width: 300px;
  background-color: var(--bg-secondary);
  border-left: 1px solid var(--border-color);
  overflow: hidden;
  display: flex;
}

.resize-handle {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 6px;
  cursor: col-resize;
  background: transparent;
  z-index: 10;
  transition: background 0.2s;
}

.resize-handle:hover,
.resize-handle:active {
  background: var(--accent-color);
}

.resize-handle::before {
  content: '';
  position: absolute;
  left: 2px;
  top: 50%;
  transform: translateY(-50%);
  width: 2px;
  height: 40px;
  background: var(--border-color);
  border-radius: 1px;
  opacity: 0.5;
}

.resize-handle:hover::before,
.resize-handle:active::before {
  background: #fff;
  opacity: 1;
}

.slide-right-enter-active,
.slide-right-leave-active {
  transition: transform 0.3s ease;
}

.slide-right-enter-from,
.slide-right-leave-to {
  transform: translateX(100%);
}

@media (max-width: 768px) {
  .sidebar {
    position: absolute;
    left: 0;
    top: 40px;
    bottom: 0;
    width: 280px;
    z-index: 100;
    box-shadow: 2px 0 8px rgba(0, 0, 0, 0.3);
  }

  .sidebar-hidden {
    width: 280px;
  }

  .preview-panel {
    position: absolute;
    right: 0;
    top: 40px;
    bottom: 0;
    width: 100%;
    z-index: 100;
    box-shadow: -2px 0 8px rgba(0, 0, 0, 0.3);
  }
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(1.2); }
}
</style>
