<template>
  <span class="avatar-wrap" :style="{ width: size + 'px', height: size + 'px' }" v-html="svg" />
</template>

<script setup>
/**
 * 头像显示组件。
 *
 * 为什么用 v-html 而不是 <img src="data:...">：
 *   v-html 让 SVG 直接进 DOM，能用 CSS 变量（主题色），也没有 data URI 的编码开销。
 *
 * 用法：
 *   <AvatarView :style-key="user.avatar_style" :config="user.avatar_config" :size="32" />
 */
import { computed } from 'vue'
import { theme } from '@/composables/useMotion'
import { avatarBgFor, renderSvg } from '@/utils/avatar'

const props = defineProps({
  styleKey: { type: String, default: 'avataaars' },
  config: { type: Object, default: () => ({}) },
  size: { type: Number, default: 32 }
})

// 背景联动：config.followTheme !== false 时（默认联动）用当前主题的底色；
// 用户关掉「背景随主题」后，才用自己挑的背景色。
const effectiveConfig = computed(() => {
  const cfg = props.config || {}
  if (cfg.followTheme === false) return cfg
  return { ...cfg, backgroundColor: [avatarBgFor(theme.value)] }
})

const svg = computed(() => renderSvg(props.styleKey, effectiveConfig.value, props.size))
</script>

<style scoped>
.avatar-wrap {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  overflow: hidden;
  background: var(--el-fill-color-light, #f2f4f7);
  flex: 0 0 auto;
}
.avatar-wrap :deep(svg) {
  width: 100%;
  height: 100%;
  display: block;
}
</style>
