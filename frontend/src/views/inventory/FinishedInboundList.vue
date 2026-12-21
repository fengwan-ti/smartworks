<template>
  <div class="sw-page">
    <div class="sw-card">
      <SearchForm
        :fields="searchFields"
        :loading="loading"
        @search="onSearch"
        @reset="onReset"
      >
        <el-button type="primary" @click="openCreate">新建成品入库单</el-button>
      </SearchForm>

      <BaseTable :columns="columns" :rows="rows" :total="total" @change="onPageChange">
        <template #qty="{ row }">
          <b>{{ row.qty }}</b>
        </template>
        <template #status="{ row }">
          <el-tag :type="row.status === 'confirmed' ? 'success' : 'info'" size="small" effect="light">
            {{ row.status_label || row.status }}
          </el-tag>
        </template>
        <template #actions="{ row }">
          <el-button
            v-if="row.status === 'draft'"
            link
            type="primary"
            @click="onConfirm(row)"
          >
            确认入库
          </el-button>
          <span v-else class="sw-muted">已入账</span>
        </template>
      </BaseTable>

      <el-alert
        class="sw-tip"
        type="info"
        :closable="false"
        show-icon
        title="成品批次由工单号自动生成，不用手工先建"
        description="建单时可以不选批次：系统会按「FG-工单号」自动生成或复用成品批次。确认入库后写一条 inbound 库存流水，批次结余增加；之后发货从这里扣减。"
      />
    </div>

    <el-dialog v-model="dialogVisible" title="新建成品入库单" width="560px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="110px">
        <el-form-item label="产品" prop="product">
          <el-select
            v-model="form.product"
            filterable
            placeholder="请选择产品"
            style="width: 100%"
            @change="onProductChange"
          >
            <el-option
              v-for="o in productList"
              :key="o.id"
              :label="`${o.code} ${o.name}`"
              :value="o.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="数量" prop="qty">
          <el-input-number v-model="form.qty" :min="0.001" :precision="3" style="width: 200px" />
        </el-form-item>
        <el-form-item label="工单号">
          <el-input v-model="form.work_order_code" placeholder="如 WO202611-0013（用于自动生成成品批次）" />
        </el-form-item>
        <el-form-item label="入库仓库" prop="warehouse">
          <el-select v-model="form.warehouse" style="width: 100%">
            <el-option v-for="o in warehouseList" :key="o.id" :label="o.name" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="入库日期">
          <el-date-picker
            v-model="form.inbound_date"
            type="date"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="检验单号">
          <el-input v-model="form.inspection_code" placeholder="留空则不校验检验结果" />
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
 * 成品入库页（补齐占位页）。
 *
 * 之前这个功能只能靠接口调：完工后没有界面能建成品入库单，
 * 结果是「成品入库 0 张、发货 0 张」，整条链的最后一段在界面上是空的。
 *
 * 建单不要求选批次 —— 成品批次在完工后才有，
 * 由后端按「FG-工单号」自动生成（见 inventory/serializers_finished.py）。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import SearchForm from '@/components/SearchForm.vue'
import BaseTable from '@/components/BaseTable.vue'
import {
  confirmFinishedInbound,
  listFinishedInbounds,
  warehouseOptions
} from '@/api/inventory'
import { productOptions } from '@/api/masterdata'
import { createFinishedInbound } from '@/api/inventory'

const loading = ref(false)
const saving = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const query = ref({})
const dialogVisible = ref(false)
const formRef = ref(null)
const productList = ref([])
const warehouseList = ref([])

const searchFields = ref([
  { prop: 'search', label: '关键字', placeholder: '单号 / 批次 / 工单号' },
  {
    prop: 'status',
    label: '状态',
    type: 'select',
    options: [
      { value: 'draft', label: '草稿' },
      { value: 'confirmed', label: '已确认' }
    ]
  }
])

const columns = [
  { prop: 'code', label: '入库单号', width: 170 },
  { prop: 'batch_no', label: '成品批次', width: 170 },
  { prop: 'product_code', label: '产品编码', width: 130 },
  { prop: 'product_name', label: '产品名称', minWidth: 140 },
  { prop: 'qty', label: '数量', width: 100, slot: 'qty' },
  { prop: 'warehouse_name', label: '仓库', width: 140 },
  { prop: 'work_order_code', label: '工单号', width: 150 },
  { prop: 'inbound_date', label: '入库日期', width: 120 },
  { prop: 'status', label: '状态', width: 100, slot: 'status' },
  { prop: 'actions', label: '操作', width: 120, slot: 'actions' }
]

const emptyForm = () => ({
  product: null,
  qty: 1,
  work_order_code: '',
  warehouse: null,
  inbound_date: new Date().toISOString().slice(0, 10),
  inspection_code: '',
  remark: ''
})

const form = reactive(emptyForm())

const rules = {
  product: [{ required: true, message: '请选择产品', trigger: 'change' }],
  qty: [{ required: true, message: '请填数量', trigger: 'blur' }],
  warehouse: [{ required: true, message: '请选择仓库', trigger: 'change' }]
}

async function load() {
  loading.value = true
  try {
    const data = await listFinishedInbounds({ page: page.value, page_size: pageSize.value, ...query.value })
    rows.value = data.results || []
    total.value = data.count || 0
  } catch (e) {
    ElMessage.error('成品入库列表加载失败')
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

function onProductChange() {
  // 占位：产品变了不影响其它字段，保留函数便于以后按产品带出默认仓库
}

function openCreate() {
  Object.assign(form, emptyForm())
  if (warehouseList.value.length) {
    // 默认选成品仓（编码含 FG）
    const fg = warehouseList.value.find((w) => (w.code || '').includes('FG'))
    form.warehouse = fg ? fg.id : warehouseList.value[0].id
  }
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
  try {
    await createFinishedInbound({ ...form })
    ElMessage.success('已建单，记得点「确认入库」才会入账')
    dialogVisible.value = false
    load()
  } catch (e) {
    // 拦截器已提示
  } finally {
    saving.value = false
  }
}

async function onConfirm(row) {
  try {
    await confirmFinishedInbound(row.id)
    ElMessage.success('已入账')
    load()
  } catch (e) {
    // 已提示（常见原因：检验未通过、数量超检验合格数）
  }
}

onMounted(async () => {
  await load()
  try {
    const [products, whs] = await Promise.all([productOptions(), warehouseOptions()])
    productList.value = Array.isArray(products) ? products : products.results || []
    warehouseList.value = Array.isArray(whs) ? whs : whs.results || []
  } catch (e) {
    console.error('[FinishedInboundList] 下拉选项加载失败', e)
  }
})
</script>

<style scoped>
.sw-muted {
  color: #a0a4ab;
  font-size: 12px;
}
.sw-tip {
  margin-top: 12px;
}
</style>
