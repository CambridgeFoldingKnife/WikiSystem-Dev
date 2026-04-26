import axios from 'axios'

const isProduction = window.location.protocol === 'file:' || 
  (window.location.hostname !== 'localhost' && window.location.hostname !== '127.0.0.1')

const BASE_URL = isProduction 
  ? '/api'
  : 'http://127.0.0.1:5000/api'

const api = axios.create({
  baseURL: BASE_URL,
  timeout: 30000
})

// 文件上传
export const uploadFile = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}

// 触发编译 (支持事务回滚) - 同步版本（已废弃，使用异步版本）
export const compileFile = (text, sourceFile = '') => {
  return api.post('/compile', 
    { 
      text,
      source_file: sourceFile
    },
    {
      headers: { 'Content-Type': 'application/json' },
      timeout: 120000
    }
  )
}

// ==================== 异步编译 API ====================

// 创建异步编译任务
export const createCompileTask = (text, sourceFile = '') => {
  return api.post('/compile/async', 
    { 
      text,
      source_file: sourceFile
    },
    {
      headers: { 'Content-Type': 'application/json' },
      timeout: 10000  // 创建任务很快，10秒超时足够
    }
  )
}

// 获取编译任务状态
export const getCompileTaskStatus = (taskId) => {
  return api.get(`/compile/status/${taskId}`, {
    timeout: 5000  // 查询很快，5秒超时
  })
}

// 获取所有活跃编译任务
export const getActiveCompileTasks = () => {
  return api.get('/compile/active', {
    timeout: 5000
  })
}

// 获取图谱数据
export const getGraphData = () => {
  return api.get('/graph')
}

// 获取文件列表
export const getFileList = () => {
  return api.get('/files')
}

// 获取 Wiki 内容 (兼容旧接口)
export const getWikiContent = (filename) => {
  return api.get(`/wiki/content/${encodeURIComponent(filename)}`)
}

// 获取任意文件内容 (支持 raw/wiki/output 目录)
export const getFileContent = (dir, filename) => {
  return api.get('/file/content', {
    params: { dir, filename }
  })
}

// 导出内容 - node_ids: 节点ID数组
export const exportContent = (nodeIds) => {
  return api.post('/export', { node_ids: nodeIds }, {
    headers: { 'Content-Type': 'application/json' }
  })
}

// 下载导出的文件
export const downloadFile = (filename) => {
  return api.get(`/download/${encodeURIComponent(filename)}`, {
    responseType: 'blob'
  })
}

// 删除 wiki 文章 (复利工程标准: 删除后自动重建图谱)
export const deleteWikiFile = (filename) => {
  return api.delete(`/wiki/${encodeURIComponent(filename)}`)
}

// 删除 raw 或 output 目录的文件 (不影响知识图谱)
export const deleteRawOutputFile = (directory, filename) => {
  return api.delete(`/files/${directory}/${encodeURIComponent(filename)}`)
}

// 强制重建图谱 (从所有 MD 文件重新解析 [[...]])
export const rebuildGraph = () => {
  return api.get('/graph?rebuild=1')
}

// ==================== 智能问答 Chat API ====================

// 发送聊天消息
export const sendChatMessage = (query, sessionId = 'default') => {
  return api.post('/chat', 
    { 
      query,
      session_id: sessionId
    },
    {
      headers: { 'Content-Type': 'application/json' },
      timeout: 300000  // 5分钟超时，AI生成内容可能需要较长时间
    }
  )
}

// 确认保存到Wiki
export const confirmSaveToWiki = (sessionId, decision, editedNodes = null) => {
  const payload = {
    session_id: sessionId,
    decision: decision  // 'save', 'edit', 'cancel'
  }
  if (editedNodes) {
    payload.edited_nodes = editedNodes
  }
  return api.post('/chat/confirm_save', payload, {
    headers: { 'Content-Type': 'application/json' }
  })
}

// 获取Wiki草稿
export const getChatDraft = (sessionId = 'default') => {
  return api.get('/chat/draft', {
    params: { session_id: sessionId }
  })
}

// 获取会话信息
export const getChatSession = (sessionId = 'default') => {
  return api.get('/chat/session', {
    params: { session_id: sessionId }
  })
}

// 清空会话
export const clearChatSession = (sessionId = 'default') => {
  return api.delete('/chat/session', {
    params: { session_id: sessionId }
  })
}

// ==================== 知识缺口检测 API ====================

// 处理知识缺口保存请求
export const handleKnowledgeGap = (sessionId, gapConcept, decision = 'save') => {
  return api.post('/chat/knowledge_gap', {
    session_id: sessionId,
    gap_concept: gapConcept,
    decision: decision  // 'save', 'edit', 'cancel'
  }, {
    headers: { 'Content-Type': 'application/json' }
  })
}

// 获取知识缺口统计
export const getGapStats = (sessionId = 'default') => {
  return api.get('/chat/gap_stats', {
    params: { session_id: sessionId }
  })
}

