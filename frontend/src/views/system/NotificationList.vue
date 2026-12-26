<template>
  <div class="sw-page">
    <div class="sw-card">
      <div class="bar">
        <div class="left">
          <el-radio-group v-model="scope" aria-label="通知状态" @change="onPage(1)">
            <el-radio-button value="unread">未读 <b v-if="unread">({{ unread }})</b></el-radio-button>
            <el-radio-button value="all">全部</el-radio-button>
          </el-radio-group>
        </div>
        <div class="right">
          <el-button :disabled="!unread" type="primary" plain @click="onReadAll">
            全部标记已读
          </el-button>
        </div>
      </div>

      <el-empty v-if="!loading && !rows.length" :description="scope === 'unread' ? '暂无未读通知' : '暂无通知'" />

      <div v-else v-loading="loading" class="list">
        <div v-for="n in rows" :key="n.id" :class="['item', { unread: !n.is_read }]">
          <div class="dot"></div>
          <div class="body">
            <div class="title-row">
              <span class="title">{{ n.title }}</span>
              <el-tag size="small" effect="plain" class="biz">{{ n.biz_type || '系统' }}</el-tag>
              <span class="time">{{ formatTime(n.created_at) }}</span>
            </div>
            <div v-if="n.content" class="content">{{ n.content }}</div>
          </div>
          <div class="ops">
            <el-button v-if="!n.is_read" link type="primary" @click="onRead(n)">标记已读</el-button>
            <span v-else class="done">已读</span>
          </div>
        </div>
      </div>

      <el-pagination
        v-if="total > pageSize"
        class="pager"
        layout="total, prev, pager, next"
        :total="total"
        :current-page="page"
        :page-size="pageSize"
        @current-change="onPage"
      />
    </div>
  </div>
</template>

<script setup>
/**
 * 通知页（只读 + 标记已读）。
 *
 * 为什么不能新建：通知由业务侧产生（派工、报警、待检），
 * 允许手工新建会让"通知"变成留言板，失去提醒的语义。
 */
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  listNotifications,
  markAllRead,
  markRead,
  unreadCount
} from '@/api/core'

const loading = ref(false)
const rows = ref([])
const total = ref(0)
const unread = ref(0)
const page = ref(1)
const pageSize = ref(20)
const scope = ref('unread')

function formatTime(t) {
  if (!t) return ''
  return String(t).replace('T', ' ').slice(0, 19)
}

async function reload() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (scope.value === 'unread') params.is_read = false
    const data = await listNotifications(params)
    rows.value = (data && data.results) || []
    total.value = (data && data.count) || 0
    const u = await unreadCount()
    unread.value = (u && u.unread) || 0
  } catch (e) {
    console.error('[NotificationList] 加载失败', e)
  } finally {
    loading.value = false
  }
}

async function onRead(n) {
  try {
    await markRead(n.id)
    ElMessage.success('已标记已读')
    if (scope.value === 'unread' && rows.value.length === 1 && page.value > 1) page.value--
    await reload()
  } catch (e) {
    console.error('[NotificationList] 标记失败', e)
  }
}

async function onReadAll() {
  try {
    const r = await markAllRead()
    if (scope.value === 'unread') page.value = 1
    ElMessage.success(`已标记 ${(r && r.updated) || 0} 条为已读`)
    await reload()
  } catch (e) {
    console.error('[NotificationList] 全部标记失败', e)
  }
}

function onPage(p) {
  page.value = p
  reload()
}

onMounted(reload)
</script>

<style scoped>
.bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--el-border-color-light);
  margin-bottom: 6px;
}
.bar .left {
  display: flex;
  align-items: center;
  gap: 12px;
}
.list { min-height: 100px; }
.list .item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 12px;
  border-bottom: 1px dashed var(--el-border-color-lighter);
}
.list .item.unread {
  background: var(--el-fill-color-light);
  box-shadow: inset 3px 0 var(--el-color-warning);
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-top: 7px;
  background: var(--el-border-color);
  flex: 0 0 auto;
}
.item.unread .dot {
  background: var(--el-color-warning);
}
.body {
  flex: 1;
  min-width: 0;
}
.title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.title {
  font-size: 14px;
  font-weight: 600;
  color: var(--sw-primary);
}
.item.unread .title {
  color: var(--el-text-color-primary);
}
.biz {
  font-size: 11px;
}
.time {
  margin-left: auto;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.content {
  margin-top: 4px;
  font-size: 13px;
  color: var(--el-text-color-regular);
  line-height: 1.6;
}
.ops {
  flex: 0 0 auto;
}
.done {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.pager {
  margin-top: 14px;
  justify-content: flex-end;
}
</style>
