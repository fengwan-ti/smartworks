# ER 图与数据字典 v1.0

> 维护人：A。任何表结构变更，先改本文件再改代码。
> 正式 ER 图（图片）在 W1 末用 draw.io 绘制，导出到 `docs/img/er-v1.png`。

## 一、实体分组总览（约 60 张表）

| 分组 | 应用 | 核心实体 | 建表状态 |
|---|---|---|---|
| 组织与权限 | core | User、Role、Menu、Department、Position、Shift、DataDict、OperationLog、Notification | **已建（Day 1）** |
| 人员 | planning | Employee、Skill、EmployeeSkill、Schedule、ShiftAssignment、Workload | 待建 |
| 主数据 | masterdata | Product、ProductFamily、Material、Customer、Supplier、Workshop、Workstation | 待建 |
| 工艺 | process | ProcessTemplate、ProcessRoute、RouteStep、Bom、BomItem、ChangeoverMatrix | 待建 |
| 设备能力 | equipment | EquipmentCapability（B 只读） | 待建 |
| 订单与计划 | order | SalesOrder、OrderItem、DemandForecast、Mps、MpsDetail、MaterialRequirement | 待建 |
| 排产 | planning | WorkOrder、WorkOrderOperation、Dispatch、CapacityLoad、SchedulePlan、SchedulePlanDetail | 待建 |
| 仓储 | inventory | Warehouse、Location、Batch、StockItem、StockTransaction、InboundOrder、InboundItem、OutboundOrder、OutboundItem、StockTaking、StockTakingItem | 待建 |
| 生产 | production | ReportRecord、WipRecord、AnomalyReport、TraceabilityRecord | 待建 |
| 质量 | quality | InspectionStandard、InspectionItem、InspectionOrder、DefectCode、DefectRecord、SpcData、VisionResult | 待建 |
| 设备 | equipment | Equipment、InspectionPlan、InspectionRecord、SensorReading、EquipmentStatusLog、Alarm、MaintenanceOrder、OeeRecord | 待建 |
| 物流 | logistics | Agv、RoadNode、RoadEdge、TransportTask、AgvSchedulePlan、AgvScheduleDetail、AgvPath | 待建 |
| 算法 | algorithms | AlgorithmTask、AlgorithmParam | 待建 |
| 分析 | analytics | KpiSnapshot | 待建 |

---

## 二、已建表（core 应用，Day 1 落地）

### 2.1 core_department 部门

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| code | varchar(32) 唯一 | ✔ | 部门编码 |
| name | varchar(64) | ✔ | 部门名称 |
| parent_id | bigint 外键→本表 | | 上级部门 |
| is_active | bool | ✔ | 是否启用，默认 true |
| created_at | datetime | 自动 | 创建时间 |

### 2.2 core_position 岗位

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| code | varchar(32) 唯一 | ✔ | 岗位编码 |
| name | varchar(64) | ✔ | 岗位名称 |
| description | varchar(255) | | 说明 |
| is_active | bool | ✔ | 是否启用 |

### 2.3 core_shift 班次

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| code | varchar(16) 唯一 | ✔ | 班次编码（DAY / MID） |
| name | varchar(32) | ✔ | 班次名称 |
| start_time | time | ✔ | 开始时间 |
| end_time | time | ✔ | 结束时间 |

### 2.4 core_menu 菜单与权限

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| code | varchar(64) 唯一 | ✔ | 菜单编码 |
| name | varchar(64) | ✔ | 显示名称 |
| parent_id | bigint 外键→本表 | | 上级菜单 |
| menu_type | varchar(10) | ✔ | dir 目录 / menu 菜单 / button 按钮 |
| path | varchar(128) | | 前端路由 |
| component | varchar(128) | | 前端组件路径 |
| icon | varchar(64) | | 图标名 |
| permission_code | varchar(64) | | 按钮权限码 |
| sort | int | ✔ | 排序，默认 0 |
| is_active | bool | ✔ | 是否启用 |

