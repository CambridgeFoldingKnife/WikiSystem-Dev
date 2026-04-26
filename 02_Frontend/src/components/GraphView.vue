<template>
  <div class="graph-container">
    <div v-if="loading" class="graph-loading">
      <div class="loading-spinner"></div>
      <span class="loading-text">知识图谱加载中...</span>
    </div>

    <div v-else-if="isEmpty" class="graph-empty">
      <div class="empty-icon">🕸️</div>
      <p class="empty-text">暂无知识网络</p>
      <p class="empty-hint">上传文件以构建知识图谱</p>
    </div>

    <div v-show="!loading && !isEmpty" ref="graphDom" class="graph-dom">
      <svg ref="svgRef" class="graph-svg"></svg>
    </div>

    <div class="graph-controls">
      <div class="graph-info">
        <span class="info-item">{{ nodeCount }} nodes</span>
        <span class="info-item">{{ edgeCount }} links</span>
      </div>
      <div class="zoom-controls">
        <button @click="zoomIn" class="zoom-btn" title="放大">+</button>
        <button @click="resetZoom" class="zoom-btn" title="重置">⟲</button>
        <button @click="zoomOut" class="zoom-btn" title="缩小">−</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import * as d3 from 'd3'
import { getGraphData } from '../api.js'

const emit = defineEmits(['node-click'])

const graphDom = ref(null)
const svgRef = ref(null)
const loading = ref(true)
const isEmpty = ref(false)
const nodeCount = ref(0)
const edgeCount = ref(0)

// D3 相关变量
let svg = null
let g = null
let simulation = null
let nodes = []
let links = []
let transform = d3.zoomIdentity
let linkElements = null
let nodeElements = null
let labelElements = null
let zoom = null

// 画布拖拽相关变量
let isCanvasDragging = false
let dragStartPos = { x: 0, y: 0 }

// 边界约束变量（模块级，供 tick 和 resize 共享）
let boundMinX = 60, boundMaxX = 740, boundMinY = 60, boundMaxY = 540

// 从 CSS 变量获取主题色
const getThemeColors = () => {
  const root = getComputedStyle(document.documentElement)
  const isLight = document.documentElement.getAttribute('data-theme') === 'light'
  const isCyberpunk = document.documentElement.getAttribute('data-theme') === 'cyberpunk'

  return {
    background: root.getPropertyValue('--graph-bg').trim() || '#1e1e1e',
    nodeDefault: root.getPropertyValue('--graph-node').trim() || '#5a5a5a',
    nodeHover: root.getPropertyValue('--graph-node-hover').trim() || '#a0a0a0',
    nodeActive: root.getPropertyValue('--graph-node-active').trim() || '#e0e0e0',
    linkDefault: root.getPropertyValue('--graph-link').trim() || 'rgba(120, 120, 120, 0.25)',
    linkHover: root.getPropertyValue('--graph-link-hover').trim() || 'rgba(180, 180, 180, 0.6)',
    labelDefault: root.getPropertyValue('--graph-label').trim() || '#888888',
    labelHover: root.getPropertyValue('--graph-label-hover').trim() || '#ffffff',
    dimmed: isLight ? 'rgba(200, 200, 200, 0.2)' : 'rgba(100, 100, 100, 0.15)',
    isCyberpunk
  }
}

// 赛博朋克多彩节点色系 - 深空悬浮风格（降低亮度30-40%）
const CYBERPUNK_COLORS = [
  'rgba(0, 160, 140, 0.6)',   // 青绿 (原rgb(0,255,200) -> rgb(0,160,140), 60%透明度)
  'rgba(0, 130, 170, 0.6)',   // 青色 (原rgb(0,212,255) -> rgb(0,130,170))
  'rgba(130, 50, 150, 0.6)',  // 紫色 (原rgb(184,41,221) -> rgb(130,50,150))
  'rgba(180, 110, 40, 0.6)',  // 橙色 (原rgb(255,149,0) -> rgb(180,110,40))
  'rgba(180, 50, 80, 0.6)',   // 粉红 (原rgb(255,51,102) -> rgb(180,50,80))
  'rgba(180, 150, 40, 0.6)',  // 黄色 (原rgb(255,221,0) -> rgb(180,150,40))
  'rgba(0, 160, 110, 0.6)',   // 绿色 (原rgb(0,255,159) -> rgb(0,160,110))
  'rgba(180, 80, 80, 0.6)'    // 红色 (原rgb(255,107,107) -> rgb(180,80,80))
]

