<template>
  <div class="login-wrap">
      <div class="brand-universal"><BrandLogo /></div>
    <header class="forge-only masthead">
      <svg viewBox="0 0 52 52" width="46" height="46" fill="none" stroke="currentColor" aria-hidden="true">
        <path stroke-width="3" d="M26 2 47 14v24L26 50 5 38V14Z"/>
        <path stroke-width="5" stroke-linejoin="bevel" d="M37 20 26 14 15 20l22 12-11 6-11-6"/>
      </svg>
      <div class="wordmark">Smart<span>Works</span></div>
      <span class="platform">智能车间感知分析与决策平台</span>
      <span class="terminal">INDUSTRIAL CONTROL　/　01</span>
    </header>
    <div class="assembly">
      <figure class="forge-only drive">
        <svg viewBox="0 0 620 542" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="sw-copper" x1=".18" y1="0" x2=".85" y2=".94">
              <stop stop-color="#ffdf9c"/><stop offset=".22" stop-color="#df9956"/>
              <stop offset=".44" stop-color="#9c5328"/><stop offset=".68" stop-color="#e7a65d"/>
              <stop offset=".85" stop-color="#c17c41"/><stop offset="1" stop-color="#714228"/>
            </linearGradient>
            <linearGradient id="sw-iron" x1=".28" y1="0" x2=".7" y2="1">
              <stop stop-color="#a2b1a8"/><stop offset=".18" stop-color="#566967"/>
              <stop offset=".55" stop-color="#2c3e41"/><stop offset=".77" stop-color="#647674"/>
              <stop offset="1" stop-color="#253135"/>
            </linearGradient>
            <radialGradient id="sw-housing" cx=".4" cy=".23" r=".78">
              <stop stop-color="#435659"/><stop offset=".7" stop-color="#1d2d31"/>
              <stop offset="1" stop-color="#0d1619"/>
            </radialGradient>
            <pattern id="sw-mesh" width="9" height="8" patternUnits="userSpaceOnUse">
              <rect width="9" height="8" fill="#233235"/>
              <circle cx="4" cy="4" r="2.6" fill="#11191b" stroke="#344245" stroke-width=".8"/>
            </pattern>
            <g id="sw-rivet">
              <circle r="7" fill="#0d1719" stroke="#5c6d6b"/>
              <path d="M-5 0-2.5-4.4H2.5L5 0 2.5 4.4H-2.5Z" fill="url(#sw-iron)"/>
              <path d="M-2 2 2-2" stroke="#11191b" stroke-width="1.2"/>
            </g>
            <path id="sw-pipes" d="M16 345H42Q65 345 65 368V431Q65 479 113 479H277Q302 479 302 504V530
              M54 136V95Q54 66 83 66H279Q308 66 308 37V12 M523 449H553Q582 449 582 420V240Q582 212 554 212H488V130"/>
            <path id="sw-case" d="M238 81A189 189 0 1 0 238 459H325L385 490A118 118 0 0 0 516 298L374 138Q320 81 238 81Z"/>
          </defs>

          <!-- 固定管线、管箍与铸铁机座 -->
          <use href="#sw-pipes" stroke="#080f11" stroke-width="22" y="5"/>
          <use href="#sw-pipes" stroke="#6f3b25" stroke-width="17"/>
          <use href="#sw-pipes" stroke="#b77640" stroke-width="12" x="-1" y="-1"/>
          <use href="#sw-pipes" stroke="#edba78" stroke-width="3" x="-4" y="-4"/>
          <g v-for="joint in joints" :key="joint" :transform="joint">
            <rect x="-13" y="-10" width="26" height="20" rx="2" fill="url(#sw-iron)" stroke="#0f1a1b" stroke-width="2"/>
            <path d="M-11-6H11 M-11 6H11" stroke="#96a7a2" stroke-width="1.5"/>
          </g>
          <use href="#sw-case" fill="#081013" y="9" stroke="#0c1416" stroke-width="9"/>
          <use href="#sw-case" fill="url(#sw-housing)" stroke="url(#sw-iron)" stroke-width="9"/>
          <use href="#sw-case" stroke="#131e21" stroke-width="2"/>
          <circle cx="238" cy="270" r="166" fill="url(#sw-mesh)" stroke="#121b1e" stroke-width="9"/>
          <circle cx="433" cy="382.5" r="93" fill="url(#sw-mesh)" stroke="#121b1e" stroke-width="9"/>
          <path d="M365 141 507 299M311 437H268" stroke="#5b6d6b" stroke-width="2"/>
          <circle cx="238" cy="270" r="178" stroke="#72807b" stroke-width="2" stroke-dasharray="1 5.2"/>
          <g v-for="n in 12" :key="n" :transform="`rotate(${n*30} 238 270)`">
            <use v-if="n !== 4 && n !== 5" href="#sw-rivet" x="238" y="92"/>
          </g>
          <use v-for="point in mounts" :key="point" href="#sw-rivet" :transform="point"/>

          <!-- 两轮共用模数，节圆相切。小齿轮转速为大齿轮两倍。 -->
          <g v-for="wheel in wheels" :key="wheel.id" :transform="wheel.position">
            <g :class="wheel.id">
              <path :d="wheel.rim" fill="#0c1416" stroke="#101415" stroke-width="5" transform="translate(0 7)" fill-rule="evenodd"/>
              <path :d="wheel.rim" fill="#744324" stroke="#462c1d" stroke-width="2" transform="translate(0 3)" fill-rule="evenodd"/>
              <path :d="wheel.rim" fill="url(#sw-copper)" stroke="#f0b774" stroke-width="1.5" fill-rule="evenodd"/>
              <g :transform="`scale(${wheel.scale})`">
                <circle r="133" stroke="#674128" stroke-width="2"/>
                <circle r="130" stroke="#f6c680" stroke-width="1.5"/>
                <circle r="113" stroke="#6e4023" stroke-width="5"/>
                <circle r="111" stroke="#ffc881" stroke-width="1.5"/>
                <g v-for="n in 8" :key="n" :transform="`rotate(${45*n})`">
                  <path d="M-24-41Q-11-71-15-111H15Q11-71 24-41Z" fill="url(#sw-copper)" stroke="#f3b874" stroke-width="1.4"/>
                  <path d="M-6-56-4-95Q0-102 4-95L6-56Q0-48-6-56Z" fill="#80492a" stroke="#eaa663" stroke-width="1.4"/>
                  <use href="#sw-rivet" y="-121"/>
                </g>
                <circle r="51" fill="url(#sw-copper)" stroke="#ffcf82" stroke-width="2"/>
                <circle r="44" fill="#1e2c2d" stroke="#643a21" stroke-width="3"/>
                <circle r="39" fill="url(#sw-iron)" stroke="#acb7ab" stroke-width="2"/>
                <g v-for="n in 6" :key="n" :transform="`rotate(${n*60})`">
                  <use href="#sw-rivet" y="-30"/>
                </g>
                <circle r="19" fill="#111a1c" stroke="#122024" stroke-width="3"/>
                <path d="M-14 0-7-12H7L14 0 7 12H-7Z" fill="url(#sw-copper)" stroke="#ffc779"/>
              </g>
            </g>
          </g>

          <!-- 独立压力表，示意刻度不对应实时业务读数 -->
          <g transform="translate(486 111)">
            <circle r="80" cy="5" fill="#0b1216"/>
            <circle r="78" fill="url(#sw-iron)" stroke="#9eaba5"/>
            <circle r="69" fill="#142024" stroke="#10171a" stroke-width="4"/>
            <circle r="64" stroke="#b27b44" stroke-width="1.5"/>
            <g v-for="n in 49" :key="n" :transform="`rotate(${(n-1)*5-120})`">
              <path :d="(n-1)%6 === 0 ? 'M0-58v11' : 'M0-58v5'"
                :stroke="n > 40 ? '#ff8069' : '#dddecc'" :stroke-width="(n-1)%6 === 0 ? 2 : 1"/>
            </g>
            <path d="M-35 0A35 35 0 0 1 30-18" stroke="#52c9b0" stroke-width="3"/>
            <path class="needle" d="M-4 10 0-52 4 10Z" fill="#efb761"/>
            <circle r="8" fill="url(#sw-copper)" stroke="#10171a" stroke-width="2"/>
            <text y="34" fill="#bccac3" font-size="14" text-anchor="middle">MPa</text>
          </g>

          <g transform="translate(101 478)">
            <rect width="176" height="36" rx="3" fill="#0c1618" stroke="#604831" stroke-width="3"/>
            <rect x="4" y="4" width="168" height="28" rx="2" fill="url(#sw-copper)" stroke="#f5c07b"/>
            <use href="#sw-rivet" x="16" y="18"/><use href="#sw-rivet" x="160" y="18"/>
            <text x="88" y="23" text-anchor="middle" font-size="15" font-weight="bold" fill="#2b2319" letter-spacing="2">SW–36 / 18</text>
          </g>
        </svg>
      </figure>
    <div class="login-card">
      <div class="forge-only plate">
        <span>OPERATOR ACCESS</span><span class="lamp"></span>
      </div>
      <h2 class="login-title"><span class="classic-only">SmartWorks</span><span class="forge-only">登录工作台</span></h2>
      <p class="login-sub classic-only">智能车间感知分析与决策平台</p>

      <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="onSubmit">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" autocomplete="username" placeholder="请输入用户名" size="large" clearable>
            <template #prefix v-if="forgeTheme"><el-icon><User /></el-icon></template>
          </el-input>
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            autocomplete="current-password"
            placeholder="请输入密码"
            size="large"
            show-password
          >
            <template #prefix v-if="forgeTheme"><el-icon><Lock /></el-icon></template>
          </el-input>
        </el-form-item>
        <el-button type="primary" native-type="submit" size="large" class="login-btn" :loading="loading">
          登 录
          <el-icon v-if="forgeTheme && !loading" class="advance"><Right /></el-icon>
        </el-button>
      </el-form>

      <i v-for="n in 4" :key="n" aria-hidden="true" :class="['forge-only', 'screw', 'screw-' + n]"></i>
    </div>
    </div>
    <div class="forge-only footing" aria-hidden="true"><span></span></div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/store/user'
