# 角色 D（设备与物流调度）· W6–W7 交付归档

> 交付人：杨雨洁（角色 D）
> 覆盖周次：**W6（11-23~11-29）**、**W7（11-30~12-06）**
> 分支：`dw3`　代码与文档同仓，文档正文在 `docs/role-d-w7/`

**2026-12-26 验收进度**　[PR #3](https://github.com/fengwan-ti/smartworks/pull/3) 的 7 个冲突已在 `a65c363` 解决，`f299261` 将 `main`（`dd687f9`）同步到 `dw3`，`d670f87` 完成 D-3 至 D-5。PR 仍打开，待 A 验收并合入 `main`。设备台账、AGV 台账、三率 OEE 使用 D 版，库龄分析使用 main 版。

12-26 原分支复测 326 项通过。增加 16 项回归后，后端全量结果为 **342 passed in 310.48s**。A 在 11-30 跑通的主链本次复测 **26/26 步**。下方交接单、章节和截图保留各自交付时的记录，当前演示流程见第四节。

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
| [D 验收补充（12-26）](D-验收补充-20261226.md) | 本次修复、页面入口和复测命令 |
| `00-总览-W6W7交付了什么.md` | 两周总览：做了什么、缺什么、演示命令、数字口径 |
| `00-W7完成清单.md` | W7 逐项完成度（含未做的项与原因） |
| `交接材料/D-交接单-W6W7-20261214.md` | **正式交接单**，15 项证据和表、接口、页面、遗留问题四问 |
| [PR #3 冲突解决说明](PR3-冲突解决说明-20261214.md) | 12-14 的逐项合并记录与页面验收证据 |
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
| `交接材料/D-OEE产量归集与equipment_id需求.md` | C | 初版提议，后续已改用排产工序的设备字段 |
| `交接材料/D-口径答复-给B-最终版.md` | B | 排产设备分配、换型时间实测与否、`seq` 稳定性 |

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
| 测试 | `backend/apps/equipment/tests/test_w7_oee.py`、`backend/apps/equipment/tests/test_oee_demo_safety.py`、`backend/apps/logistics/tests/test_w3_transport.py` |

设备迁移位于 `backend/apps/equipment/migrations/`，按以下顺序执行。

| 文件 | 用途 |
|---|---|
| `0005_equipmentstatuslog_oeerecord.py` | 建立设备状态流水和 OEE 日快照两张表 |
| `0006_equipment_last_tool_change_at_and_more.py` | 添加刀具寿命、上次换刀时间和换刀工单标识 |
| `0007_oeerecord_qty_source.py` | 记录 OEE 产量来源 |

## 四、演示怎么跑

已准备好数据时，直接运行 `scripts\3-启动系统.bat`，使用前端 `http://localhost:5173` 和后端 8000，演示停用 8090 网关。启动脚本会结束占用 5173 或 8000 的进程，请先确认这两个端口可用。

需要重新准备样本时，在已安装依赖、初始化基础数据的**独立演示库**上，从仓库根目录运行以下命令。`demo_w5_schedule --reset` 会删除所有手工搬运任务，`--apply` 会实际下发计划。

```bat
.venv\Scripts\python.exe backend\manage.py migrate
.venv\Scripts\python.exe backend\manage.py seed_w7_oee --days 7 --seed 20261214
.venv\Scripts\python.exe backend\manage.py check_tool_life --dry-run
.venv\Scripts\python.exe backend\manage.py seed_agvs --keep-battery
.venv\Scripts\python.exe backend\manage.py demo_w5_schedule --reset --tasks 6 --apply
scripts\3-启动系统.bat
```

登录后查看 [OEE 分析](http://localhost:5173/#/equipment/oee) 和 [AGV 回放](http://localhost:5173/#/logistics/agv-map)。`scripts/check_agv_replay.py` 可复核回放顺序、装卸停留和预计用时。`scripts/walk_main_chain.py` 会实际执行领料、报工、入库和发货等业务操作，应在演示库中单独运行。

## 五、口径说明（评审容易被问）

- **产量归属**　有效正常报工按本地完工日统计，未填 `end_time` 时按提交日统计。通过工单和工序序号找到排产工序的 `equipment_id`。不占设备的工序跳过，缺少工单、工序或设备映射时按工序能力和运行分钟分摊。明细中的 `qty_source` 区分直接归集、近似、混合和演示数据。
- **性能告警**　P 超过 100% 时保留计算值并提示核对。多日页面按设备去重，另列异常日期和记录数。12-26 临时样本中，同一设备两天的 P 为 100.01% 和 147%，页面显示 1 台设备、2 条异常记录。
- **换型时间**　30 对换型均为估算值。
- **AGV 地图**　回放调度计划。先执行已开始的任务，再按计划时间排序，未排时的任务按优先级和编号排列。每趟计算空驶及载货里程除以车速，再加一次装卸停留（当前 120 秒）。并行车辆取最长用时。12-26 浏览器实测六单三车约 327 秒。
- **6 单演示基线会浮动**：取决于 AGV-03 起始停放点，基线 866.7~878.7 s，缩短约 62%，报告一律写"约 62%"。
