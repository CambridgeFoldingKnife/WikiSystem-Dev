<template>
  <div class="file-tree">
    <div class="explorer-header">
      <span class="explorer-title">Explorer</span>
      <div class="explorer-actions">
        <button class="action-btn" @click="$emit('refresh')" title="刷新">⟳</button>
        <button class="action-btn" @click="$emit('upload-click')" title="上传">+</button>
      </div>
    </div>

    <div class="tree-content custom-scrollbar">
      <div v-for="rootNode in treeData" :key="rootNode.name" class="tree-node-group">
        <div
          class="folder-item"
          @click="toggleFolder(rootNode.name)"
        >
          <span class="caret-icon">{{ expandedFolders[rootNode.name] ? '▾' : '▸' }}</span>
          <span class="folder-icon" :class="expandedFolders[rootNode.name] ? 'open' : 'closed'">{{ getFolderIcon(rootNode) }}</span>
          <span class="folder-name">{{ rootNode.label }}</span>
        </div>

        <div v-show="expandedFolders[rootNode.name]" class="folder-children">
          <div
            v-for="file in rootNode.children"
            :key="file.name"
            class="file-item"
            :class="{ active: selectedFile === file.name }"
            @click="selectFile(file)"
            @contextmenu.prevent="showContextMenu($event, file)"
          >
            <span class="file-icon">{{ getFileIcon(file) }}</span>
            <span class="file-name">{{ file.name }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 右键菜单 -->
    <div
      v-if="contextMenu.show"
      class="context-menu"
      :style="{ top: contextMenu.y + 'px', left: contextMenu.x + 'px' }"
    >
      <div class="context-menu-item" @click="handleDelete">
        <span class="menu-icon">🗑️</span>
        <span>删除</span>
      </div>
    </div>

    <div class="sidebar-footer">
      <div class="storage-info">
        <span>存储: {{ fileCount }} 文件</span>
        <span class="storage-percent">{{ treeData.length }} 目录</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { getFileList, deleteWikiFile, deleteRawOutputFile } from '../api.js'

const emit = defineEmits(['file-select', 'upload-click', 'refresh', 'file-deleted'])

const treeData = ref([
  {
    name: 'raw',
    label: 'raw',
    children: []
  },
  {
    name: 'wiki',
    label: 'wiki',
    children: []
  },
  {
    name: 'output',
    label: 'output',
    children: []
  }
])

const expandedFolders = reactive({
  raw: false,
  wiki: false,
  output: false
})

const selectedFile = ref('')

// 右键菜单状态
const contextMenu = reactive({
  show: false,
  x: 0,
  y: 0,
  file: null
})

const fileCount = computed(() => {
  return treeData.value.reduce((sum, node) => sum + node.children.length, 0)
})

// 显示右键菜单
const showContextMenu = (event, file) => {
  contextMenu.show = true
  contextMenu.x = event.clientX
  contextMenu.y = event.clientY
  contextMenu.file = file
}

// 隐藏右键菜单
const hideContextMenu = () => {
  contextMenu.show = false
  contextMenu.file = null
}

// 处理删除
const handleDelete = async () => {
  if (!contextMenu.file) return

  const file = contextMenu.file

  // 根据目录显示不同的提示
  const hintText = file.dir === 'wiki'
    ? '\n\n删除后会自动重建知识图谱。'
    : '\n\n注意: 删除此文件不影响知识图谱。'

  const confirmed = confirm(`确定要删除 "${file.name}" 吗?${hintText}`)

  if (confirmed) {
    try {
      if (file.dir === 'wiki') {
        // 删除 wiki 文件 (影响图谱)
        const res = await deleteWikiFile(file.name)
        if (res.data.code === 0) {
          emit('file-deleted', {
            file: file,
            remainingNodes: res.data.data.remaining_nodes,
            remainingEdges: res.data.data.remaining_edges,
            note: '图谱已重建'
          })
          // 刷新文件树
          await loadFileTree()
        }
      } else if (file.dir === 'raw' || file.dir === 'output') {
        // 删除 raw/output 文件 (不影响图谱)
        const res = await deleteRawOutputFile(file.dir, file.name)
        if (res.data.code === 0) {
          emit('file-deleted', {
            file: file,
            note: '不影响知识图谱'
          })
          // 刷新文件树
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

// 点击其他地方隐藏菜单
onMounted(() => {
  document.addEventListener('click', hideContextMenu)
})

onUnmounted(() => {
  document.removeEventListener('click', hideContextMenu)
})

const toggleFolder = (folderName) => {
  expandedFolders[folderName] = !expandedFolders[folderName]
}

const selectFile = (file) => {
  selectedFile.value = file.name
  emit('file-select', file)
}

const getFolderIcon = (node) => {
  const colors = { raw: '📁', wiki: '📄', output: '📦' }
  return colors[node.name] || '📁'
}

const getFileIcon = (file) => {
  const ext = file.name.split('.').pop().toLowerCase()
  const iconMap = {
    'md': '📝',
    'txt': '📄',
    'pdf': '📕',
    'docx': '📘',
    'doc': '📘'
  }
  return iconMap[ext] || '📎'
}

const loadFileTree = async () => {
  try {
    const res = await getFileList()
    const data = res.data.data

    if (data.raw) {
      treeData.value[0].children = data.raw.map(f => ({ 
        name: f, 
        dir: 'raw',
        type: getFileType(f)
      }))
    }
    if (data.wiki) {
      treeData.value[1].children = data.wiki.map(f => ({ 
        name: f, 
        dir: 'wiki',
        type: getFileType(f)
      }))
    }
    if (data.output) {
      treeData.value[2].children = data.output.map(f => ({ 
        name: f, 
        dir: 'output',
        type: getFileType(f)
      }))
    }
  } catch (err) {
    console.error('Failed to load file tree:', err)
  }
}

const getFileType = (filename) => {
  const ext = filename.split('.').pop().toLowerCase()
  const typeMap = {
    'md': 'markdown',
    'txt': 'text',
    'pdf': 'pdf',
    'docx': 'word',
    'doc': 'word'
  }
  return typeMap[ext] || 'unknown'
}

onMounted(() => {
  loadFileTree()
})

// 暴露方法供父组件调用
defineExpose({
  loadFileTree
})
</script>

<style scoped>
.file-tree {
  height: 100%;
  display: flex;
  flex-direction: column;
  background-color: var(--bg-secondary);
}

.explorer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 2px;
  color: var(--text-muted);
}

.explorer-actions {
  display: flex;
  gap: 8px;
}

.action-btn {
  background: none;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  font-size: 14px;
  padding: 2px 6px;
  border-radius: 4px;
  transition: all 0.2s;
}

.action-btn:hover {
  color: var(--text-primary);
  background-color: var(--bg-hover);
}

.tree-content {
  flex: 1;
  overflow-y: auto;
  padding: 4px 8px;
}

.tree-node-group {
  margin-bottom: 8px;
}

.folder-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px;
  cursor: pointer;
  border-radius: 4px;
  transition: background-color 0.2s;
  color: var(--text-secondary);
  font-size: 13px;
}

.folder-item:hover {
  background-color: var(--bg-hover);
  color: var(--text-primary);
}

.caret-icon {
  font-size: 10px;
  width: 12px;
  text-align: center;
}

.folder-icon {
  font-size: 14px;
}

.folder-name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.folder-children {
  margin-left: 16px;
  padding-left: 8px;
  border-left: 1px solid var(--border-color);
}

.file-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 8px;
  cursor: pointer;
  border-radius: 4px;
  transition: all 0.2s;
  color: var(--text-secondary);
  font-size: 12px;
}

.file-item:hover {
  background-color: var(--bg-hover);
  color: var(--text-primary);
}

.file-item.active {
  background-color: var(--accent-bg);
  color: var(--accent-color);
  border-left: 2px solid var(--accent-color);
}

.file-icon {
  font-size: 12px;
}

.file-name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-footer {
  padding: 12px 16px;
  background-color: var(--bg-primary);
  border-top: 1px solid var(--border-color);
}

.storage-info {
  display: flex;
  justify-content: space-between;
  font-size: 10px;
  color: var(--text-muted);
  font-family: monospace;
}

.storage-percent {
  color: var(--accent-color);
  opacity: 0.7;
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

.custom-scrollbar::-webkit-scrollbar-thumb:hover {
  background: var(--border-color);
}

/* 右键菜单 */
.context-menu {
  position: fixed;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
  z-index: 1000;
  min-width: 120px;
  padding: 4px;
}

.context-menu-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  cursor: pointer;
  border-radius: 4px;
  font-size: 13px;
  color: var(--text-secondary);
  transition: all 0.2s;
}

.context-menu-item:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.menu-icon {
  font-size: 14px;
}
</style>
