<template>
  <div class="app-container">
    <header class="top-bar">
      <div class="left-section">
        <!-- 全局搜索框 -->
        <div class="global-search">
          <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="11" cy="11" r="8"></circle>
            <path d="m21 21-4.35-4.35"></path>
          </svg>
          <input
            v-model="searchQuery"
            type="text"
            class="search-input"
            placeholder="搜索文件..."
            @focus="isSearchFocused = true"
            @blur="isSearchFocused = false"
          />
          <button v-if="searchQuery" class="search-clear" @click="clearSearch">×</button>
          <div v-else class="search-shortcut">Ctrl K</div>
        </div>
        <div class="breadcrumb">
          <button class="toggle-sidebar-btn" @click="toggleSidebar" :title="showSidebar ? '隐藏文件栏' : '显示文件栏'">
            <span class="toggle-icon" :class="{ 'collapsed': !showSidebar }">☰</span>
          </button>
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
        <!-- 图谱开关按钮 -->
        <button 
          class="graph-toggle-btn" 
          @click="toggleGraph" 
          :class="{ 'active': showGraph }"
          :title="showGraph ? '隐藏知识图谱' : '显示知识图谱'"
        >
          <svg class="graph-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <circle cx="6" cy="6" r="3"></circle>
            <circle cx="18" cy="6" r="3"></circle>
            <circle cx="12" cy="18" r="3"></circle>
            <path d="M8.5 8.5L10.5 15.5"></path>
            <path d="M15.5 8.5L13.5 15.5"></path>
          </svg>
        </button>
        <button class="ai-trigger-btn" @click="toggleAiChat" :class="{ 'active': showAiChat }">
          <span class="ai-trigger-icon">✨</span>
          <span class="ai-trigger-text">AI 助手</span>
          <span v-if="isCompiling" class="compiling-dot"></span>
        </button>
        <button class="settings-btn" @click="showSettings = true" :title="apiConfigured ? 'API 已配置，点击修改' : 'API 未配置，点击设置'" :class="{ 'configured': apiConfigured }">
          <span class="settings-icon">⚙️</span>
          <span v-if="!apiConfigured" class="unconfigured-dot"></span>
        </button>
        <div class="sync-status">
          <span class="status-icon synced">●</span>
          <span class="status-text">{{ syncStatus }}</span>
        </div>
      </div>
    </header>

    <main class="main-layout">
      <!-- 文件栏 -->
      <aside
        class="sidebar"
        :style="{ width: sidebarWidth + 'px' }"
        :class="{ 'sidebar-collapsed': !showSidebar }"
      >
        <FileTree
          ref="fileTreeRef"
          @file-select="handleFileSelect"
          @upload-click="showUpload = true"
          @refresh="handleRefresh"
          @file-deleted="handleFileDeleted"
        />
        <!-- 文件栏右边缘拖动条 -->
        <div
          class="resize-handle sidebar-resize"
          @mousedown="startSidebarResize"
          title="拖动调整宽度"
        ></div>
      </aside>

      <!-- 知识网络区域 -->
      <section 
        v-show="showGraph"
        class="graph-section" 
        :style="{ width: graphWidth + 'px' }"
      >
        <GraphView
          @node-click="handleNodeClick"
          ref="graphRef"
        />
      </section>
      
      <!-- 图谱隐藏时的占位区域 -->
      <section 
        v-show="!showGraph"
        class="graph-section graph-hidden"
      >
        <div class="graph-placeholder">
          <svg class="placeholder-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <circle cx="6" cy="6" r="3"></circle>
            <circle cx="18" cy="6" r="3"></circle>
            <circle cx="12" cy="18" r="3"></circle>
            <path d="M8.5 8.5L10.5 15.5" stroke-dasharray="2,2"></path>
            <path d="M15.5 8.5L13.5 15.5" stroke-dasharray="2,2"></path>
          </svg>
          <span class="placeholder-text">知识图谱已隐藏</span>
          <button class="show-graph-btn" @click="toggleGraph">显示图谱</button>
        </div>
      </section>

      <!-- 文档预览区域 -->
      <aside
        class="preview-panel"
        :style="{ width: previewWidth + 'px' }"
        :class="{ 'preview-collapsed': !showPreview }"
      >
        <div
          class="resize-handle preview-resize"
          @mousedown="startPreviewResize"
          title="拖动调整宽度"
        ></div>
        <PreviewPanel
          :file-content="currentContent"
          :file-name="currentFileName"
          @close="showPreview = false"
          @export="handleExport"
        />
      </aside>

      <!-- AI 助手区域 -->
      <aside
        class="ai-panel"
        :style="{ width: aiWidth + 'px' }"
        :class="{ 'ai-collapsed': !showAiChat }"
      >
        <div
          class="resize-handle ai-resize"
          @mousedown="startAiResize"
          title="拖动调整宽度"
        ></div>
        <AiChatPanel
          :visible="showAiChat"
          :processing="isCompiling"
          :processing-text="compilingText"
          @close="showAiChat = false"
          @send-message="handleAiMessage"
          @cancel-streaming="handleCancelStreaming"
          @knowledge-gap-action="handleKnowledgeGapAction"
          @download-export="downloadExportedFile"
          ref="aiChatRef"
        />
      </aside>
    </main>

    <UploadButton
      v-if="showUpload"
      @close="showUpload = false"
      @upload-success="handleUploadSuccess"
    />

    <FloatingUploadBtn @click="showUpload = true" />

    <!-- 异步编译状态条 -->
    <CompilationStatusBar
      ref="statusBarRef"
      :tasks="compileTasks"
      @task-complete="handleTaskComplete"
      @task-failed="handleTaskFailed"
      @task-update="handleTaskUpdate"
      @remove-task="handleRemoveTask"
    />

    <!-- API 设置对话框 -->
    <SettingsDialog
      :visible="showSettings"
      @close="showSettings = false"
      @saved="handleApiConfigSaved"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import FileTree from './components/FileTree.vue'
