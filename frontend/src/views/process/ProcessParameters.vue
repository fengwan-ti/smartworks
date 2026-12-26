<template>
  <span v-if="!entries.length">—</span>
  <el-popover v-else placement="top" :width="260" trigger="click">
    <template #reference>
      <button type="button" class="params" aria-label="查看关键参数" @click.stop>
        <span class="summary">{{ entries[0].label }} {{ entries[0].value }}</span>
        <span v-if="entries.length > 1" class="more">+{{ entries.length - 1 }}</span>
      </button>
    </template>
    <dl class="values">
      <template v-for="entry in entries" :key="entry.key">
        <dt>{{ entry.label }}</dt>
        <dd>{{ entry.value }}</dd>
      </template>
    </dl>
  </el-popover>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({ params: Object })
const fields = {
  cut_type: ['下料方式'], allowance_mm: ['余量', 'mm'],
  spindle_rpm: ['主轴', 'rpm'], feed_mm_per_rev: ['进给量', 'mm/r'],
  feed_mm_per_min: ['进给速度', 'mm/min'], depth_of_cut_mm: ['切深', 'mm'],
  faces: ['加工面数'], tool: ['刀具'], module: ['模数'], teeth: ['齿数'],
  wheel_grit: ['砂轮粒度'], surface_roughness: ['粗糙度'], temperature_c: ['温度', '℃'],
  minutes: ['时长', 'min'], method: ['方式'], key_dimensions: ['关键尺寸数'], gauge: ['量具']
}
function formatValue(value) {
  if (value == null || value === '') return '—'
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (Array.isArray(value)) return value.map(formatValue).join('、')
  if (typeof value === 'object') {
    return Object.entries(value).map(([k, v]) => k + ' ' + formatValue(v)).join('、')
  }
  return String(value)
}
const entries = computed(() => Object.entries(props.params || {}).map(([key, raw]) => {
  const [label, unit] = Object.hasOwn(fields, key) ? fields[key] : [key]
  const value = formatValue(raw)
  return { key, label, value: unit && value !== '—' ? value + ' ' + unit : value }
}))
</script>

<style scoped>
.params {
  display: flex;
  align-items: center;
  gap: 6px;
  max-width: 100%;
  border: none;
  padding: 2px 0;
  background: none;
  color: var(--el-text-color-regular);
  font: inherit;
  cursor: pointer;
}
.params:hover { color: var(--el-color-primary); }
.summary { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.more { color: var(--el-color-primary); font-size: 12px; }
.values { display: grid; grid-template-columns: auto 1fr; gap: 8px 14px; margin: 0; overflow-wrap: anywhere; }
dt { color: var(--el-text-color-secondary); }
dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
</style>
