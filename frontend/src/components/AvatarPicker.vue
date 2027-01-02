<template>
  <div class="picker">
    <!-- 左：大预览 + 风格切换 + 随机 -->
    <div class="preview-col">
      <AvatarView :style-key="innerStyle" :config="innerConfig" :size="148" />
      <div class="preview-actions">
        <el-button size="small" @click="onRandom">
          <el-icon><Refresh /></el-icon> 随机
        </el-button>
        <el-button size="small" link type="primary" @click="onReset">重置</el-button>
      </div>
      <el-select v-model="innerStyle" size="small" class="style-select" @change="onStyleChange">
        <el-option
          v-for="(s, key) in STYLES"
          :key="key"
          :label="'风格：' + s.label"
          :value="key"
        />
      </el-select>
      <el-checkbox v-model="innerFollow" size="small" @change="onFollowChange"
        title="开启后头像背景色随当前主题变化">背景随主题</el-checkbox>
      </div>

    <!-- 右：维度标签 + 当前维度的选项网格 -->
    <div class="options-col">
      <div class="dim-tabs">
        <span
          v-for="d in dims"
          :key="d.key"
          class="dim-tab"
          :class="{ active: d.key === activeDim }"
          @click="activeDim = d.key"
        >
          {{ d.label }}
        </span>
      </div>

      <div v-if="currentDim" class="option-grid">
        <!-- 颜色维度：色块 -->
        <template v-if="currentDim.type === 'color'">
          <div v-if="currentDim.key === 'backgroundColor' && innerFollow" class="follow-tip">
            背景已随主题联动（当前主题色）。点下面任一色块可改为自定义背景。
          </div>
          <span
            v-for="c in currentDim.values"
            :key="c"
            class="swatch"
            :class="{ active: isColorActive(c) }"
            :style="{ background: '#' + c }"
            :title="'#' + c"
            @click="pickColor(c)"
          />
        </template>

        <!-- 枚举维度：缩略图 -->
        <template v-else>
          <span
            v-for="v in currentDim.values"
            :key="v"
            class="thumb"
            :class="{ active: innerConfig[currentDim.key] === v }"
            :title="v"
            @click="pickEnum(v)"
          >
            <img :src="thumbSrc(v)" :alt="v" />
          </span>
        </template>
      </div>

      <div class="options-foot">
        <span class="dim-hint">
          {{ currentDim?.label }} · {{ currentDim?.values.length || 0 }} 项
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 二维头像捏脸器（8 个维度 + 随机）。
 *
 * 三个设计取舍：
 *   1. 选项用**缩略图**而不是英文代号 —— 34 个发型写成 id 没人看得懂
 *   2. 一次只渲染**当前维度**的缩略图 —— 全部渲染约 90 个 SVG，会卡
 *   3. 预览不落库，点「保存」才写后端 —— 避免每点一下发一次请求
 *
 * 用 v-model 双向绑定：v-model:style-key / v-model:config
 */
import { computed, ref, watch } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import AvatarView from '@/components/AvatarView.vue'
import {
  DEFAULT_STYLE,
  STYLES,
  dimensions,
  normalize,
  optionThumb,
  randomConfig
} from '@/utils/avatar'

const props = defineProps({
  styleKey: { type: String, default: DEFAULT_STYLE },
  config: { type: Object, default: () => ({}) }
})
const emit = defineEmits(['update:styleKey', 'update:config', 'change'])

const innerStyle = ref(props.styleKey || DEFAULT_STYLE)
const innerConfig = ref(normalize(innerStyle.value, props.config))
const activeDim = ref('')
// 背景是否随主题（默认跟随；旧配置没有 followTheme 字段也按跟随处理，与 AvatarView 一致）
const innerFollow = ref(props.config?.followTheme !== false)

const dims = computed(() => dimensions(innerStyle.value))

const currentDim = computed(
  () => dims.value.find((d) => d.key === activeDim.value) || dims.value[0]
)

// 默认选中第一个维度（通常是发型）
watch(dims, (list) => {
  if (list.length && !list.some((d) => d.key === activeDim.value)) {
    activeDim.value = list[0].key
  }
}, { immediate: true })