import GraphView from './components/GraphView.vue'
import PreviewPanel from './components/PreviewPanel.vue'
import UploadButton from './components/UploadButton.vue'
import FloatingUploadBtn from './components/FloatingUploadBtn.vue'
import AiChatPanel from './components/AiChatPanel.vue'
import CompilationStatusBar from './components/CompilationStatusBar.vue'
import SettingsDialog from './components/SettingsDialog.vue'
import { 
  getWikiContent, 
  getFileContent, 
  exportContent, 
  uploadFile, 
  compileFile, 
  createCompileTask,
  sendChatMessage,
  confirmSaveToWiki,
  downloadFile,
  handleKnowledgeGap as apiHandleKnowledgeGap
} from './api.js'
import { ThemeManager, THEME_CONFIG } from './utils/theme.js'

const showSidebar = ref(true)
const showPreview = ref(false)
const showUpload = ref(false)
const showAiChat = ref(true)  // 默认显示AI助手
const showGraph = ref(true)   // 默认显示知识图谱
const showSettings = ref(false) // API设置对话框
const currentFileName = ref('')
const currentContent = ref('')
const isCompiling = ref(false)
const compilingText = ref('AI 正在思考...')
const lastUploadedText = ref('')
const lastUploadedFile = ref('')
const currentTheme = ref('dark')

// 搜索相关
const searchQuery = ref('')
const isSearchFocused = ref(false)
const searchMode = ref('fuzzy') // 'fuzzy' | 'exact'

// ============ 面板宽度配置 ============
const MIN_SIDEBAR_WIDTH = 0          // 最小0（完全隐藏）
const MAX_SIDEBAR_WIDTH = 0.4        // 最大40%屏幕宽度
const DEFAULT_SIDEBAR_WIDTH = 220    // 默认宽度

const MIN_PREVIEW_WIDTH = 280        // 预览最小宽度
const MAX_PREVIEW_WIDTH = 0.4        // 预览最大40%屏幕宽度
const DEFAULT_PREVIEW_WIDTH = 350

const MIN_AI_WIDTH = 300             // AI助手最小宽度
const MAX_AI_WIDTH = 0.45            // AI助手最大45%屏幕宽度
const DEFAULT_AI_WIDTH = 360

const MIN_GRAPH_WIDTH = 300          // 图谱最小宽度

// 响应式宽度
const sidebarWidth = ref(DEFAULT_SIDEBAR_WIDTH)
const previewWidth = ref(DEFAULT_PREVIEW_WIDTH)
const aiWidth = ref(DEFAULT_AI_WIDTH)
const graphWidth = ref(0)  // 动态计算

const isResizing = ref(false)
const resizeType = ref('')  // 'sidebar', 'preview', 'ai'

const graphRef = ref(null)
const aiChatRef = ref(null)
const fileTreeRef = ref(null)
const statusBarRef = ref(null)

// 异步编译任务管理
const compileTasks = ref([])

