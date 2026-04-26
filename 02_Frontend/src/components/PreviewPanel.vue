<template>
  <div class="preview-container">
    <div class="preview-header">
      <div class="header-tabs">
        <button class="tab active">Preview</button>
        <button class="tab">Source</button>
      </div>
      <div class="header-actions">
        <button class="action-btn" @click="$emit('export', fileName)" title="Export">↓</button>
        <button class="action-btn" @click="$emit('close')" title="Close">×</button>
      </div>
    </div>

    <article class="preview-content custom-scrollbar" v-html="renderedContent"></article>

    <div class="preview-footer">
      <div class="file-meta">
        <span>UTF-8</span>
        <span>MD / TEXT</span>
        <span>CHARS: {{ charCount }}</span>
      </div>
      <div class="status-indicator">
        <span class="status-dot"></span>
        <span>READY</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { marked } from 'marked'
import hljs from 'highlight.js'
import 'highlight.js/styles/github-dark.css'

const props = defineProps({
  fileContent: {
    type: String,
    default: ''
  },
  fileName: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['close', 'export', 'wiki-link-click'])

marked.setOptions({
  highlight: function(code, lang) {
    if (lang && hljs.getLanguage(lang)) {
      return hljs.highlight(code, { language: lang }).value
    }
    return hljs.highlightAuto(code).value
  },
  breaks: true
})

/**
 * 复利工程标准：处理 [[...]] 双向链接
 * 将 [[目标文件]] 转换为可点击的链接
 */
const processWikilinks = (content) => {
  if (!content) return ''
  
  // 匹配 [[目标]] 或 [[目标|显示文本]] 格式
  // 转换为 <a href="#!" data-wiki="目标" class="wiki-link">显示文本</a>
  return content.replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (match, target, display) => {
    const linkText = display ? display.trim() : target.trim()
    const linkTarget = target.trim()
    return `<a href="#" class="wiki-link" data-wiki="${linkTarget}" onclick="event.preventDefault(); window.handleWikiLinkClick('${linkTarget}')">${linkText}</a>`
  })
}

const renderedContent = computed(() => {
  if (!props.fileContent) {
    return '<h1>暂无内容</h1><p>请选择一个文件或点击图谱节点查看内容。</p>'
  }
  
  // 先处理 [[...]] 双向链接
  const processedContent = processWikilinks(props.fileContent)
  
  // 再用 marked 渲染 Markdown
  return marked.parse(processedContent)
})

const charCount = computed(() => {
  return props.fileContent ? props.fileContent.length : 0
})

// 暴露给全局，供内联 onclick 使用
if (typeof window !== 'undefined') {
  window.handleWikiLinkClick = (target) => {
    emit('wiki-link-click', target)
  }
}
</script>

<style scoped>
.preview-container {
  flex: 1;
  height: 100%;
  display: flex;
  flex-direction: column;
  background-color: var(--bg-secondary);
  overflow: hidden;
}

.preview-header {
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  border-bottom: 1px solid var(--border-color);
  flex-shrink: 0;
}

.header-tabs {
  display: flex;
  gap: 16px;
}

.tab {
  background: none;
  border: none;
  color: var(--text-muted);
  font-size: 12px;
  padding: 12px 0;
  cursor: pointer;
  transition: color 0.2s;
}

.tab.active {
  color: var(--accent-color);
  border-bottom: 2px solid var(--accent-color);
}

.header-actions {
  display: flex;
  gap: 12px;
}

.action-btn {
  background: none;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  font-size: 16px;
  padding: 4px 8px;
  border-radius: 4px;
  transition: all 0.2s;
}

.action-btn:hover {
  color: var(--text-primary);
  background-color: var(--bg-hover);
}

.preview-content {
  flex: 1;
  overflow-y: auto;
  padding: 40px;
}

.preview-content :deep(h1) {
  font-size: 1.875rem;
  font-weight: 700;
  margin-bottom: 1.5rem;
  color: var(--text-primary);
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 0.5rem;
}

.preview-content :deep(h2) {
  font-size: 1.5rem;
  font-weight: 600;
  margin-top: 2rem;
  margin-bottom: 1rem;
  color: var(--accent-color);
}

.preview-content :deep(h3) {
  font-size: 1.25rem;
  font-weight: 600;
  margin-top: 1.5rem;
  margin-bottom: 0.75rem;
  color: var(--text-primary);
}

.preview-content :deep(p) {
  line-height: 1.8;
  margin-bottom: 1rem;
  color: var(--text-secondary);
}

.preview-content :deep(a) {
  color: var(--accent-color);
  text-decoration: none;
}

.preview-content :deep(a:hover) {
  text-decoration: underline;
}

/* 复利工程标准：双向链接样式 */
.preview-content :deep(.wiki-link) {
  color: #8b5cf6;
  background: rgba(139, 92, 246, 0.1);
  padding: 2px 6px;
  border-radius: 4px;
  border-bottom: 2px solid #8b5cf6;
  font-weight: 500;
  transition: all 0.2s ease;
}

.preview-content :deep(.wiki-link:hover) {
  background: rgba(139, 92, 246, 0.2);
  color: #a78bfa;
  text-decoration: none;
  box-shadow: 0 0 10px rgba(139, 92, 246, 0.3);
}

.preview-content :deep(ul),
.preview-content :deep(ol) {
  padding-left: 1.5rem;
  margin-bottom: 1rem;
}

.preview-content :deep(li) {
  margin-bottom: 0.5rem;
  color: var(--text-secondary);
  line-height: 1.6;
}

.preview-content :deep(code) {
  font-family: 'JetBrains Mono', 'Fira Code', monospace;
  background: var(--bg-tertiary);
  padding: 0.2rem 0.4rem;
  border-radius: 4px;
  font-size: 0.9em;
  color: #ff79c6;
}

.preview-content :deep(pre) {
  background: var(--bg-primary);
  padding: 1rem;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  margin: 1.5rem 0;
  overflow-x: auto;
}

.preview-content :deep(pre code) {
  background: none;
  padding: 0;
  color: inherit;
  font-size: 0.875rem;
  line-height: 1.6;
}

.preview-content :deep(blockquote) {
  border-left: 3px solid var(--accent-color);
  padding-left: 1rem;
  margin: 1rem 0;
  color: var(--text-muted);
}

.preview-content :deep(img) {
  max-width: 100%;
  border-radius: 8px;
}

.preview-content :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 1rem 0;
}

.preview-content :deep(th),
.preview-content :deep(td) {
  border: 1px solid var(--border-color);
  padding: 0.5rem;
  text-align: left;
}

.preview-content :deep(th) {
  background-color: var(--bg-tertiary);
  font-weight: 600;
}

.preview-footer {
  padding: 12px 16px;
  background-color: var(--bg-primary);
  border-top: 1px solid var(--border-color);
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 10px;
  color: var(--text-muted);
  font-family: monospace;
}

.file-meta {
  display: flex;
  gap: 16px;
}

.status-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: var(--success-color);
  box-shadow: 0 0 5px var(--success-color);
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
</style>