// 赛博朋克高亮颜色（悬停时使用，85%透明度）
const CYBERPUNK_HIGHLIGHT_COLORS = [
  'rgba(0, 200, 175, 0.85)',   // 青绿高亮
  'rgba(0, 165, 215, 0.85)',   // 青色高亮
  'rgba(165, 65, 190, 0.85)',  // 紫色高亮
  'rgba(225, 140, 50, 0.85)',  // 橙色高亮
  'rgba(225, 65, 100, 0.85)',  // 粉红高亮
  'rgba(225, 185, 50, 0.85)',  // 黄色高亮
  'rgba(0, 200, 140, 0.85)',   // 绿色高亮
  'rgba(225, 100, 100, 0.85)'  // 红色高亮
]

// 根据节点ID分配颜色索引
const getNodeColorIndex = (nodeId) => {
  let hash = 0
  for (let i = 0; i < nodeId.length; i++) {
    hash = nodeId.charCodeAt(i) + ((hash << 5) - hash)
  }
  return Math.abs(hash) % CYBERPUNK_COLORS.length
}

// 获取节点颜色
const getNodeColor = (nodeId, isCyberpunk, highlight = false) => {
  if (!isCyberpunk) return null
  const index = getNodeColorIndex(nodeId)
  return highlight ? CYBERPUNK_HIGHLIGHT_COLORS[index] : CYBERPUNK_COLORS[index]
}

// 计算节点大小（基于连接数）
const getNodeSize = (node) => {
  const linkCount = links.filter(l => l.source.id === node.id || l.target.id === node.id).length
  // 基础大小 4-8，根据连接数增加
  return Math.min(4 + linkCount * 0.8, 10)
}

// ResizeObserver 实例
let resizeObserver = null

