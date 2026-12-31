<template>
  <div class="sw-page">
    <div class="sw-card">
      <div class="vw-toolbar">
        <el-radio-group v-model="mode" :disabled="loading" @change="resetResult">
          <el-radio-button value="detect">缺陷检测</el-radio-button>
          <el-radio-button value="recognize">物体识别</el-radio-button>
        </el-radio-group>
        <el-upload :auto-upload="false" :disabled="loading" :show-file-list="false" accept="image/*" :on-change="onPickFile">
          <el-button type="primary">选择图片</el-button>
        </el-upload>
        <el-button type="success" :loading="loading" :disabled="!imgEl" @click="onRun">
          {{ mode === 'detect' ? '开始检测' : '开始识别' }}
        </el-button>
        <span v-if="result" class="elapsed">耗时 {{ result.process_ms ?? elapsed }} ms</span>
      </div>
    </div>

    <div class="vw-body">
      <div class="sw-card vw-canvas-card">
        <h5 class="block-title">图像预览 <span class="elapsed">{{ file?.name }}</span></h5>
        <div class="vw-stage">
          <canvas v-show="imgEl" ref="canvasRef" class="vw-canvas" />
          <div v-if="!imgEl" class="vw-empty">未选择图片</div>
        </div>
      </div>

      <div class="sw-card vw-result-card">
        <h5 class="block-title">{{ mode === 'detect' ? '检测结果' : '识别结果' }}</h5>
        <template v-if="mode === 'detect' && result">
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="判定">
              <el-tag :type="defective == null ? 'info' : defective ? 'danger' : 'success'">
                {{ defective == null ? '未判定' : defective ? '存在缺陷' : '正常' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="缺陷框数">{{ result.boxes?.length ?? 0 }}</el-descriptions-item>
            <el-descriptions-item v-if="result.confidence != null" label="置信度">{{ (result.confidence * 100).toFixed(1) }}%</el-descriptions-item>
            <el-descriptions-item v-if="result.params?.area_threshold != null" label="面积阈值">{{ result.params.area_threshold }}</el-descriptions-item>
          </el-descriptions>
        </template>
        <template v-else-if="mode === 'recognize' && result">
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="目标数">{{ targets.length }}</el-descriptions-item>
            <el-descriptions-item v-if="result.mean_iou != null" label="平均 IoU">{{ result.mean_iou }}</el-descriptions-item>
          </el-descriptions>
          <el-table v-if="targets.length" :data="targets" size="small">
            <el-table-column prop="label" label="目标" />
            <el-table-column prop="center_x" label="中心 X" />
            <el-table-column prop="center_y" label="中心 Y" />
          </el-table>
        </template>
        <el-empty v-else description="暂无结果" :image-size="60" />
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 视觉工作台 —— 任务4 /vision/detect/、任务5 /vision/recognize/（multipart）。
 * 结果框直接画在 canvas 上：检测画缺陷外接框，识别画预测框+类别。
 */
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { visionDetect, visionRecognize } from '@/api/quality'

const COLORS = ['#f56c6c', '#e6a23c', '#67c23a', '#409eff', '#909399', '#b37feb']

const mode = ref('detect')
const file = ref(null)
const loading = ref(false)
const result = ref(null)
const elapsed = ref('')
const canvasRef = ref()
const imgEl = ref(null)
const targets = computed(() => result.value?.parts ?? result.value?.targets ?? [])
const defective = computed(() => {
  const label = result.value?.result_label
  return label === 'defect' ? true : label === 'ok' ? false : result.value?.is_defect
})

function resetResult() {
  result.value = null
  elapsed.value = ''
  if (imgEl.value) drawBase(imgEl.value)
}

function onPickFile(uploadFile) {
  file.value = uploadFile.raw
  imgEl.value = null
  resetResult()
  const url = URL.createObjectURL(file.value)
  const img = new Image()
  img.onload = () => {
    URL.revokeObjectURL(url)
    if (file.value !== uploadFile.raw) return
    imgEl.value = img
    drawBase(img)
  }
  img.onerror = () => {
    URL.revokeObjectURL(url)
    if (file.value !== uploadFile.raw) return
    file.value = null
    ElMessage.error('图片加载失败')
  }
  img.src = url
}

function drawBase(img) {
  const canvas = canvasRef.value
  if (!canvas) return
  canvas.width = img.width
  canvas.height = img.height
  const ctx = canvas.getContext('2d')
  ctx.drawImage(img, 0, 0)
}

function drawBoxes(boxes) {
  const canvas = canvasRef.value
  const img = imgEl.value
  if (!canvas || !img) return
  drawBase(img)
  const ctx = canvas.getContext('2d')
  ctx.lineWidth = 2
  ctx.font = '12px sans-serif'
  ;(boxes || []).forEach((b, i) => {
    const color = COLORS[i % COLORS.length]
    ctx.strokeStyle = color
    const [x1, y1, x2, y2] = b.box ?? [b.x1 ?? b[0], b.y1 ?? b[1], b.x2 ?? b[2], b.y2 ?? b[3]]
    ctx.strokeRect(x1, y1, x2 - x1, y2 - y1)
    if (b.label || b.class_name) {
      ctx.fillStyle = color
      ctx.fillText(b.label || b.class_name, x1, Math.max(y1 - 4, 12))
    }
  })
}

async function onRun() {
  if (!imgEl.value || loading.value) return
  resetResult()
  loading.value = true
  const fd = new FormData()
  fd.append('image', file.value)
  try {
    const t0 = performance.now()
    result.value = mode.value === 'detect'
      ? await visionDetect(fd)
      : await visionRecognize(fd)
    elapsed.value = Math.round(performance.now() - t0)
    const boxes = mode.value === 'detect' ? result.value.boxes : targets.value
    drawBoxes(boxes)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.vw-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
}
.elapsed {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.vw-body {
  display: flex;
  gap: 16px;
  margin-top: 16px;
  align-items: flex-start;
}
.vw-canvas-card {
  flex: 1;
  min-width: 0;
}
.vw-stage {
  display: grid;
  place-items: center;
  min-height: 300px;
  background-color: var(--well, var(--el-fill-color-light));
  background-image: linear-gradient(var(--fine-grid, transparent) 1px, transparent 1px),
    linear-gradient(90deg, var(--fine-grid, transparent) 1px, transparent 1px);
  background-size: 24px 24px;
  border: 1px solid var(--el-border-color);
  border-radius: 5px;
}
.vw-result-card {
  width: 320px;
  flex-shrink: 0;
}
.vw-canvas {
  max-width: 100%;
  max-height: 64vh;
  object-fit: contain;
}
.vw-empty {
  padding: 60px 0;
  text-align: center;
  color: var(--el-text-color-placeholder);
}
.block-title {
  margin: 0 0 10px;
  font-size: 14px;
  overflow-wrap: anywhere;
}
@media (max-width: 950px) {
  .vw-body { display: grid; grid-template-columns: minmax(0,1fr); }
  .vw-result-card { width: 100%; }
}
</style>
