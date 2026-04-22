// 主题管理工具
const THEME_KEY = 'wikisystem-theme'

// 可用主题列表
export const THEMES = ['dark', 'light', 'cyberpunk']

// 主题配置信息
export const THEME_CONFIG = {
  dark: {
    name: '深色',
    icon: '🌙',
    next: 'light'
  },
  light: {
    name: '浅色',
    icon: '☀️',
    next: 'cyberpunk'
  },
  cyberpunk: {
    name: '赛博朋克',
    icon: '⚡',
    next: 'dark'
  }
}

export const ThemeManager = {
  // 获取当前主题
  getTheme() {
    const saved = localStorage.getItem(THEME_KEY)
    // 验证保存的主题是否有效
    if (saved && THEMES.includes(saved)) {
      return saved
    }
    return 'dark'
  },

  // 设置主题
  setTheme(theme) {
    const html = document.documentElement
    // 移除所有主题属性
    html.removeAttribute('data-theme')

    // 应用新主题（dark是默认值，不需要data-theme属性）
    if (theme === 'light') {
      html.setAttribute('data-theme', 'light')
    } else if (theme === 'cyberpunk') {
      html.setAttribute('data-theme', 'cyberpunk')
    }

    localStorage.setItem(THEME_KEY, theme)
  },

  // 获取下一个主题
  getNextTheme() {
    const current = this.getTheme()
    return THEME_CONFIG[current].next
  },

  // 切换到下一个主题（支持三种主题循环）
  toggleTheme() {
    const next = this.getNextTheme()
    this.setTheme(next)
    return next
  },

  // 直接切换到指定主题
  switchTo(theme) {
    if (THEMES.includes(theme)) {
      this.setTheme(theme)
      return theme
    }
    console.warn(`Invalid theme: ${theme}. Available themes: ${THEMES.join(', ')}`)
    return this.getTheme()
  },

  // 获取当前主题配置
  getCurrentConfig() {
    return THEME_CONFIG[this.getTheme()]
  },

  // 初始化主题
  init() {
    const saved = this.getTheme()
    this.setTheme(saved)
  }
}

export default ThemeManager
