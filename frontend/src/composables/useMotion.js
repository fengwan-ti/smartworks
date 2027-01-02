import { computed, ref, watchEffect } from 'vue'

const media = window.matchMedia('(prefers-reduced-motion: reduce)')
function preference(key, fallback) {
  try { return localStorage.getItem(key) ?? fallback } catch { return fallback }
}

function save(key, value) {
  try { localStorage.setItem(key, value) } catch { /* 隐私模式下本次会话依然生效 */ }
}

export const systemReduced = ref(media.matches)
const followSystem = e => { systemReduced.value = e.matches }
media.addEventListener('change', followSystem)

const motionEnabled = ref(preference('sw-motion', 'full') !== 'reduced')
export const reducedMotion = computed(() => systemReduced.value || !motionEnabled.value)

/**
 * 主题列表。两套旧主题（机械深色 / 经典浅色）保留，
 * 新增三套：科技深色（tech）、白金黑金（platinum）、可爱（cute）。
 * 每套主题的 CSS 变量写在 assets/styles/themes.css 里，这里只存名字。
 */
export const THEMES = [
  { key: 'forge', label: '机械深色', hint: '铁灰 + 铜色，工坊质感' },
  { key: 'tech', label: '科技深色', hint: '深蓝 + 青色，数据大屏感' },
  { key: 'classic', label: '经典浅色', hint: '白底 + 藏蓝，朴素百搭' },
  { key: 'platinum', label: '白金黑金', hint: '象牙白 + 金色，商务质感' },
  { key: 'cute', label: '可爱', hint: '粉嫩 + 圆角，轻松一点' },
]
const VALID = THEMES.map(t => t.key)
const stored = preference('sw-theme', 'forge')
export const theme = ref(VALID.includes(stored) ? stored : 'forge')

/** 暗色主题集合：图表/组件里判「要不要用暗色配色」都看这个 */
const DARK_THEMES = ['forge', 'tech']
export const isDark = computed(() => DARK_THEMES.includes(theme.value))
/** 兼容旧引用：原组件里 forgeTheme 当「暗色」用，这里继续给暗色判断 */
export const forgeTheme = isDark
export const themeLabel = computed(
  () => (THEMES.find(t => t.key === theme.value) || THEMES[0]).label
)

export function setMotion(enabled) {
  motionEnabled.value = enabled
  save('sw-motion', enabled ? 'full' : 'reduced')
}

export function setTheme(key) {
  if (VALID.includes(key)) {
    theme.value = key
    save('sw-theme', key)
  }
}

/** 保留旧函数：在机械深色与经典浅色之间切换（旧按钮/测试可能还调它） */
export function toggleTheme() {
  theme.value = theme.value === 'forge' ? 'classic' : 'forge'
  save('sw-theme', theme.value)
}

const stop = watchEffect(() => {
  const root = document.documentElement
  root.dataset.motion = reducedMotion.value ? 'reduced' : 'full'
  root.dataset.theme = theme.value
  root.classList.toggle('dark', isDark.value)
}, { flush: 'sync' })

if (import.meta.hot) {
  import.meta.hot.dispose(() => {
    media.removeEventListener('change', followSystem)
    stop()
  })
}