// 初始化图谱
const initGraph = (data) => {
  if (!svgRef.value || !graphDom.value) return

  // 清空之前的图谱
  d3.select(svgRef.value).selectAll('*').remove()

  // 获取当前主题色
  const colors = getThemeColors()

  // 获取容器实际尺寸（使用 clientWidth/clientHeight 更准确）
  const width = graphDom.value.clientWidth || graphDom.value.offsetWidth || 800
  const height = graphDom.value.clientHeight || graphDom.value.offsetHeight || 600
  
  // 如果高度为 0，使用视口高度作为后备
  const finalHeight = height > 100 ? height : window.innerHeight - 100

  // 创建 SVG - 背景透明，由 CSS 控制容器背景
  svg = d3.select(svgRef.value)
    .attr('width', width)
    .attr('height', finalHeight)
    .attr('viewBox', [0, 0, width, finalHeight])
    .style('cursor', 'default')
    .style('background-color', 'transparent')

  // 创建主容器（用于缩放）
  g = svg.append('g')

  // 准备数据
  nodes = data.nodes.map(d => ({ ...d }))
  links = data.edges.map(d => ({ ...d }))

  // 为节点添加连接数
  nodes.forEach(node => {
    node.linkCount = links.filter(l => 
      (typeof l.source === 'string' ? l.source : l.source.id) === node.id ||
      (typeof l.target === 'string' ? l.target : l.target.id) === node.id
    ).length
  })

  nodeCount.value = nodes.length
  edgeCount.value = links.length

  // 更新模块级边界约束
  const margin = 60
  boundMaxX = width - margin
  boundMaxY = finalHeight - margin
  boundMinX = margin
  boundMinY = margin

  // 创建力导向模拟 - 增强中心引力防止孤立节点飞出
  simulation = d3.forceSimulation(nodes)
    .force('link', d3.forceLink(links).id(d => d.id).distance(140).strength(0.9))
    .force('charge', d3.forceManyBody().strength(d => {
      // 孤立节点使用较弱的排斥力，已连接节点使用正常排斥力
      if (d.linkCount === 0) return -80
      return -180 - d.linkCount * 25
    }))
    .force('center', d3.forceCenter(width / 2, finalHeight / 2).strength(0.12))
    .force('collision', d3.forceCollide().radius(d => getNodeSize(d) + 15).strength(0.9))
    .force('x', d3.forceX(width / 2).strength(d => {
      // 孤立节点使用更强的X轴引力，将其拉回中心
      return d.linkCount === 0 ? 0.15 : 0.05
    }))
    .force('y', d3.forceY(finalHeight / 2).strength(d => {
      // 孤立节点使用更强的Y轴引力，将其拉回中心
      return d.linkCount === 0 ? 0.15 : 0.05
    }))
    .alpha(1)
    .alphaDecay(0.015)
    .velocityDecay(0.4)

  // 绘制连线 - 深空悬浮风格
  linkElements = g.append('g')
    .attr('class', 'links')
    .selectAll('line')
    .data(links)
    .join('line')
    .attr('stroke', colors.isCyberpunk ? 'rgba(255, 255, 255, 0.12)' : '#666666')
    .attr('stroke-width', colors.isCyberpunk ? 1 : 0.5)  // 赛博朋克1px确保可见，其他细如发丝
    .attr('stroke-opacity', colors.isCyberpunk ? 0.15 : 0.4)

  // 为赛博朋克主题分配节点颜色索引
  if (colors.isCyberpunk) {
    nodes.forEach(node => {
      node.colorIndex = getNodeColorIndex(node.id)
      node.cyberColor = CYBERPUNK_COLORS[node.colorIndex]
      // 提取RGB用于边框颜色
      const rgb = d3.rgb(CYBERPUNK_COLORS[node.colorIndex])
      node.borderColor = `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.3)`
      // 标签颜色（亮度60-70%）
      node.labelColor = `rgba(${Math.min(255, rgb.r * 1.15)}, ${Math.min(255, rgb.g * 1.15)}, ${Math.min(255, rgb.b * 1.15)}, 0.7)`
    })
  }

  // 绘制节点 - 深空悬浮风格：半透明彩色玻璃珠
  nodeElements = g.append('g')
    .attr('class', 'nodes')
    .selectAll('circle')
    .data(nodes)
    .join('circle')
    .attr('r', d => getNodeSize(d))
    .attr('fill', d => colors.isCyberpunk ? (d.cyberColor || colors.nodeDefault) : colors.nodeDefault)
    .attr('stroke', d => colors.isCyberpunk ? (d.borderColor || 'none') : 'none')
    .attr('stroke-width', d => colors.isCyberpunk ? 1 : 0)
    .style('cursor', 'pointer')
    // 发光半径缩小50%，不透明度15-20%
    .style('filter', d => colors.isCyberpunk && d.cyberColor ? `drop-shadow(0 0 4px ${d3.rgb(d.cyberColor).copy({opacity: 0.18})})` : null)
    .call(d3.drag()
      .on('start', dragstarted)
      .on('drag', dragged)
      .on('end', dragended))

  // 绘制标签（节点名称）- 深空悬浮风格：安静注释
  labelElements = g.append('g')
    .attr('class', 'labels')
    .selectAll('text')
    .data(nodes)
    .join('text')
    .text(d => d.label || d.name || d.id)
    .attr('font-size', d => Math.max(10, 12 - d.linkCount * 0.2) + 'px')
    .attr('font-family', '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif')
    // 标签颜色亮度60-70%，无发光
    .attr('fill', d => colors.isCyberpunk && d.labelColor ? d.labelColor : colors.labelDefault)
    .attr('pointer-events', 'none')
    .attr('dx', d => getNodeSize(d) + 8)
    .attr('dy', 4)
    // 移除text-shadow发光效果
    .style('text-shadow', 'none')

  // 节点点击事件
  nodeElements.on('click', (event, d) => {
    event.stopPropagation()
    emit('node-click', {
      id: d.id,
      label: d.label || d.name || d.id
    })
  })

  // 节点悬停高亮
  nodeElements
    .on('mouseenter', (event, d) => highlightNode(d))
    .on('mouseleave', resetHighlight)

  // 模拟更新位置 - 添加边界约束防止节点飞出画布
  simulation.on('tick', () => {
    // 约束节点位置在画布边界内（使用模块级变量）
    nodes.forEach(d => {
      const nodeRadius = getNodeSize(d) + 20 // 加上标签空间
      d.x = Math.max(boundMinX + nodeRadius, Math.min(boundMaxX - nodeRadius, d.x))
      d.y = Math.max(boundMinY + nodeRadius, Math.min(boundMaxY - nodeRadius, d.y))
    })

    linkElements
      .attr('x1', d => d.source.x)
      .attr('y1', d => d.source.y)
      .attr('x2', d => d.target.x)
      .attr('y2', d => d.target.y)

    nodeElements
      .attr('cx', d => d.x)
      .attr('cy', d => d.y)

    labelElements
      .attr('x', d => d.x)
      .attr('y', d => d.y)
  })

  // 初始动画：从中心弹开
  nodes.forEach(node => {
    node.x = width / 2 + (Math.random() - 0.5) * 50
    node.y = finalHeight / 2 + (Math.random() - 0.5) * 50
  })
  simulation.alpha(1).restart()

  // 添加缩放行为 - 滚轮缩放，长按左键拖拽画布
  zoom = d3.zoom()
    .scaleExtent([0.1, 4])
    .filter(event => {
      // 禁用所有鼠标拖拽，只允许滚轮缩放
      // 画布拖拽通过自定义长按逻辑实现
      if (event.type === 'mousedown' || event.type === 'mousemove' || event.type === 'mouseup') {
        return false // 禁用 D3 默认的拖拽
      }
      return true // 允许滚轮等其他事件
    })
    .on('zoom', (event) => {
      transform = event.transform
      g.attr('transform', transform)
    })

  // 应用到 SVG
  svg.call(zoom)
    .call(zoom.transform, d3.zoomIdentity)
  
  // 实现立即拖拽画布功能（按下即拖拽）
  let startTransform = null
  
  svg.on('mousedown', function(event) {
    // 只响应左键 (button === 0)
    if (event.button !== 0) return
    
    // 如果点击的是节点，不触发画布拖拽，保持默认光标
    if (event.target.tagName === 'circle') return
    
    // 立即进入拖拽模式
    isCanvasDragging = true
    dragStartPos = { x: event.clientX, y: event.clientY }
    startTransform = transform
    
    // 按下时改变光标为 grabbing（小手）
    d3.select(this).style('cursor', 'grabbing')
  })
  
  svg.on('mousemove', function(event) {
    // 如果在拖拽画布中
    if (isCanvasDragging && startTransform) {
      event.preventDefault()
      const dx = event.clientX - dragStartPos.x
      const dy = event.clientY - dragStartPos.y
      
      // 应用平移
      const newTransform = d3.zoomIdentity
        .translate(startTransform.x + dx, startTransform.y + dy)
        .scale(startTransform.k)
      
      // 更新变换
      svg.call(zoom.transform, newTransform)
    }
  })
  
  svg.on('mouseup', function() {
    // 重置状态
    isCanvasDragging = false
    startTransform = null
    
    // 释放后恢复默认光标
    d3.select(this).style('cursor', 'default')
  })
  
  svg.on('mouseleave', function() {
    // 鼠标离开画布时清理状态
    isCanvasDragging = false
    startTransform = null
    d3.select(this).style('cursor', 'default')
  })
}

