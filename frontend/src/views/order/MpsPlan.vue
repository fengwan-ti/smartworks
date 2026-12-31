<template>
  <div class="sw-page">
    <el-card shadow="never">
      <div class="actions">
        <span>计划期</span>
        <el-date-picker v-model="period" type="date" value-format="YYYY-MM-DD" placeholder="计划期" style="width: 165px; flex: none" />
        <el-button type="primary" :loading="generating" @click="generate">从已确认订单生成</el-button>
        <el-button :loading="loading" @click="load()">刷新</el-button>
      </div>
      <el-table v-loading="loading" :data="rows" border stripe row-key="id" :current-row-key="current?.id"
        highlight-current-row @row-click="selectMps">
        <el-table-column prop="code" label="MPS 编码" width="160" />
        <el-table-column prop="period" label="计划期" width="120" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="row.status === 'confirmed' ? 'success' : 'info'">
              {{ row.status === 'confirmed' ? '已确认' : row.status === 'draft' ? '草稿' : row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="items_count" label="明细数" width="90" align="center" />
        <el-table-column prop="remark" label="备注" min-width="160" />
        <el-table-column label="生成时间" width="176">
          <template #default="{ row }">{{ row.created_at?.replace('T', ' ').slice(0,16) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }"><el-button link type="primary" @click.stop="selectMps(row)">明细</el-button></template>
        </el-table-column>
      </el-table>
      <el-pagination v-if="total > pageSize" layout="total, prev, pager, next" :total="total"
        :current-page="page" :page-size="pageSize" @current-change="changePage" />

      <template v-if="current">
        <div class="kit-bar">
          <strong>{{ current.code }} · 计划明细</strong>
          <el-button type="primary" :disabled="!current.items?.length" :loading="checking" @click="checkKit">齐套检查</el-button>
        </div>
        <el-table :data="current.items || []" border size="small">
          <el-table-column prop="product_code" label="产品编码" width="130" />
          <el-table-column prop="product_name" label="产品" width="130" />
          <el-table-column prop="qty" label="计划数量" align="right" width="120" />
          <el-table-column label="来源" min-width="100">
            <template #default="{ row }">{{ sources[row.source] || row.source }}</template>
          </el-table-column>
        </el-table>

        <template v-if="kitResult">
          <el-alert
            :type="kitResult.ready ? 'success' : 'error'"
            :title="kitResult.ready ? '物料齐套' : '物料短缺'"
            :closable="false" show-icon style="margin: 12px 0"
          />
          <el-table :data="kitResult.items || []" border size="small">
            <el-table-column prop="material_code" label="物料编码" width="130" />
            <el-table-column prop="material_name" label="物料" width="140" />
            <el-table-column prop="required_qty" label="需求" align="right" />
            <el-table-column prop="available_qty" label="可用" align="right" />
            <el-table-column label="缺口" align="right">
              <template #default="{ row }">
                <span :class="{ danger: Number(row.shortage_qty) > 0 }">{{ row.shortage_qty }}</span>
              </template>
            </el-table-column>
          </el-table>
        </template>
      </template>
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { checkKit as runKitCheck, fetchMpsList, mpsFromOrders } from '@/api/order'

const loading = ref(false)
const checking = ref(false)
const generating = ref(false)
const page = ref(1)
const pageSize = 8
const total = ref(0)
const sources = { order: '订单', forecast: '预测', manual: '手工录入' }
let latestRequest = 0
let kitRequest = 0
const rows = ref([])
const current = ref(null)
const kitResult = ref(null)
const period = ref(new Date().toLocaleDateString('sv-SE'))

async function load(preferredId = current.value?.id) {
  const id = ++latestRequest
  loading.value = true
  try {
    const data = await fetchMpsList({ page: page.value, page_size: pageSize, ordering: '-created_at' })
    if (id !== latestRequest) return
    rows.value = data.results || []
    total.value = data.count || 0
    selectMps(rows.value.find(row => row.id === preferredId) || rows.value[0] || null)
  } finally {
    if (id === latestRequest) loading.value = false
  }
}

function changePage(number) {
  page.value = number
  load()
}

async function generate() {
  if (!period.value) { ElMessage.warning('请选择计划期'); return }
  generating.value = true
  try {
    const mps = await mpsFromOrders({ period: period.value })
    ElMessage.success(`已生成 ${mps.code}`)
    page.value = 1
    await load(mps.id)
  } finally {
    generating.value = false
  }
}

function selectMps(row) {
  if (current.value === row) return
  kitRequest++
  checking.value = false
  current.value = row
  kitResult.value = null
}

async function checkKit() {
  if (!current.value) { ElMessage.warning('先选一条 MPS'); return }
  const id = ++kitRequest
  checking.value = true
  kitResult.value = null
  try {
    const result = await runKitCheck(current.value.id)
    if (id === kitRequest) kitResult.value = result
  } finally {
    if (id === kitRequest) checking.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.actions, .kit-bar { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
.actions { margin-bottom: 14px; font-size: 14px; }
.actions .el-button + .el-button { margin-left: 0; }
.kit-bar { justify-content: space-between; margin: 20px 0 12px; color: var(--sw-primary); font-size: 14px; }
.el-pagination { justify-content: flex-end; margin-top: 12px; }
.danger { color: var(--el-color-danger); font-weight: 600; }
</style>
