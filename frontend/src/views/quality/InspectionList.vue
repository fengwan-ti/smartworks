<template>
  <div class="sw-page">
    <div class="sw-card">
      <SearchForm :fields="searchFields" :loading="loading" @search="onSearch">
        <el-button type="primary" @click="openCreate">新建质检单</el-button>
      </SearchForm>

      <BaseTable :columns="columns" :rows="rows" :total="total" :page="page" :page-size="pageSize" @change="onPageChange">
        <template #target="{ row }">{{ row.material_name || row.product_name || '—' }}</template>
        <template #status="{ row }">
          <!-- 判定结论唯一读 status：pending/inspecting/passed/failed/concession -->
          <StatusTag :value="row.status" :map="statusMap" />
        </template>
        <template #actions="{ row }">
          <el-button v-if="canSubmit(row)" link type="primary" @click="openSubmit(row)">录入判定</el-button>
          <span v-else>—</span>
        </template>
      </BaseTable>
    </div>

    <el-dialog v-model="dialogVisible" title="新建质检单" width="520px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="110px">
        <el-form-item label="检验类型" prop="inspection_type">
          <el-select v-model="form.inspection_type" @change="form.standard = null">
            <el-option v-for="t in inspectionTypes" :key="t.value" :label="t.label" :value="t.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="物料/产品" prop="target_id">
          <el-select v-model="form.target_id" filterable @change="changeTarget">
            <el-option v-for="o in materialList" :key="`m${o.id}`" :label="'[物料] ' + o.name" :value="`m${o.id}`" />
            <el-option v-for="o in productList" :key="`p${o.id}`" :label="'[产品] ' + o.name" :value="`p${o.id}`" />
          </el-select>
        </el-form-item>
        <el-form-item label="批次号">
          <el-select v-model="form.batch" filterable remote clearable :disabled="!form.target_id"
            :remote-method="loadBatches" :loading="batchLoading" placeholder="选择或搜索批次号">
            <el-option v-for="o in batchList" :key="o.id" :label="o.batch_no" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="数量" prop="qty">
          <el-input-number v-model="form.qty" :min="0.001" :max="999999999.999" :precision="3" style="width: 180px" />
        </el-form-item>
        <el-form-item label="检验标准">
          <el-select v-model="form.standard" filterable clearable :disabled="!form.inspection_type || !form.target_id">
            <el-option v-for="o in applicableStandards" :key="o.id" :label="o.code + ' / ' + o.name" :value="o.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSave">创建</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="submitDialog" title="提交判定" width="480px">
      <el-form label-width="110px">
        <el-form-item label="质检单号">{{ currentRow?.code }}</el-form-item>
        <el-form-item label="送检数量">{{ currentRow?.qty }}</el-form-item>
        <el-form-item label="合格数量" required>
          <el-input-number v-model="submitForm.qualified_qty" :min="0" :precision="3" style="width: 180px" />
        </el-form-item>
        <el-form-item label="不良数量" required>
          <el-input-number v-model="submitForm.defect_qty" :min="0" :precision="3" style="width: 180px" />
        </el-form-item>
        <el-form-item label="判定结论" required>
          <el-select v-model="submitForm.result" placeholder="选择判定结论">
            <el-option v-for="result in results" :key="result" :label="statusMap[result].label" :value="result" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="submitForm.result === 'concession'" label="让步理由" required>
          <el-input v-model="submitForm.concession_reason" type="textarea" :rows="2" maxlength="255" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="submitDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSubmit">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import StatusTag from '@/components/StatusTag.vue'
import { createInspection, inspectionTypes, listInspections, listStandards, submitInspection } from '@/api/quality'
import { listBatches } from '@/api/inventory'
import { materialOptions, productOptions } from '@/api/masterdata'

const statusMap = {
  pending: { label: '待检', type: 'info' },
  inspecting: { label: '检验中', type: 'warning' },
  passed: { label: '合格', type: 'success' },
  failed: { label: '不合格', type: 'danger' },
  concession: { label: '让步放行', type: 'warning' }
}
const results = ['passed', 'failed', 'concession']
const canSubmit = row => row?.status === 'pending' || row?.status === 'inspecting'

const loading = ref(false)
const saving = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const query = ref({})
const materialList = ref([])
const productList = ref([])
const standardList = ref([])
const batchList = ref([])
const batchLoading = ref(false)
let batchRequest = 0

const searchFields = ref([
  { prop: 'search', label: '关键字', placeholder: '质检单号 / 名称' },
  { prop: 'inspection_type', label: '检验类型', type: 'select', options: inspectionTypes },
  { prop: 'status', label: '状态', type: 'select',
    options: Object.entries(statusMap).map(([value, v]) => ({ value, label: v.label })) }
])

