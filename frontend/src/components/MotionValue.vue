<template>
  <span class="sw-motion-value" role="img" :aria-label="text"><span
    aria-hidden="true"
    v-for="(char, i) in text" :key="(text.length - i) + ':' + char"
    :class="{ digit: isDigit(char) && !reducedMotion }"
    :style="{ '--delay': Math.min(i, 6) * 32 + 'ms' }"
    :data-prev="previousDigit(i)"
  >{{ char }}</span></span>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { reducedMotion } from '@/composables/useMotion'

const props = defineProps({ value: [String, Number] })
const text = computed(() => String(props.value ?? '—'))
const previous = ref('')
const isDigit = char => /[0-9]/.test(char || '')
watch(text, (_, old) => { previous.value = old })
function previousDigit(i) {
  const char = previous.value[previous.value.length - text.value.length + i]
  return isDigit(char) ? char : '0'
}
</script>

<style scoped>
.sw-motion-value {
  display: inline-flex;
  font-variant-numeric: tabular-nums;
  overflow: hidden;
  vertical-align: bottom;
  white-space: nowrap;
}
.digit {
  position: relative;
  animation: sw-roll .48s cubic-bezier(.22,.7,.21,1) var(--delay) backwards;
}
.digit::before {
  content: attr(data-prev);
  position: absolute;
  bottom: 100%;
  right: 0;
  opacity: .45;
  speak: never;
}
@keyframes sw-roll {
  from { transform: translateY(100%); }
  to { transform: translateY(0); }
}
</style>