### 2.5 core_role 角色

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| code | varchar(32) 唯一 | ✔ | 角色编码 |
| name | varchar(64) | ✔ | 角色名称 |
| description | varchar(255) | | 说明 |
| is_active | bool | ✔ | 是否启用 |

### 2.6 core_role_menus 角色-菜单关联（多对多）

| 字段 | 类型 | 说明 |
|---|---|---|
| role_id | bigint 外键→core_role | 角色 |
| menu_id | bigint 外键→core_menu | 菜单 |

### 2.7 core_user 用户（继承 Django AbstractUser）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| username | varchar(150) 唯一 | ✔ | 登录名（继承） |
| password | varchar(128) | ✔ | 加密后的密码（继承） |
| email / first_name / last_name | — | | 继承字段 |
| is_active / is_staff / is_superuser | bool | ✔ | 继承字段 |
| last_login / date_joined | datetime | | 继承字段 |
| **name** | varchar(32) | | 姓名 |
| **employee_no** | varchar(32) | | 工号 |
| **department_id** | bigint 外键→core_department | | 部门 |
| **position_id** | bigint 外键→core_position | | 岗位 |
| **phone** | varchar(20) | | 手机号 |

加粗为用户扩展字段。用户与角色为多对多：`core_user_roles`。

### 2.8 core_data_dict 数据字典

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| dict_type | varchar(64) | ✔ | 字典类型（如 work_order_status） |
| dict_code | varchar(64) | ✔ | 字典编码（如 released） |
| dict_name | varchar(128) | ✔ | 显示名称（如 已下达） |
| sort | int | ✔ | 排序 |
| is_active | bool | ✔ | 是否启用 |

唯一约束：(dict_type, dict_code)。

### 2.9 core_operation_log 操作日志

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| user_id | bigint 外键→core_user | | 操作人 |
| action | varchar(64) | ✔ | 动作（login / create / update …） |
| target_model | varchar(64) | | 目标模型 |
| target_id | varchar(64) | | 目标 ID |
| detail | jsonb | | 详情快照 |
| ip | varchar(64) | | IP |
| created_at | datetime | 自动 | 时间 |

### 2.10 core_notification 通知

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| user_id | bigint 外键→core_user | ✔ | 接收人 |
| title | varchar(128) | ✔ | 标题 |
| content | text | | 内容 |
| biz_type | varchar(32) | | 业务类型 |
| biz_id | varchar(64) | | 业务 ID |
| is_read | bool | ✔ | 是否已读 |
| created_at | datetime | 自动 | 时间 |

---

## 三、待建表的关键字段（W2 之后逐个落地）

### 3.1 工艺相关（process，负责人 B）

**pr_process_template 工序模板**

| 字段 | 类型 | 说明 |
|---|---|---|
| id / code / name | — | 主键 / 模板编码 / 模板名（如"粗车"） |
| step_type | varchar(32) | 工序类型，设备能力据此匹配 |
| std_hours | decimal(8,3) | 标准工时 |
| required_equipment_type | varchar(32) | 所需设备类型 |
| key_params | jsonb | 关键工艺参数（转速、进给等） |
| inspection_rule | jsonb | 检验要求 |

**pr_route / pr_route_step 工艺路线与工序**

| 表 | 关键字段 |
|---|---|
| pr_route | id、code、product_id、**family_id**、version、status |
| pr_route_step | route_id、seq、template_id、std_hours、**required_equipment_type**、is_special |

**pr_bom / pr_bom_item**：bom（product_id、version、status）；item（material_id、qty_per、loss_rate）

**pr_changeover_matrix 换型时间矩阵**：from_product_id、to_product_id、changeover_minutes。唯一约束 (from, to)。

### 3.2 订单与排产（order / planning，负责人 B）

**pl_work_order 生产工单**

