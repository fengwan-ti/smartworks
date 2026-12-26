<template>
  <el-container class="layout">
    <el-aside width="210px" class="layout-aside">
      <router-link class="layout-logo" to="/dashboard">
        <svg v-if="forgeTheme" width="34" height="34" viewBox="-20 -20 40 40" aria-hidden="true">
          <g fill="currentColor">
            <path v-for="i in 12" :key="i" :transform="'rotate('+ i * 30 +')'" d="M-3-13 -2-19 2-19 3-13Z"/>
            <circle r="14" fill="none" stroke="currentColor" stroke-width="4"/>
            <path fill-rule="evenodd" d="M0-10 9-5V5L0 10 -9 5V-5Z M0-5 4-2V2L0 5 -4 2V-2Z"/>
          </g>
        </svg>
        SmartWorks
      </router-link>
      <el-menu
        :default-active="route.path"
        router
        :background-color="forgeTheme ? '#152024' : '#1f3864'"
        :text-color="forgeTheme ? '#c3ccc7' : '#c9d3e6'"
        :active-text-color="forgeTheme ? '#ffcf83' : '#ffffff'"
      >
        <template v-for="item in menus" :key="item.code">
          <el-sub-menu v-if="item.children && item.children.length" :index="item.code">
            <template #title>
              <el-icon v-if="item.icon"><component :is="item.icon" /></el-icon>
              <span>{{ item.name }}</span>
            </template>
            <el-menu-item
              v-for="child in item.children"
              :key="child.code"
              :index="child.path"
            >
              {{ child.name }}
            </el-menu-item>
          </el-sub-menu>
          <el-menu-item v-else :index="item.path">
            <el-icon v-if="item.icon"><component :is="item.icon" /></el-icon>
            <span>{{ item.name }}</span>
          </el-menu-item>
        </template>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="layout-header">
        <span class="layout-title">{{ route.meta.title || '' }}</span>
        <div class="layout-tools">
          <label class="motion-pref" :title="systemReduced ? '已跟随系统减弱动态效果' : '控制装饰动效，保留手动回放'">
            <span>{{ systemReduced ? '系统减动' : '界面动效' }}</span>
            <el-switch size="small" :model-value="!reducedMotion" :disabled="systemReduced"
              aria-label="界面动效" @change="setMotion" />
          </label>
          <button type="button" class="theme-toggle" @click="toggleTheme">
            <el-icon><Sunny v-if="forgeTheme" /><Setting v-else /></el-icon>
            {{ forgeTheme ? '经典浅色' : '机械朋克' }}
          </button>
        </div>
        <el-dropdown @command="onCommand">
          <span class="layout-user">
            <AvatarView
              v-if="userStore.user"
              :style-key="userStore.user.avatar_style || 'avataaars'"
              :config="userStore.user.avatar_config || {}"
              :size="26"
              class="layout-avatar"
            />
            {{ userStore.displayName }}
            <el-icon><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="profile">个人信息</el-dropdown-item>
              <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>

      <el-main class="layout-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/store/user'
import AvatarView from '@/components/AvatarView.vue'
import { forgeTheme, reducedMotion, setMotion, systemReduced, toggleTheme } from '@/composables/useMotion'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

// 菜单完全由后端驱动：加岗位只改数据库，不改前端
const menus = computed(() => userStore.menus)

onMounted(async () => {
  if (!userStore.user) {
    try {
      await userStore.fetchMe()
    } catch (e) {
      userStore.reset()
      router.push('/login')
    }
  }
})

async function onCommand(command) {
  if (command === 'logout') {
    await userStore.logout()
    ElMessage.success('已退出登录')
    router.push('/login')
  } else if (command === 'profile') {
    router.push('/system/profile')
  }
}
</script>

<style scoped>
.layout {
  height: 100%;
}
.layout-aside {
  background: #1f3864;
  overflow-y: auto;
}
.layout-logo {
  text-decoration: none;
  gap: 10px;
  height: 56px;
  color: #fff;
  font-size: 17px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  letter-spacing: 1px;
}
.layout-header {
  height: 56px;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #e6e8eb;
}
.layout-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--sw-primary);
}
.layout-tools, .motion-pref, .theme-toggle {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  white-space: nowrap;
}
.layout-tools {
  margin-left: auto;
  margin-right: 20px;
  gap: 18px;
  color: #52667c;
}
.theme-toggle {
  background: transparent;
  color: inherit;
  border: 1px solid #ccd4dd;
  border-radius: 4px;
  padding: 6px 10px;
  cursor: pointer;
}
.theme-toggle:hover { color: #197c88; }
@media (max-width: 760px) {
  .motion-pref span { display: none; }
  .layout-tools { gap: 6px; margin-right: 8px; }
  .layout-header { padding-inline: 7px; }
}
.layout-avatar {
  margin-right: 6px;
}
.layout-user {
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
}
.layout-main {
  padding: 0;
  background: var(--sw-page-bg);
  overflow-y: auto;
}
</style>
