# 接口与功能进度看板

> 状态取值：⬜ 未开始 / 🟡 开发中 / ✅ 已上线 / ⛔ 已取消
> **最近更新：2026-12-14**（重写：上一版停在 11-15，多数模块还写着「未开始」，与事实不符）
> 本文件描述 **main 分支** 上已经合入的东西。D 的 `dw3` 已于 12-14 经 `f299261` 并入（PR #3 七冲突已解），B 的 `opt-algorithms` 还没合，见第五节。

---

## 一、模块级进度（main 分支实测）

接口数来自 `/api/v1/` 下叶子路径统计（一个资源带 6 类方法算 1 条路径）。

| 应用 | 负责人 | 接口数 | 状态 | 说明 |
|---|---|---|---|---|
| core | A | **49** | ✅ 已上线 | 登录、用户、角色、菜单、字典、日志、通知、部门、岗位；`/core/me/` 支持 GET/POST（**头像与改密码**） |
| masterdata | A | **44** | ✅ 已上线 | 产品族、产品、物料、客户、供应商、车间、工位 + 7 个 options |
| process | B | **35** | ✅ 已上线 | 工序模板、工艺路线、BOM（含损耗率）、换型矩阵、Excel 导入导出 |
| order | B | **32** | ✅ 已上线 | 销售订单、MPS（含齐套检查）、需求预测（SARIMA，MAPE 2.49%） |
| planning | A / B | **45** | ✅ 已上线 | 人员技能（A）+ 排产方案/工单/工序/派工（B） |
| inventory | C / D | **81** | ✅ 已上线 | C 的原料仓（10 表、FIFO、盘点）+ D 的成品仓（入库/发货/库龄）+ **库存周转率与缺料预警**（W6 新增） |
| production | C | **26** | ✅ 已上线 | 报工、在制品、异常、批次追溯（正查/反查/节点） |
| quality | C | **42** | ✅ 已上线 | 检验单、缺陷、SPC（x̄±3σ / Cp / Cpk）、AQL 抽样、视觉检测（**T4 二分类模型已上线**）、缺陷定位 |
| equipment | D | **83** | ✅ 已上线 | 台账、能力矩阵、step-types、传感器读数、监测总览、告警（扫描/确认/关闭/统计）、维修工单、点检；**W7：设备状态流水、OEE 记录/汇总/重算、刀具寿命**（已随 `dw3` 并入） |
| logistics | D | **49** | ✅ 已上线 | 路网导入/矩阵/体检/最短路、AGV 台账与充能、搬运任务（派生/派车/状态流转/联动撤销）、任务 1/2 调度、方案留档 |
| analytics | A | **1** | ✅ 已上线 | 看板聚合（KPI 10 项 + 路网体检 + 任务进度 + **按角色待办卡片**） |
| integration | — | 0 | ⬜ 预留 | 外部接入空壳 |

**合计 487 条业务接口**（其中动作类 158 条，口径同 `scripts/collect_design_facts.py` 的 `ACTION_HINTS`）。
> 487 = main 上的 466 + `dw3` 并入的 21 条（equipment OEE/刀具 +17、inventory 成品仓 +4）。

### 本轮（12-14）新增

| 项 | 内容 |
|---|---|
| `POST /core/me/` | 保存自己的头像（`avatar_style` + `avatar_config`）与改密码；**不需要 system:user 权限码**，普通操作工也能用 |
| `core_user.avatar_style / avatar_config` | 迁移 `core.0003`；只存配置不存图片 |
| 库存周转率 / 缺料预警 | 合入 C 的 `24ccc62`：`GET /inventory/stock/turnover/`、`/inventory/stock/shortage/` |
| 领料单按天过滤 | 合入 C 的 `79b97a8`：`?created_at_after=&created_at_before=` |
| 视觉 T4 模型 | 合入 C 的 `model_t4.json` + `features.py`（12 手工特征 + 144 维 HOG + LR） |

### 并入 `dw3` 的 W7 第二批（D-3 / D-4 / D-5，12-14）