| 字段 | 类型 | 说明 |
|---|---|---|
| id / code | — | 主键 / 工单号 |
| product_id | 外键 | 产品 |
| qty | decimal(12,3) | 计划数量 |
| plan_start / plan_end | datetime | 计划开始 / 结束 |
| status | varchar(16) | draft / released / in_progress / paused / completed / closed / cancelled |
| priority | int | 优先级 |
| **frozen_flag** | bool | **冻结区标记：为 true 时不参与重排** |
| source_mps_id | 外键 | 来源 MPS |

**pl_work_order_operation 工单工序**

| 字段 | 类型 | 说明 |
|---|---|---|
| work_order_id | 外键 | 工单 |
| seq | int | 工序序号 |
| step_type | varchar(32) | 工序类型 |
| equipment_id | 外键 | 分配设备 |
| operator_id | 外键 | 分配人员 |
| plan_start / plan_end | datetime | 计划时间 |
| status | varchar(16) | pending / in_progress / completed |

**or_demand_forecast 需求预测**：product_id、period（周起始日）、forecast_qty、lower_bound、upper_bound、model、mape

**pl_schedule_plan 排产方案**：code、trigger_type、objective(jsonb)、kpi(jsonb)

### 3.3 仓储（inventory，负责人 C / D）

**in_batch 批次（追溯的锚点）**

| 字段 | 类型 | 说明 |
|---|---|---|
| batch_no | varchar(64) 唯一 | 批次号 |
| material_id / product_id | 外键 | 物料或成品 |
| source_type | varchar(16) | purchase 采购 / production 生产 |
| supplier_id | 外键 | 来源供应商 |
| in_date / expire_date | date | 入库日 / 效期 |
| qty | decimal(12,3) | 数量 |

**in_stock_transaction 库存流水**：batch_id、biz_type（inbound/issue/return/adjust）、ref_doc、qty、warehouse_id、location_id、operator_id、created_at

**in_location 库位**：warehouse_id、code、area、is_receiving（收料口）、is_shipping（发货口）

### 3.4 生产与追溯（production，负责人 C）

**pd_report_record 报工记录**：work_order_id、operation_seq、good_qty、defect_qty、work_hours、operator_id、equipment_id、report_time

**pd_traceability_record 追溯记录（每完成一道工序写一条）**

| 字段 | 说明 |
|---|---|
| finished_batch_no | 成品批次号 |
| material_batch_no | 消耗的原料批次号 |
| work_order_id / operation_seq | 工单与工序 |
| equipment_id / operator_id | 设备与操作人 |
| params | jsonb，当道工序的关键工艺参数 |
| inspect_result | 检验结果 |

### 3.5 质量（quality，负责人 C）

**qa_inspection_order 检验单**：code、inspection_type（IQC/IPQC/FQC）、work_order_id、product_id、material_id、qty、status（pending/inspecting/passed/failed/concession）、concession_reason

**qa_vision_result 视觉结果**：inspection_id、image_path、annotated_image_path、result（pass/fail）、defect_type、defect_area、score、algorithm、cost_ms

### 3.6 设备与物流（equipment / logistics，负责人 D）

**eq_equipment**：code、name、model、workshop_id、workstation_id、status、install_date

**eq_equipment_capability（D 写，B 读）**：equipment_id、step_type、precision_level、capacity_per_hour、params(jsonb)

**eq_equipment_status_log**：equipment_id、status（normal/wearing/abnormal）、confidence、features(jsonb)、detected_at、suggested_action

**lg_road_node / lg_road_edge 路网（D 建，A 读）**

| 表 | 关键字段 |
|---|---|
| lg_road_node | code、x、y、type（通道 / 装卸点 / 充电位） |
| lg_road_edge | from_node_id、to_node_id、distance、is_bidirectional |

**lg_transport_task**：code、type（领料/转序/入库/其他）、from_location、from_node_id、to_location、to_node_id、qty、priority、status、ref_doc

### 3.7 设备台账字段（D 提供，已确认）