// ==================== 异步内容生成 API (性能优化版) ====================

/**
 * 创建异步内容生成任务
 * 立即返回taskId，通过SSE或轮询获取进度
 */
export const createContentTask = (query, sessionId = 'default') => {
  return api.post('/chat/async', 
    { 
      query,
      session_id: sessionId
    },
    {
      headers: { 'Content-Type': 'application/json' },
      timeout: 10000  // 创建任务很快
    }
  )
}

/**
 * 获取任务状态 (轮询方式)
 */
export const getContentTaskStatus = (taskId) => {
  return api.get(`/chat/async/${taskId}`, {
    timeout: 5000
  })
}

/**
 * 连接SSE实时进度流
 * @param {string} taskId - 任务ID
 * @param {object} callbacks - 回调函数对象
 *   - onProgress: (progress, status, step) => void
 *   - onChunk: (chunk, contentSoFar) => void
 *   - onComplete: (content, result, knowledgeGap) => void
 *   - onError: (error) => void
 * @returns {EventSource} - 可用于关闭连接
 */
export const connectTaskStream = (taskId, callbacks = {}) => {
  const { onProgress, onChunk, onComplete, onError, onCancelled } = callbacks
  
  const eventSource = new EventSource(`${BASE_URL}/stream/${taskId}`)
  let completed = false
  let timeoutTimer = null
  
  // 超时保护：30秒内未收到complete则强制完成
  const setCompletionTimeout = () => {
    clearTimeout(timeoutTimer)
    timeoutTimer = setTimeout(() => {
      if (!completed) {
        console.warn('[SSE] 超时保护：30秒未收到complete事件，强制完成')
        completed = true
        eventSource.close()
        if (onComplete) onComplete('', null, null)
      }
    }, 30000)
  }
  
  setCompletionTimeout()
  
  eventSource.addEventListener('init', (event) => {
    const data = JSON.parse(event.data)
    console.log('[SSE] 初始化:', data)
    if (onProgress) onProgress(data.progress, data.status, data.current_step)
    setCompletionTimeout()
  })
  
  eventSource.addEventListener('progress', (event) => {
    const data = JSON.parse(event.data)
    console.log('[SSE] 进度:', data.progress, data.current_step)
    if (onProgress) onProgress(data.progress, data.status, data.current_step)
    setCompletionTimeout()
  })
  
  eventSource.addEventListener('chunk', (event) => {
    const data = JSON.parse(event.data)
    console.log('[SSE] 内容块:', data.chunk.substring(0, 50) + '...')
    if (onChunk) onChunk(data.chunk, data.content_so_far)
    setCompletionTimeout()
  })
  
  eventSource.addEventListener('complete', (event) => {
    completed = true
    clearTimeout(timeoutTimer)
    const data = JSON.parse(event.data)
    console.log('[SSE] 完成:', data)
    if (onComplete) onComplete(data.content, data.result, data.knowledge_gap)
    eventSource.close()
  })
  
  eventSource.addEventListener('error', (event) => {
    completed = true
    clearTimeout(timeoutTimer)
    const data = JSON.parse(event.data)
    console.error('[SSE] 错误:', data)
    if (onError) onError(data.error)
    eventSource.close()
  })
  
  eventSource.addEventListener('cancelled', (event) => {
    completed = true
    clearTimeout(timeoutTimer)
    console.log('[SSE] 取消')
    if (onCancelled) onCancelled()
    eventSource.close()
  })
  
  eventSource.onerror = (error) => {
    if (eventSource.readyState === EventSource.CLOSED) return
    if (!completed) {
      completed = true
      clearTimeout(timeoutTimer)
      console.error('[SSE] 连接错误:', error)
      if (onError) onError('SSE连接失败')
    }
    eventSource.close()
  }
  
  return eventSource
}

/**
 * 取消内容生成任务
 */
export const cancelContentTask = (taskId) => {
  return api.post(`/chat/async/${taskId}/cancel`, {}, {
    timeout: 5000
  })
}

// ==================== API 配置管理 ====================

// 获取 API 配置
export const getApiConfig = () => {
  return api.get('/config', {
    timeout: 5000
  })
}

// 更新 API 配置
export const updateApiConfig = (apiKey, apiBaseUrl, modelName) => {
  return api.post('/config', {
    api_key: apiKey,
    api_base_url: apiBaseUrl,
    model_name: modelName
  }, {
    headers: { 'Content-Type': 'application/json' },
    timeout: 10000
  })
}

// 验证 API 配置
export const validateApiConfig = (apiKey, apiBaseUrl, modelName) => {
  return api.post('/config/validate', {
    api_key: apiKey,
    api_base_url: apiBaseUrl,
    model_name: modelName
  }, {
    headers: { 'Content-Type': 'application/json' },
    timeout: 20000
  })
}

export default api
