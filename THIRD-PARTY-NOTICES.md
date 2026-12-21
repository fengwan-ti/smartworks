# 第三方资产与授权说明（THIRD-PARTY NOTICES）

本文件登记项目里用到的**非自研资产**及其授权，避免交付时说不清来源。

> 核对方式：所有条款都从 `node_modules/<包名>/LICENSE` 原文件抄录，
> 不是凭记忆写的 —— 因为这些包已经装进仓库，文件就在本地，可以随时复核。

---

## 一、头像素材（DiceBear 集合包，前端依赖）

安装命令（已写入 `frontend/package.json`）：

```bash
npm i @dicebear/core @dicebear/collection
```

实测版本：`@dicebear/core@9.4.3`、`@dicebear/collection@9.4.3`

### 1. avataaars（默认风格）

来源：`node_modules/@dicebear/avataaars/LICENSE`

```
# Design
Applies to all design files in this package.

Source: Avataaars (https://avataaars.com/)
Designer: Pablo Stanley (https://twitter.com/pablostanley)
License: Free for personal and commercial use (https://avataaars.com/)

# Code
Applies to all non-design files in this package.
MIT License
Copyright (c) 2024 Florian Körner
```

**结论：个人与商用免费**（无需署名，但我们在文档里署名了）。

### 2. open-peeps

来源：`node_modules/@dicebear/open-peeps/LICENSE`

```
# Design
Source: Open Peeps (https://www.openpeeps.com/)
Designer: Pablo Stanley
License: CC0 1.0 (https://creativecommons.org/publicdomain/zero/1.0/)

# Code
MIT License, Copyright (c) 2024 Florian Körner
```

**结论：CC0 1.0（公有领域），最宽松。**

### 3. personas

来源：`node_modules/@dicebear/personas/package.json`

```
"license": "(MIT AND CC-BY-4.0)"
```

**结论：设计部分 CC BY 4.0 —— 需要署名。**
如果以后不想承担署名义务，把这个风格从 `src/utils/avatar.js` 的 `STYLES` 里删掉即可，
不影响已保存的其他风格头像（配置里带 `avatar_style`，会自动回落到默认风格）。

### 4. 其他未启用的风格

`@dicebear/collection` 里还有 micah（MIT AND CC-BY-4.0）、lorelei（MIT）、
notionists（MIT）、bottts、pixel-art 等 30 多套。**当前代码只用上面三套**，
其余只是随包安装、未在界面暴露。

---

## 二、头像素材的实现说明

- **不引入任何外部图片文件**：头像由 `@dicebear/core` 在浏览器里用内联 SVG 生成，
  没有网络请求，打包后离线可用。
- **不存图片**：数据库只存 `avatar_style` + `avatar_config`（JSON，几百字节），
  换风格/换主题时重新渲染。
- 渲染与维度定义见 `frontend/src/utils/avatar.js`。维度是从 DiceBear 的
  `schema.properties` **运行时读出来的**，不是硬编码 —— 升级素材包不用改代码。

---

## 三、其他第三方依赖

| 类别 | 依赖 | 授权 |
|---|---|---|
| 后端框架 | Django / djangorestframework / django-filter / drf-spectacular | BSD-3-Clause |
| 后端工具 | django-simple-history / django-import-export / python-dotenv | MIT / BSD |
| 数值与视觉 | numpy / opencv-python-headless / statsmodels / scikit-learn / joblib | BSD / MIT / Apache-2.0 |
| 优化求解 | ortools（CP-SAT，B 的排产与 AGV 调度） | Apache-2.0 |
| 前端框架 | Vue 3 / Vite / Pinia / vue-router | MIT |
| UI 组件 | Element Plus / @element-plus/icons-vue | MIT |
| 图表 | ECharts / echarts-for-wordcloud 等 | Apache-2.0 |
| 头像 | @dicebear/core / @dicebear/collection | MIT（设计部分见上文逐套说明） |

> 精确版本见 `frontend/package.json`、`backend/requirements.txt`、`requirements.lock`。
> 商用前建议跑一次 `npx license-checker --summary`（前端）与
> `pip-licenses`（后端）做完整的清单核对 —— 本文件只登记了**我们主动引入并实际使用**的部分。

---

## 四、我们自己的资产

| 资产 | 位置 | 说明 |
|---|---|---|
| 工厂 logo / slogan | `frontend/src/assets/`（待做） | 自绘 SVG，无第三方素材 |
| 路网图 | `data/road-network-v1.svg` | 自绘，按车间实测坐标 |
| 缺陷样本图 | `data/samples/*.jpg` | **教师提供的教学数据集**，仅用于课程演示，不对外分发 |
| 订单历史数据 | `data/orders*.csv` | 教师提供，同上 |
| 设备时序数据 | 模拟器生成 | 自研生成器，非真实设备数据（已在报告注明） |

---

*最后更新：2026-12-14*