**eq_equipment 设备台账**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| code | varchar(32) 唯一 | ✔ | EQ-<类型缩写>-<2位序号>，如 EQ-CNC-01 |
| name | varchar(64) | ✔ | 设备名称 |
| model | varchar(64) | | 型号 |
| manufacturer | varchar(64) | | 厂商 |
| workshop_id | 外键→md_workshop | ✔ | 所属车间 |
| workstation_id | 外键→md_workstation | | 所属工位（即 AGV 装卸点，用于派生转序搬运任务） |
| status | varchar(16) | ✔ | 
ormal / wearing / bnormal |
| install_date | date | | 安装日期 |
| is_active | bool | ✔ | 默认 true |
| remark | text | | 备注 |

> 台账的 status 是**当前值**（由最近一条状态记录同步），eq_equipment_status_log 是**历史**。
> 前端只读台账 status，不许直接写。

**eq_equipment_capability 设备能力（D 写，B 读）**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| equipment_id | 外键→eq_equipment | ✔ | 设备 |
| step_type | varchar(32) | ✔ | 可执行的工序类型（字典由 B 提供，见下） |
| precision_level | varchar(16) | | high / medium / 
ormal |
| capacity_per_hour | decimal(12,3) | | 每小时可加工件数 |
| setup_minutes | int | | 换型准备时间（分钟） |
| params | JSONField | | 动态参数，**只做展示** |
| is_active | bool | ✔ | 是否启用 |

唯一约束：(equipment_id, step_type)。

> ⚠️ **params 只给详情页用，排产匹配不许读它。** 否则排产就依赖动态参数结构，
> 以后加设备要改代码，正好撞上创新点 N4「元数据驱动、零改代码」。
> **匹配只走 step_type / capacity_per_hour / precision_level 三列。**

### 3.8 库存表拆分说明（A 拍板，已落地）

Django 一个应用只有一个 models.py，而原料仓归 C、成品仓归 D。两人同时改同一文件会让
makemigrations 互相覆盖，迁移历史错乱。**已拆为：**

`
apps/inventory/
├── models.py              只做汇总 import，不写模型
├── models_warehouse.py    C 负责（A 已按 3.3 节建 4 张共享表骨架）
├── models_finished.py     D 负责（成品入库单、发货出库单）
└── migrations/
`

A 先建 4 张共享表的原因：D 的成品单据要外键引用 Batch / Warehouse / Location，
等 C 建完 D 才能动会卡住。C 可自由改字段，改完跑 makemigrations inventory 即可。


---

## 三·九、W2 新增 7 张表完整字段（D 交付，A 已采纳，2026-11-13）

> 以下为 D 的 `01-字段清单-7张表.md` 原文并入。3.6 / 3.8 节原有的是「关键字段」摘要，
> 本节才是完整字段、约束与索引。**四人建表以本节为准。**


用途：A 的 `docs/er-v1.md` 第 3.6/3.8 节目前只有表名和「关键字段」，
下面是可以直接抄进去的完整字段表。**这是「统一数据库表和字段」这件事里 D 交的那一份。**

公共约定（照抄，不要另立）：主键 `id` 自增；业务编码 `code` 唯一；
`created_at`/`updated_at` 自动；数量 `decimal(12,3)`；金额 `decimal(12,2)`；
枚举存**小写字符串**；动态参数 `jsonb`；备注 `remark`；布尔 `is_` 开头。

---

## 1. eq_equipment 设备台账

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| code | varchar(32) 唯一 | ✔ | `EQ-<类型>-<2位序号>`，如 EQ-CNC-01 |
| name | varchar(64) | ✔ | 设备名称 |
| model | varchar(64) | | 型号 |
| manufacturer | varchar(64) | | 厂商 |
| workshop_id | 外键 → md_workshop | | 所属车间（SET_NULL） |
| workstation_id | 外键 → md_workstation | | 所属工位；工位的 `agv_load_point` 就是 AGV 装卸节点 |
| status | varchar(16) | ✔ | `normal` / `wearing` / `abnormal`，**当前值，前端只读** |
| install_date | date | | 安装日期 |
| is_active | bool | ✔ | 默认 true |
| remark | varchar(255) | | 备注 |

