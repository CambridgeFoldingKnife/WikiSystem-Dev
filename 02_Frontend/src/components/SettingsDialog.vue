<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="visible" class="settings-overlay" @click.self="close">
        <div class="settings-dialog">
          <div class="settings-header">
            <h3>
              <span class="header-icon">⚙️</span>
              API 设置
            </h3>
            <button class="close-btn" @click="close" title="关闭">×</button>
          </div>

          <div class="settings-body">
            <div class="form-group">
              <label>API Base URL</label>
              <input
                v-model="form.api_base_url"
                type="text"
                class="form-input"
                placeholder="https://api.moonshot.cn/v1/chat/completions"
                @input="markDirty"
              />
              <span class="form-hint">兼容 OpenAI 格式的 API 地址</span>
            </div>

            <div class="form-group">
              <label>API Key</label>
              <div class="input-with-toggle">
                <input
                  v-model="form.api_key"
                  :type="showKey ? 'text' : 'password'"
                  class="form-input"
                  placeholder="sk-xxxxxxxxxxxxxxxx"
                  @input="markDirty"
                />
                <button
                  class="toggle-btn"
                  @click="showKey = !showKey"
                  :title="showKey ? '隐藏' : '显示'"
                >
                  {{ showKey ? '🙈' : '👁️' }}
                </button>
              </div>
            </div>

            <div class="form-group">
              <label>模型名称</label>
              <input
                v-model="form.model_name"
                type="text"
                class="form-input"
                placeholder="moonshot-v1-32k"
                @input="markDirty"
              />
              <span class="form-hint">输入你的模型名称，如 moonshot-v1-32k、gpt-4o 等</span>
            </div>

            <div v-if="configError" class="error-message">
              {{ configError }}
            </div>

            <div v-if="successMessage" class="success-message">
              {{ successMessage }}
            </div>
          </div>

          <div class="settings-footer">
            <button class="btn btn-secondary" @click="loadCurrentConfig">重置</button>
            <button
              class="btn btn-secondary"
              @click="testConnection"
              :disabled="validating"
            >
              {{ validating ? '验证中...' : '验证连接' }}
            </button>
            <button
              class="btn btn-primary"
              @click="saveConfig"
              :disabled="saving"
            >
              {{ saving ? '保存中...' : '保存配置' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { updateApiConfig, validateApiConfig } from '../api.js'

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['close', 'saved'])

const form = ref({
  api_base_url: '',
  api_key: '',
  model_name: ''
})

const originalForm = ref({
  api_base_url: '',
  api_key: '',
  model_name: ''
})

const showKey = ref(false)
const saving = ref(false)
const validating = ref(false)
const configError = ref('')
const successMessage = ref('')

function markDirty() {
  configError.value = ''
  successMessage.value = ''
}

function loadCurrentConfig() {
  const saved = localStorage.getItem('apiConfig')
  if (saved) {
    try {
      const config = JSON.parse(saved)
      form.value = {
        api_base_url: config.api_base_url || '',
        api_key: config.api_key || '',
        model_name: config.model_name || ''
      }
    } catch (e) {
      // ignore
    }
  }
  configError.value = ''
  successMessage.value = ''
}

function close() {
  loadCurrentConfig()
  emit('close')
}

async function saveConfig() {
  if (!form.value.api_key || !form.value.api_base_url || !form.value.model_name) {
    configError.value = '请填写所有配置项'
    return
  }

  saving.value = true
  configError.value = ''
  successMessage.value = ''

  try {
    const res = await updateApiConfig(form.value.api_key, form.value.api_base_url, form.value.model_name)

    if (res.data.code === 0) {
      // 保存到 localStorage
      const config = {
        api_base_url: form.value.api_base_url,
        api_key: form.value.api_key,
        model_name: form.value.model_name
      }
      localStorage.setItem('apiConfig', JSON.stringify(config))
      originalForm.value = { ...form.value }
      successMessage.value = '配置已保存'
      emit('saved', config)
    } else {
      configError.value = res.data.msg || '保存失败'
    }
  } catch (err) {
    configError.value = `保存失败: ${err.message}`
  } finally {
    saving.value = false
  }
}

async function testConnection() {
  if (!form.value.api_key || !form.value.api_base_url || !form.value.model_name) {
    configError.value = '请填写所有配置项后再验证'
    return
  }

  validating.value = true
  configError.value = ''
  successMessage.value = ''

  try {
    const res = await validateApiConfig(form.value.api_key, form.value.api_base_url, form.value.model_name)

    if (res.data.code === 0) {
      successMessage.value = 'API 连接验证成功!'
    } else {
      configError.value = res.data.msg || '验证失败'
    }
  } catch (err) {
    configError.value = `验证失败: ${err.message}`
  } finally {
    validating.value = false
  }
}

watch(() => props.visible, (newVal) => {
  if (newVal) {
    loadCurrentConfig()
    // 如果有已保存的配置，同步到原始状态
    const saved = localStorage.getItem('apiConfig')
    if (saved) {
      try {
        originalForm.value = JSON.parse(saved)
      } catch (e) {
        // ignore
      }
    }
  }
})

onMounted(() => {
  loadCurrentConfig()
})
</script>

<style scoped>
.settings-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
  backdrop-filter: blur(4px);
}