// 初始化主题和宽度
onMounted(() => {
  ThemeManager.init()
  currentTheme.value = ThemeManager.getTheme()
  
  // 从localStorage恢复设置
  const savedSidebarWidth = localStorage.getItem('sidebarWidth')
  const savedPreviewWidth = localStorage.getItem('previewWidth')
  const savedAiWidth = localStorage.getItem('aiWidth')
  const savedShowSidebar = localStorage.getItem('showSidebar')
  const savedShowGraph = localStorage.getItem('showGraph')
  
  if (savedSidebarWidth) sidebarWidth.value = parseInt(savedSidebarWidth)
  if (savedPreviewWidth) previewWidth.value = parseInt(savedPreviewWidth)
  if (savedAiWidth) aiWidth.value = parseInt(savedAiWidth)
  if (savedShowSidebar !== null) showSidebar.value = savedShowSidebar === 'true'
  if (savedShowGraph !== null) showGraph.value = savedShowGraph === 'true'
  
  // 初始计算图谱宽度
  calculateLayout()
  
  // 确保图谱默认显示时宽度正确
  if (showGraph.value && graphWidth.value < MIN_GRAPH_WIDTH) {
    graphWidth.value = Math.max(MIN_GRAPH_WIDTH, window.innerWidth * 0.4)
  }
  
  // 如果图谱被隐藏，也要计算一次布局
  if (!showGraph.value) {
    calculateLayout()
  }
  
  // 监听窗口大小变化
  window.addEventListener('resize', handleWindowResize)
  // 监听键盘快捷键
  window.addEventListener('keydown', handleKeyDown)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleWindowResize)
  window.removeEventListener('keydown', handleKeyDown)
})

// 切换主题
const toggleTheme = () => {
  currentTheme.value = ThemeManager.toggleTheme()
}

// 防抖函数
let searchTimeout = null
const debouncedSearch = (query) => {
  clearTimeout(searchTimeout)
  searchTimeout = setTimeout(() => {
    if (fileTreeRef.value) {
      if (query.trim()) {
        fileTreeRef.value.filterFiles(query, searchMode.value)
        // 如果文件栏是隐藏的，显示它
        if (!showSidebar.value) {
          showSidebar.value = true
          calculateLayout()
        }
      } else {
        fileTreeRef.value.clearFilter()
      }
    }
  }, 200) // 200ms 防抖延迟
}

// 监听搜索输入变化
watch(searchQuery, (newValue) => {
  debouncedSearch(newValue)
})

// 清空搜索
const clearSearch = () => {
  searchQuery.value = ''
  if (fileTreeRef.value) {
    fileTreeRef.value.clearFilter()
  }
}

// 键盘快捷键
const handleKeyDown = (e) => {
  // Ctrl+K 聚焦搜索框
  if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
    e.preventDefault()
    const searchInput = document.querySelector('.search-input')
    if (searchInput) {
      searchInput.focus()
    }
  }
}

const currentBreadcrumb = computed(() => {
  return currentFileName.value ? `星云 / Wiki库 / ${currentFileName.value}` : '星云 / Wiki库'
})

const syncStatus = computed(() => {
  return isCompiling.value ? '处理中...' : '已同步'
})

const apiConfigured = computed(() => {
  try {
    const saved = localStorage.getItem('apiConfig')
    if (!saved) return false
    const config = JSON.parse(saved)
    return !!(config.api_key && config.api_base_url && config.model_name)
  } catch (e) {
    return false
  }
})

// 计算布局 - 自动分配剩余空间给图谱
const calculateLayout = () => {
  const totalWidth = window.innerWidth
  const usedWidth = (showSidebar.value ? sidebarWidth.value : 0) + 
                    (showPreview.value ? previewWidth.value : 0) + 
                    (showAiChat.value ? aiWidth.value : 0)
  
  let availableWidth = totalWidth - usedWidth
  
  // 确保图谱至少有一定宽度
  if (availableWidth < MIN_GRAPH_WIDTH) {
    // 如果空间不够，按比例缩小其他面板
    const excess = MIN_GRAPH_WIDTH - availableWidth
    const adjustablePanels = []
    if (showSidebar.value && sidebarWidth.value > MIN_SIDEBAR_WIDTH + 50) adjustablePanels.push('sidebar')
    if (showPreview.value && previewWidth.value > MIN_PREVIEW_WIDTH + 50) adjustablePanels.push('preview')
    if (showAiChat.value && aiWidth.value > MIN_AI_WIDTH + 50) adjustablePanels.push('ai')
    
    if (adjustablePanels.length > 0) {
      const reductionPerPanel = excess / adjustablePanels.length
      adjustablePanels.forEach(panel => {
        if (panel === 'sidebar') sidebarWidth.value = Math.max(MIN_SIDEBAR_WIDTH + 50, sidebarWidth.value - reductionPerPanel)
        if (panel === 'preview') previewWidth.value = Math.max(MIN_PREVIEW_WIDTH + 50, previewWidth.value - reductionPerPanel)
        if (panel === 'ai') aiWidth.value = Math.max(MIN_AI_WIDTH + 50, aiWidth.value - reductionPerPanel)
      })
      
      // 重新计算
      availableWidth = totalWidth - 
        (showSidebar.value ? sidebarWidth.value : 0) - 
        (showPreview.value ? previewWidth.value : 0) - 
        (showAiChat.value ? aiWidth.value : 0)
    }
  }
  
  graphWidth.value = Math.max(MIN_GRAPH_WIDTH, availableWidth)
}