历史：`django-simple-history` 记录（表 `hist_equipment`）。

## 2. eq_equipment_capability 设备能力（D 写，B 只读）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| equipment_id | 外键 → eq_equipment | ✔ | 设备（级联删除） |
| step_type | varchar(32) | ✔ | 11 个工序类型之一 |
| precision_level | varchar(16) | ✔ | `high` / `medium` / `normal` |
| capacity_per_hour | decimal(12,3) | ✔ | 件/小时 |
| setup_minutes | int | ✔ | 换型准备分钟（默认 0） |
| params | jsonb | | **只做展示，不参与排产匹配** |
| is_active | bool | ✔ | 默认 true |

约束：`UNIQUE(equipment_id, step_type)`；索引 `(step_type, is_active)`。

## 3. lg_road_node 路网节点

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| code | varchar(16) 唯一 | ✔ | `N001`…`N029`，**三位数字** |
| name | varchar(64) | | 节点名称（如「5#钻床装卸点」） |
| x | int | ✔ | X 坐标，**毫米** |
| y | int | ✔ | Y 坐标，**毫米** |
| node_type | varchar(16) | ✔ | `lane` 通道 / `dock` 装卸点 / `charger` 充电位 |
| is_active | bool | ✔ | 默认 true |
| remark | varchar(255) | | 备注 |

## 4. lg_road_edge 路网边

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| from_node_id | 外键 → lg_road_node | ✔ | 起点（级联删除） |
| to_node_id | 外键 → lg_road_node | ✔ | 终点 |
| distance | decimal(12,3) | ✔ | **沿路长度（毫米）**，不是两点直线距离 |
| is_bidirectional | bool | ✔ | 默认 true（双向边只存一条，不建反向） |
| is_active | bool | ✔ | 默认 true |
| remark | varchar(255) | | 备注 |

约束：`UNIQUE(from_node_id, to_node_id)`；`CHECK(from_node_id <> to_node_id)`；
`CHECK(distance > 0)`。历史表：`hist_road_edge`。

## 5. in_finished_inbound 成品入库单

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| code | varchar(32) 唯一 | ✔ | `PI-YYYYMMDD-001` |
| batch_id | 外键 → in_batch | ✔ | 成品批次（PROTECT） |
| product_id | 外键 → md_product | ✔ | 产品（PROTECT） |
| qty | decimal(12,3) | ✔ | 入库数量，必须 >0 |
| warehouse_id | 外键 → in_warehouse | ✔ | 仓库（PROTECT） |
| location_id | 外键 → in_location | | 库位 |
| work_order_code | varchar(32) | | 来源工单号（B 的表建好后可加外键，字符串保留做对账） |
| inspection_code | varchar(32) | | 检验单号；填了就校验必须 passed |
| inbound_date | date | ✔ | 入库日期 |
| status | varchar(16) | ✔ | `draft` / `confirmed` / `cancelled` |
| operator_id | 外键 → core_user | | 操作人 |
| remark | varchar(255) | | 备注 |

## 6. in_shipment 发货出库单

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| code | varchar(32) 唯一 | ✔ | `SH-YYYYMMDD-001` |
| customer_id | 外键 → md_customer | | 客户 |
| warehouse_id | 外键 → in_warehouse | ✔ | 发货仓库 |
| order_code | varchar(32) | | 来源订单号 |
| ship_date | date | | 发货日期 |
| status | varchar(16) | ✔ | `draft` / `confirmed` / `shipped` / `cancelled` |
| operator_id | 外键 → core_user | | 操作人 |
| remark | varchar(255) | | 备注 |

