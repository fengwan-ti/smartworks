<template>
  <div class="sw-page">
    <div class="sw-card">
      <SearchForm :fields="searchFields" :loading="loading" @search="onSearch">
        <el-button type="primary" @click="openCreate">上报异常</el-button>
      </SearchForm>

      <BaseTable :columns="columns" :rows="rows" :total="total" :page="page" :page-size="pageSize" @change="onPageChange">
        <template #status="{ row }">
          <StatusTag :value="row.status" :map="statusMap" />
        </template>
        <template #actions="{ row }">
          <el-button v-if="row.status !== 'closed'" link type="success" @click="onClose(row)">关闭</el-button>
        </template>
      </BaseTable>
    </div>

    <el-dialog v-model="dialogVisible" title="上报异常" width="520px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="异常标题" prop="name">
          <el-input v-model="form.name" maxlength="64" />
        </el-form-item>
        <el-form-item label="异常类型" prop="anomaly_type">
          <el-select v-model="form.anomaly_type">
            <el-option v-for="type in anomalyTypes" :key="type.value" :label="type.label" :value="type.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="异常描述" prop="description">
          <el-input v-model="form.description" type="textarea" :rows="3" maxlength="500" show-word-limit />
        </el-form-item>
        <el-form-item label="工单 ID">
          <el-input-number v-model="form.work_order_id" :min="1" :max="Number.MAX_SAFE_INTEGER" :precision="0" :controls="false" />
        </el-form-item>
        <el-form-item label="设备 ID">
          <el-input-number v-model="form.equipment_id" :min="1" :max="Number.MAX_SAFE_INTEGER" :precision="0" :controls="false" />
        </el-form-item>
        <el-form-item label="处理记录">
          <el-input v-model="form.handle_note" type="textarea" :rows="2" maxlength="500" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSave">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/** 异常上报 —— /production/anomalies/ + {id}/close/。 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import StatusTag from '@/components/StatusTag.vue'
import { closeAnomaly, createAnomaly, listAnomalies } from '@/api/production'

const statusMap = {
  open: { label: '待处理', type: 'danger' },
  closed: { label: '已关闭', type: 'info' }
}
const anomalyTypes = [
  { value: 'equipment', label: '设备' },
  { value: 'quality', label: '质量' },
  { value: 'material', label: '物料' },
  { value: 'other', label: '其他' }
]

const loading = ref(false)
const saving = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const query = ref({})

const searchFields = ref([
  { prop: 'search', label: '关键字', placeholder: '编号 / 标题 / 描述' },
  { prop: 'anomaly_type', label: '异常类型', type: 'select', options: anomalyTypes },
  { prop: 'status', label: '状态', type: 'select',
    options: [{ value: 'open', label: '待处理' }, { value: 'closed', label: '已关闭' }] }
])

const columns = [
  { prop: 'code', label: '异常编号', width: 150 },
  { prop: 'name', label: '异常标题', minWidth: 150 },
  { prop: 'anomaly_type_display', label: '类型', width: 90 },
  { prop: 'description', label: '异常描述', minWidth: 180 },
  { prop: 'work_order_id', label: '工单 ID', width: 86 },
  { prop: 'equipment_id', label: '设备 ID', width: 86 },
  { prop: 'handle_note', label: '处理记录', minWidth: 150 },
  { prop: 'reported_by_name', label: '上报人', width: 108 },
  { prop: 'status', label: '状态', width: 90, slot: 'status' },
  { prop: 'created_at', label: '上报时间', width: 160 },
  { prop: 'actions', label: '操作', width: 80, slot: 'actions', fixed: 'right' }
]

const dialogVisible = ref(false)
const formRef = ref()
const emptyForm = () => ({
  name: '', anomaly_type: '', description: '',
  work_order_id: undefined, equipment_id: undefined, handle_note: ''
})
const form = reactive(emptyForm())
const rules = {
  name: [{ required: true, whitespace: true, message: '请输入异常标题', trigger: 'blur' }],
  anomaly_type: [{ required: true, message: '请选择异常类型', trigger: 'change' }],
  description: [{ required: true, whitespace: true, message: '请输入异常描述', trigger: 'blur' }]
}

async function load() {
  loading.value = true
  try {
    const data = await listAnomalies({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = (data.results || []).map(row => ({
      ...row,
      description: row.description || '—',
      handle_note: row.handle_note || '',
      created_at: row.created_at?.replace('T', ' ').slice(0, 16) || '—'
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
  dialogVisible.value = true
}

async function onSave() {
  if (saving.value || !await formRef.value.validate().catch(() => false)) return
  saving.value = true
  try {
    await createAnomaly({
      name: form.name.trim(),
      anomaly_type: form.anomaly_type,
      description: form.description.trim(),
      work_order_id: form.work_order_id ?? null,
      equipment_id: form.equipment_id ?? null,
      handle_note: form.handle_note.trim()
    })
    ElMessage.success('已上报')
    dialogVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

async function onClose(row) {
  const result = await ElMessageBox.prompt(`确定关闭异常「${row.code}」？`, '关闭确认', {
    type: 'warning',
    inputType: 'textarea',
    inputPlaceholder: '处理记录（选填）',
    inputValue: row.handle_note || '',
    inputValidator: value => !value || value.length <= 500 || '处理记录不得超过 500 字',
    confirmButtonText: '确认关闭',
    cancelButtonText: '取消'
  }).catch(() => null)
  if (!result) return
  await closeAnomaly(row.id, { handle_note: result.value?.trim() || '' })
  ElMessage.success('已关闭')
  load()
}

onMounted(load)
</script>
