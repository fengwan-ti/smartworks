# W7 接口与表变更清单（给 A 并入契约与 ER）

> 变更人：D（设备与物流调度）
> 适用版本：`dw3` 分支，W7 提交
> 用法：本文件已按 `docs/api-contract.md` 的写法组织，直接复制对应小节即可；表结构可直接贴进 ER 图 v1 的附录。

---

## 一、新增路由（6 条）

| 方法 | 路径 | 说明 | 错误码 |
|---|---|---|---|
| GET / POST | `/api/v1/equipment/status-logs/` | 运行状态流水。POST 即"切状态"，会自动收盘上一段并开出新段 | 14311 / 14312 / 14314 |
| POST | `/api/v1/equipment/status-logs/{id}/close/` | 手动结束当前段（补录用） | 14313 |
| GET | `/api/v1/equipment/oee-records/` | OEE 日记录（只读）。支持 `stat_date` / `date_from` / `date_to` / `equipment_code` | 14221 |
| POST | `/api/v1/equipment/oee-records/compute/` | 按日重算，幂等（同日重复调用覆盖旧值） | 14221 / 14222 / 14314 |
| GET | `/api/v1/equipment/oee/summary/` | 看板主接口：逐设备行 + 时间加权整体 OEE | 14221 / 14222 |
| GET | `/api/v1/equipment/equipments/{id}/tool-life/`<br>POST `/api/v1/equipment/equipments/tool-life-scan/` | 刀具寿命查询 / 批量扫描并开单 | — |

**请求/响应示例（`POST /status-logs/`）**

```json
// 请求
{ "equipment": 3, "run_status": "down", "stop_reason": "fault", "remark": "主轴异响" }

// 响应（统一响应体）
{ "code": 0, "message": "ok",
  "data": { "id": 88, "equipment": 3, "run_status": "down", "stop_reason": "fault",
            "started_at": "2026-11-30T09:12:00+08:00", "ended_at": null,
            "duration_minutes": null } }
```

**`GET /oee/summary/?stat_date=2026-11-30&days=7` 的 data 结构**

```json
{ "stat_date": "2026-11-30", "days": 7,
  "overall": { "availability": 0.898, "performance": 0.765, "quality": 0.948, "oee": 0.652,
               "planned_minutes": 20160, "run_minutes": 18105 },
  "rows": [ { "equipment_code": "EQ-CNC", "equipment_name": "数控车床",
              "oee": 0.772, "availability": 0.91, "performance": 0.85, "quality": 0.99,
              "planned_minutes": 2880, "output_qty": 960, "good_qty": 950 } ] }
```

---

## 二、新增表（2 张）

```sql
-- 1. 运行状态流水：OEE 的时间账本
eq_equipment_status_log (
  id                 bigint PK,
  equipment_id       bigint FK -> eq_equipment,
  run_status         varchar(16)   -- run / setup / down / idle / off
  stop_reason        varchar(16)   -- fault / tool_wear / material / changeover / no_order / manpower / other
  started_at         datetime
  ended_at           datetime NULL -- 为空 = 当前正在这一段
  duration_minutes   int NULL
  source             varchar(16)   -- manual / sensor / alarm / system
  alarm_id           bigint NULL FK -> eq_alarm
  remark             varchar(255)
  is_active          bool
  created_at         datetime
)
-- 部分唯一约束：一台设备同一时刻只能有一条未结束段
-- UNIQUE (equipment_id) WHERE ended_at IS NULL   [uk_statuslog_open_per_eq]

-- 2. OEE 日快照
eq_oee_record (
  id                        bigint PK,
  equipment_id              bigint FK -> eq_equipment,
  stat_date                 date,
  planned_minutes           int,
  run_minutes               int,
  setup_minutes             int,
  down_minutes              int,
  idle_minutes              int,
  output_qty                decimal(12,3),
  good_qty                  decimal(12,3),
  ideal_capacity_per_hour   decimal(12,3),
  availability              decimal(6,4),
  performance               decimal(6,4),
  quality                   decimal(6,4),
  oee                       decimal(6,4),
  is_active                 bool,
  created_at / updated_at   datetime
)
-- UNIQUE (equipment_id, stat_date)
```

---

## 三、字段变更（3 处）

| 表 | 字段 | 类型 | 说明 |
|---|---|---|---|
| `eq_equipment` | `tool_life_hours` | decimal(8,2) default 0 | 刀具额定寿命（小时），0 = 不跟踪 |
| `eq_equipment` | `last_tool_change_at` | datetime NULL | 上次换刀时间；换刀工单完工时自动回填，累计起点 |
| `eq_maintenance_order` | `is_tool_change` | bool default false | 是否换刀工单；true 时完工回填上面那个字段 |

**迁移文件**：`0005_equipmentstatuslog_oeerecord.py`、`0006_equipment_last_tool_change_at_and_more.py`

---

## 四、错误码（D 段 14xxx）

| 码 | 所属子段 | 含义 | 触发场景 |
|---|---|---|---|
| 14311 | 143xx 状态记录 | 未知的运行状态 | `run_status` 不在五个枚举内 |
| 14312 | 143xx 状态记录 | 未知的停机原因 | `stop_reason` 不在七个枚举内 |
| 14313 | 143xx 状态记录 | 结束时间早于开始时间 | 手动 close 传了更早的时间 |
| 14314 | 143xx 状态记录 | 设备不存在 | `equipment` 传了不存在的 id |
| 14221 | 142xx 设备台账 | `stat_date` 格式错误 | 传 `2026-13-01` 之类 |
| 14222 | 142xx 设备台账 | `days` 参数非法 | 传 0 或负数 |

> **号段冲突记录（建议写进团队约定）**：原计划用 14201~14206，核对 `docs/error-codes.md` 后发现 `14201` = 设备编码重复、`14203` = 工序类型非法，已被占用。改成上述分散号段后无冲突。
> 结论：**新增错误码前先跑一遍号段占用检查，不要按顺序往下排。**

---

## 五、菜单变更

| 菜单 code | 名称 | 路径 | 权限码 | 父目录 | 排序 |
|---|---|---|---|---|---|
| `logistics_agv_map` | AGV 地图 | `/logistics/agv-map` | `logistics:agv-map` | `logistics` | 45 |

已同时写进：

- `apps/core/management/commands/init_core.py`（新增库初始化时就带上）
- `apps/equipment/management/commands/seed_d_menus.py`（已初始化的库补登记）

> 注意 `seed_d_menus.py` 的兜底逻辑已改为按父 code 找目录（`FALLBACK_DIRS`）。原实现父目录缺失时会把物流菜单挂到"设备管理"下面，排序号还是 30，看不出来错。

---

## 六、与既有契约的兼容性

| 改动 | 是否破坏既有调用方 |
|---|---|
| 新增两张表 | 否 |
| `Equipment` 加两个字段 | 否（`/equipments/available/` 未新增字段，B 的排产代码不受影响） |
| 新增 6 条路由 | 否 |
| 新增 6 个错误码 | 否（前端只判 `code === 0`） |

**唯一需要留意**：`/equipments/available/` 的返回字段一个都没改。B 的代码里写死了 `row['changeover_minutes']`，这周我没有动它，也有一组契约测试（`test_available_contract.py`）把它钉住。