## 7. in_shipment_item 发货明细

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | bigint 自增 | ✔ | 主键 |
| shipment_id | 外键 → in_shipment | ✔ | 发货单（级联删除） |
| batch_id | 外键 → in_batch | ✔ | 批次（PROTECT） |
| qty | decimal(12,3) | ✔ | 必须 >0 |
| location_id | 外键 → in_location | | 发货库位 |
| remark | varchar(255) | | 备注 |

约束：`UNIQUE(shipment_id, batch_id)`；`CHECK(qty > 0)`。

---

## 与 C 的边界（一句话写进契约）

> **成品仓与原料仓同库不同单据表。**
> 底层 `in_warehouse` / `in_location` / `in_batch` / `in_stock_transaction` 由 C 维护；
> D 只新增 `in_finished_inbound` / `in_shipment` / `in_shipment_item` 三张单据表，
> 库存变动一律写 C 的 `in_stock_transaction`，**不新建任何"成品库存表"**。

## 需要 A 补进 api-contract 的四条

1. `step_type` 11 个值（`cutting` … `inspection`）列入字典，写明「B 的工艺模板只能从这 11 个里选」。
2. 路网口径：**编号 N001-N029、单位毫米、不可达用 `null`**、双向边只存一条。
3. 设备能力唯一定位：`(equipment_id, step_type)`，B 只读 `step_type / precision_level / capacity_per_hour` 三列。
4. 错误码：14501/14502 沿用已登记；新增 `14104 成品批次不属于该产品`（当前用序列化器校验 + `14104`）。


---

## 四、命名与字段约定（全员必须遵守）

| 约定 | 规则 |
|---|---|
| 表名 | `<应用名>_<实体>`，如 production_report_record |
| 主键 | 统一 `id`，bigint 自增 |
| 业务编码 | 统一 `code`，字符串，唯一 |
| 外键 | `xxx_id` |
| 时间 | `created_at` / `updated_at` 自动维护；业务时间以 `_time` 或 `_at` 结尾 |
| 日期 | 以 `_date` 结尾 |
| 金额 | decimal(12,2)，禁止 float |
| 数量 | decimal(12,3)，禁止 float |
| 布尔 | `is_` 开头 |
| 百分比 | 存 0~100 数值，字段名以 `_rate` 结尾 |
| 枚举 | 小写字符串，不用数字 |
| 动态参数 | jsonb |
| 备注 | 统一 `remark` |

## 五、状态值统一表

| 对象 | 允许取值 |
|---|---|
| 销售订单 sales_order.status | draft → confirmed → scheduled → in_production → shipped → closed（异常 cancelled） |
| 生产工单 work_order.status | draft → released → in_progress → paused → completed → closed（异常 cancelled） |
| 工序 operation.status | pending → in_progress → completed |
| 搬运任务 transport_task.status | pending → assigned → running → done（异常 cancelled） |
| 检验单 inspection_order.status | pending → inspecting → passed / failed / concession |
| 库存单据 in/outbound.status | draft → confirmed → done（异常 cancelled） |
| 维修工单 maintenance_order.status | draft → assigned → in_progress → done |
| AGV status | idle → busy → charging → offline |
| 设备状态 equipment_status_log.status | normal → wearing → abnormal |

---

## 四、W7 新增两表与口径更正（2026-12-14，A 核对后补）

### 4.0 先更正三处与实现不一致的地方

核对 D 的实现代码后发现，本文件此前有几处描述与真实表结构/状态机不符。
**保留更正记录比悄悄改掉更有用** —— 评委会拿 ER 图对照代码，对不上就是硬伤。

| 位置 | 原来写的 | 实际实现 | 影响 |
|---|---|---|---|
| `eq_equipment_status_log` 的字段 | `status(normal/wearing/abnormal)、confidence、features…` | **`run_status`（run/setup/down/idle/off）+ `stop_reason` + `started_at/ended_at` + `duration_minutes` + `source` + `alarm_id`** | **语义都不同**：原来写的是「设备健康三态历史」，实际是「运行状态分段流水」。三态是 `eq_equipment.status` 的当前值，历史靠 alarm 与 state 识别结果，不是这张表 |
| `maintenance_order.status` | `draft → assigned → in_progress → done` | **`created → assigned → repairing → done`（异常 cancelled）** | 状态名对不上，前端按旧名判断会失效 |
| `AGV status` | `idle → busy → charging → offline` | **`idle / running / charging / maintenance`** | 同上 |
| `库存单据 status` | `draft → confirmed → done` | **`draft → confirmed`（异常 cancelled）** | 没有 done 这个态 |