import { forgeTheme } from '@/composables/useMotion'
import BrandLogo from '@/components/BrandLogo.vue'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

const joints = ['translate(54 104)', 'translate(147 66) rotate(90)', 'translate(308 28)',
  'translate(65 403)', 'translate(302 511)', 'translate(582 271)', 'translate(582 406)']
const mounts = ['translate(409 211)', 'translate(510 321)', 'translate(540 383)',
  'translate(500 465)', 'translate(411 485)', 'translate(331 450)']

// 各齿由节距内的角度和齿顶、齿根半径生成，孔洞由 evenodd 填充规则镂空。
function gearRim(teeth, radius, hole) {
  const points = []
  for (let i = 0; i < teeth; i++) {
    for (const [fraction, height] of [[-.5, -9], [-.31, -9], [-.18, 6], [-.13, 8],
      [.13, 8], [.18, 6], [.31, -9]]) {
      const angle = (i + fraction) * Math.PI * 2 / teeth
      const r = radius + height
      points.push(`${(Math.cos(angle)*r).toFixed(2)},${(Math.sin(angle)*r).toFixed(2)}`)
    }
  }
  const arc = `A${hole} ${hole} 0 1 0`
  return `M${points.join('L')}Z M${hole} 0${arc} -${hole} 0${arc} ${hole} 0Z`
}
const wheels = [
  { id: 'drive-gear', position: 'translate(238 270)', scale: 1, rim: gearRim(36, 150, 108) },
  { id: 'pinion', position: 'translate(432.856 382.5)', scale: 0.5, rim: gearRim(18, 75, 54) }
]

