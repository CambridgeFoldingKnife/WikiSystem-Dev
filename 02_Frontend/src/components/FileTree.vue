<template>
  <div class="file-tree">
    <!-- Header -->
    <div class="explorer-header">
      <span class="explorer-title">文件</span>
      <div class="explorer-actions">
        <button class="action-btn" @click="$emit('refresh')" title="刷新">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21.5 2v6h-6M2.5 22v-6h6M2 11.5a10 10 0 0 1 18.8-4.3M22 12.5a10 10 0 0 1-18.8 4.3"/>
          </svg>
        </button>
        <button class="action-btn" @click="$emit('upload-click')" title="上传">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 5v14M5 12h14"/>
          </svg>
        </button>
      </div>
    </div>

    <!-- 搜索过滤提示 -->
    <div v-if="searchQuery" class="filter-info">
      <span class="filter-text">"{{ searchQuery }}"</span>
      <button class="filter-clear" @click="clearSearch">×</button>
    </div>

    <!-- 文件树 -->
    <div class="tree-content custom-scrollbar">
      <template v-for="(folder, index) in folders" :key="folder.name">
        <!-- 文件夹 -->
        <div
          class="folder-item"
          :class="{ 'has-match': folder.matchCount > 0 }"
          @click="toggleFolder(folder.name)"
        >
          <span class="collapse-icon" :class="{ 'is-collapsed': !expandedFolders[folder.name] }">
            <svg viewBox="0 0 24 24" width="10" height="10" fill="none" stroke="currentColor" stroke-width="2.5">
              <polyline points="6 9 12 15 18 9"/>
            </svg>
          </span>
          <span class="folder-name">{{ folder.label }}</span>
          <span v-if="searchQuery && folder.matchCount > 0" class="match-badge">{{ folder.matchCount }}</span>
        </div>

        <!-- 文件列表 -->
        <div
          v-show="expandedFolders[folder.name]"
          class="folder-children"
        >
          <div
            v-for="file in folder.files"
            :key="file.name"
            class="file-item"
            :class="{ active: selectedFile === file.name }"
            @click="selectFile(file)"
            @contextmenu.prevent="showContextMenu($event, file)"
          >
            <span class="tree-line"></span>
            <span class="file-name" v-html="highlightMatch(file.name)"></span>
          </div>
          <div v-if="searchQuery && folder.files.length === 0" class="no-match">
            无匹配
          </div>
        </div>
      </template>
    </div>

    <!-- 右键菜单 -->
    <div
      v-if="contextMenu.show"
      class="context-menu"
      :style="{ top: contextMenu.y + 'px', left: contextMenu.x + 'px' }"
    >
      <div class="context-menu-item" @click="handleDelete">
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M3 6h18M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>
        </svg>
        <span>删除</span>
      </div>
    </div>

    <!-- Footer -->
    <div class="sidebar-footer">
      <span>{{ totalCount }} 个文件</span>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted, watch } from 'vue'
import { getFileList, deleteWikiFile, deleteRawOutputFile } from '../api.js'

const emit = defineEmits(['file-select', 'upload-click', 'refresh', 'file-deleted'])

// 数据源
const rawFiles = ref([])
const wikiFiles = ref([])
const outputFiles = ref([])

// 折叠状态
const expandedFolders = reactive({
  raw: false,
  wiki: true,
  output: false
})

const selectedFile = ref('')
const contextMenu = reactive({ show: false, x: 0, y: 0, file: null })

// 搜索
const searchQuery = ref('')

// 文件夹数据 (computed)
const folders = computed(() => {
  const query = searchQuery.value.toLowerCase()
  const all = [
    { name: 'raw', label: 'raw', source: rawFiles, dir: 'raw' },
    { name: 'wiki', label: 'wiki', source: wikiFiles, dir: 'wiki' },
    { name: 'output', label: 'output', source: outputFiles, dir: 'output' }
  ]

  return all.map(folder => {
    let fileObjects = folder.source.value.map(fname => ({ name: fname, dir: folder.dir }))
    let matchCount = fileObjects.length

    if (query) {
      fileObjects = fileObjects.filter(f => {
        const match = f.name.toLowerCase().includes(query)
        if (match) matchCount++
        return match
      })
    }

    return {
      name: folder.name,
      label: folder.label,
      files: fileObjects,
      matchCount: matchCount
    }
  })
})

