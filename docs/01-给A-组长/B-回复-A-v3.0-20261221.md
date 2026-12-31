# B 对 A v3.0 任务单的回复

> 日期：2026-12-21　分支：`feature/opt-algorithms`
> 说明：A 发群里「给D、解 PR #3」那段是给 D 的，不是给 B 的；B 本轮按 `给BCD的任务分配-v3.0` 的 B-1~B-5 执行。

## B-1 证明 CP-SAT 真在跑（已完成）

命令：

```powershell
cd backend
..\.venv\Scripts\python.exe manage.py benchmark_schedule --date 2026-12-14 --time-limit 10
```

真实输出（2026-12-21 本机，4 工单 / 20 工序）：

```text
| 求解器 | makespan(h) | 换型 | 设备 | solver | 校验 |
| rule  | 171.0       | 7    | 5    | rule   | OK   |
| cpsat | 118.25      | 5    | 6    | cpsat  | OK   |

| 求解器 | 状态    | 目标值  | 下界    | solver用时(s) |
| cpsat | OPTIMAL | 7122825 | 7122825 | 0.024        |
```

- `kpi.solver == "cpsat"`，`solver_info.status == "OPTIMAL"`，不是 `rule-fallback` / `reason: ortools_not_installed`；
- makespan 171.0h → **118.25h（−30.85%）**；
- 换型 7 → 5（本次数据；之前 11 月演示是 7→4，数字随演示 MPS 变，换型口径不变）；
- `validate_plan()` 校验 OK（工序顺序、设备不重叠、换型间隔）；
- **on_time_rate 当前是 0%**：演示订单交期在 11 月，系统日期已到 12 月；11-16 跑时是 100%。答辩/验收前请把演示交期调到当前日期，或只引用 makespan/换型/求解状态，不要把 0% 当算法退化。

## B-2 requirements 三行（已完成）

`backend/requirements.txt` 已有：

```text
ortools>=9.10
scikit-learn>=1.5
joblib>=1.4
onnxruntime>=1.18    # 适配器已写进 requirements；当前无训练权重，默认仍走 LR/传统 CV
```

本机已安装并跑通：`ortools 9.15.6755`、`scikit-learn 1.10.0`、`joblib 1.6.0`。

## B-3 merge main 后重贴 4 个页面开关（已完成）

已把 `origin/main`（含 C、A v3.0 的 284 测试工程）合入 `feature/opt-algorithms`，解决 `.gitignore` 与 `vision/defect.py` 两处冲突；4 个页面开关重新确认仍在：

- `/planning/schedule`：规则版 / CP-SAT 下拉（`ScheduleGantt.vue`）
- `/order/forecast`：自动选模 / 加权集成（`ForecastChart.vue`）
- `/logistics/path`：Dijkstra / A*（`PathPlanner.vue`，保留 A 的 SVG 交互）
- `/logistics/dispatch`：贪心 / CP-SAT（`SchedulePlan.vue`，保留 D 的调度页）

视觉：采用 main 上 C 的 LR 模型作为默认 detector，ONNX 适配器作为可选（无模型时回退）。

## B-4 / B-5（下一批，尚未做）

- B-4 人员有限产能：当前排产仍是设备有限产能 + 人员无限产能；需要把 `EmployeeSkill` / 班次 / 人员在制品约束加入排程模型。预计 1~2 天。
- B-5 CP-SAT 可解释输出：当前只有 `makespan/objective/changeover`，还没有逐工序「为什么这台设备」的解释字段。预计 0.5~1 天。

## A 那段「给D」的消息

- PR #3 的 7 个冲突是 `dw3`（D 分支），B 没有改 `dw3`，不代 D 解；
- 3 个页面选择（设备台账/AGV台账用 D、库龄用 A、OEE 用 D）是 A/D 的前端合并决策，B 不覆盖；
- 启动统一 `3-启动系统.bat`（5173+8000），B 不启用 8090；
- `walk_main_chain.py` 26/26 是 A 的联调成果，B 不需要重复造。

