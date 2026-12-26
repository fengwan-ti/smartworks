<template>
  <svg class="workshop-gauge" viewBox="0 0 636 176" aria-hidden="true" fill="none">
    <defs>
      <linearGradient id="sw-copper" x2=".24" y2="1">
        <stop stop-color="#fff2c1"/><stop offset=".14" stop-color="#b5793c"/>
        <stop offset=".36" stop-color="#f5c87c"/><stop offset=".64" stop-color="#8d572c"/>
        <stop offset=".84" stop-color="#edbc70"/><stop offset="1" stop-color="#613c21"/>
      </linearGradient>
      <linearGradient id="sw-pipe" x2="0" y2="1">
        <stop stop-color="#6a4528"/><stop offset=".15" stop-color="#ce9255"/>
        <stop offset=".3" stop-color="#ffdf9d"/><stop offset=".55" stop-color="#a56436"/>
        <stop offset=".9" stop-color="#502e1a"/><stop offset="1" stop-color="#b67946"/>
      </linearGradient>
      <radialGradient id="sw-glass" cx=".4" cy=".28" r=".75">
        <stop stop-color="#33494b"/><stop offset=".62" stop-color="#192629"/><stop offset="1" stop-color="#080e10"/>
      </radialGradient>
      <g id="sw-drive">
        <circle r="87" fill="#080e10" opacity=".6"/>
        <g stroke="#362819" stroke-width="1.5" fill="url(#sw-copper)">
          <path v-for="i in 26" :key="i" :transform="'rotate('+ i * 360/26 +')'" d="M-7 -74 -4 -86H4L7 -74Z"/>
          <circle r="76"/>
        </g>
        <circle r="65" fill="#0e1619" stroke="#593b26" stroke-width="3"/>
        <circle r="60" stroke="#b38957" stroke-width="1.5"/>
        <g v-for="i in 8" :key="i" :transform="'rotate('+ i * 45 +')'">
          <path d="M-7 -66H7L12 -20H-12Z" stroke="#452d1d" stroke-width="2" fill="url(#sw-copper)"/>
          <circle cy="-56" r="3.6" fill="#32251a" stroke="#f4c577"/>
        </g>
        <circle r="29" fill="url(#sw-copper)" stroke="#33281c" stroke-width="3"/>
        <circle r="22" fill="#10191c" stroke="#63422a" stroke-width="2"/>
        <path d="M0-17 15-8V8L0 17 -15 8V-8Z" fill="url(#sw-copper)"/>
        <circle r="8" fill="#241c16" stroke="#ffdc9a"/>
      </g>
      <g id="sw-rod" fill="url(#sw-pipe)" stroke="#140f09">
        <rect width="650" height="14" rx="6"/>
        <g v-for="x in [88,203,488,591]" :key="x">
          <rect :x="x" y="-3" width="25" height="20" rx="2"/>
          <rect :x="x-3" y="-5" width="6" height="24" rx="1"/>
          <rect :x="x+21" y="-5" width="6" height="24" rx="1"/>
        </g>
      </g>
    </defs>
    <use href="#sw-rod" y="31" opacity=".72"/>
    <use href="#sw-rod" y="127" opacity=".8"/>
    <path d="M0 76H650M0 102H650" stroke="#0c1011" stroke-width="7"/>
    <path d="M0 74H650M0 100H650" stroke="#607275" stroke-width="3"/>
    <g transform="translate(241 77) scale(1.24)">
      <use class="rotor" href="#sw-drive"/>
    </g>
    <g transform="translate(115 161) scale(.63)">
      <use class="rotor pinion" href="#sw-drive"/>
    </g>
    <g transform="translate(596 138) scale(1.04)">
      <use class="rotor" href="#sw-drive"/>
    </g>
    <path d="M324 0 362 33H475L514 0M324 176 362 143H475L514 176" stroke="#0c1315" stroke-width="35"/>
    <path d="M324 0 362 33H475L514 0M324 176 362 143H475L514 176" stroke="#647070" stroke-width="25"/>
    <path d="M324 0 362 33H475L514 0M324 176 362 143H475L514 176" stroke="#243236" stroke-width="19"/>
    <g transform="translate(419 88)">
      <circle r="86" fill="#090f10" stroke="#5f4a2e" stroke-width="3"/>
      <circle r="79" fill="url(#sw-glass)" stroke="url(#sw-copper)" stroke-width="9"/>
      <circle r="70" stroke="#b38346"/>
      <path d="M-54 31A62 62 0 1 1 54 31" stroke="#668683" stroke-width="4"/>
      <path d="M-54 31A62 62 0 0 1 -54 -31" stroke="#52c9b0" stroke-width="4"/>
      <path d="M54 -31A62 62 0 0 1 54 31" stroke="#f58661" stroke-width="4"/>
      <path v-for="i in 41" :key="i" :transform="'rotate('+ ((i-1)*6-120) +')'"
            :d="(i-1)%5 ? 'M0 -57V-53' : 'M0 -58V-48'" :stroke-width="(i-1)%5 ? 1.2 : 2" stroke="#f1d9ae"/>
      <g text-anchor="middle" font-family="Consolas, monospace" fill="#eadbbc" font-size="10">
        <text y="-34">50</text><text y="23" x="-38">0</text><text y="23" x="37">100</text>
      </g>
      <g class="needle" :style="{ transform: 'rotate(' + (fraction * 240 - 120) + 'deg)' }">
        <path d="M0 -57 4 13H-4Z" stroke="#6e331a" fill="#ff9f4e"/>
      </g>
      <circle r="9" fill="url(#sw-copper)" stroke="#1c1812" stroke-width="2"/>
      <circle r="3" fill="#131c1e"/>
      <rect x="-25" y="17" width="50" height="20" rx="3" fill="#0c1517" stroke="#826541"/>
      <text text-anchor="middle" y="32" font-weight="700" font-family="Consolas, monospace" font-size="16" fill="#ffcd7e">{{ total ? Math.round(fraction * 100) + '%' : '—' }}</text>
      <text text-anchor="middle" y="52" font-size="11" fill="#c7d7d1">待办占比</text>
    </g>
  </svg>
</template>

<script setup>
import { computed } from 'vue'
const props = defineProps({ count: Number, total: Number })
const fraction = computed(() => props.total ? props.count / props.total : 0)
</script>

<style scoped>
.workshop-gauge {
  position: absolute;
  inset: 0 0 0 auto;
  height: 100%;
  width: auto;
  mask-image: linear-gradient(90deg, transparent, #000 25%);
  pointer-events: none;
}
@media (prefers-reduced-motion: no-preference) {
  html[data-motion="full"] .rotor { animation: turn 44s linear infinite; }
  html[data-motion="full"] .pinion { animation-duration: 22.35s; animation-direction: reverse; }
  html[data-motion="full"] .needle { transition: transform 850ms cubic-bezier(.25,.92,.28,1.08); }
}
@keyframes turn { to { transform: rotate(360deg); } }
</style>
