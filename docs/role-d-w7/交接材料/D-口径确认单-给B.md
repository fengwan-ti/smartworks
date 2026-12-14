# 给 B（工艺与排产）的交付包

> 交付人：杨雨洁（角色 D：设备与物流调度）
> 日期：2026-11-30
> 你只需要看一件事：**我给你的设备能力接口这周没改，但 OEE 那边暴露了一个和你有关的缺口。**

---

## 一、结论先说

| 事项 | 状态 | 对你的影响 |
|---|---|---|
| `/api/v1/equipments/available/` 返回字段 | **一个都没改** | 你的 `row['changeover_minutes']` 可以继续用 |
| 新增字段 | 只有 `Equipment` 表加了两个刀具字段 | 不影响排产入参 |
| 契约测试 | `test_available_contract.py` 把这组字段名钉住了 | 以后我要是改名，测试先红，不会让你联调当天 `KeyError` |

---

## 二、我要问你的两件事（都是口径，不用你写代码）

### B-1 排产结果里能不能带"工序派给哪台设备"

**为什么要**：OEE 的 P（性能）和 Q（良品率）必须按设备算，但 C 的报工表只有 `work_order_id / operation_seq / step_type`，**没有设备字段**。

现在的做法：用 `step_type` 做桥——设备能力表说明哪台设备能做哪种工序，同工序有多台设备时按各自当天运行分钟占比分摊。

**问题**：两台同型号机床同时开工，分不清活是谁干的。所以 OEE 的 P 是**近似值**，报告里已经标成局限。

**如果你能给**：排产结果里加一个 `equipment_id`（或 `equipment_code`），我这边就能把分摊代码删掉，P 和 Q 变实测。

**如果不给**：我继续按工序类型分摊，报告里保留"近似归集"这条局限。这不影响交付，只影响精度。

### B-2 换型时间 30 对，是估算还是实测

P13 上我自己认的问题："30 对换型为 estimated，不是实测"。

- 有实测：我把真值换进去，OEE 的分母（setup 分钟）和你的排产结果同时变准；
- 没有实测：我保持 estimated，并继续用敏感性分析兜（±50% 只影响 makespan ±0.3%）。

**我要的不是数据，是一句话**：这批数是估的还是测的。报告里必须写清来源。

---

## 三、我这边你可能会用到的两样东西

### 3.1 设备能力接口的字段（W7 未变，贴一份备查）

`GET /api/v1/equipments/available/?step_type=cnc`

```json
{ "code": 0, "message": "ok", "data": [
  { "equipment_code": "EQ-CNC", "equipment_name": "数控车床",
    "step_type": "cnc", "precision_level": "high",
    "capacity_per_hour": "20.000",
    "changeover_minutes": 45,
    "status": "normal" } ] }
```

字段口径：

| 字段 | 含义 | 你要注意的 |
|---|---|---|
| `capacity_per_hour` | 每小时产能（件/小时） | 字符串（Decimal），用之前转数字 |
| `changeover_minutes` | 换型准备时间（分钟） | **不含在工序工时里**，排产要自己加 |
| `precision_level` | 精度等级 | `normal / high / precision` |
| `status` | 健康状态 | `normal / wearing / abnormal`；`abnormal` 的不要排 |

### 3.2 搬运任务派生：你传 legs，我建任务

`POST /api/v1/transport-tasks/from-legs/`

你排产出的 legs 数组可以原样传，幂等键是 `ref_operation_id`（= `pl_work_order_operation.id`）。**工单号会变、工序主键不会**，所以你重排之后不会重复派车。

---

## 四、一个提醒：换型时间会进 OEE 的分母

W7 的 OEE 把时间分成 `run / setup / down / idle` 四段，`setup` 就是换型调机时间。所以：

- 换型时间填得偏大 → OEE 的可用率 A 偏低；
- 填得偏小 → A 偏高，但排产会低估换型成本。

两边用的是**同一个数**，所以哪怕它是估算值，至少口径是一致的。这一点我在报告里写明了，避免被问"你们两个人算的不是一个东西"。

---

## 五、回执（复制回我就行）

```
B-1 排产结果带设备：能 / 不能 / 什么时候能给
B-2 换型时间：估算 / 实测（若有实测，文件在哪）
```

两条都不回也不会阻塞我交付，但会决定报告里那两条局限是"保留"还是"划掉"。
