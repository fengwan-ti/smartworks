<template>
  <div class="sw-page">
    <el-card shadow="never" class="mx-card">
      <template #header>
        <div class="mx-head">
          <div class="mx-summary">
            <strong>{{ products.length }} 种产品 · {{ cells.length }} 个产品对</strong>
            <el-tag v-for="entry in sources" :key="entry.value" size="small" :type="entry.type">
              {{ entry.label }} {{ entry.count }}
            </el-tag>
          </div>
          <div class="mx-actions">
            <el-button @click="openAdd">新增产品对</el-button>
            <el-upload :show-file-list="false" :http-request="doImport" accept=".xlsx">
              <el-button type="primary" :loading="importing">Excel 导入</el-button>
            </el-upload>
            <el-button @click="load">刷新</el-button>
          </div>
        </div>
      </template>

      <el-table v-loading="loading" :data="products" border size="default" class="mx-table">
        <el-table-column prop="name" label="前产品 → 后产品" width="150" fixed>
          <template #default="{ row }">{{ row.name }}<div class="cell-sub">{{ row.code }}</div></template>
        </el-table-column>
        <el-table-column
          v-for="to in products"
          :key="to.id"
          :label="to.name"
          min-width="110"
          align="center"
        >
          <template #header>
            <div>{{ to.name }}</div>
            <div class="cell-sub">{{ to.code }}</div>
          </template>
          <template #default="{ row }">
            <span v-if="row.id === to.id" class="diag">—</span>
            <el-link v-else type="primary" @click="openEdit(row, to)">
              {{ cellText(row.id, to.id) }}
            </el-link>
          </template>
        </el-table-column>
      </el-table>

    </el-card>

    <el-dialog v-model="dialog" :title="editing ? '修改换型时间' : '新增产品对'" width="460px">
      <el-form label-width="100px">
        <el-form-item label="前产品">
          <el-select v-model="form.from_product" :disabled="editing" filterable style="width: 100%">
            <el-option v-for="p in products" :key="p.id" :label="`${p.code} ${p.name}`" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="后产品">
          <el-select v-model="form.to_product" :disabled="editing" filterable style="width: 100%">
            <el-option v-for="p in products" :key="p.id" :label="`${p.code} ${p.name}`" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="换型时间 (分)">
          <el-input-number v-model="form.changeover_minutes" :min="0" :max="480" :step="1" />
        </el-form-item>
        <el-form-item label="数据来源">
          <el-select v-model="form.source" style="width: 100%">
            <el-option v-for="option in sourceOptions" :key="option.value" :label="option.label" :value="option.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  createChangeover, fetchChangeoverMatrix, importChangeovers, patchChangeover,
} from '@/api/process'

const loading = ref(false)
const saving = ref(false)
const importing = ref(false)
const products = ref([])
const cells = ref([])
const sourceOptions = [
  { value: 'estimated', label: '估算', type: 'warning' },
  { value: 'standard', label: '工艺标准', type: 'primary' },
  { value: 'measured', label: '实测', type: 'success' },
  { value: 'imported', label: '导入', type: 'info' }
]
const sources = computed(() => sourceOptions.map(option => ({
  ...option, count: cells.value.filter(cell => cell.source === option.value).length
})).filter(option => option.count))
const dialog = ref(false)
const editing = ref(false)
const form = reactive({ id: null, from_product: null, to_product: null, changeover_minutes: 15, source: 'estimated', remark: '' })

const cellMap = ref({})

function key(f, t) { return `${f}-${t}` }

function cellText(f, t) {
  const c = cellMap.value[key(f, t)]
  return c ? `${c.changeover_minutes} 分` : '未登记'
}

async function load() {
  loading.value = true
  try {
    const data = await fetchChangeoverMatrix()
    products.value = data.products || []
    cells.value = data.cells || []
    const map = {}
    for (const c of cells.value) map[key(c.from_product_id, c.to_product_id)] = c
    cellMap.value = map
  } finally { loading.value = false }
}

function openAdd() {
  editing.value = false
  Object.assign(form, { id: null, from_product: null, to_product: null, changeover_minutes: 15, source: 'estimated', remark: '' })
  dialog.value = true
}

function openEdit(from, to) {
  const existing = cellMap.value[key(from.id, to.id)]
  editing.value = Boolean(existing)
  Object.assign(form, {
    id: existing ? existing.id : null,
    from_product: from.id,
    to_product: to.id,
    changeover_minutes: existing ? existing.changeover_minutes : 15,
    source: existing ? existing.source : 'estimated',
    remark: '',
  })
  dialog.value = true
}

async function submit() {
  if (!form.from_product || !form.to_product) { ElMessage.warning('请选择前后产品'); return }
  if (form.from_product === form.to_product) { ElMessage.warning('前后产品不能相同'); return }
  saving.value = true
  try {
    const payload = { from_product: form.from_product, to_product: form.to_product, changeover_minutes: form.changeover_minutes, source: form.source, remark: form.remark }
    if (form.id) {
      // 矩阵没有返回备注，编辑用时不能覆盖原备注。
      if (!payload.remark) delete payload.remark
      await patchChangeover(form.id, payload)
    } else {
      await createChangeover(payload)
    }
    ElMessage.success('已保存')
    dialog.value = false
    await load()
  } finally { saving.value = false }
}

async function doImport({ file }) {
  importing.value = true
  try {
    const result = await importChangeovers(file)
    ElMessage.success(`新建 ${result.created}，更新 ${result.updated}，失败 ${result.failed.length}`)
    await load()
  } finally { importing.value = false }
}

onMounted(load)
</script>

<style scoped>
.mx-head, .mx-summary, .mx-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.mx-head { justify-content: space-between; }
.mx-summary strong { color: var(--sw-primary); font-size: 14px; }
.cell-sub { font-size: 12px; color: var(--el-text-color-secondary); }
.diag { color: var(--el-text-color-placeholder); }
.mx-table :deep(.el-link) { font-variant-numeric: tabular-nums; }
</style>