const formRef = ref()
const loading = ref(false)
const form = ref({ username: '', password: '' })

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

async function onSubmit() {
  if (loading.value) return
  const ok = await formRef.value.validate().catch(() => false)
  if (!ok) return
  loading.value = true
  try {
    await userStore.login(form.value)
    ElMessage.success('登录成功')
    router.push(route.query.redirect || '/')
  } catch (e) {
    // 错误提示已在 request.js 统一处理
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.brand-universal { display: none; padding: 14px 0 0 6px; color: var(--sw-primary, #1f3864); }
html[data-theme='tech'] .brand-universal,
html[data-theme='platinum'] .brand-universal,
html[data-theme='cute'] .brand-universal,
html[data-theme='classic'] .brand-universal { display: block; }
.brand-universal :deep(.brand-name) { font-size: 18px; }
.forge-only { display: none; }
.assembly { display: contents; }
.login-wrap {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1f3864 0%, #2d5aa0 100%);
}
.login-card {
  width: 380px;
  padding: 32px;
  background: #fff;
  border-radius: 10px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.18);
}
.login-title {
  margin: 0;
  text-align: center;
  color: var(--sw-primary);
  letter-spacing: 2px;
}
.login-sub {
  margin: 6px 0 22px;
  text-align: center;
  color: #8a93a5;
  font-size: 13px;
}
.login-btn {
  width: 100%;
  margin-top: 6px;
}

/* 主题选择器挂在根元素，登录页的机件、表盘和表单样式仅在铸造主题下启用。 */
html[data-theme='forge'] .login-wrap {
  --brass: #efb761;
  --paper: #eee7d5;
  --muted: #9cafae;
  --rule: #415053;
  --teal: #52c9b0;
  min-height: 100%;
  height: auto;
  display: grid;
  grid-template-rows: auto 1fr auto;
  grid-template-columns: minmax(0, 1fr);
  justify-items: center;
  gap: clamp(24px, 4vh, 64px);
  padding: clamp(22px, 5vh, 64px) clamp(22px, 6vw, 110px);
  color: var(--paper);
  background:
    linear-gradient(90deg, #91afac07 1px, transparent 1px) center / 36px 36px,
    linear-gradient(#91afac07 1px, transparent 1px) center / 36px 36px,
    radial-gradient(ellipse at 30% 48%, #213337, transparent 58%),
    #10171a;
}
html[data-theme='forge'] .forge-only { display: flex; }
html[data-theme='forge'] .classic-only { display: none; }
.masthead, .footing {
  width: min(100%, 1350px);
  align-items: center;
}
.masthead {
  padding-bottom: 22px;
  border-bottom: 1px solid var(--rule);
  gap: 14px;
}
.masthead svg { color: var(--brass); flex-shrink: 0; }
.wordmark {
  color: var(--paper);
  font: 750 clamp(24px, 2.2vw, 34px)/1 'Segoe UI', sans-serif;
  letter-spacing: -1.2px;
}
.wordmark span { color: var(--brass); }
.platform {
  border-left: 1px solid var(--rule);
  margin-left: 8px;
  padding-left: 22px;
  font-size: 15px;
  letter-spacing: 2px;
}
.terminal, .plate {
  font: bold 13px/1.2 Consolas, monospace;
  letter-spacing: 2px;
  color: var(--muted);
}
.terminal { margin-left: auto; }
.footing { height: 12px; gap: 18px; }
.footing::before, .footing::after {
  content: '';
  width: 80px;
  height: 100%;
  background: repeating-linear-gradient(-56deg, #926336 0 5px, transparent 5px 10px);
}
.footing span {
  flex: 1;
  height: 6px;
  border-block: 1px solid var(--rule);
}
html[data-theme='forge'] .assembly {
  display: grid;
  width: min(100%, 1160px);
  grid-template-columns: minmax(0, 1fr) minmax(370px, 38%);
  align-items: center;
  gap: clamp(30px, 6vw, 104px);
}
.drive {
  margin: 0;
  justify-content: center;
  position: relative;
}
.drive svg {
  width: 100%;
  max-height: min(65vh, 620px);
  filter: drop-shadow(0 14px 18px #02070a80);
  overflow: visible;
}
.drive-gear, .pinion, .needle { transform-origin: 0 0; transform-box: view-box; }
.needle { transform: rotate(42deg); }
@keyframes turn-drive { to { transform: rotate(360deg); } }
@keyframes indicate {
  0%, 100% { transform: rotate(42deg); }
  45% { transform: rotate(34deg); }
  68% { transform: rotate(45deg); }
}
@media (prefers-reduced-motion: no-preference) {
  html[data-theme='forge']:not([data-motion='reduced']) .drive-gear { animation: turn-drive 85s linear infinite; }
  html[data-theme='forge']:not([data-motion='reduced']) .pinion { animation: turn-drive 42.5s linear infinite reverse; }
  html[data-theme='forge']:not([data-motion='reduced']) .needle { animation: indicate 6s ease-in-out infinite; }
}
html[data-theme='forge'] .login-card {
  position: relative;
  width: 100%;
  padding: clamp(32px, 3.6vw, 52px) clamp(32px, 3.35vw, 48px);
  border: 1px solid #596b6c;
  border-radius: 12px;
  color: var(--paper);
  background: linear-gradient(154deg, #273538 0, #1c282c 52%, #1a2428);
  box-shadow: inset 0 0 0 5px #253236, inset 0 0 0 6px #111c20,
    0 3px 0 #0b1113, 0 22px 48px #0005;
}
.screw {
  position: absolute;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: linear-gradient(140deg, #899895, #344345 44%, #10171a 46% 56%, #94a29f 58%, #405152);
  box-shadow: 0 0 0 1px #0f1719, 0 1px 1px 1px #485556;
}
.screw-1, .screw-2 { top: 14px; }
.screw-3, .screw-4 { bottom: 14px; }
.screw-1, .screw-3 { left: 14px; }
.screw-2, .screw-4 { right: 14px; }
.screw-2, .screw-3 { transform: rotate(80deg); }
.plate { align-items: center; gap: 15px; color: var(--brass); }
.plate::after {
  content: '';
  flex: 1;
  border-top: 1px solid var(--rule);
}
.lamp {
  order: 1;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--teal);
  box-shadow: 0 0 0 3px #111e22, 0 0 0 4px #48615e, 0 0 12px #52c9b099;
}
html[data-theme='forge'] .login-title {
  color: var(--paper);
  text-align: left;
  font-size: 30px;
  line-height: 1.4;
  letter-spacing: 1px;
  margin: 12px 0 26px;
}
html[data-theme='forge'] .login-card :deep(.el-form-item) { margin-bottom: 23px; }
html[data-theme='forge'] .login-card :deep(.el-form-item__label) {
  color: var(--paper);
  font-weight: 500;
  letter-spacing: 1px;
}
html[data-theme='forge'] .login-card :deep(.el-input__wrapper) {
  background: #111c20;
  box-shadow: inset 0 0 0 1px #4c5d60, inset 0 3px 6px #0c1418;
  min-height: 46px;
}
html[data-theme='forge'] .login-card :deep(.el-input__wrapper.is-focus) {
  box-shadow: inset 0 0 0 1px var(--brass), 0 0 0 3px #efb76121;
}
html[data-theme='forge'] .login-card :deep(.is-error .el-input__wrapper) {
  box-shadow: inset 0 0 0 1px #ff8069;
}
html[data-theme='forge'] .login-card :deep(.el-input__inner) { color: var(--paper); }
html[data-theme='forge'] .login-card :deep(.el-input__inner::placeholder),
html[data-theme='forge'] .login-card :deep(.el-input__prefix) { color: var(--muted); }
html[data-theme='forge'] .login-card :deep(.el-form-item__error) { color: #ff8069; }
html[data-theme='forge'] .login-btn {
  height: 46px;
  color: #231d14;
  font-size: 16px;
  font-weight: bold;
  border: 1px solid #ffcf8b;
  background: linear-gradient(#f4c375, #e7a855);
  box-shadow: 0 3px 0 #8e571e, 0 5px 9px #0003;
}
html[data-theme='forge'] .login-btn:hover { background: #ffd38b; }
html[data-theme='forge'] .login-btn:focus-visible { outline: 2px solid var(--teal); outline-offset: 4px; }
html[data-theme='forge'] .login-btn:active { box-shadow: 0 1px 0 #8e571e; }
.advance { margin-left: 12px; font-size: 18px; }
@media (max-width: 1020px) {
  .terminal { display: none; }
}
@media (max-width: 840px) {
  html[data-theme='forge'] .assembly { grid-template-columns: minmax(0, 428px); justify-content: center; }
  html[data-theme='forge'] .drive { display: none; }
  .masthead { justify-content: center; }
}
@media (max-width: 620px) {
  .masthead { flex-wrap: wrap; gap: 8px; padding-bottom: 16px; }
  .masthead svg { width: 36px; height: 36px; }
  .platform { width: 100%; margin: 0; padding: 0; border: 0; text-align: center; font-size: 13px; }
  html[data-theme='forge'] .login-wrap { padding: 24px 14px; }
  html[data-theme='forge'] .login-card { padding: 36px 27px; }
  html[data-theme='forge'] .login-title { font-size: 26px; margin-bottom: 20px; }
}
</style>
