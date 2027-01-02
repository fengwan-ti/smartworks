/**
 * 头像渲染工具（基于 DiceBear，本地包，无网络请求）
 *
 * 设计要点：
 *   1. 后端只存「风格 + 配置 JSON」，SVG 在前端实时渲染 —— 换主题/换风格不用改库
 *   2. 维度不是硬编码的，而是从 DiceBear 的 schema 里读 —— 换素材不用改代码
 *   3. 每个选项的缩略图按需生成，一次只渲染当前选中的维度（避免一次生成 90 个 SVG）
 *
 * 授权（已在 node_modules/@dicebear/<style>/LICENSE 里核实）：
 *   avataaars  设计：Avataaars by Pablo Stanley，个人与商用免费；代码 MIT
 *   openPeeps  设计：Open Peeps by Pablo Stanley，CC0 1.0；代码 MIT
 *   personas   设计：CC BY 4.0（需署名）；代码 MIT
 */
import { createAvatar } from '@dicebear/core'
import { avataaars, openPeeps, personas } from '@dicebear/collection'

export const STYLES = {
  avataaars: { label: '卡通', mod: avataaars },
  openPeeps: { label: '线描', mod: openPeeps },
  personas: { label: '简约', mod: personas }
}

export const DEFAULT_STYLE = 'avataaars'

/**
 * 头像背景色随主题联动：每套主题一个底色（DiceBear 的 hex 颜色）。
 * 为什么用映射表而不是读 CSS 变量：SVG 是内联字符串，读 CSS 变量还要等样式计算，
 * 映射表最直接、也能在 Node 里单测。
 */
export const THEME_AVATAR_BG = {
  forge: '2c3a3d',
  tech: '0d2036',
  classic: 'dbe7f3',
  platinum: 'f0e2bd',
  cute: 'ffd9e8',
}

/** 取某主题下头像的背景色（未知主题回落经典浅色） */
export function avatarBgFor(themeKey) {
  return THEME_AVATAR_BG[themeKey] || THEME_AVATAR_BG.classic
}

/** 维度中文名。没有的键会把英文键名显示出来，方便发现新维度 */
const LABEL = {
  top: '发型',
  hair: '发型',
  head: '头型',
  face: '表情',
  eyes: '眼睛',
  eyebrows: '眉毛',
  mouth: '嘴巴',
  nose: '鼻子',
  facialHair: '胡子',
  accessories: '配饰',
  clothing: '衣服',
  clothingGraphic: '衣服图案',
  body: '体形',
  style: '外框',
  skinColor: '肤色',
  hairColor: '发色',
  headContrastColor: '发色',
  hatColor: '帽子颜色',
  accessoriesColor: '配饰颜色',
  clothingColor: '衣服颜色',
  clothesColor: '衣服颜色',
  facialHairColor: '胡子颜色',
  backgroundColor: '背景色'
}

/** 不展示给用户的维度：只有 1 个选项的、或纯装饰的 */
const HIDDEN = new Set(['base', 'nose'])

/** 维度的展示顺序（脸 → 五官 → 配饰 → 颜色） */
const ORDER = [
  'top', 'hair', 'head', 'face', 'body',
  'eyes', 'eyebrows', 'mouth', 'facialHair',
  'accessories', 'clothing', 'clothingGraphic', 'style',
  'skinColor', 'hairColor', 'headContrastColor', 'hatColor',
  'accessoriesColor', 'clothingColor', 'clothesColor', 'facialHairColor',
  'backgroundColor'
]

/**
 * 调色板。DiceBear 只接受 hex 数组、不给预设色板，所以这里自己定。
 * 肤色从浅到深、发色避开和肤色太近的色，方便现场调出好看的头像。
 */
const PALETTE = {
  skinColor: ['ffdbb4', 'edb98a', 'f8d25c', 'd08b5b', 'ae5d29', '614335'],
  hairColor: ['2c1b18', '724133', 'a55728', 'b58143', 'd6b370', 'c93305', 'e8e1e1', 'b39ddb', '00a0ff', '7bc96f'],
  headContrastColor: ['2c1b18', '724133', 'a55728', 'b58143', 'c93305', 'e8e1e1'],
  hatColor: ['262e33', 'a7ffc4', 'ffafb9', '3c4f5c', 'e6e6e6', 'c93305'],
  accessoriesColor: ['262e33', '3c4f5c', 'c93305', '0b7b84', 'd6b370'],
  clothingColor: ['262e33', '3c4f5c', '0b7b84', 'a7ffc4', 'ffafb9', 'e6e6e6', 'c05a1e'],
  clothesColor: ['262e33', '3c4f5c', '0b7b84', 'a7ffc4', 'ffafb9', 'e6e6e6', 'c05a1e'],
  facialHairColor: ['2c1b18', '724133', 'a55728', 'b58143', 'e8e1e1'],
  backgroundColor: ['b6e3f4', 'c0aede', 'd1d4f9', 'ffd5dc', 'ffdfbf', 'd6f5e3', 'ffe8cc', 'e8eaee']
}

