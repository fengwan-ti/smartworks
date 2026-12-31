<template>
  <div class="sw-page">
    <div class="sw-card">
      <el-result icon="info" :title="title" sub-title="暂未开放">
        <template #extra>
          <el-button type="primary" @click="$router.push('/dashboard')">返回工作台</el-button>
        </template>
      </el-result>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const title = computed(() => route.meta.title || '功能建设中')
</script>