.settings-dialog {
  width: 520px;
  max-width: 90vw;
  max-height: 90vh;
  background: var(--bg-secondary, #1a1a2e);
  border: 1px solid var(--border-color, #333);
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
}

.settings-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid var(--border-color, #333);
  flex-shrink: 0;
}

.settings-header h3 {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary, #e0e0e0);
}

.header-icon {
  font-size: 18px;
}

.close-btn {
  background: none;
  border: none;
  color: var(--text-muted, #888);
  font-size: 22px;
  cursor: pointer;
  padding: 2px 8px;
  border-radius: 6px;
  transition: all 0.2s;
  line-height: 1;
}

.close-btn:hover {
  color: var(--text-primary, #e0e0e0);
  background: var(--bg-tertiary, #2a2a3e);
}

.settings-body {
  padding: 20px;
  overflow-y: auto;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-group label {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary, #b0b0b0);
}

.form-input {
  width: 100%;
  padding: 10px 12px;
  background: var(--bg-tertiary, #0d0d1a);
  border: 1px solid var(--border-color, #333);
  border-radius: 8px;
  color: var(--text-primary, #e0e0e0);
  font-size: 13px;
  outline: none;
  transition: border-color 0.2s;
  box-sizing: border-box;
}

.form-input:focus {
  border-color: var(--accent-color, #4a9eff);
  box-shadow: 0 0 0 3px rgba(74, 158, 255, 0.15);
}

.form-input::placeholder {
  color: var(--text-muted, #666);
}

.form-hint {
  font-size: 11px;
  color: var(--text-muted, #666);
  margin-top: 2px;
}

.input-with-toggle {
  position: relative;
  display: flex;
  align-items: center;
}

.input-with-toggle .form-input {
  padding-right: 44px;
}

.toggle-btn {
  position: absolute;
  right: 8px;
  background: none;
  border: none;
  cursor: pointer;
  font-size: 16px;
  padding: 4px;
  border-radius: 4px;
  transition: background 0.2s;
  line-height: 1;
}

.toggle-btn:hover {
  background: var(--bg-secondary, #1a1a2e);
}

.error-message {
  padding: 10px 14px;
  background: rgba(255, 71, 87, 0.1);
  border: 1px solid rgba(255, 71, 87, 0.3);
  border-radius: 8px;
  color: #ff6b7a;
  font-size: 13px;
}

.success-message {
  padding: 10px 14px;
  background: rgba(46, 213, 115, 0.1);
  border: 1px solid rgba(46, 213, 115, 0.3);
  border-radius: 8px;
  color: #2ed573;
  font-size: 13px;
}

.settings-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  padding: 14px 20px;
  border-top: 1px solid var(--border-color, #333);
  flex-shrink: 0;
}

.btn {
  padding: 8px 18px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid transparent;
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-secondary {
  background: var(--bg-tertiary, #0d0d1a);
  border-color: var(--border-color, #333);
  color: var(--text-secondary, #b0b0b0);
}

.btn-secondary:hover:not(:disabled) {
  border-color: var(--accent-color, #4a9eff);
  color: var(--accent-color, #4a9eff);
}

.btn-primary {
  background: var(--accent-color, #4a9eff);
  color: #fff;
}

.btn-primary:hover:not(:disabled) {
  opacity: 0.9;
}

/* Transition */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-active .settings-dialog,
.modal-leave-active .settings-dialog {
  transition: transform 0.2s ease, opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-from .settings-dialog,
.modal-leave-to .settings-dialog {
  opacity: 0;
  transform: scale(0.95);
}
</style>
