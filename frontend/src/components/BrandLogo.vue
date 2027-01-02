<template>
  <span class="brand" :class="{ compact }">
    <svg class="brand-mark" viewBox="0 0 48 48" fill="none" aria-hidden="true">
      <path d="M24 3 42 13v22L24 45 6 35V13Z" stroke="currentColor" stroke-width="2.6" fill="none" />
      <circle cx="24" cy="24" r="8.5" stroke="currentColor" stroke-width="2.4" fill="none" />
      <path v-for="i in 6" :key="i" :transform="'rotate(' + (i * 60) + ' 24 24)'"
        d="M24 12.5v4.2M21 13.4l1.1 3.6M27 13.4l-1.1 3.6" stroke="currentColor" stroke-width="2.2"
        stroke-linecap="round" />
      <circle cx="24" cy="24" r="2.2" fill="currentColor" />
    </svg>
    <span class="brand-text">
      <span class="brand-name">{{ name }}</span>
      <span v-if="!compact" class="brand-slogan">{{ slogan }}</span>
    </span>
  </span>
</template>

<script setup>
/**
 * 品牌标识：图形 + 名称 + 标语。
 * 图形用 currentColor，因此主题切换时自动跟着主色变；名称与标语集中放在
 * src/config/brand.js，团队定了正式名字只改那一处即可。
 */
import { BRAND } from '@/config/brand'

const props = defineProps({
  compact: { type: Boolean, default: false },
  name: { type: String, default: BRAND.name },
  slogan: { type: String, default: BRAND.slogan },
})
</script>

<style scoped>
.brand { display: inline-flex; align-items: center; gap: 8px; min-width: 0; }
.brand-mark { width: 30px; height: 30px; flex: 0 0 auto; color: currentColor; }
.compact .brand-mark { width: 26px; height: 26px; }
.brand-text { display: inline-flex; flex-direction: column; line-height: 1.15; min-width: 0; }
.brand-name { font-weight: 700; letter-spacing: .4px; white-space: nowrap; }
.brand-slogan { font-size: 11px; opacity: .75; white-space: nowrap; }
</style>