// 拖拽函数
const dragstarted = (event, d) => {
  if (!event.active) simulation.alphaTarget(0.3).restart()
  d.fx = d.x
  d.fy = d.y
}

const dragged = (event, d) => {
  d.fx = event.x
  d.fy = event.y
}

const dragended = (event, d) => {
  if (!event.active) simulation.alphaTarget(0)
  // 释放固定位置，让力导向接管
  d.fx = null
  d.fy = null
  // 增加能量产生回弹效果
  simulation.alpha(0.5).restart()
}

// 获取当前主题类型
const getCurrentTheme = () => {
  return document.documentElement.getAttribute('data-theme') || 'dark'
}

// 高亮节点及其连接 - 深空悬浮聚光灯效果
const highlightNode = (node) => {
  const colors = getThemeColors()
  const currentTheme = getCurrentTheme()
  const isCyberpunk = currentTheme === 'cyberpunk'

  // 获取相邻节点
  const linkedNodeIds = new Set()
  linkedNodeIds.add(node.id)

  links.forEach(link => {
    const sourceId = typeof link.source === 'string' ? link.source : link.source.id
    const targetId = typeof link.target === 'string' ? link.target : link.target.id
    if (sourceId === node.id) linkedNodeIds.add(targetId)
    if (targetId === node.id) linkedNodeIds.add(sourceId)
  })

  // 获取高亮颜色
  const getHighlightColor = (d) => {
    if (isCyberpunk && d.colorIndex !== undefined) {
      return CYBERPUNK_HIGHLIGHT_COLORS[d.colorIndex]
    }
    return '#8b5cf6'
  }

  // 节点样式 - 深空悬浮聚光灯效果
  nodeElements
    .attr('fill', d => {
      if (d.id === node.id) {
        // 悬停节点：不透明度提升至85%
        return isCyberpunk ? getHighlightColor(d) : '#8b5cf6'
      }
      if (linkedNodeIds.has(d.id)) {
        // 关联节点：不透明度提升至75%
        if (isCyberpunk && d.colorIndex !== undefined) {
          const color = d3.rgb(CYBERPUNK_HIGHLIGHT_COLORS[d.colorIndex])
          return `rgba(${color.r}, ${color.g}, ${color.b}, 0.75)`
        }
        return colors.nodeHover
      }
      return colors.dimmed
    })
    .attr('r', d => {
      const baseSize = getNodeSize(d)
      if (d.id === node.id) return baseSize * 1.15
      if (linkedNodeIds.has(d.id)) return baseSize * 1.05
      return baseSize * 0.85
    })
    .attr('stroke', d => {
      if (d.id === node.id || linkedNodeIds.has(d.id)) {
        if (isCyberpunk && d.borderColor) {
          // 提取原色，不透明度提升至50%
          const rgb = d3.rgb(d.cyberColor)
          return `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.5)`
        }
        return isCyberpunk ? '#00ffc8' : '#8b5cf6'
      }
      return isCyberpunk && d.borderColor ? d.borderColor : 'none'
    })
    .attr('stroke-width', d => d.id === node.id ? 2 : 1)
    .style('filter', d => {
      if (isCyberpunk) {
        // 悬停节点：发光半径适度增大，不透明度提升
        if (d.id === node.id) {
          const color = d.cyberColor ? d3.rgb(d.cyberColor) : d3.rgb('#00ffc8')
          return `drop-shadow(0 0 8px rgba(${color.r}, ${color.g}, ${color.b}, 0.35))`
        }
        // 关联节点：保持适度发光
        if (linkedNodeIds.has(d.id) && d.cyberColor) {
          const color = d3.rgb(d.cyberColor)
          return `drop-shadow(0 0 6px rgba(${color.r}, ${color.g}, ${color.b}, 0.25))`
        }
      }
      return null
    })

  // 连线样式 - 深空悬浮：悬停时显现
  linkElements
    .attr('stroke', d => {
      const sourceId = typeof d.source === 'string' ? d.source : d.source.id
      const targetId = typeof d.target === 'string' ? d.target : d.target.id
      if (sourceId === node.id || targetId === node.id) {
        // 关联连线：使用节点颜色，增加亮度
        if (isCyberpunk && node.cyberColor) {
          const highlightColor = CYBERPUNK_HIGHLIGHT_COLORS[node.colorIndex]
          return highlightColor
        }
        return '#8b5cf6'
      }
      return isCyberpunk ? 'rgba(255, 255, 255, 0.08)' : 'rgba(100, 100, 100, 0.1)'
    })
    .attr('stroke-width', d => {
      const sourceId = typeof d.source === 'string' ? d.source : d.source.id
      const targetId = typeof d.target === 'string' ? d.target : d.target.id
      // 赛博朋克加粗并添加发光
      const baseWidth = isCyberpunk ? 1.2 : 0.5
      if (sourceId === node.id || targetId === node.id) {
        return isCyberpunk ? 2 : 1  // 悬停时赛博朋克连线加粗
      }
      return baseWidth
    })
    .attr('stroke-opacity', d => {
      const sourceId = typeof d.source === 'string' ? d.source : d.source.id
      const targetId = typeof d.target === 'string' ? d.target : d.target.id
      if (sourceId === node.id || targetId === node.id) {
        return isCyberpunk ? 0.6 : 0.9  // 赛博朋克悬停连线提高可见度
      }
      return isCyberpunk ? 0.15 : 0.1  // 赛博朋克基础连线提高可见度
    })
    // 为赛博朋克连线添加发光滤镜
    .style('filter', d => {
      if (!isCyberpunk) return null
      const sourceId = typeof d.source === 'string' ? d.source : d.source.id
      const targetId = typeof d.target === 'string' ? d.target : d.target.id
      if (sourceId === node.id || targetId === node.id) {
        // 关联连线发光
        const color = node.cyberColor ? d3.rgb(node.cyberColor) : d3.rgb('#00ffc8')
        return `drop-shadow(0 0 6px rgba(${color.r}, ${color.g}, ${color.b}, 0.5))`
      }
      return null
    })

  // 标签样式 - 深空悬浮：安静注释
  labelElements
    .attr('fill', d => {
      if (d.id === node.id) {
        // 悬停节点标签：高亮度白色
        return '#ffffff'
      }
      if (linkedNodeIds.has(d.id)) {
        // 关联节点标签：使用对应颜色，亮度提升
        if (isCyberpunk && d.labelColor) {
          const rgb = d3.rgb(CYBERPUNK_HIGHLIGHT_COLORS[d.colorIndex])
          return `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.9)`
        }
        return colors.labelHover === '#ffffff' ? '#dddddd' : '#555555'
      }
      // 非关联标签：更淡（50%透明度）
      if (isCyberpunk && d.labelColor) {
        const rgb = d3.rgb(d.labelColor)
        return `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.4)`
      }
      return colors.dimmed
    })
    .attr('font-size', d => {
      if (d.id === node.id) return '14px'
      if (linkedNodeIds.has(d.id)) return '11px'
      return Math.max(9, 11 - d.linkCount * 0.2) + 'px'
    })
    .attr('opacity', d => {
      if (d.id === node.id || linkedNodeIds.has(d.id)) return 1
      return isCyberpunk ? 0.35 : 0.3
    })
    // 移除所有text-shadow发光
    .style('text-shadow', 'none')
}