| 项 | 内容 |
|---|---|
| **D-3 产量归集改实测** | `equipment/services.py` 的 `allocate_day_output` 改为先按报工 `(work_order_id, operation_seq)` 查 `pl_work_order_operation.equipment_id` 归属，命中即记 `qty_source=MEASURED_BY_OPERATION`；只有「有报工无工单 / 工序未定设备」才回退「工序类型 + 运行分钟占比」近似，并在 `qty_source` 里如实标注（`ALLOCATED_BY_STEP_TYPE` / `MIXED_MEASURED_AND_ALLOCATED`）。`eq_oee_record` 新增 `qty_source`（迁移 `equipment/0007`） |
| **D-4 P>1 显形** | 后端原本只告警（`performance_over_1` / `warnings`）；现在 `/oee-records/`、`/oee/summary/` 直接下发这两个字段 + `qty_source_label`，OEE 页用 `<el-alert>` 把「N 台设备 P > 100%」写在 KPI 下方，明细表加「产量来源」列并给 P>1 行打标 |
| **D-5 AGV 装卸停留** | `transport-tasks` 新增 `handling_seconds`（= `scheduling.DEFAULT_HANDLING_SECONDS` = 120 s/趟）；AGV 地图动画时间轴从「里程 ÷ 车速」改为「里程 ÷ 车速 + 载货段末尾停留」，ETA 与进度条同步按时间轴算（同一批任务实测 130.5 m 由 1′15″ 变 3′15″） |

---

## 二、数据与页面规模

| 指标 | 数值 | 统计方式 |
|---|---|---|
| 数据模型 / 数据表 | **70 / 90** | `_meta` + `sqlite_master`；88 是 main 原值，+2 是 W7 的 `eq_equipment_status_log`、`eq_oee_record` |
| 前端页面 | **52 个页面视图 / 56 条路由**（占位页 0） | `find src/views + router` 统计 |
| 菜单 | **58 条 / 10 个目录** | `init_core` |
| 字段规范 | **70 模型 0 违规** | `manage.py check_schema` |
| 菜单 ↔ 路由一致性 | **0 条失效**（叶子菜单都有对应路由） | `scripts/check_menu_routes.py` |

---

## 三、七项课程任务（main 上的真实状态）

| 任务 | 负责人 | 算法 | 接口 | 实测指标 |
|---|---|---|---|---|
| 1 单 AGV 调度 | D | ✅ | ✅ | 已随 `dw3` 并入 main；基线 makespan 878.7 s |
| 2 多 AGV 调度 | D | ✅ | ✅ | **约 −62%**（866.7~878.7 s → 327.1 s），已随 `dw3` 并入 main |
| **3 路径规划** | **A** | ✅ | ✅ | 29 节点 841 格 **0.45 ms**；与暴力枚举 5/5 一致；与 D 的矩阵零误差 |
| 4 表面缺陷检测 | C | ✅ | ✅ | **二分类**：acc **87.16%** / F1 0.9167 / 漏检 3.86%（1800 张 NEU-DET） |
| 5 缺陷定位 | C | ✅ | ✅ | recall@IoU0.5 = **0.11**（传统法上限，是已知短板） |
| 6 设备状态监测 | D | ✅ | ✅ | 8 台 → 7 告警 / 3 critical → 3 维修单；OEE 三率（A 93.6 / P 74.9 / Q 96.0，整体 67.4%）已在 main |
| 7 订单预测 | B | ✅ | ✅ | MAPE **2.49%**（单产品口径）；B 另有六产品均值 3.66%→3.22%（在 `opt-algorithms`） |

D 的两项、C 的两项均已在 main；B 的 CP-SAT / A\* 仍在 `opt-algorithms` 上（见第五节）。

---

## 四、测试现状

> 2026-12-14 实测（`dw3` 合并 main 之后）：**326 passed / 0 failed**（5 分 00 秒）。
> 上一版记的「284 passed / 2 failed」是 12-14 早些时候的 main；2 个失败是 `apps/process/tests/test_commands.py`
> 的 Excel 用例在受限目录报 `PermissionError WinError 5`，本次在 D 的普通用户环境里跑过，**0 失败**，可以确认是环境相关。
> 数量的增量来自：C 补合的 4 个文件 + D 的 W7（OEE/状态流水/刀具）+ 本轮新加的 6 条（D-3~D-5）。