const totalCount = computed(() => {
  return rawFiles.value.length + wikiFiles.value.length + outputFiles.value.length
})

// 加载文件列表
const loadFileTree = async () => {
  try {
    console.log('[FileTree] Loading file tree...')
    const res = await getFileList()
    console.log('[FileTree] API Response:', res)
    console.log('[FileTree] res.data:', res.data)
    
    const data = res.data.data || {}
    console.log('[FileTree] Extracted data:', data)
    
    rawFiles.value = data.raw || []
    wikiFiles.value = data.wiki || []
    outputFiles.value = data.output || []
    
    console.log('[FileTree] rawFiles:', rawFiles.value)
    console.log('[FileTree] wikiFiles:', wikiFiles.value)
    console.log('[FileTree] outputFiles:', outputFiles.value)
    console.log('[FileTree] folders computed:', folders.value)
  } catch (err) {
    console.error('[FileTree] Failed to load file tree:', err)
  }
}

// 搜索过滤 (供父组件调用)
const filterFiles = (query) => {
  searchQuery.value = query || ''
  // 自动展开有匹配的文件夹
  if (query) {
    expandedFolders.raw = true
    expandedFolders.wiki = true
    expandedFolders.output = true
  }
}

const clearFilter = () => {
  filterFiles('')
  expandedFolders.raw = false
  expandedFolders.wiki = true
  expandedFolders.output = false
}

const clearSearch = () => {
  clearFilter()
}

// 高亮匹配
const highlightMatch = (name) => {
  if (!searchQuery.value) return name
  const query = searchQuery.value
  const regex = new RegExp(`(${query})`, 'gi')
  return name.replace(regex, '<mark>$1</mark>')
}

// 右键菜单
const showContextMenu = (event, file) => {
  contextMenu.show = true
  contextMenu.x = event.clientX
  contextMenu.y = event.clientY
  contextMenu.file = file
}

const hideContextMenu = () => {
  contextMenu.show = false
  contextMenu.file = null
}

const handleDelete = async () => {
  if (!contextMenu.file) return
  const file = contextMenu.file

  const hintText = file.dir === 'wiki'
    ? '\n\n删除后会自动重建知识图谱。'
    : '\n\n注意: 删除此文件不影响知识图谱。'

  const confirmed = confirm(`确定要删除 "${file.name}" 吗?${hintText}`)

  if (confirmed) {
    try {
      if (file.dir === 'wiki') {
        const res = await deleteWikiFile(file.name)
        if (res.data.code === 0) {
          emit('file-deleted', {
            file: file,
            remainingNodes: res.data.data.remaining_nodes,
            remainingEdges: res.data.data.remaining_edges,
            note: '图谱已重建'
          })
          await loadFileTree()
        }
      } else if (file.dir === 'raw' || file.dir === 'output') {
        const res = await deleteRawOutputFile(file.dir, file.name)
        if (res.data.code === 0) {
          emit('file-deleted', { file: file, note: '不影响知识图谱' })
          await loadFileTree()
        }
      }
    } catch (err) {
      console.error('Delete failed:', err)
      alert('删除失败: ' + (err.response?.data?.msg || err.message))
    }
  }
  hideContextMenu()
}

const toggleFolder = (folderName) => {
  expandedFolders[folderName] = !expandedFolders[folderName]
}

const selectFile = (file) => {
  selectedFile.value = file.name
  emit('file-select', file)
}

onMounted(() => {
  loadFileTree()
  document.addEventListener('click', hideContextMenu)
})

onUnmounted(() => {
  document.removeEventListener('click', hideContextMenu)
})

defineExpose({ loadFileTree, filterFiles, clearFilter })
</script>

<style scoped>
.file-tree {
  height: 100%;
  display: flex;
  flex-direction: column;
  background-color: var(--bg-secondary);
  font-size: 13px;
}

