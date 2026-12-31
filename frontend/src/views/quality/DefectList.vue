<template>
  <div class="sw-page">
    <div class="sw-card">
      <SearchForm :fields="searchFields" :loading="loading" @search="onSearch">
        <el-button type="primary" @click="openCreate">登记不良</el-button>
      </SearchForm>

      <BaseTable :columns="columns" :rows="tableRows" :total="total" :page="page" :page-size="pageSize" @change="onPageChange" />
    </div>

    <el-dialog v-model="dialogVisible" title="登记不良" width="520px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="关联质检单" prop="inspection">
          <el-select v-model="form.inspection" filterable style="width: 100%">
            <el-option v-for="o in inspectionOptions" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="缺陷代码" prop="defect_code">
          <el-select v-model="form.defect_code" filterable style="width: 100%">
            <el-option v-for="o in activeCodes" :key="o.id" :label="o.code + ' / ' + o.name" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="不良数量" prop="qty">
          <el-input-number v-model="form.qty" :min="0.001" :max="999999999.999" :precision="3" style="width: 180px" />
        </el-form-item>
        <el-form-item label="处置备注">
          <el-select v-model="form.disposition" clearable placeholder="选择备注">
            <el-option v-for="text in dispositions" :key="text" :label="text" :value="text" />
          </el-select>
        </el-form-item>
        <el-form-item label="缺陷描述">
          <el-input v-model="form.description" type="textarea" :rows="3"
            :maxlength="255 - dispositionPrefix.length" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/** 不良记录 —— /quality/defects/，与缺陷代码字典联动（判定结论唯一读质检单 status）。 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import { createDefect, listDefectCodes, listDefects, listInspections } from '@/api/quality'

const loading = ref(false)
const saving = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const query = ref({})
const inspectionList = ref([])
const codeList = ref([])

const activeCodes = computed(() => codeList.value.filter(code => code.is_active))
const inspectionOptions = computed(() => inspectionList.value.map(item => ({
  value: item.id,
  label: (item.code || '#' + item.id) + (item.batch_no ? ' / ' + item.batch_no : '')
})))
const searchFields = computed(() => [
  { prop: 'inspection', label: '质检单', type: 'select', width: '215px', options: inspectionOptions.value },
  { prop: 'defect_code', label: '缺陷类型', type: 'select',
    options: codeList.value.map(item => ({ value: item.id, label: item.name })) }
])

const columns = [
  { prop: 'code', label: '不良编号', width: 150 },
  { prop: 'inspection_code', label: '质检单', width: 150 },
  { prop: 'batch_no', label: '批次号', width: 140 },
  { prop: 'defect_code_name', label: '缺陷类型' },
  { prop: 'qty', label: '不良数量', width: 100 },
  { prop: 'description', label: '缺陷描述', minWidth: 154 },
  { prop: 'created_at', label: '登记时间', width: 160 }
]
const tableRows = computed(() => {
  const inspections = new Map(inspectionList.value.map(item => [item.id, item]))
  return rows.value.map(row => ({
    ...row,
    code: '#' + row.id,
    inspection_code: inspections.get(row.inspection)?.code || (row.inspection ? '#' + row.inspection : '—'),
    batch_no: inspections.get(row.inspection)?.batch_no || '—',
    description: row.description || '—',
    created_at: row.created_at?.replace('T', ' ').slice(0, 16) || '—'
  }))
})

const dialogVisible = ref(false)
const formRef = ref()
const dispositions = ['返工', '报废', '让步接收', '退供应商']
const emptyForm = () => ({ inspection: null, defect_code: null, qty: undefined, disposition: '', description: '' })
const form = reactive(emptyForm())
// 不良接口仅支持文本描述，处置备注不改变检验单的判定。
const dispositionPrefix = computed(() => form.disposition ? '【' + form.disposition + '】' : '')
const rules = {
  inspection: [{ required: true, message: '请选择质检单', trigger: 'change' }],
  defect_code: [{ required: true, message: '请选择缺陷代码', trigger: 'change' }],
  qty: [{ required: true, message: '请输入不良数量', trigger: 'change' }]
}

async function load() {
  loading.value = true
  try {
    const data = await listDefects({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = data.results || []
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
  const { inspection, defect_code, qty } = form
  const description = dispositionPrefix.value + form.description.trim()
  if (description.length > 255) return ElMessage.warning('描述与处置备注合计不能超过 255 字')
  saving.value = true
  try {
    await createDefect({ inspection, defect_code, qty, description })
    ElMessage.success('已登记')
    dialogVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  load()
  const [ins, codes] = await Promise.all([
    listInspections({ page_size: 200 }),
    listDefectCodes({ page_size: 200 })
  ])
  inspectionList.value = ins.results || ins || []
  codeList.value = codes.results || codes || []
})
</script>
