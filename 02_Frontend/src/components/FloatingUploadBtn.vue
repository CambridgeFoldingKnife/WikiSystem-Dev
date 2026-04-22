<template>
  <div class="floating-upload-btn" @click="$emit('click')">
    <div class="btn-inner">
      <span class="plus-icon">+</span>
    </div>
    <div class="tooltip">上传 / 新建笔记</div>
  </div>
</template>

<script setup>
defineEmits(['click'])
</script>

<style scoped>
.floating-upload-btn {
  position: fixed;
  bottom: 100px;
  right: 32px;
  z-index: 999;
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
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
}

.btn-inner:hover {
  transform: scale(1.1);
  box-shadow: 0 6px 30px rgba(122, 162, 247, 0.6);
}

.plus-icon {
  font-size: 28px;
  font-weight: 300;
  color: #fff;
  line-height: 1;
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
</style>
