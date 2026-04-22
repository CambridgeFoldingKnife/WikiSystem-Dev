import axios from 'axios'

const BASE_URL = 'http://127.0.0.1:5000/api'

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

// 导出内容
export const exportContent = (filename) => {
  return api.post('/export', { filename }, {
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

export default api