const DEFAULT_COLORS = ['8fa8c8', 'b6e3f4', 'ffd5dc', 'd6f5e3']

/** 取某套风格的 schema 属性表 */
function props(styleKey) {
  const s = STYLES[styleKey] || STYLES[DEFAULT_STYLE]
  return (s.mod.schema && s.mod.schema.properties) || {}
}

/**
 * 列出某套风格的全部可调维度。
 * 返回 [{ key, label, type: 'enum' | 'color', values: [] }]
 */
export function dimensions(styleKey) {
  const p = props(styleKey)
  const dims = []
  Object.keys(p).forEach((key) => {
    if (key.endsWith('Probability') || HIDDEN.has(key)) return
    const spec = p[key] || {}
    const enums = (spec.items && spec.items.enum) || spec.enum
    if (key.endsWith('Color')) {
      dims.push({
        key,
        label: LABEL[key] || key,
        type: 'color',
        values: PALETTE[key] || DEFAULT_COLORS
      })
    } else if (Array.isArray(enums) && enums.length > 0) {
      // 只保留 >= 2 个选项的维度，1 个选项的选了也没区别
      if (enums.length < 2) return
      dims.push({ key, label: LABEL[key] || key, type: 'enum', values: enums })
    }
  })
  // 按 ORDER 排序，未列出的排后面
  const rank = (k) => {
    const i = ORDER.indexOf(k)
    return i === -1 ? 999 : i
  }
  dims.sort((a, b) => rank(a.key) - rank(b.key))
  return dims
}

/** 某项的默认值 */
function firstOf(dim) {
  return dim.type === 'color' ? [dim.values[0]] : dim.values[0]
}

/** 用默认值补齐缺失项，并丢掉不认识的键 */
export function normalize(styleKey, cfg) {
  const src = cfg && typeof cfg === 'object' ? cfg : {}
  const out = {}
  dimensions(styleKey).forEach((d) => {
    const v = src[d.key]
    if (d.type === 'color') {
      // 颜色统一成数组，且必须是 hex
      const arr = Array.isArray(v) ? v : v ? [v] : []
      const clean = arr.filter((x) => typeof x === 'string' && /^[0-9a-fA-F]{3,8}$/.test(x))
      out[d.key] = clean.length ? clean : [d.values[0]]
    } else {
      out[d.key] = d.values.includes(v) ? v : d.values[0]
    }
  })
  return out
}

/** 随机一套配置 —— 多邻国那种「点两下就有个能看的」体验 */
export function randomConfig(styleKey) {
  const out = {}
  dimensions(styleKey).forEach((d) => {
    const pick = d.values[Math.floor(Math.random() * d.values.length)]
    out[d.key] = d.type === 'color' ? [pick] : pick
  })
  return out
}

/**
 * 把配置转成 DiceBear 要的形态：**所有选项都必须是数组**。
 *
 * 踩过的坑：DiceBear v9 对枚举项传字符串不会报错，而是**静默忽略**。
 * 表现是「长度完全一样、换发型没反应」，很难看出是参数类型问题。
 * 实测：top:'hat' 与 top:'shortFlat' 输出长度相同（都等于不传）；改成数组后才有差异。
 */
function toOptions(cfg) {
  const out = {}
  Object.keys(cfg).forEach((k) => {
    const v = cfg[k]
    out[k] = Array.isArray(v) ? v : [v]
  })
  return out
}

/** 生成 SVG 字符串 */
export function renderSvg(styleKey, cfg, size = 160) {
  const style = STYLES[styleKey] || STYLES[DEFAULT_STYLE]
  const options = { size, ...toOptions(normalize(styleKey, cfg)) }
  try {
    return createAvatar(style.mod, options).toString()
  } catch (e) {
    console.warn('[avatar] 渲染失败，返回空 SVG', e)
    return '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"></svg>'.replace(/%d/g, size)
  }
}

/** 生成可直接塞进 <img src> 的 data URI（用于列表、日志等处） */
export function svgUri(styleKey, cfg, size = 48) {
  return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(renderSvg(styleKey, cfg, size))
}

/**
 * 单个选项的缩略图：其他维度保持当前值，只替换这一维。
 * 用于选项网格，让人「看图挑」而不是「看英文 id 猜」。
 */
export function optionThumb(styleKey, cfg, dim, value, size = 44) {
  const base = normalize(styleKey, cfg)
  const next = { ...base }
  next[dim.key] = dim.type === 'color' ? [value] : value
  return svgUri(styleKey, next, size)
}

/** 风格的展示名 */
export function styleLabel(styleKey) {
  return (STYLES[styleKey] || {}).label || styleKey
}
