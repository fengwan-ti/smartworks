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
export const forgeTheme = ref(preference('sw-theme', 'forge') !== 'classic')

export function setMotion(enabled) {
  motionEnabled.value = enabled
  save('sw-motion', enabled ? 'full' : 'reduced')
}
export function toggleTheme() {
  forgeTheme.value = !forgeTheme.value
  save('sw-theme', forgeTheme.value ? 'forge' : 'classic')
}

const stop = watchEffect(() => {
  const root = document.documentElement
  root.dataset.motion = reducedMotion.value ? 'reduced' : 'full'
  root.dataset.theme = forgeTheme.value ? 'forge' : 'classic'
  root.classList.toggle('dark', forgeTheme.value)
}, { flush: 'sync' })

if (import.meta.hot) {
  import.meta.hot.dispose(() => {
    media.removeEventListener('change', followSystem)
    stop()
  })
}
