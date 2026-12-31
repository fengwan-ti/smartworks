# 给 B（工艺与排产）的交付包 —— 回执与后续

> 交付人：杨雨洁（角色 D：设备与物流调度）
> 日期：2026-12-14
> 你的回执（`B-回执-D-02-20261214.md`）我已经收到并处理，这一包是**结论 + 我需要你后续配合的两件小事**。
> 不急，合并前后都行，不阻塞你。

---

## 一、包里有什么

| 文件 | 用途 |
|---|---|
| `D-README-给B.md` | 本文件 |
| `D-回执-给B-20261214.txt` | 我对你两条答复的处置（可直接回我一句「收到」） |
| `D-口径确认单-给B.md` | 11-30 那版原始提问，留档用，**不用再回** |

---

## 二、你的两条答复，我这边怎么用

### B-1 排产结果带设备 → **你这个答复帮我解决了一个大问题**

你说 `pl_work_order_operation.equipment_id` 早就存在、不需要新增字段。那我 OEE 的产量归集就有两条路可走：

| 方案 | 数据来源 | 精度 | 我做的时间 |
|---|---|---|---|
| 现在（第一代） | `step_type` 桥接 + 运行分钟分摊 | 近似，同工序多台机会互相污染 | 已上线 |
| 第二代-A | 报工 `(work_order_id, operation_seq)` → 排产 `operation.equipment_id` | 每条报工精确到设备 | 合并后半天 |
| 第二代-B | C 在报工表直接加 `equipment_id` | 最准，但要多改一张表 + 迁移 | 看 C |

我优先走 **第二代-A**：不用改表、不用 C 配合，只要 `mo_report_record.work_order_id` 与 `pl_work_order_operation.work_order_id` 同源、`operation_seq` 对得上 `seq`。

所以只要你确认一句「`work_order_id` 是同一个口径」，我就能把近似分摊整个删掉。

### B-2 换型时间是估算 → **接受，我这边这条遗留项关闭了**

- 30 对全为估算（`source=estimated`）；
- 敏感性 ±50% 只影响 makespan ±0.3%，不影响结论 —— 我不再拿它当 OEE 偏差的解释；
- 你排产用 `pr_changeover_matrix`（产品对矩阵），我用 `/equipments/available/` 的 `changeover_minutes`（设备能力默认值），**两份数不混用**，这条已写进我的文档。

---

## 三、我请你后续配合的两件事（都很小）

1. **确认一句口径**：`mo_report_record.work_order_id` 是否与 `pl_work_order_operation.work_order_id` 同源、可直接 join？`operation_seq` 是否对得上你那边的 `seq`？
2. **字段别改名**：`GET /planning/schedule-plans/{id}/gantt/` 的 `bars[].equipment_id` 我可能用来做 OEE 日归集的交叉校验，改名请提前一天说。

如果第 1 条的答案是「不同源」，那第二代-A 就不可行，我改走「请 C 加字段」——**这不影响交付，只影响精度**，我会在报告里保留「近似归集」这条局限。

---

## 四、我这周给你的三样东西（已上线，可直接用）

### 4.1 OEE 汇总：看「计划给谁、实际跑成什么样」

```
GET /api/v1/equipment/oee/summary/?stat_date=2026-12-14&days=7
```

返回按计划分钟加权的 A / P / Q / OEE，以及每台设备的 `planned_minutes`、`run_minutes`、`output_qty`。
你复盘排产时可以对照：计划里某台机排了 480 分钟，实际 `run` 只有 300 分钟 —— 差的 180 分钟在 `stop_reason` 里能看到是待料还是缺人。

### 4.2 刀具寿命：排产时把「快换刀的机台」往后放

```
GET /api/v1/equipment/equipments/{id}/tool-life/
```

返回额定 / 已用 / 剩余 / 是否超。超寿命的机台随时可能进换刀工单，排产尽量别把关键工序压在它身上。

### 4.3 AGV 地图：看空驶浪费在哪一段

`/#/logistics/agv-map` —— 空驶画灰虚线、载货画彩线，与你给的 legs 一一对应。
（注意：时间是「计划里程 ÷ 台账车速」，不含装卸停留，演的是方案不是实测。）

---

## 五、设备能力接口本周未变（贴一份备查）

`GET /api/v1/equipments/available/?step_type=cnc`

```json
{ "code": 0, "message": "ok", "data": [
  { "equipment_code": "EQ-CNC", "equipment_name": "数控车床",
    "step_type": "cnc", "precision_level": "high",
    "capacity_per_hour": "20.000",
    "changeover_minutes": 45,
    "status": "normal" } ] }
```

| 字段 | 注意点 |
|---|---|
| `capacity_per_hour` | 字符串（Decimal），用之前转数字 |
| `changeover_minutes` | 设备能力默认值，**不是** `pr_changeover_matrix` 里的产品对时间，别混用 |
| `status` | `normal / wearing / abnormal`，`abnormal` 的不要排 |

契约测试 `test_available_contract.py` 把这组字段名钉住了：以后我要是改名，测试先红，不会让你联调当天 `KeyError`。