const columns = [
  { prop: 'code', label: '质检单号', width: 150 },
  { prop: 'inspection_type_display', label: '检验类型', width: 100 },
  { prop: 'target', label: '物料 / 产品', minWidth: 140, slot: 'target' },
  { prop: 'batch_no', label: '批次号', width: 140 },
  { prop: 'qty', label: '数量', width: 90 },
  { prop: 'qualified_qty', label: '合格', width: 80 },
  { prop: 'defect_qty', label: '不良', width: 80 },
  { prop: 'status', label: '检验状态', width: 100, slot: 'status' },
  { prop: 'inspector_name', label: '检验员', width: 90 },
  { prop: 'actions', label: '操作', width: 104, fixed: 'right', slot: 'actions' }
]

const dialogVisible = ref(false)
const submitDialog = ref(false)
const currentRow = ref(null)
const formRef = ref()
const emptyForm = () => ({ inspection_type: '', target_id: null, batch: null, qty: undefined, standard: null })
const emptyDecision = () => ({ result: '', qualified_qty: undefined, defect_qty: undefined, concession_reason: '' })
const form = reactive(emptyForm())
const submitForm = reactive(emptyDecision())
const target = computed(() => {
  if (!form.target_id) return null
  const field = form.target_id.startsWith('p') ? 'product' : 'material'
  return { [field]: Number(form.target_id.slice(1)) }
})
const applicableStandards = computed(() => standardList.value.filter(item =>
  (!item.standard_type || item.standard_type === form.inspection_type) &&
  ((!item.material && !item.product) ||
    (item.material && item.material === target.value?.material) ||
    (item.product && item.product === target.value?.product))
))
const rules = {
  inspection_type: [{ required: true, message: '请选择检验类型', trigger: 'change' }],
  target_id: [{ required: true, message: '请选择物料/产品', trigger: 'change' }],
  qty: [{ required: true, message: '请输入数量', trigger: 'change' }]
}

async function load() {
  loading.value = true
  try {
    const data = await listInspections({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = (data.results || []).map(row => ({
      ...row,
      code: row.code || '#' + row.id,
      inspection_type_display: row.inspection_type_display || row.inspection_type || '—'
    }))
    total.value = data.count || 0
  } finally {
    loading.value = false
  }
}

function onSearch(params) {
  query.value = params
  page.value = 1
  load()
}
function onPageChange({ page: p, pageSize: s }) {
  page.value = p
  pageSize.value = s
  load()
}

function openCreate() {
  Object.assign(form, emptyForm())
  batchList.value = []
  batchLoading.value = false
  batchRequest++
  dialogVisible.value = true
}

function changeTarget() {
  form.standard = null
  form.batch = null
  batchList.value = []
  return loadBatches()
}

async function loadBatches(search = '') {
  if (!target.value) return
  const request = ++batchRequest
  batchLoading.value = true
  try {
    const data = await listBatches({ ...target.value, is_active: true, search, page_size: 100 })
    if (batchRequest === request) batchList.value = data.results || []
  } finally {
    if (batchRequest === request) batchLoading.value = false
  }
}

async function onSave() {
  if (saving.value || !await formRef.value.validate().catch(() => false)) return
  saving.value = true
  try {
    await createInspection({
      inspection_type: form.inspection_type,
      ...target.value,
      batch: form.batch || null,
      qty: form.qty,
      standard: form.standard || null
    })
    ElMessage.success('质检单已创建')
    dialogVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

function openSubmit(row) {
  if (!canSubmit(row)) return
  currentRow.value = row
  Object.assign(submitForm, emptyDecision())
  submitDialog.value = true
}

async function onSubmit() {
  if (saving.value || !submitDialog.value || !canSubmit(currentRow.value)) return
  const { qualified_qty, defect_qty, result } = submitForm
  if (![qualified_qty, defect_qty].every(q => Number.isFinite(q) && q >= 0)) {
    return ElMessage.warning('请填写合格数量和不良数量')
  }
  // 用千分之一单位相加，避免 0.1 + 0.2 超过 0.300 的误判。
  const sum = Math.round(qualified_qty * 1000) + Math.round(defect_qty * 1000)
  if (!sum) return ElMessage.warning('检验数量合计必须大于 0')
  if (sum > Math.round(Number(currentRow.value.qty) * 1000)) {
    return ElMessage.warning('检验数量合计不能超过送检数量')
  }
  if (!results.includes(result)) return ElMessage.warning('请选择判定结论')
  const reason = result === 'concession' ? submitForm.concession_reason.trim() : ''
  if (result === 'concession' && !reason) return ElMessage.warning('请填写让步理由')
  saving.value = true
  try {
    await submitInspection(currentRow.value.id, { result, qualified_qty, defect_qty, concession_reason: reason })
    ElMessage.success('判定已提交')
    submitDialog.value = false
    load()
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  load()
  const [ms, ps, ss] = await Promise.all([materialOptions(), productOptions(), listStandards({ page_size: 200, is_active: true })])
  materialList.value = ms
  productList.value = ps
  standardList.value = ss.results || ss || []
})
</script>
