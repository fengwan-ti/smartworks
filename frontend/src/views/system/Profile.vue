<template>
  <div class="sw-page">
    <el-row :gutter="14">
      <!-- 左：头像捏脸 -->
      <el-col :xs="24" :sm="24" :lg="15">
        <div class="sw-card">
          <div class="card-title">
            <span>我的头像</span>
          </div>
          <AvatarPicker
            v-model:style-key="styleKey"
            v-model:config="config"
          />
          <div class="save-row">
            <el-button @click="onRandomAll">随机头像</el-button>
            <el-button type="primary" :loading="saving" @click="onSaveAvatar">保存头像</el-button>
          </div>
        </div>
      </el-col>

      <!-- 右：账号信息 + 改密码 -->
      <el-col :xs="24" :sm="24" :lg="9">
        <div class="sw-card">
          <div class="card-title"><span>账号</span></div>
          <div class="me">
            <AvatarView :style-key="styleKey" :config="config" :size="52" />
            <div class="me-info">
              <div class="me-name">{{ user.name || user.username }}</div>
              <div class="me-sub">{{ user.username }}
                <template v-if="user.roles && user.roles.length">
                  ｜{{ user.roles.map((r) => r.name).join('、') }}
                </template>
              </div>
            </div>
          </div>
          <el-descriptions :column="1" size="small" border class="me-desc">
            <el-descriptions-item label="部门">{{ user.department || '—' }}</el-descriptions-item>
            <el-descriptions-item label="岗位">{{ user.position || '—' }}</el-descriptions-item>
            <el-descriptions-item label="工号">{{ user.employee_no || '—' }}</el-descriptions-item>
          </el-descriptions>
        </div>

        <div class="sw-card">
          <div class="card-title"><span>修改密码</span></div>
          <el-form ref="pwdRef" :model="pwd" :rules="pwdRules" label-width="86px" size="default">
            <el-form-item label="原密码" prop="old_password">
              <el-input v-model="pwd.old_password" type="password" show-password />
            </el-form-item>
            <el-form-item label="新密码" prop="new_password">
              <el-input v-model="pwd.new_password" type="password" show-password />
            </el-form-item>
            <el-form-item label="确认新密码" prop="confirm">
              <el-input v-model="pwd.confirm" type="password" show-password />
            </el-form-item>
          </el-form>
          <el-alert
            type="warning"
            :closable="false"
            show-icon
            title="修改后需重新登录"
          />
          <div class="save-row">
            <el-button type="primary" :loading="savingPwd" @click="onSavePwd">修改密码</el-button>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
/**
 * 个人中心。
 *
 * 为什么需要这一页：
 *   改头像和改密码不需要「系统管理」权限 —— 操作工也要能改自己头像。
 *   所以接口走 /core/me/（只操作 request.user），不走 users/{id}/（要 system:user 权限码）。
 *
 * 保存后会用返回的 payload 更新 Pinia，顶栏头像立刻跟着变，不用刷新页面。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import AvatarView from '@/components/AvatarView.vue'
import AvatarPicker from '@/components/AvatarPicker.vue'
import { saveMe } from '@/api/core'
import { useUserStore } from '@/store/user'
import { DEFAULT_STYLE, randomConfig, normalize } from '@/utils/avatar'

const userStore = useUserStore()
const user = computed(() => userStore.user || {})

const styleKey = ref(user.value.avatar_style || DEFAULT_STYLE)
const config = ref(normalize(styleKey.value, user.value.avatar_config))
const saving = ref(false)
const savingPwd = ref(false)
const pwdRef = ref(null)

const pwd = reactive({ old_password: '', new_password: '', confirm: '' })

const pwdRules = {
  old_password: [{ required: true, message: '请填原密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请填新密码', trigger: 'blur' },
    { min: 6, message: '至少 6 位', trigger: 'blur' }
  ],
  confirm: [
    { required: true, message: '请再输一次', trigger: 'blur' },
    {
      validator: (rule, value, cb) => {
        if (value !== pwd.new_password) cb(new Error('两次输入不一致'))
        else cb()
      },
      trigger: 'blur'
    }
  ]
}

function onRandomAll() {
  config.value = randomConfig(styleKey.value)
}

async function onSaveAvatar() {
  saving.value = true
  try {
    const data = await saveMe({
      avatar_style: styleKey.value,
      avatar_config: config.value
    })
    // 用返回的 payload 直接更新 store，顶栏头像立即生效
    if (data && data.user) {
      userStore.user = data.user
      userStore.menus = data.menus
      userStore.permissions = data.permissions
    }
    ElMessage.success('头像已保存')
  } catch (e) {
    // 拦截器已提示
  } finally {
    saving.value = false
  }
}

async function onSavePwd() {
  if (!pwdRef.value) return
  try {
    await pwdRef.value.validate()
  } catch (e) {
    return
  }
  savingPwd.value = true
  try {
    await saveMe({ old_password: pwd.old_password, new_password: pwd.new_password })
    await ElMessageBox.alert('密码已修改，请用新密码重新登录', '修改成功', {
      type: 'success',
      confirmButtonText: '去登录'
    })
    await userStore.logout()
    window.location.hash = '#/login'
  } catch (e) {
    // 拦截器已提示（原密码不对会返回 10001）
  } finally {
    savingPwd.value = false
  }
}

onMounted(async () => {
  if (!userStore.user) {
    try {
      await userStore.fetchMe()
    } catch (e) {
      return
    }
  }
  styleKey.value = user.value.avatar_style || DEFAULT_STYLE
  config.value = normalize(styleKey.value, user.value.avatar_config)
})
</script>

<style scoped>
.card-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 14px;
  font-weight: 700;
  color: var(--sw-primary);
  padding-bottom: 10px;
  border-bottom: 1px solid var(--el-border-color-light);
  margin-bottom: 12px;
}
.sw-card + .sw-card { margin-top: 14px; }
.save-row {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 14px;
}
.me {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}
.me-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--sw-primary);
}
.me-sub {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 2px;
}
.me-desc {
  margin-top: 4px;
}
@media (max-width: 1199px) {
  .el-col + .el-col { margin-top: 14px; }
}
</style>