// 重置高亮 - 深空悬浮基础状态
const resetHighlight = () => {
  const colors = getThemeColors()

  nodeElements
    .attr('fill', d => colors.isCyberpunk && d.cyberColor ? d.cyberColor : colors.nodeDefault)
    .attr('r', d => getNodeSize(d))
    .attr('stroke', d => colors.isCyberpunk && d.borderColor ? d.borderColor : 'none')
    .attr('stroke-width', d => colors.isCyberpunk ? 1 : 0)
    // 基础发光：半径4px，不透明度15-20%
    .style('filter', d => colors.isCyberpunk && d.cyberColor ? `drop-shadow(0 0 4px ${d3.rgb(d.cyberColor).copy({opacity: 0.18})})` : null)

  linkElements
    // 连线：赛博朋克1px确保可见，其他细如发丝
    .attr('stroke', colors.isCyberpunk ? 'rgba(255, 255, 255, 0.12)' : '#666666')
    .attr('stroke-width', colors.isCyberpunk ? 1 : 0.5)
    .attr('stroke-opacity', colors.isCyberpunk ? 0.15 : 0.4)
    .style('filter', null)  // 移除发光

  labelElements
    // 标签：亮度60-70%，无发光
    .attr('fill', d => colors.isCyberpunk && d.labelColor ? d.labelColor : colors.labelDefault)
    .attr('font-size', d => Math.max(10, 12 - d.linkCount * 0.2) + 'px')
    .attr('opacity', 1)
    // 移除text-shadow
    .style('text-shadow', 'none')
}