> 这三处都不影响功能，但**影响文档可信度**。以后改状态机请同步改本文件。

### 4.1 eq_equipment_status_log 设备运行状态流水（新建）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigint PK | — |
| equipment_id | bigint FK → eq_equipment | 哪台设备 |
| run_status | varchar(16) | `run / setup / down / idle / off` |
| stop_reason | varchar(16) | `fault / tool_wear / material / changeover / no_order / manpower / other` |
| started_at | datetime | 本段开始 |
| ended_at | datetime NULL | **为空 = 当前正在这一段** |
| duration_minutes | int NULL | 段时长；跨天时按交集切到当天 |
| source | varchar(16) | `manual / sensor / alarm / system` |
| alarm_id | bigint NULL FK → eq_alarm | 由告警触发的段 |
| remark | varchar(255) | — |
| is_active / created_at | — | — |

**约束**：部分唯一索引 `uk_statuslog_open_per_eq`（`condition: ended_at IS NULL`），
保证一台设备同一时刻只有一条未结束段；切换状态时先关旧段、再开新段。

### 4.2 eq_oee_record OEE 日快照（新建）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigint PK | — |
| equipment_id | bigint FK → eq_equipment | 哪台设备 |
| stat_date | date | 统计日 |
| planned_minutes / run_minutes / setup_minutes / down_minutes / idle_minutes | int | 时间账本（OEE 的 A 就靠它算） |
| output_qty / good_qty | decimal(12,3) | 产出与良品（P 与 Q 靠它算） |
| ideal_capacity_per_hour | decimal(12,3) | 理想产能 |
| availability / performance / quality / oee | decimal(6,4) | 三率与综合值 |
| is_active / created_at / updated_at | — | — |

**约束**：`UNIQUE (equipment_id, stat_date)` —— 按日重算幂等，不会越算越多。

### 4.3 字段变更（3 处）

| 表 | 字段 | 类型 | 说明 |
|---|---|---|---|
| eq_equipment | tool_life_hours | decimal(8,2) default 0 | 刀具额定寿命（小时），0 = 不跟踪 |
| eq_equipment | last_tool_change_at | datetime NULL | 上次换刀时间，换刀工单完工时回填，作为累计起点 |
| eq_maintenance_order | is_tool_change | bool default false | 区分「修故障」与「按寿命换刀」 |

**迁移**：`0005_equipmentstatuslog_oeerecord.py`、`0006_equipment_last_tool_change_at_and_more.py`

### 4.4 两张表的 OEE 计算口径（写在这里，免得每次都要翻代码）

```
A 可用率 = run_minutes / planned_minutes        # off 不计入 planned
P 性能率 = output_qty / (ideal_capacity_per_hour × run_minutes / 60)
Q 质量率 = good_qty / output_qty
OEE     = A × P × Q
```

三条硬口径：

1. **`off` 不算计划时间** —— 否则全厂 OEE 随订单饱满度漂移（没排产时分母变大，OEE 假性变低）。
2. **`planned=0` 返回 0，不返回 100%** —— 没生产就没有 OEE，不能让它满分污染加权平均。
3. **P > 1 只告警、不截断** —— 超过 100% 说明数据错（产量归错设备/理想产能填小），截断会把错藏起来。

> 已知局限：报工表当初没有设备字段，产量是按 `step_type` + 当天运行分钟占比**近似归集**。
> B 已确认 `pl_work_order_operation.equipment_id` 存在，`dw3` 与 main 合并后可改成按设备实测。

