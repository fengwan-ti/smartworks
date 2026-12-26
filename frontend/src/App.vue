<template>
  <router-view />
</template>

<script setup>
import { watchEffect } from 'vue'
import { useRoute } from 'vue-router'
import { forgeTheme } from './composables/useMotion'

// 已适配暗色仪表的页面连同浮层一起切换。其余业务页沿用浅色表单和图表。
const route = useRoute()
const instruments = new Set([
  '/login', '/dashboard', '/equipment/oee', '/equipment/list', '/logistics/agvs',
  '/logistics/agv-map', '/inventory/aging', '/equipment/alarms', '/equipment/maintain',
  '/logistics/tasks', '/equipment/monitor', '/logistics/dispatch'
])
watchEffect(() => {
  document.documentElement.classList.toggle('dark', forgeTheme.value && instruments.has(route.path))
}, { flush: 'sync' })
</script>
