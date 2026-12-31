<template>
  <div class="sw-page">
    <div class="sw-card">
      <SearchForm :fields="searchFields" :loading="loading" @search="onSearch">
        <el-button type="primary" @click="openCreate">新增标准</el-button>
      </SearchForm>

      <BaseTable :columns="columns" :rows="rows" :total="total" :page="page" :page-size="pageSize" @change="onPageChange">
        <template #is_active="{ row }">
          <el-tag size="small" :type="row.is_active ? 'success' : 'info'">
            {{ row.is_active ? '启用' : '停用' }}
          </el-tag>
        </template>
        <template #actions="{ row }">
          <el-button link type="primary" @click="openItems(row)">检验项</el-button>
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button v-if="row.is_active" link type="danger" @click="onDelete(row)">停用</el-button>
        </template>
      </BaseTable>
    </div>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑标准' : '新增标准'" width="520px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="标准编码" prop="code">
          <el-input v-model.trim="form.code" maxlength="32" :disabled="Boolean(form.id)" />
        </el-form-item>
        <el-form-item label="标准名称" prop="name">
          <el-input v-model.trim="form.name" maxlength="64" />
        </el-form-item>
        <el-form-item label="检验类型" prop="standard_type">
          <el-select v-model="form.standard_type">
            <el-option v-for="t in inspectionTypes" :key="t.value" :label="t.label" :value="t.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="版本" prop="version">
          <el-input v-model.trim="form.version" maxlength="16" />
        </el-form-item>
        <el-form-item label="适用物料">
          <el-select v-model="form.material" filterable clearable>
            <el-option v-for="o in materialList" :key="o.id" :label="o.name" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="适用产品">
          <el-select v-model="form.product" filterable clearable style="width: 100%">
            <el-option v-for="o in productList" :key="o.id" :label="o.name" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="是否启用">
          <el-switch v-model="form.is_active" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
      </template>
    </el-dialog>

    <!-- 检验项维护 -->
    <el-drawer v-model="itemsVisible" :title="`检验项 · ${current?.name || ''}`" size="min(920px, 100%)">
      <div class="item-toolbar">
        <el-button type="primary" size="small" :disabled="loadingItems" @click="openNewItem">添加检验项</el-button>
      </div>
      <el-table v-loading="loadingItems" :data="itemRows" border size="small">
        <el-table-column prop="seq" label="序号" width="60" />
        <el-table-column prop="item_name" label="检验项" min-width="110" />
        <el-table-column prop="spec" label="规格要求" min-width="120" />
        <el-table-column prop="nominal" label="目标值" width="90" />
        <el-table-column prop="lower_limit" label="下差" width="90" />
        <el-table-column prop="upper_limit" label="上差" width="90" />
        <el-table-column prop="tool" label="检具" min-width="90" />
        <el-table-column prop="method" label="检验方法" min-width="110" />
        <el-table-column label="操作" width="70" fixed="right">
          <template #default="{ row }">
            <el-button link type="danger" @click="onDeleteItem(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-drawer>

    <el-dialog v-model="itemDialog" title="添加检验项" width="460px" append-to-body>
      <el-form :model="itemForm" label-width="90px">
        <el-form-item label="序号" required>
          <el-input-number v-model="itemForm.seq" :min="1" :precision="0" />
        </el-form-item>
        <el-form-item label="检验项名" required>
          <el-input v-model="itemForm.item_name" maxlength="64" />
        </el-form-item>
        <el-form-item label="规格要求">
          <el-input v-model="itemForm.spec" maxlength="128" />
        </el-form-item>
        <el-form-item label="目标值">
          <el-input-number v-model="itemForm.nominal" :precision="3" />
        </el-form-item>
        <el-form-item label="下差">
          <el-input-number v-model="itemForm.lower_limit" :precision="3" />
        </el-form-item>
        <el-form-item label="上差">
          <el-input-number v-model="itemForm.upper_limit" :precision="3" />
        </el-form-item>
        <el-form-item label="检具">
          <el-input v-model="itemForm.tool" maxlength="64" />
        </el-form-item>
        <el-form-item label="检验方法">
          <el-input v-model="itemForm.method" maxlength="128" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="itemDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSaveItem">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import {
  createStandard, createStandardItem, deleteStandardItem,
  inspectionTypes, listStandardItems, listStandards, updateStandard
} from '@/api/quality'
import { materialOptions, productOptions } from '@/api/masterdata'

const loading = ref(false)
const saving = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const query = ref({})
const productList = ref([])
const materialList = ref([])

