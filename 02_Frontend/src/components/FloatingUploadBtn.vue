<template>
  <div
    ref="btnRef"
    class="floating-upload-btn"
    :style="positionStyle"
    @mousedown="startDrag"
    @touchstart="startDrag"
  >
    <div class="btn-inner" @click="handleClick">
      <span class="plus-icon">+</span>
    </div>
    <div class="tooltip" v-show="!isDragging">上传 / 新建笔记</div>
    <div class="drag-hint" v-show="isDragging">释放以固定位置</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'

const emit = defineEmits(['click'])

const btnRef = ref(null)
const isDragging = ref(false)
const position = ref({ x: 0, y: 0 })
const dragOffset = ref({ x: 0, y: 0 })

// 从 localStorage 加载保存的位置
onMounted(() => {
  const saved = localStorage.getItem('floatingBtnPosition')
  if (saved) {
    position.value = JSON.parse(saved)
  } else {
    // 默认位置：右下角
    position.value = { x: window.innerWidth - 88, y: window.innerHeight - 156 }
  }
})

const positionStyle = computed(() => {
  return {
    left: `${position.value.x}px`,
    top: `${position.value.y}px`,
    cursor: isDragging.value ? 'grabbing' : 'grab'
  }
})

const startDrag = (e) => {
  // 只响应左键或触摸
  if (e.type === 'mousedown' && e.button !== 0) return

  dragStartTime = Date.now()
  isDragging.value = true

  const clientX = e.type.includes('touch') ? e.touches[0].clientX : e.clientX
  const clientY = e.type.includes('touch') ? e.touches[0].clientY : e.clientY

  dragOffset.value = {
    x: clientX - position.value.x,
    y: clientY - position.value.y
  }

  document.addEventListener('mousemove', onDrag)
  document.addEventListener('mouseup', stopDrag)
  document.addEventListener('touchmove', onDrag)
  document.addEventListener('touchend', stopDrag)
}

const onDrag = (e) => {
  if (!isDragging.value) return

  e.preventDefault()

  const clientX = e.type.includes('touch') ? e.touches[0].clientX : e.clientX
  const clientY = e.type.includes('touch') ? e.touches[0].clientY : e.clientY

  let newX = clientX - dragOffset.value.x
  let newY = clientY - dragOffset.value.y

  // 限制在视窗内
  const btnWidth = 56
  const btnHeight = 56
  newX = Math.max(0, Math.min(newX, window.innerWidth - btnWidth))
  newY = Math.max(0, Math.min(newY, window.innerHeight - btnHeight))

  position.value = { x: newX, y: newY }
}

const stopDrag = () => {
  isDragging.value = false

  // 保存位置到 localStorage
  localStorage.setItem('floatingBtnPosition', JSON.stringify(position.value))

  document.removeEventListener('mousemove', onDrag)
  document.removeEventListener('mouseup', stopDrag)
  document.removeEventListener('touchmove', onDrag)
  document.removeEventListener('touchend', stopDrag)
}

// 处理点击事件（区分点击和拖拽）
let dragStartTime = 0
const handleClick = (e) => {
  // 如果拖拽时间超过 200ms，视为拖拽而非点击
  const dragDuration = Date.now() - dragStartTime
  if (dragDuration < 200) {
    emit('click')
  }
}

// 监听窗口大小变化，确保按钮不超出视窗
const handleResize = () => {
  const btnWidth = 56
  const btnHeight = 56
  position.value.x = Math.min(position.value.x, window.innerWidth - btnWidth)
  position.value.y = Math.min(position.value.y, window.innerHeight - btnHeight)
}

onMounted(() => {
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  document.removeEventListener('mousemove', onDrag)
  document.removeEventListener('mouseup', stopDrag)
  document.removeEventListener('touchmove', onDrag)
  document.removeEventListener('touchend', stopDrag)
})
</script>

<style scoped>
.floating-upload-btn {
  position: fixed;
  z-index: 999;
  display: flex;
  align-items: center;
  gap: 12px;
  user-select: none;
  touch-action: none;
}

.btn-inner {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--accent-color), #6366f1);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 20px rgba(122, 162, 247, 0.4);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  cursor: pointer;
}

.btn-inner:hover {
  transform: scale(1.1);
  box-shadow: 0 6px 30px rgba(122, 162, 247, 0.6);
}

.btn-inner:active {
  transform: scale(0.95);
}

.plus-icon {
  font-size: 28px;
  font-weight: 300;
  color: #fff;
  line-height: 1;
  pointer-events: none;
}

.tooltip {
  background-color: var(--bg-tertiary);
  border: 1px solid var(--border-color);
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 11px;
  color: var(--text-secondary);
  white-space: nowrap;
  opacity: 0;
  transform: translateX(10px);
  transition: all 0.3s ease;
  pointer-events: none;
}

.floating-upload-btn:hover .tooltip {
  opacity: 1;
  transform: translateX(0);
}

.drag-hint {
  background-color: var(--bg-primary);
  border: 1px solid var(--accent-color);
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 11px;
  color: var(--accent-color);
  white-space: nowrap;
  pointer-events: none;
  animation: pulse-hint 1s ease-in-out infinite;
}

@keyframes pulse-hint {
  0%, 100% {
    opacity: 0.7;
  }
  50% {
    opacity: 1;
  }
}
</style>
