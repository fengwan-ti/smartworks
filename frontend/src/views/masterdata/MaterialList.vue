<template>
  <div class="sw-page">
    <div class="sw-card">
      <SearchForm
        :fields="searchFields"
        :loading="loading"
        @search="onSearch"
        @reset="onReset"
      >
        <el-button type="primary" @click="openCreate">新增物料</el-button>
      </SearchForm>

      <BaseTable :columns="columns" :rows="rows" :total="total" @change="onPageChange">
        <template #category="{ row }">
          <el-tag size="small" effect="plain">{{ row.category_display || row.category }}</el-tag>
        </template>
        <template #safety_stock="{ row }">
          {{ row.safety_stock }} {{ row.uom }}
        </template>
        <template #status="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small" effect="light">
            {{ row.is_active ? '启用' : '停用' }}
          </el-tag>
        </template>
        <template #actions="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" @click="onDelete(row)">删除</el-button>
        </template>
      </BaseTable>
    </div>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑物料' : '新增物料'" width="540px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-form-item label="物料编码" prop="code">
          <el-input v-model="form.code" :disabled="Boolean(form.id)" placeholder="如 MT-45" />
        </el-form-item>
        <el-form-item label="物料名称" prop="name">
          <el-input v-model="form.name" placeholder="如 45 号钢" />
        </el-form-item>
        <el-form-item label="类别" prop="category">
          <el-select v-model="form.category" style="width: 100%">
            <el-option label="原材料" value="raw" />
            <el-option label="辅料" value="aux" />
            <el-option label="外购件" value="purchased" />
          </el-select>
        </el-form-item>
        <el-form-item label="规格">
          <el-input v-model="form.spec" placeholder="如 φ40×2000" />
        </el-form-item>
        <el-form-item label="单位">
          <el-input v-model="form.uom" style="width: 120px" placeholder="kg / 件" />
        </el-form-item>
        <el-form-item label="安全库存">
          <el-input-number v-model="form.safety_stock" :min="0" :precision="3" style="width: 180px" />
        </el-form-item>
        <el-form-item label="是否启用">
          <el-switch v-model="form.is_active" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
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
/**
 * 物料管理页（补齐占位页）。
 *
 * 为什么需要它：领料是按 BOM 展开的，BOM 明细引用的是物料编码。
 * 没有这一页，仓库管理员无法确认「系统里的物料和现场对得上」，
 * 也无法为新材料建档——而领料失败往往就是物料档缺失导致的。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import {
  createMaterial,
  deleteMaterial,
  listMaterials,
  updateMaterial
} from '@/api/masterdata'

const loading = ref(false)
const saving = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const query = ref({})
const dialogVisible = ref(false)
const formRef = ref(null)

const searchFields = ref([
  { prop: 'search', label: '关键字', placeholder: '编码 / 名称' },
  {
    prop: 'category',
    label: '类别',
    type: 'select',
    options: [
      { value: 'raw', label: '原材料' },
      { value: 'aux', label: '辅料' },
      { value: 'purchased', label: '外购件' }
    ]
  },
  {
    prop: 'is_active',
    label: '状态',
    type: 'select',
    options: [
      { value: true, label: '启用' },
      { value: false, label: '停用' }
    ]
  }
])

const columns = [
  { prop: 'code', label: '物料编码', width: 140 },
  { prop: 'name', label: '名称', minWidth: 160 },
  { prop: 'category', label: '类别', width: 100, slot: 'category' },
  { prop: 'spec', label: '规格', width: 140 },
  { prop: 'uom', label: '单位', width: 80 },
  { prop: 'safety_stock', label: '安全库存', width: 130, slot: 'safety_stock' },
  { prop: 'is_active', label: '状态', width: 90, slot: 'status' },
  { prop: 'actions', label: '操作', width: 130, slot: 'actions' }
]

const emptyForm = () => ({
  id: null,
  code: '',
  name: '',
  category: 'raw',
  spec: '',
  uom: 'kg',
  safety_stock: 0,
  is_active: true,
  remark: ''
})

const form = reactive(emptyForm())

const rules = {
  code: [{ required: true, message: '请填物料编码', trigger: 'blur' }],
  name: [{ required: true, message: '请填物料名称', trigger: 'blur' }],
  category: [{ required: true, message: '请选择类别', trigger: 'change' }]
}

async function load() {
  loading.value = true
  try {
    const data = await listMaterials({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = data.results || []
    total.value = data.count || 0
  } catch (e) {
    ElMessage.error('物料列表加载失败')
  } finally {
    loading.value = false
  }
}

function onSearch(values) {
  query.value = values || {}
  page.value = 1
  load()
}

function onReset() {
  query.value = {}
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

function openEdit(row) {
  Object.assign(form, emptyForm(), row)
  dialogVisible.value = true
}

async function onSave() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
  } catch (e) {
    return
  }
  saving.value = true
  const payload = { ...form }
  delete payload.id
  try {
    if (form.id) {
      await updateMaterial(form.id, payload)
      ElMessage.success('已保存')
    } else {
      await createMaterial(payload)
      ElMessage.success('已新增')
    }
    dialogVisible.value = false
    load()
  } catch (e) {
    // 拦截器已提示
  } finally {
    saving.value = false
  }
}

async function onDelete(row) {
  try {
    await ElMessageBox.confirm(`确定删除物料「${row.name}」吗？已入过库的物料建议改为停用。`, '确认删除', {
      type: 'warning'
    })
  } catch (e) {
    return
  }
  try {
    await deleteMaterial(row.id)
    ElMessage.success('已删除')
    load()
  } catch (e) {
    // 已提示
  }
}

onMounted(load)
</script>