const handleWindowResize = () => {
  calculateLayout()
}

// 切换文件栏显示/隐藏
const toggleSidebar = () => {
  showSidebar.value = !showSidebar.value
  localStorage.setItem('showSidebar', showSidebar.value)
  
  // 如果显示但宽度为0，恢复默认宽度
  if (showSidebar.value && sidebarWidth.value < 100) {
    sidebarWidth.value = DEFAULT_SIDEBAR_WIDTH
  }
  
  calculateLayout()
}

const toggleAiChat = () => {
  showAiChat.value = !showAiChat.value
  calculateLayout()
}

const toggleGraph = () => {
  const newShowGraph = !showGraph.value
  showGraph.value = newShowGraph
  
  // 保存状态到 localStorage
  localStorage.setItem('showGraph', newShowGraph)
  
  // 重新计算布局
  calculateLayout()
}

// ============ 拖动调整大小 ============
const startSidebarResize = (e) => {
  if (!showSidebar.value) return
  startResize(e, 'sidebar')
}

const startPreviewResize = (e) => {
  if (!showPreview.value) return
  startResize(e, 'preview')
}

const startAiResize = (e) => {
  if (!showAiChat.value) return
  startResize(e, 'ai')
}

const startResize = (e, type) => {
  isResizing.value = true
  resizeType.value = type
  document.body.style.cursor = type === 'sidebar' ? 'ew-resize' : 'ew-resize'
  document.body.style.userSelect = 'none'
  
  const startX = e.clientX
  const startWidth = type === 'sidebar' ? sidebarWidth.value : 
                     type === 'preview' ? previewWidth.value : aiWidth.value
  
  const handleMouseMove = (e) => {
    if (!isResizing.value) return
    
    const deltaX = e.clientX - startX
    let newWidth = startWidth + (type === 'sidebar' ? deltaX : -deltaX)
    
    const totalWidth = window.innerWidth
    
    if (type === 'sidebar') {
      // 文件栏：0 到 40%
      newWidth = Math.max(MIN_SIDEBAR_WIDTH, Math.min(newWidth, totalWidth * MAX_SIDEBAR_WIDTH))
      sidebarWidth.value = newWidth
      
      // 如果拖到接近0，自动隐藏
      if (newWidth < 50) {
        showSidebar.value = false
        sidebarWidth.value = DEFAULT_SIDEBAR_WIDTH
      } else {
        showSidebar.value = true
      }
    } else if (type === 'preview') {
      // 预览：最小280到40%
      newWidth = Math.max(MIN_PREVIEW_WIDTH, Math.min(newWidth, totalWidth * MAX_PREVIEW_WIDTH))
      previewWidth.value = newWidth
    } else if (type === 'ai') {
      // AI助手：最小300到45%
      newWidth = Math.max(MIN_AI_WIDTH, Math.min(newWidth, totalWidth * MAX_AI_WIDTH))
      aiWidth.value = newWidth
    }
    
    calculateLayout()
  }
  
  const handleMouseUp = () => {
    isResizing.value = false
    resizeType.value = ''
    document.body.style.cursor = ''
    document.body.style.userSelect = ''
    
    // 保存到localStorage
    localStorage.setItem('sidebarWidth', sidebarWidth.value)
    localStorage.setItem('previewWidth', previewWidth.value)
    localStorage.setItem('aiWidth', aiWidth.value)
    
    document.removeEventListener('mousemove', handleMouseMove)
    document.removeEventListener('mouseup', handleMouseUp)
  }
  
  document.addEventListener('mousemove', handleMouseMove)
  document.addEventListener('mouseup', handleMouseUp)
}

// 复利工程标准: 刷新文件树和图谱
const handleRefresh = async () => {
  if (fileTreeRef.value) {
    await fileTreeRef.value.loadFileTree()
  }
  if (graphRef.value) {
    graphRef.value.refreshGraph()
  }
  if (aiChatRef.value) {
    aiChatRef.value.addMessage('ai', '文件树和知识图谱已刷新。')
  }
}