// 外部配置变了（比如切换账号）要同步进来
watch(() => props.config, (v) => {
  innerConfig.value = normalize(innerStyle.value, v)
  innerFollow.value = v?.followTheme !== false
}, { deep: true })
watch(() => props.styleKey, (v) => {
  innerStyle.value = v || DEFAULT_STYLE
})

function emitChange() {
  emit('update:styleKey', innerStyle.value)
  const cfg = JSON.parse(JSON.stringify(innerConfig.value))
  cfg.followTheme = innerFollow.value
  emit('update:config', cfg)
  emit('change', { style: innerStyle.value, config: cfg })
}

function onFollowChange() {
  emitChange()
}

function pickEnum(v) {
  innerConfig.value = { ...innerConfig.value, [currentDim.value.key]: v }
  emitChange()
}

function pickColor(c) {
  // 用户手动挑了背景色 → 关闭「背景随主题」，否则挑了也不生效
  if (currentDim.value.key === 'backgroundColor') innerFollow.value = false
  innerConfig.value = { ...innerConfig.value, [currentDim.value.key]: [c] }
  emitChange()
}

function isColorActive(c) {
  const cur = innerConfig.value[currentDim.value.key]
  return Array.isArray(cur) ? cur.includes(c) : cur === c
}

function thumbSrc(v) {
  return optionThumb(innerStyle.value, innerConfig.value, currentDim.value, v, 44)
}

function onRandom() {
  innerConfig.value = randomConfig(innerStyle.value)
  emitChange()
}

function onReset() {
  innerConfig.value = normalize(innerStyle.value, {})
  emitChange()
}

function onStyleChange() {
  innerConfig.value = normalize(innerStyle.value, {})
  activeDim.value = dims.value.length ? dims.value[0].key : ''
  emitChange()
}
</script>

<style scoped>
.follow-tip {
  grid-column: 1 / -1;
  font-size: 11px;
  color: #0b7b84;
  background: #eef8f8;
  padding: 4px 8px;
  border-radius: 6px;
  margin-bottom: 2px;
}
.picker {
  display: flex;
  gap: 18px;
  align-items: flex-start;
}
.preview-col {
  width: 190px;
  flex: 0 0 auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 14px;
  border: 1px solid var(--el-border-color-lighter, #eef1f5);
  border-radius: 10px;
  background: var(--el-fill-color-blank, #fcfdfe);
}
.preview-actions {
  display: flex;
  gap: 6px;
  align-items: center;
}
.style-select {
  width: 100%;
}
.preview-hint {
  font-size: 11px;
  color: #9aa7b4;
  text-align: center;
  line-height: 1.5;
}
.options-col {
  flex: 1;
  min-width: 0;
}
.dim-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}
.dim-tab {
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 12px;
  border: 1px solid var(--el-border-color-lighter, #dfe3e8);
  color: var(--el-text-color-regular);
  cursor: pointer;
  user-select: none;
  background: var(--el-fill-color-blank, #fff);
}
.dim-tab:hover {
  border-color: var(--mint, #0b7b84);
  color: var(--mint, #0b7b84);
}
.dim-tab.active {
  background: var(--brass, #0b7b84);
  border-color: var(--brass, #0b7b84);
  color: var(--well, #fff);
}
.option-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(56px, 1fr));
  gap: 8px;
  max-height: 260px;
  overflow-y: auto;
  padding: 4px;
  border: 1px solid var(--el-border-color-lighter, #eef1f5);
  border-radius: 8px;
  background: var(--el-fill-color-blank, #fcfdfe);
}
.thumb {
  width: 56px;
  height: 56px;
  border-radius: 8px;
  border: 2px solid transparent;
  background: var(--el-fill-color-light, #f4f6f8);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}
.thumb img {
  width: 48px;
  height: 48px;
  display: block;
}
.thumb:hover {
  border-color: #8fb8bb;
}
.thumb.active {
  border-color: #0b7b84;
  background: var(--el-color-success-light-9);
}
.swatch {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  border: 2px solid #fff;
  box-shadow: 0 0 0 1px var(--el-border-color-lighter, #dfe3e8);
  cursor: pointer;
  display: inline-block;
}
.swatch:hover {
  transform: scale(1.08);
}
.swatch.active {
  box-shadow: 0 0 0 2px #0b7b84;
}
.options-foot {
  margin-top: 8px;
}
.dim-hint {
  font-size: 11px;
  color: #9aa7b4;
}
</style>