const searchFields = ref([
  { prop: 'search', label: '关键字', placeholder: '标准编码/名称' },
  { prop: 'standard_type', label: '检验类型', type: 'select', options: inspectionTypes },
  { prop: 'is_active', label: '状态', type: 'select',
    options: [{ value: true, label: '启用' }, { value: false, label: '停用' }] }
])

const columns = [
  { prop: 'code', label: '标准编码', width: 140 },
  { prop: 'name', label: '标准名称' },
  { prop: 'standard_type_display', label: '检验类型', width: 110 },
  { prop: 'version', label: '版本', width: 90 },
  { prop: 'material_name', label: '适用物料', width: 130 },
  { prop: 'product_name', label: '适用产品', width: 130 },
  { prop: 'is_active', label: '状态', width: 80, slot: 'is_active' },
  { prop: 'actions', label: '操作', width: 180, fixed: 'right', slot: 'actions' }
]

const dialogVisible = ref(false)
const formRef = ref()
const standardForm = ({
  id = null, code = '', name = '', standard_type = '', version = 'V1.0',
  material = null, product = null, is_active = true
} = {}) => ({ id, code, name, standard_type, version, material, product, is_active })
const form = reactive(standardForm())
const rules = {
  code: [{ required: true, message: '请输入标准编码', trigger: 'blur' }],
  name: [{ required: true, message: '请输入标准名称', trigger: 'blur' }],
  standard_type: [{ required: true, message: '请选择检验类型', trigger: 'change' }],
  version: [{ required: true, message: '请输入版本', trigger: 'blur' }]
}

const itemsVisible = ref(false)
const itemDialog = ref(false)
const current = ref(null)
const itemRows = ref([])
const loadingItems = ref(false)
const emptyItem = () => ({
  seq: 1, item_name: '', spec: '', tool: '', method: '',
  nominal: undefined, lower_limit: undefined, upper_limit: undefined
})
const itemForm = reactive(emptyItem())

async function load() {
  loading.value = true
  try {
    const data = await listStandards({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = (data.results || []).map(row => ({
      ...row,
      standard_type_display: row.standard_type_display || row.standard_type || '—'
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
  Object.assign(form, standardForm())
  dialogVisible.value = true
}
function openEdit(row) {
  Object.assign(form, standardForm(row))
  dialogVisible.value = true
}

async function onSave() {
  if (saving.value || !await formRef.value.validate().catch(() => false)) return
  saving.value = true
  try {
    const { id, ...payload } = form
    payload.material = form.material || null
    payload.product = form.product || null
    if (id) {
      await updateStandard(id, payload)
    } else {
      await createStandard(payload)
    }
    ElMessage.success('保存成功')
    dialogVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

async function onDelete(row) {
  await ElMessageBox.confirm(`确定停用标准「${row.name}」？`, '停用确认', { type: 'warning' })
  await updateStandard(row.id, { is_active: false })
  ElMessage.success('已停用')
  load()
}

async function openItems(row) {
  current.value = row
  itemsVisible.value = true
  itemRows.value = []
  loadingItems.value = true
  try {
    const data = await listStandardItems(row.id, { page_size: 200 })
    if (current.value?.id === row.id) itemRows.value = data.results || []
  } finally {
    if (current.value?.id === row.id) loadingItems.value = false
  }
}

function openNewItem() {
  const seq = itemRows.value.reduce((max, item) => Math.max(max, item.seq), 0) + 1
  Object.assign(itemForm, emptyItem(), { seq })
  itemDialog.value = true
}

async function onSaveItem() {
  if (saving.value || !current.value) return
  if (!itemForm.seq) return ElMessage.warning('请输入序号')
  if (!itemForm.item_name.trim()) return ElMessage.warning('请输入检验项名')
  const { lower_limit, upper_limit } = itemForm
  if (lower_limit != null && upper_limit != null && lower_limit > upper_limit) {
    return ElMessage.warning('下差不能大于上差')
  }
  saving.value = true
  try {
    await createStandardItem(current.value.id, { ...itemForm, item_name: itemForm.item_name.trim() })
    ElMessage.success('已添加')
    itemDialog.value = false
    await openItems(current.value)
  } finally {
    saving.value = false
  }
}

async function onDeleteItem(row) {
  await ElMessageBox.confirm(`删除检验项「${row.item_name}」？`, '删除确认', { type: 'warning' })
  await deleteStandardItem(row.id)
  await openItems(current.value)
}

onMounted(async () => {
  load()
  const [materials, products] = await Promise.all([materialOptions(), productOptions()])
  materialList.value = materials
  productList.value = products
})
</script>

<style scoped>
.item-toolbar {
  margin-bottom: 12px;
}
</style>