// 缩放控制 - 修复版本
const zoomIn = () => {
  if (!svg || !zoom) return
  const newScale = transform.k * 1.3
  const newTransform = d3.zoomIdentity.scale(newScale).translate(transform.x / transform.k, transform.y / transform.k)
  svg.transition().duration(300).call(zoom.transform, newTransform)
}

const zoomOut = () => {
  if (!svg || !zoom) return
  const newScale = transform.k * 0.7
  const newTransform = d3.zoomIdentity.scale(newScale).translate(transform.x / transform.k, transform.y / transform.k)
  svg.transition().duration(300).call(zoom.transform, newTransform)
}

const resetZoom = () => {
  if (!svg || !zoom) return
  svg.transition().duration(300).call(zoom.transform, d3.zoomIdentity)
}

// 加载数据
const loadGraphData = async () => {
  loading.value = true
  isEmpty.value = false

  try {
    const res = await getGraphData()
    const graphData = res.data.data

    if (!graphData || !graphData.nodes || graphData.nodes.length === 0) {
      isEmpty.value = true
    } else {
      isEmpty.value = false
      setTimeout(() => initGraph(graphData), 50)
    }
  } catch (err) {
    console.error('Failed to load graph data:', err)
    isEmpty.value = true
  } finally {
    loading.value = false
  }
}

// 刷新图谱
const refreshGraph = () => {
  loadGraphData()
}