// 复利工程标准: 处理文件删除
const handleFileDeleted = async (data) => {
  const { file, remainingNodes, remainingEdges, note } = data

  if (currentFileName.value === file.name) {
    showPreview.value = false
    currentFileName.value = ''
    currentContent.value = ''
  }

  if (fileTreeRef.value) {
    await fileTreeRef.value.loadFileTree()
  }

  if (file.dir === 'wiki' && graphRef.value) {
    graphRef.value.refreshGraph()
  }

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
  
  if (typeof data === 'object' && data !== null) {
    const text = data.text
    const filename = data.filename
    
    if (text) lastUploadedText.value = text
    if (filename) lastUploadedFile.value = filename
    
    try {
      const res = await createCompileTask(text, filename)
      const taskData = res.data.data
      
      compileTasks.value.push({
        id: taskData.task_id,
        status: 'pending',
        progress: 0,
        current_step: '等待开始...',
        source_file: filename
      })
      
      if (statusBarRef.value) {
        statusBarRef.value.addTask({
          id: taskData.task_id,
          status: 'pending',
          progress: 0,
          current_step: '等待开始...',
          source_file: filename
        })
      }
      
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

// ==================== 智能问答 Chat API ====================
const chatSessionId = ref('default')
const currentEventSource = ref(null)
const currentTaskId = ref(null)

const handleAiMessage = async (message) => {
  if (!apiConfigured.value) {
    if (aiChatRef.value) {
      aiChatRef.value.addMessage('ai', '⚠️ 请先配置 API 设置才能使用 AI 助手功能。\n\n点击右上角的 ⚙️ 按钮，填写你的 API Key、Base URL 和模型名称。')
    }
    return
  }
  
  isCompiling.value = true
  compilingText.value = '思考中...'
  
  if (aiChatRef.value) {
    aiChatRef.value.startStreaming()
  }
  
  try {
    const { createContentTask, connectTaskStream, cancelContentTask } = await import('./api.js')
    const res = await createContentTask(message, chatSessionId.value)
    const taskData = res.data.data
    
    const taskId = taskData.task_id
    currentTaskId.value = taskId
    
    // 启动备用轮询：直接检查任务状态，防止SSE事件丢失
    const statusCheckTimer = setInterval(async () => {
      try {
        const { getContentTaskStatus } = await import('./api.js')
        const statusRes = await getContentTaskStatus(taskId)
        const status = statusRes.data.data?.status
        if (status === 'completed' || status === 'failed' || status === 'cancelled') {
            clearInterval(statusCheckTimer)
            isCompiling.value = false
            currentEventSource.value = null
            if (aiChatRef.value) {
              aiChatRef.value.finishStreaming()
            }
            if (fileTreeRef.value) {
              fileTreeRef.value.loadFileTree()
            }
          }
      } catch (e) {
        // 忽略轮询错误
      }
    }, 2000)
    
    if (aiChatRef.value) {
      let streamingMsgId = aiChatRef.value.addStreamingMessage()
      
      currentEventSource.value = connectTaskStream(taskId, {
        onChunk: (chunk) => {
          aiChatRef.value.appendStreamingContent(streamingMsgId, chunk)
        },
        onComplete: (content, result, knowledgeGap) => {
          console.log('[App] onComplete 被调用:', { content长度: content?.length, result, knowledgeGap })
          clearInterval(statusCheckTimer)
          isCompiling.value = false
          currentEventSource.value = null
          
          if (aiChatRef.value) {
            aiChatRef.value.finishStreaming()
          }
          
          if (streamingMsgId) {
            aiChatRef.value.finishStreamingMessage(streamingMsgId)
          }
          
          const gapInfo = knowledgeGap || (result && result.knowledge_gap)
          if (gapInfo) {
            console.log('[App] 检测到知识缺口:', gapInfo)
            handleKnowledgeGap(gapInfo)
          }
          
          console.log('[App] 检查导出:', { is_export: taskData.is_export, result是否存在: !!result })
          if (taskData.is_export && result) {
            console.log('[App] 调用 handleAsyncExportResult')
            handleAsyncExportResult(result, content)
          } else if (taskData.is_url_compile || (result && result.type === 'url_compile')) {
            handleAsyncUrlCompileResult(result, taskData.url)
          }
          
          if (fileTreeRef.value) {
            fileTreeRef.value.loadFileTree()
          }
        },
        onError: (error) => {
          clearInterval(statusCheckTimer)
          isCompiling.value = false
          currentEventSource.value = null
          
          if (aiChatRef.value) {
            aiChatRef.value.finishStreaming()
          }
          
          aiChatRef.value.addMessage('ai', `❌ 生成失败: ${error}`)
        },
        onCancelled: () => {
          clearInterval(statusCheckTimer)
          isCompiling.value = false
          currentEventSource.value = null
          
          if (aiChatRef.value) {
            aiChatRef.value.finishStreaming()
          }
          
          aiChatRef.value.addMessage('ai', '⏹️ 任务已取消')
        }
      })
    }
    
  } catch (err) {
    isCompiling.value = false
    const errorMsg = err.response?.data?.msg || err.message || '未知错误'
    if (aiChatRef.value) {
      aiChatRef.value.finishStreaming()
      aiChatRef.value.addMessage('ai', `❌ 处理失败: ${errorMsg}`)
    }
  }
}

// 取消AI输出
const handleCancelStreaming = async () => {
  if (currentEventSource.value) {
    currentEventSource.value.close()
    currentEventSource.value = null
  }
  
  isCompiling.value = false
  compilingText.value = ''
  
  if (aiChatRef.value) {
    aiChatRef.value.finishStreaming()
  }
  
  const taskId = currentTaskId.value
  if (taskId) {
    try {
      const { cancelContentTask } = await import('./api.js')
      await cancelContentTask(taskId)
      console.log('[App] 已发送取消请求到后端:', taskId)
      if (aiChatRef.value) {
        aiChatRef.value.addMessage('ai', '⏹️ AI输出已终止')
      }
    } catch (err) {
      console.error('[App] 取消任务失败:', err)
      if (aiChatRef.value) {
        aiChatRef.value.addMessage('ai', '⏹️ AI输出已终止')
      }
    }
  } else {
    if (aiChatRef.value) {
      aiChatRef.value.addMessage('ai', '⏹️ AI输出已终止')
    }
  }
  
  currentTaskId.value = null
}

const handleAsyncExportResult = (result, content) => {
  const { filename, format, size } = result

  let msg = `✅ 文件导出成功！\n\n`
  msg += `文件已生成并保存到 output/ 目录`

  if (aiChatRef.value) {
    // 使用新的导出结果消息类型，带下载按钮
    aiChatRef.value.addExportResultMessage(msg, {
      filename: filename,
      format: format,
      size: formatFileSize(size)
    })
  }

  // 自动下载
  downloadExportedFile(filename)
}

const handleAsyncUrlCompileResult = (result, sourceUrl) => {
  if (!result) {
    if (aiChatRef.value) {
      aiChatRef.value.addMessage('ai', '❌ URL编译失败：未获取到结果')
    }
    return
  }
  
  const { title, raw_file, wiki_file, source_url, note } = result
  
  let msg = `✅ URL文章编译成功！\n\n`
  msg += `📰 标题: ${title || '未命名'}\n`
  msg += `🔗 来源: ${source_url || sourceUrl || '未知'}\n`
  msg += `📄 原文: ${raw_file}\n`
  msg += `📝 编译: ${wiki_file}\n`
  
  if (note) {
    msg += `\n⚠️ ${note}`
  }
  
  msg += `\n💡 提示：原文保存在 raw/ 目录，编译后的Wiki内容保存在 wiki/ 目录`
  
  if (aiChatRef.value) {
    aiChatRef.value.addMessage('ai', msg)
  }
  
  // 刷新文件树和图谱
  if (fileTreeRef.value) {
    fileTreeRef.value.loadFileTree()
  }
  if (graphRef.value) {
    graphRef.value.refreshGraph()
  }
}

const downloadExportedFile = async (filename) => {
  try {
    const res = await downloadFile(filename)
    const blob = new Blob([res.data])
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    window.URL.revokeObjectURL(url)
  } catch (err) {
    console.error('下载失败:', err)
    if (aiChatRef.value) {
      aiChatRef.value.addMessage('ai', `❌ 下载失败: ${err.message}`)
    }
  }
}

const formatFileSize = (bytes) => {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(2) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(2) + ' MB'
}

// ==================== 异步编译任务处理 ====================
const handleTaskComplete = (task) => {
  if (graphRef.value) {
    graphRef.value.refreshGraph()
  }
  if (fileTreeRef.value) {
    fileTreeRef.value.loadFileTree()
  }
  if (aiChatRef.value && task.result) {
    let message = `✅ 编译任务 #${task.id} 完成！\n\n`
    message += `生成节点: ${task.result.nodes_count} 个\n`
    message += `连接关系: ${task.result.edges_count} 个\n`
    if (task.result.created_files && task.result.created_files.length > 0) {
      message += `\n📄 创建的文件:\n`
      task.result.created_files.slice(0, 5).forEach(file => {
        message += `- ${file}\n`
      })
    }
    aiChatRef.value.addMessage('ai', message)
  }
}

const handleTaskFailed = (task) => {
  if (aiChatRef.value) {
    aiChatRef.value.addMessage('ai', `❌ 编译任务 #${task.id} 失败: ${task.error || '未知错误'}\n文件已自动清理，请检查格式后重新上传。`)
  }
}

const handleTaskUpdate = (task) => {
  const index = compileTasks.value.findIndex(t => t.id === task.id)
  if (index !== -1) {
    compileTasks.value[index] = { ...compileTasks.value[index], ...task }
  }
}

const handleRemoveTask = (taskId) => {
  const index = compileTasks.value.findIndex(t => t.id === taskId)
  if (index !== -1) {
    compileTasks.value.splice(index, 1)
  }
}

const handleApiConfigSaved = (config) => {
  if (aiChatRef.value) {
    aiChatRef.value.addMessage('ai', `✅ API 配置已更新\n\nBase URL: ${config.api_base_url}\n模型: ${config.model_name}\n\nAI 服务将使用新配置进行调用。`)
  }
}

// 处理知识缺口
const handleKnowledgeGap = (gapInfo) => {
  if (aiChatRef.value && gapInfo) {
    aiChatRef.value.addKnowledgeGapMessage(gapInfo)
  }
}

// 处理知识缺口操作按钮点击
const handleKnowledgeGapAction = async (payload) => {
  const { concept, decision } = payload
  
  try {
    const response = await apiHandleKnowledgeGap('default', concept, decision)
    
    if (response.data.code === 0) {
      if (decision === 'save') {
        aiChatRef.value.addMessage('ai', `✅ 已创建知识节点「${concept}」并保存到 Wiki 库！`)
        
        if (fileTreeRef.value) {
          fileTreeRef.value.loadFileTree()
        }
      }
    } else {
      aiChatRef.value.addMessage('ai', `❌ 保存失败: ${response.data.msg}`)
    }
  } catch (error) {
    aiChatRef.value.addMessage('ai', `❌ 保存失败: ${error.message}`)
  }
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

/* 全局搜索框 */
.global-search {
  display: flex;
  align-items: center;
  position: relative;
  width: 280px;
  height: 28px;
  background-color: var(--bg-tertiary);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  padding: 0 8px;
  transition: all 0.2s;
}

.global-search:focus-within {
  border-color: var(--accent-color);
  box-shadow: 0 0 0 2px var(--accent-bg);
}

.search-icon {
  width: 14px;
  height: 14px;
  color: var(--text-muted);
  flex-shrink: 0;
  margin-right: 8px;
}

.search-input {
  flex: 1;
  background: transparent;
  border: none;
  outline: none;
  color: var(--text-primary);
  font-size: 13px;
  padding: 0;
}

.search-input::placeholder {
  color: var(--text-muted);
}

.search-clear {
  background: none;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  font-size: 16px;
  padding: 0 4px;
  line-height: 1;
  transition: color 0.2s;
}

.search-clear:hover {
  color: var(--text-primary);
}

.search-shortcut {
  font-size: 10px;
  color: var(--text-muted);
  background-color: var(--bg-secondary);
  padding: 2px 6px;
  border-radius: 4px;
  margin-left: 8px;
  border: 1px solid var(--border-color);
  font-family: monospace;
}

.breadcrumb {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--text-muted);
  font-family: monospace;
}

.toggle-sidebar-btn {
  background: none;
  border: none;
  padding: 4px;
  cursor: pointer;
  border-radius: 4px;
  transition: all 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
}

.toggle-sidebar-btn:hover {
  background-color: var(--bg-tertiary);
}

.toggle-icon {
  font-size: 16px;
  color: var(--text-muted);
  transition: all 0.3s;
}

.toggle-icon.collapsed {
  transform: rotate(-90deg);
  color: var(--accent-color);
}

.breadcrumb-text {
  transition: opacity 0.2s;
}

.right-section {
  display: flex;
  align-items: center;
  gap: 12px;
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

.theme-toggle-btn.cyberpunk-btn {
  background: rgba(59, 158, 255, 0.1);
  border-color: rgba(59, 158, 255, 0.3);
}

.theme-icon {
  line-height: 1;
}

/* 图谱开关按钮 */
.graph-toggle-btn {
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
  color: var(--text-muted);
}

.graph-toggle-btn:hover {
  background-color: var(--accent-bg);
  border-color: var(--accent-color);
  color: var(--accent-color);
  transform: scale(1.1);
}

.graph-toggle-btn.active {
  background-color: var(--accent-bg);
  border-color: var(--accent-color);
  color: var(--accent-color);
}

.graph-icon {
  width: 18px;
  height: 18px;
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

.ai-trigger-btn:hover,
.ai-trigger-btn.active {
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

/* 设置按钮 */
.settings-btn {
  position: relative;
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
}

.settings-btn:hover {
  background-color: var(--accent-bg);
  border-color: var(--accent-color);
  transform: scale(1.1);
}

.settings-btn.configured {
  border-color: var(--accent-color, #4a9eff);
}

.settings-icon {
  font-size: 14px;
  transition: transform 0.5s ease;
}

.settings-btn:hover .settings-icon {
  transform: rotate(90deg);
}

.unconfigured-dot {
  position: absolute;
  top: 2px;
  right: 2px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: #ff6b6b;
  border: 1.5px solid var(--bg-primary);
  animation: pulse-unconfigured 2s infinite;
}

@keyframes pulse-unconfigured {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.6; transform: scale(0.85); }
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

/* ============ 四栏布局 ============ */
.main-layout {
  flex: 1;
  display: flex;
  overflow: hidden;
}

/* 文件栏 */
.sidebar {
  position: relative;
  background-color: var(--bg-secondary);
  border-right: 1px solid var(--border-color);
  overflow: hidden;
  flex-shrink: 0;
  transition: width 0.2s ease;
}

.sidebar-collapsed {
  width: 0 !important;
  border-right: none;
}

/* 知识网络 */
.graph-section {
  flex: 1;
  min-width: 300px;
  position: relative;
  overflow: hidden;
  transition: width 0.2s ease;
}

/* 隐藏状态 - 作为 flex item 占位 */
.graph-hidden {
  flex: 1;
  min-width: 300px;
  background-color: var(--bg-graph);
  display: flex;
  align-items: center;
  justify-content: center;
}

.graph-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
}

.placeholder-icon {
  width: 48px;
  height: 48px;
  color: var(--text-muted);
  opacity: 0.5;
}

.placeholder-text {
  font-size: 14px;
  color: var(--text-muted);
}

.show-graph-btn {
  padding: 8px 16px;
  background-color: var(--accent-color);
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
  transition: all 0.2s;
}

.show-graph-btn:hover {
  opacity: 0.9;
  transform: scale(1.05);
}

/* 文档预览 */
.preview-panel {
  position: relative;
  background-color: var(--bg-secondary);
  border-left: 1px solid var(--border-color);
  overflow: hidden;
  flex-shrink: 0;
  transition: width 0.2s ease;
}

.preview-collapsed {
  width: 0 !important;
  border-left: none;
  overflow: hidden;
}

/* AI 助手面板 */
.ai-panel {
  position: relative;
  background-color: var(--bg-secondary);
  border-left: 1px solid var(--border-color);
  overflow: hidden;
  flex-shrink: 0;
  transition: width 0.2s ease;
}

.ai-collapsed {
  width: 0 !important;
  border-left: none;
  overflow: hidden;
}

/* 拖动条样式 */
.resize-handle {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 6px;
  cursor: col-resize;
  background: transparent;
  z-index: 100;
  transition: background 0.2s;
}

.resize-handle:hover,
.resize-handle:active {
  background: var(--accent-color);
}

.resize-handle::before {
  content: '';
  position: absolute;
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

/* 文件栏拖动条 - 在右侧 */
.sidebar-resize {
  right: 0;
}

.sidebar-resize::before {
  right: 2px;
}

/* 预览拖动条 - 在左侧 */
.preview-resize {
  left: 0;
}

.preview-resize::before {
  left: 2px;
}

/* AI助手拖动条 - 在左侧 */
.ai-resize {
  left: 0;
}

.ai-resize::before {
  left: 2px;
}

/* 拖动时的遮罩 */
.main-layout.resizing::after {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 99;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(1.2); }
}

/* 响应式适配 */
@media (max-width: 1200px) {
  .ai-panel {
    position: fixed;
    right: 0;
    top: 40px;
    bottom: 0;
    z-index: 200;
    box-shadow: -4px 0 20px rgba(0, 0, 0, 0.3);
  }
}

@media (max-width: 768px) {
  .sidebar {
    position: fixed;
    left: 0;
    top: 40px;
    bottom: 0;
    z-index: 200;
    box-shadow: 4px 0 20px rgba(0, 0, 0, 0.3);
  }
  
  .preview-panel {
    position: fixed;
    right: 0;
    top: 40px;
    bottom: 0;
    z-index: 200;
    box-shadow: -4px 0 20px rgba(0, 0, 0, 0.3);
  }
}
</style>