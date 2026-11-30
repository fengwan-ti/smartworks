<template>
  <div class="sw-page">
    <div class="sw-card">
      <SearchForm
        :fields="searchFields"
        :loading="loading"
        @search="onSearch"
        @reset="onReset"
      >
        <el-button type="primary" @click="openCreate">新增工位</el-button>
      </SearchForm>

      <BaseTable :columns="columns" :rows="rows" :total="total" @change="onPageChange">
        <template #agv_load_point="{ row }">
          <el-tag v-if="row.agv_load_point" size="small" type="warning" effect="plain">
            {{ row.agv_load_point }}
          </el-tag>
          <span v-else class="sw-muted">未设装卸点</span>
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

      <el-alert
        class="sw-tip"
        type="info"
        :closable="false"
        show-icon
        title="装卸点决定 AGV 能去哪些工位"
        description="工位上的「AGV 装卸点」必须填路网节点编号（如 N013）。排产派生搬运任务时，就是用这个编号把「工序」和「路网」连起来的；留空则该工位的搬运任务无法自动生成。"
      />
    </div>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑工位' : '新增工位'" width="520px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="104px">
        <el-form-item label="工位编码" prop="code">
          <el-input v-model="form.code" :disabled="Boolean(form.id)" placeholder="如 ST-CNC-01" />
        </el-form-item>
        <el-form-item label="工位名称" prop="name">
          <el-input v-model="form.name" placeholder="如 1#数控车床" />
        </el-form-item>
        <el-form-item label="所属车间" prop="workshop">
          <el-select v-model="form.workshop" style="width: 100%" placeholder="请选择">
            <el-option v-for="o in workshopList" :key="o.id" :label="o.name" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="AGV 装卸点">
          <el-input v-model="form.agv_load_point" placeholder="路网节点编号，如 N013" />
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
 * 车间工位页（补齐占位页）。
 *
 * 这一页的重点不是增删改，而是把「工位 → AGV 装卸点」这个接缝摆到明面上：
 * 排产派生搬运任务时用的是 workstation.agv_load_point，
 * 它为空就等于这个工位在物流系统里不存在。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import {
  createWorkstation,
  deleteWorkstation,
  listWorkstations,
  listWorkshops,
  updateWorkstation
} from '@/api/masterdata'

const loading = ref(false)
const saving = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const query = ref({})
const workshopList = ref([])
const dialogVisible = ref(false)
const formRef = ref(null)

const searchFields = ref([
  { prop: 'search', label: '关键字', placeholder: '编码 / 名称' },
  { prop: 'workshop', label: '车间', type: 'select', options: [] }
])

const columns = [
  { prop: 'code', label: '工位编码', width: 150 },
  { prop: 'name', label: '工位名称', minWidth: 160 },
  { prop: 'workshop_name', label: '所属车间', width: 140 },
  { prop: 'agv_load_point', label: 'AGV 装卸点', width: 130, slot: 'agv_load_point' },
  { prop: 'is_active', label: '状态', width: 90, slot: 'status' },
  { prop: 'actions', label: '操作', width: 130, slot: 'actions' }
]

const emptyForm = () => ({
  id: null,
  code: '',
  name: '',
  workshop: null,
  agv_load_point: '',
  is_active: true,
  remark: ''
})

const form = reactive(emptyForm())

const rules = {
  code: [{ required: true, message: '请填工位编码', trigger: 'blur' }],
  name: [{ required: true, message: '请填工位名称', trigger: 'blur' }],
  workshop: [{ required: true, message: '请选择车间', trigger: 'change' }]
}

async function load() {
  loading.value = true
  try {
    const data = await listWorkstations({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = data.results || []
    total.value = data.count || 0
  } catch (e) {
    ElMessage.error('工位列表加载失败')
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
      await updateWorkstation(form.id, payload)
      ElMessage.success('已保存')
    } else {
      await createWorkstation(payload)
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
    await ElMessageBox.confirm(`确定删除工位「${row.name}」吗？`, '确认删除', { type: 'warning' })
  } catch (e) {
    return
  }
  try {
    await deleteWorkstation(row.id)
    ElMessage.success('已删除')
    load()
  } catch (e) {
    // 已提示
  }
}

onMounted(async () => {
  await load()
  try {
    const list = await listWorkshops({ page_size: 100 })
    workshopList.value = list.results || []
    searchFields.value[1].options = workshopList.value.map((x) => ({ value: x.id, label: x.name }))
  } catch (e) {
    console.error('[WorkstationList] 车间选项加载失败', e)
  }
})
</script>

<style scoped>
.sw-muted {
  color: #a0a4ab;
}
.sw-tip {
  margin-top: 12px;
}
</style>