跑法：

```bat
cd SmartWorks\backend
..\.venv\Scripts\python.exe -m pytest -o addopts="" -q
```

**注意口径**：`manage.py test` 只发现 Django `TestCase` 写法，数量明显少于 pytest（pytest 同时收 unittest 与
pytest 两种写法）。**以 pytest 为准。**

---

## 五、分支合并状态（重点）

| 分支 | 提交 | 状态 | 卡在哪 |
|---|---|---|---|
| `main` | — | 已含 A + C（12-14） | — |
| `origin/dw3`（D） | 21 条 | ✅ **已合**（`a65c363` 解七冲突 → `f299261` 二次合 main） | PR #3 可快进关闭 |
| `origin/feature/opt-algorithms`（B） | 5 条 | ❌ **未合** | 依赖已补（ortools/sklearn/joblib），等 B 贴 `benchmark_schedule` 输出证明真跑 CP-SAT |
| `origin/feature/c-apps`（C） | 6 条 | ✅ 已合（`8c7d382` + 补合 4 文件） | — |

**D 已并入的部分**：`eq_equipment_status_log` / `eq_oee_record` 两张表（迁移 `equipment/0006`、`0007`）、
equipment 下新增 17 条路径（`oee-records` 含 `compute` 6 条、`oee/summary` 1 条、`status-logs` 含 `close` 6 条、
`tool-life` / `tool-life-scan` 4 条）、6 个错误码（14311~14314 / 14221~14222）、OEE 真页面（`OeeAnalysis.vue`）、AGV 地图页。

**合入时顺带修的两处**（不是 D 的功能，但不修就跑不起来）：
① `backend/apps/inventory/tests.py` 与 `backend/apps/inventory/tests/` 包**同名模块 `tests`**，pytest 一收就
`import file mismatch` 中断 → 已把前者并入包内 `tests/test_c_warehouse_api.py`（前者是后者的严格超集，多一条
`test_list_filter_by_created_at_range`），总用例数不变；
② 前端新增的 `@dicebear/core|collection` 在 `package.json` 里但 `node_modules` 没装 → `npm install` 后 build 通过（`package-lock.json` 无实质变更，已还原）。

**B 未合的部分**：CP-SAT 排产与派工、CP-SAT AGV 分配排序、A\*、敏感性分析、
设备 RandomForest、ONNX 适配器、4 个页面的算法开关。

---

## 六、已知缺口（不在 main 上的、或做不了的）

| # | 缺口 | 原因 | 谁能补 |
|---|---|---|---|
| 1 | 视觉 T4 未达 90% | 87.16%，传统特征已饱和 | C |
| 2 | 视觉误报率无法证明 | 只有 6 张缺陷图，无 OK 图 | C |
| 3 | 缺陷定位 recall 0.11 | 传统方法上限 | C |
| 4 | 排产人员无限产能 | 未建模班次与人员日历 | B |
| 5 | AGV 无时间窗/充电排队 | 未建模 | B |
| ~~6~~ | ~~OEE 产量按工序近似归集~~ | **已补（D-3，12-14）**：改为先按报工 `(work_order_id, operation_seq)` → `pl_work_order_operation.equipment_id` 实测归集，只有对不上才近似，且 `qty_source` 如实标注来源 | ✅ D |
| 7 | 换型时间 30 对是估算 | 无实测数据；敏感性分析显示 ±50% 只影响 makespan ±0.3% | 无法补 |
| 8 | 单件级追溯 / 扫码上架 / 扫码开工 | **需扫码枪** | 硬件 |
| 9 | 采购询价/比价/合同 | 明确写进 `non-goals.md` | 不做 |
| 10 | 前端自动化测试 | 人力不足 | 补 Playwright 冒烟 |
| 11 | 生产部署未执行 | 没有服务器 | 按《部署与形态说明》8 步上线 |

---

*维护：A。改本文件时请同时更新「最近更新」日期。*
