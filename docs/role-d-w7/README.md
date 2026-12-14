# 角色 D（设备与物流调度）· W6–W7 交付归档

> 交付人：杨雨洁（角色 D）
> 覆盖周次：**W6（11-23~11-29）**、**W7（11-30~12-06）**
> 分支：`dw3`　代码与文档同仓，文档正文在 `docs/role-d-w7/`

---

## 一、这两周做了什么（一句话版）

| 周次 | 主题 | 产出 |
|---|---|---|
| W6 | AGV 地图动画 | 路网回放页（48 边 / 3 车 / 分速播放 / 空驶灰虚线、载货彩线） |
| W7 | 任务 6 监测 | 运行状态流水、OEE 三率（A/P/Q）、刀具寿命—换刀工单闭环 |
| W7 | 文档 | 软件测试报告（D 主笔，正式 docx）、详细设计/用户手册/大报告 D 章节、向各方要料清单 |

---

## 二、文件导航

### 1. 交接与总览

| 文件 | 用途 |
|---|---|
| `00-总览-W6W7交付了什么.md` | 两周总览：做了什么、缺什么、演示命令、数字口径 |
| `00-W7完成清单.md` | W7 逐项完成度（含未做的项与原因） |
| `交接材料/D-交接单-W6W7-20261214.md` | **正式交接单**：13 条逐项证据表 + 表/接口/页面/遗留四问 |
| `01-W7依赖清单-向谁要什么.md` | 找 A / B / C / 老师分别要什么、为什么卡、优先级 |

### 2. 四份课程文档（D 负责的章节）

| 文件 | 交付给 | 内容 |
|---|---|---|
| `02-软件测试报告-D主笔.md` | 课程提交（A 归档） | 10 章 + 2 附录，244 条用例，14 个真实缺陷 |
| `软件测试报告-SmartWorks-v1.0.docx` | 同上（正式排版版） | 17 表 / 41 标题，微软雅黑正文 |
| `03-详细设计报告-D章节.md` | A 并稿 | 设备域 9 表 / 物流域 5 表 / 成品仓 3 表、三条状态机、OEE 设计、任务 1/2/6 算法、6 组接口 |
| `04-用户手册-D章节.md` | C 并稿 | 11 个页面的操作步骤、字段含义、出错对照 |
| `05-课程大报告-D章节-设备与算法实验.md` | A 并稿 | 感知方案 + 四组实验（34~41%、约 62%、50.3%、841 格、OEE 约 63%） |

### 3. 给协作方的材料

| 文件 | 给谁 | 说明 |
|---|---|---|
| `交接材料/D-接口与表变更清单-W7.md` | A | 6 条新路由 / 2 张新表 / 3 处字段变更 / 6 个新错误码，可直接贴进 `api-contract.md` |
| `交接材料/D-W6菜单与迁移清单.md` | A | 2 个迁移、1 条菜单、1 个新页面的上线顺序 |
| `交接材料/D-OEE产量归集与equipment_id需求.md` | C | 为什么要给 `WorkReport` 加 `equipment_id`，不加时 OEE 只能近似 |
| `交接材料/D-口径确认单-给B.md` | B | 排产设备分配、换型时间实测与否、`seq` 稳定性 |

### 4. 验收证据

| 文件 | 说明 |
|---|---|
| `截图/oee-页面.png` | `/#/equipment/oee` 实拍：4 个 KPI + 对比柱图 + 环形图 + 7 行明细 |
| `截图/agvmap-播放中.png` | `/#/logistics/agv-map` 实拍：3 台车按方案走位，空驶灰虚线 |

---

## 三、代码在哪里

| 改动 | 位置 |
|---|---|
| 设备运行状态流水表 | `backend/apps/equipment/models.py::EquipmentStatusLog`（迁移 `0005`） |
| OEE 日快照表 | 同上 `OeeRecord`（迁移 `0005`） |
| OEE 三率计算 | `backend/apps/equipment/services.py::compute_oee / build_oee_record / oee_summary` |
| 刀具寿命闭环 | 同上 `tool_running_hours / check_tool_life`，`finish_maintenance` 完工回填 |
| 接口 | `backend/apps/equipment/views.py`、`urls.py`（8 条） |
| OEE 分析页 | `frontend/src/views/equipment/OeeAnalysis.vue`（`/#/equipment/oee`） |
| AGV 地图动画页 | `frontend/src/views/logistics/AgvMap.vue`（`/#/logistics/agv-map`） |
| 演示数据命令 | `seed_w7_oee`、`check_tool_life` |
| 测试 | `backend/apps/equipment/tests/test_w7_oee.py`（20 条，全仓 244 条通过） |

## 四、演示怎么跑

```bash
# 1) OEE 演示数据（固定种子，结果可复现）
python manage.py seed_w7_oee --days 7 --reset --seed 20261214

# 2) 刀具寿命扫描（不开单，只看）
python manage.py check_tool_life --dry-run

# 3) 调度演示（6 单 3 车）
python manage.py seed_agvs --keep-battery
python manage.py demo_w5_schedule --reset --tasks 6
```

页面：`/#/equipment/oee`、`/#/logistics/agv-map`（admin / admin123）。

## 五、口径说明（评审容易被问）

- **OEE 产量是近似归集**：`WorkReport` 没有 `equipment_id`，现用 `step_type` 桥接，同工序多设备按运行分钟分摊。加了字段才能改实测。
- **换型时间是估算**：30 对换型全为估算值，等 B 给实测数据。
- **AGV 地图演的是方案不是实测**：时间 = 计划里程 ÷ 台账车速，不含装卸停留。
- **6 单演示基线会浮动**：取决于 AGV-03 起始停放点，基线 866.7~878.7 s，缩短约 62%，报告一律写"约 62%"。
- **跨模块主干**「领料→AGV→开工」不在本包内的测试范围（W7 时点尚未联调）。