// 处理窗口大小变化
const handleResize = () => {
  if (!graphDom.value || !svgRef.value || !simulation) return
  
  const width = graphDom.value.clientWidth
  const height = graphDom.value.clientHeight
  
  // 更新模块级边界约束
  const margin = 60
  boundMaxX = width - margin
  boundMaxY = height - margin
  boundMinX = margin
  boundMinY = margin
  
  // 重置transform状态，防止布局变化后拖拽异常
  transform = d3.zoomIdentity
  svg.call(zoom.transform, transform)
  
  // 更新 SVG 尺寸
  d3.select(svgRef.value)
    .attr('width', width)
    .attr('height', height)
    .attr('viewBox', [0, 0, width, height])
  
  // 将节点位置重置到新的中心点，让力导向重新分布
  nodes.forEach(node => {
    node.x = width / 2 + (Math.random() - 0.5) * 100
    node.y = height / 2 + (Math.random() - 0.5) * 100
  })
  
  // 更新力导向模拟的中心点和碰撞检测
  simulation
    .force('center', d3.forceCenter(width / 2, height / 2).strength(0.12))
    .force('collision', d3.forceCollide().radius(d => getNodeSize(d) + 15).strength(0.9))
    .force('x', d3.forceX(width / 2).strength(d => d.linkCount === 0 ? 0.15 : 0.05))
    .force('y', d3.forceY(height / 2).strength(d => d.linkCount === 0 ? 0.15 : 0.05))
    .alpha(1)
    .alphaDecay(0.015)
    .restart()
}

// 主题变化监听
let themeObserver = null

onMounted(() => {
  loadGraphData()
  window.addEventListener('resize', handleResize)
  
  // 使用 ResizeObserver 监听容器尺寸变化（更可靠）
  if (graphDom.value && typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver((entries) => {
      for (const entry of entries) {
        if (entry.target === graphDom.value) {
          handleResize()
        }
      }
    })
    resizeObserver.observe(graphDom.value)
  }
  
  // 监听主题变化
  themeObserver = new MutationObserver((mutations) => {
    mutations.forEach((mutation) => {
      if (mutation.attributeName === 'data-theme') {
        // 主题变化时重新加载图谱以应用新颜色
        refreshGraph()
      }
    })
  })
  
  themeObserver.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme']
  })
})

onUnmounted(() => {
  if (simulation) simulation.stop()
  window.removeEventListener('resize', handleResize)
  
  // 清理 ResizeObserver
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  
  // 清理主题监听
  if (themeObserver) {
    themeObserver.disconnect()
    themeObserver = null
  }
})

defineExpose({
  refreshGraph
})
</script>

<style scoped>
.graph-container {
  width: 100%;
  height: 100%;
  min-height: 400px;
  position: relative;
  background-color: var(--graph-bg);
  overflow: hidden;
}

.graph-dom {
  width: 100%;
  height: 100%;
  min-height: 400px;
}

.graph-svg {
  width: 100%;
  height: 100%;
  display: block;
  cursor: default;
}

.graph-loading {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background-color: var(--graph-bg);
}

.loading-spinner {
  width: 32px;
  height: 32px;
  border: 2px solid var(--border-color);
  border-top-color: var(--accent-color);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.loading-text {
  margin-top: 12px;
  font-size: 13px;
  color: var(--text-muted);
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.graph-empty {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background-color: var(--graph-bg);
}

.empty-icon {
  font-size: 48px;
  opacity: 0.3;
  margin-bottom: 12px;
}

.empty-text {
  font-size: 16px;
  font-weight: 500;
  color: var(--text-secondary);
  margin-bottom: 6px;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.empty-hint {
  font-size: 13px;
  color: var(--text-muted);
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.graph-controls {
  position: absolute;
  bottom: 20px;
  right: 20px;
  z-index: 10;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
}

.graph-info {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  background: var(--bg-secondary);
  padding: 8px 12px;
  border-radius: 6px;
  backdrop-filter: blur(4px);
}

.info-item {
  font-size: 11px;
  color: var(--text-muted);
  font-family: 'SF Mono', Monaco, 'Cascadia Code', monospace;
}

.zoom-controls {
  display: flex;
  gap: 6px;
}

.zoom-btn {
  width: 32px;
  height: 32px;
  border: 1px solid var(--border-color);
  background: var(--bg-tertiary);
  color: var(--text-secondary);
  font-size: 16px;
  border-radius: 6px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s ease;
  backdrop-filter: blur(4px);
}

.zoom-btn:hover {
  background: var(--accent-bg);
  color: var(--accent-color);
  border-color: var(--accent-color);
}

.zoom-btn:active {
  transform: scale(0.95);
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