.explorer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  font-weight: 600;
  color: var(--text-muted);
  letter-spacing: 0.5px;
}

.explorer-title {
  font-size: 11px;
  text-transform: uppercase;
}

.explorer-actions {
  display: flex;
  gap: 2px;
}

.action-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  background: none;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  border-radius: 4px;
  transition: all 0.15s;
  opacity: 0.7;
}

.action-btn:hover {
  opacity: 1;
  color: var(--text-primary);
  background-color: var(--bg-hover);
}

.filter-info {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 12px;
  margin: 0 8px 4px;
  background-color: var(--bg-tertiary);
  border-radius: 4px;
  font-size: 12px;
}

.filter-text {
  color: var(--text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.filter-clear {
  width: 18px;
  height: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: none;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  border-radius: 3px;
  font-size: 14px;
  line-height: 1;
  flex-shrink: 0;
  margin-left: 8px;
}

.filter-clear:hover {
  color: var(--text-primary);
  background-color: var(--bg-hover);
}

.tree-content {
  flex: 1;
  overflow-y: auto;
  padding: 2px 0;
}

.folder-item {
  display: flex;
  align-items: center;
  padding: 4px 8px 4px 6px;
  cursor: pointer;
  color: var(--text-secondary);
  transition: all 0.1s;
  border-radius: 4px;
  margin: 0 4px;
}

.folder-item:hover {
  color: var(--text-primary);
  background-color: var(--bg-hover);
}

.folder-item.has-match {
  background-color: rgba(122, 162, 247, 0.08);
}

.collapse-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  margin-right: 2px;
  color: var(--text-muted);
  transition: transform 0.15s;
  flex-shrink: 0;
}

.collapse-icon.is-collapsed {
  transform: rotate(-90deg);
}

.folder-icon {
  color: var(--accent-color);
  flex-shrink: 0;
}

.folder-name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
}

.match-badge {
  font-size: 10px;
  color: var(--accent-color);
  background-color: var(--accent-bg);
  padding: 1px 5px;
  border-radius: 8px;
  margin-left: 6px;
  flex-shrink: 0;
}

.folder-children {
  position: relative;
  padding-left: 20px;
}

.folder-children::before {
  content: '';
  position: absolute;
  left: 14px;
  top: 0;
  bottom: 0;
  width: 1px;
  background-color: var(--border-color);
  opacity: 0.5;
}

.file-item {
  display: flex;
  align-items: center;
  padding: 3px 8px 3px 0;
  cursor: pointer;
  color: var(--text-secondary);
  transition: all 0.1s;
  border-radius: 4px;
  margin: 1px 4px 1px 0;
  position: relative;
}

.file-item:hover {
  color: var(--text-primary);
  background-color: var(--bg-hover);
}

.file-item.active {
  background-color: rgba(122, 162, 247, 0.15);
  color: var(--accent-color);
}

.tree-line {
  width: 12px;
  height: 1px;
  background-color: var(--border-color);
  margin-right: 6px;
  flex-shrink: 0;
  opacity: 0.5;
}

.file-name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-name :deep(mark) {
  background-color: rgba(234, 179, 8, 0.3);
  color: inherit;
  border-radius: 2px;
  padding: 0 1px;
}

.no-match {
  padding: 8px 0 8px 20px;
  font-size: 12px;
  color: var(--text-muted);
  font-style: italic;
}

.sidebar-footer {
  padding: 8px 16px;
  border-top: 1px solid var(--border-color);
  font-size: 11px;
  color: var(--text-muted);
}

.custom-scrollbar::-webkit-scrollbar {
  width: 6px;
}

.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}

.custom-scrollbar::-webkit-scrollbar-thumb {
  background: transparent;
  border-radius: 3px;
}

.custom-scrollbar:hover::-webkit-scrollbar-thumb {
  background: var(--bg-tertiary);
}

.context-menu {
  position: fixed;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.4);
  z-index: 1000;
  min-width: 140px;
  padding: 4px;
  font-size: 13px;
}

.context-menu-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  cursor: pointer;
  border-radius: 4px;
  color: var(--text-secondary);
  transition: all 0.15s;
}

.context-menu-item:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}
</style>