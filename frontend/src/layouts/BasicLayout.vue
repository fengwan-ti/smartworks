<template>
  <el-container class="layout" @keydown.esc="navOpen = false">
    <button v-if="navOpen" class="nav-scrim" type="button" aria-label="关闭菜单" @click="navOpen = false" />
    <el-aside id="main-nav" width="208px" class="layout-aside" :class="{ open: navOpen }">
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
        unique-opened
        @select="navOpen = false"
        :background-color="forgeTheme ? '#152024' : '#1f3864'"
        :text-color="forgeTheme ? '#c3ccc7' : '#c9d3e6'"
        :active-text-color="forgeTheme ? '#ffcf83' : '#ffffff'"
      >
        <template v-for="({ item, heading }) in menus" :key="item.code">
          <li v-if="heading" class="nav-heading" role="presentation">{{ heading }}</li>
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
        <button type="button" class="nav-toggle" aria-label="导航菜单" aria-controls="main-nav"
          :aria-expanded="navOpen" @click="navOpen = !navOpen">
          <el-icon><Fold v-if="navOpen" /><Expand v-else /></el-icon>
        </button>
        <span class="layout-title">
          <span v-if="parentName" class="nav-parent">{{ parentName }} <span aria-hidden="true">/</span></span>
          {{ route.meta.title || '' }}
        </span>
        <div class="layout-tools">
          <label class="motion-pref">
            <span>{{ systemReduced ? '系统减动' : '界面动效' }}</span>
            <el-switch size="small" :model-value="!reducedMotion" :disabled="systemReduced"
              aria-label="界面动效" @change="setMotion" />
          </label>
          <button type="button" class="theme-toggle" :aria-label="forgeTheme ? '经典浅色' : '机械朋克'" @click="toggleTheme">
            <el-icon><Sunny v-if="forgeTheme" /><Setting v-else /></el-icon>
            <span>{{ forgeTheme ? '经典浅色' : '机械朋克' }}</span>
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
            <span class="user-name">{{ userStore.displayName }}</span>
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

      <el-main ref="main" class="layout-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/store/user'
import AvatarView from '@/components/AvatarView.vue'
import { forgeTheme, reducedMotion, setMotion, systemReduced, toggleTheme } from '@/composables/useMotion'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const main = ref()
const navOpen = ref(false)
const groups = [
  ['生产作业', ['order', 'planning', 'production', 'quality']],
  ['车间保障', ['inventory', 'logistics', 'equipment']],
  ['基础配置', ['masterdata', 'process', 'system']]
]
const order = ['dashboard', ...groups.flatMap(([, keys]) => keys)]
// 只排列当前账号已有的目录，保留后端动态菜单与自定义项目。
const menus = computed(() => {
  const entries = userStore.menus.map(item => {
    const key = (item.children?.[0]?.path || item.path || '').split('/').filter(Boolean)[0]
    const rank = order.indexOf(key)
    const section = groups.find(([, keys]) => keys.includes(key))?.[0]
    return { item, section, rank: rank < 0 ? order.length : rank }
  }).sort((a, b) => a.rank - b.rank)
  return entries.map(({ item, section }, i) => ({
    item,
    heading: section && section !== entries[i - 1]?.section ? section : ''
  }))
})
const parentName = computed(() => userStore.menus.find(menu =>
  menu.children?.some(child => child.path === route.path))?.name)
watch(() => route.path, () => {
  navOpen.value = false
  main.value?.$el?.scrollTo(0, 0)
}, { flush: 'post' })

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
  overflow-x: hidden;
}
.nav-heading {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 17px 16px 8px;
  color: var(--subtle, #c9d3e6);
  font-size: 11px;
  letter-spacing: 2px;
}
.nav-heading::after {
  content: '';
  flex: 1;
  border-top: 1px solid var(--edge, #49608a);
}
.nav-parent {
  color: var(--subtle, #64748b);
  font-weight: 400;
  font-size: 13px;
}
.nav-parent span { margin: 0 11px; opacity: .65; }
.nav-toggle, .nav-scrim { display: none; }
.layout-logo {
  position: sticky;
  top: 0;
  z-index: 2;
  background: #1f3864;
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
@media (max-width: 940px) {
  .layout-aside {
    position: fixed;
    inset: 0 auto 0 0;
    z-index: 101;
    display: none;
  }
  .layout-aside.open { display: block; }
  .nav-scrim {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 100;
    border: none;
    background: #091013a8;
  }
  .nav-toggle {
    display: inline-flex;
    padding: 7px;
    margin-right: 4px;
    font-size: 20px;
    color: var(--sw-primary);
    background: none;
    border: 0;
    cursor: pointer;
  }
  .nav-parent { display: none; }
}
@media (max-width: 630px) {
  .motion-pref span, .theme-toggle span, .user-name { display: none; }
  .layout-tools { gap: 6px; margin-right: 8px; }
  .layout-header { padding-inline: 7px; }
  .layout-title { white-space: nowrap; }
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
