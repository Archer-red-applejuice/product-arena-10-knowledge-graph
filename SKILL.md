---
name: literature-knowledge-graph
description: 当需要从科研论文（文献）构建可复核的知识图谱时使用——抽取研究者/材料/方法/任务/指标/结论六类实体与使用/比较/优于/支持/矛盾五类关系，做跨篇实体对齐（别名归一、同名冲突）、逐节点逐边绑定原文证据（source_id+paragraph_id+原文短引），并输出可查询、可导出、可增量更新的图谱。适用于"文献知识图谱构建""实体关系抽取""证据绑定""图谱查询"等任务。
version: 1.1.3
tags:
  - bohrium
  - science
---

# 文献知识图谱构建（Evidence-Bound Literature Knowledge Graph）

把一批论文转成**每个节点、每条边都能回到原文**的可查询知识图谱。核心目标四个字：**抽得准、连得对、对得齐、查得到回得去**。

## 硬规则（违反任何一条都算失败）

1. **抽得准**：按 `output_contract` 字段与材料里**实际出现**的实体（研究者/材料/方法/任务/指标/结论）与关系（使用/比较/优于/支持/矛盾）如实覆盖，**不设任意数量门槛**、不为凑数补常识概念；材料里真实出现的对象不概括式省略。
2. **连得对**：每条边主语-谓语-宾语方向正确，条件/适用场景写进 `condition`；边不指向不存在的节点。
3. **对得齐（仅跨文献强对齐）**：只有**跨文献**且**有明确同指证据**（原文缩写定义、同义表述）的同一概念才合并为一个节点，别名写进 `aliases`、依据写进 `alignment_notes`；**文内关系与无同指证据的对象诚实保留、不强制合并**；同名不同物写进 `distinct_from`，绝不误合并。
4. **逐节点逐边绑定证据**：每个节点至少一条 `mentions`（`source_id`+`paragraph_id`+`quote`），每条边至少一条 `evidence`（同三件套）；`quote` 是逐字原文，`source_id`/`paragraph_id` 用材料给的 JATS 段落 ID，**不是 PDF 页码**。
5. **不编造**：材料里没有的数值/结论/属性一律不写；抽不到就标 `not_reported`，不确定标 `uncertainty`。
6. **合同字段一个不能少**：`output_contract` 里的每个字段都要出现在 `result.json`，缺失的显式写 `null`。
7. **状态诚实**：有 `problems` 就 `status=partial`，材料缺失/无法抽取就 `status=blocked` 并写 `blocked_reason`，绝不虚报 `ok`。
8. **语言跟随任务**：任务用英文则节点标签/关系/查询用英文，任务用中文则用中文。

## 1. 何时用 / 何时不用

**用**：已拿到论文正文（JATS 段落化 JSON / XML / Markdown / 纯文本），需要产出节点-边图谱、实体对齐、证据绑定、图谱查询或增量更新。
**不用**：只需检索文献（用检索类技能）；只需成文润色（用写作类技能）；材料为纯图片且无文本层。

## 2. 输入契约（先发现，不假设）

1. 先扫描 `/input`：递归列出文件，记录 `path/sha256/bytes`。典型文件（本题固定提供，勿臆造额外字段）：
   - `case.json`：案例任务与 `output_contract`（含 `case_id`、`task_type`、`questions/target_fields` 等），**以实际键为准**。
   - `task.md`：任务说明（含材料说明、评分要点、交付要求）。
   - `corpus-manifest.json`：各论文的 DOI/标题/作者/来源哈希/许可证。
   - `material.json`：两篇正文段落的**汇总索引**。
   - `primary-material.json`：第一篇论文正文（原论文）。
   - `secondary-material.json`：第二篇论文正文（新增论文）。
   - `secondary-publisher.xml`：第二篇论文的 JATS XML（供核对）。
2. 结构未知时：先读每个文件的前若干行，识别"段落记录"所在的列表及其 `text` 与 ID 字段名，**原样读取、原样回填**，不臆造字段名。
3. **位置口径（本题强制）**：证据定位用组织方给的 **`source_id` + `paragraph_id`（JATS 段落 ID）**，**不是 PDF 页码**。本包无 PDF 页码，禁止把自建"第 1 页"当原文页码。
4. 根 DOI/title/authors 属于**第一篇**，不得套到第二篇；两篇是独立论文，其条件、样本、数值结果**不得合成一个结论**。

## 3. 工作流（六阶段，S0/S3.5/S4 为脚本段零模型请求）

**运行路径（强制）**：用环境变量 `SKILL_DIR` 定位脚本，`python3 "$SKILL_DIR/scripts/kg.py" ...`；**禁止 `cd` 到 Skill 根目录后裸跑 `python3 kg.py`**。脚本内部不依赖 cwd，从任意目录可运行。评测沙箱为 Linux（`python3` 可用）；本机若 `python3` 缺失（部分 Windows），改用 `python`。

| 阶段 | 动作 | 落盘 |
|---|---|---|
| S0 扫描 | `python3 "$SKILL_DIR/scripts/kg.py" scan --input /input --work /app/work` | `inventory.json` + `blocks.json`（含 per_source 计数） |
| S1 抽取 | Agent 逐段读 blocks，抽实体+关系（按合同与材料覆盖，不设数量门槛），增量写 `graph.json` | graph.json |
| S2 对齐 | 跨文献同指概念合并 + 同名冲突判定，写 `alignment_notes` | graph.json |
| S3 查询定题 | Agent 定 ≥3 个固定查询文本 | 查询文本清单 |
| S3.5 查询执行 | `python3 "$SKILL_DIR/scripts/kg.py" query --work /app/work --query "..."`；证据/实体回查 `--lookup <id>` | `query_results.json`（命中节点/边+排序+证据） |
| S4 导出 | `python3 "$SKILL_DIR/scripts/kg.py" export --work /app/work --output /app/output` | result.json + nodes.csv + edges.csv + graph.jsonl（含 executed_queries） |
| S5 自测 | `python3 "$SKILL_DIR/scripts/kg.py" selftest --work /app/work` | `selftest_report.json`（源扫描/实体去重/别名冲突/回查/重复导出五类日志，fail_count 应为 0） |

脚本只做扫描/查询检索/核算/导出；**判断、抽取、对齐、结论由 Agent 真实推导**，禁止脚本端到端代写。S3.5 的查询是**实际执行**的确定性检索（禁止仅导出或空转查询）。脚本失败时按 §7 降级，绝不阻断产出。

## 4. 图谱 schema（严格遵守）

### 4.1 实体（node）六类
`researcher`（研究者/作者/机构）、`material`（材料/数据集/样本/化合物/设备）、`method`（方法/模型/算法/流程）、`task`（任务/问题/基准）、`metric`（指标/度量/评价标准）、`conclusion`（结论/发现/主张）。

```json
{
  "id": "n001",
  "type": "method",
  "label": "Graph Convolutional Network",
  "aliases": ["GCN", "graph convolutional network"],
  "definition": "原文给出的定义或上下文界定（无则 null）",
  "paper": "primary|secondary|both",
  "mentions": [
    {"source_id": "<paper doi/id>", "paragraph_id": "P12", "section": "Methods",
     "surface_form": "GCN", "quote": "we use a graph convolutional network (GCN)"}
  ],
  "confidence": 0.90
}
```

### 4.2 关系（edge）五类
`uses`（使用/采用）、`compares`（比较/对比）、`outperforms`（优于/胜过）、`supports`（支持/证实）、`contradicts`（矛盾/不一致）。方向 = source → target，必须与原文主谓宾一致。`supports`/`contradicts` 是强关系断言，优先要求原文有明确支持/矛盾措辞（如 supports / confirms / consistent with / contradicts / unlike）；无明确措辞时降 `confidence ≤ 0.50` 并记 `uncertainty`，不得仅凭数值并列或领域常识写满。

```json
{
  "id": "e001",
  "type": "uses",
  "source": "n001",
  "target": "n002",
  "condition": "node classification on Cora（适用条件，无则 null）",
  "paper": "primary",
  "evidence": [
    {"source_id": "<doi/id>", "paragraph_id": "P12", "section": "Results",
     "quote": "we apply GCN to the Cora dataset"}
  ],
  "confidence": 0.95,
  "uncertainty": null
}
```

### 4.3 证据绑定（不可妥协）
- **每个实质节点、每条边**必须至少 1 条 `evidence`，含 `source_id` + `paragraph_id` + 逐字 `quote`（空白归一化后与原文精确匹配；匹配失败标 `quote_unverified` 且 `confidence ≤ 0.50`）。
- **研究者/作者元数据的证据口径**：作者实体若来自 `corpus-manifest.json` 的 `authors` 元数据（非正文段落），证据记 `source_id`（取 manifest）+ `quote`（逐字作者名）+ `paragraph_id: null`，并在 `uncertainty` 注明「作者元数据，非正文段落」；仅正文里被讨论/转述的研究者才按正文 `paragraph_id` 绑定。作者节点若无任何关系可连，可只保留与贡献最相关者，其余省略并在 `uncertainty` 说明。
- 短引控制在 1–2 句；不整段复制（版权材料只输出必要短引）。
- `confidence ∈ [0,1]` 两位小数。转述/综述/推测不得写成直接证据——共现 ≠ 关系，综述转述 ≠ 原文直接主张。

### 4.4 跨文献对齐（对得齐）
- **强对齐只针对跨文献同指概念**：两篇各自出现、且有原文同指证据（缩写定义/同义表述）的同一概念（如相同基准数据集、同指方法名）才合并为一个节点，合并依据写进 `alignment_notes[]`，别名写进 `aliases`。
- **文内关系诚实保留**：同一篇内、或跨篇但无同指证据的对象**不强制合并**；不同物理样品/模型实例/数据集/实验条件各自成节点。
- **同名冲突不误合并**：同一通用术语在两篇指不同对象时保持分节点，用 `distinct_from` 记录"为何不合并"（如两篇各自的 accuracy 数值结论不可合成一个）。
- 每个 `alignment_notes` 条目：`{id, action: merge|keep_distinct|rename, node_ids[], basis, evidence[], confidence}`。

### 4.5 查询（查得到、回得去）
至少 3 个**固定查询文本**，用 `query` 命令**实际执行**（确定性检索，命中节点/边 + 排序 + 证据），覆盖不同关系类型。命令与返回：

- `python3 "$SKILL_DIR/scripts/kg.py" query --work /app/work --query "GCN" --top-k 10` → 返回 `matched_nodes`/`matched_edges`（按 score 降序，附 `source_id+paragraph_id+quote` 证据）、`result_nodes`/`result_edges`/`unresolved`；写 `work/query_results.json`。
- **≥3 个查询在同一条命令里批量执行**：重复 `--query`（如 `--query "GCN" --query "GAT" --query "Cora"`）一次写入 `work/query_results.json`；**逐条执行会互相覆盖**，导致导出的 `queries_total` 被低估。回查用 `--lookup`（不回写 query_results.json）。
- 别名/大小写查询走归一化检索，命中同一 canonical 节点（不产生重复节点）；无命中返回 `matched:0` + `unresolved`，**不是报错**。检索是确定性的子串/词形匹配，命中按 score 降序，query 词可能命中含同一词的相邻节点/边（含端点 label 与 evidence quote 中的同形词），属正常；回证命中数一律以 `result_nodes`/`result_edges` 为准，不下结论说「多命中了关系类型」。
- `--lookup <node_id|edge_id>`：实体/证据回查——返回该节点的 `mentions`、关联边及其证据、相关 `alignment_notes`。

S3.5 执行结果落入 graph.json 的 `queries`（紧凑字段），由 S4 导出为 `result.json` 的 `graph.queries` + 顶层 `executed_queries`：
```json
{
  "id": "q1",
  "query": "GCN",
  "result_nodes": ["n001"],
  "result_edges": ["e001"],
  "evidence": [{"source_id": "...", "paragraph_id": "P12", "quote": "..."}],
  "unresolved": []
}
```

### 4.6 增量更新（第二篇作为新增论文）
把 `secondary-material.json` 当作新论文加入既有图谱：**保留既有节点编号**，新增节点用新编号；记录三类处置：
`incremental_update{new_nodes[], merged_nodes[{kept, absorbed, basis}], conflicts[{node_a, node_b, reason}]}`。跨篇"候选同一概念"给合并依据；"不得合并"给冲突记录。

### 4.7 自测（五类操作留测试日志）
导出后跑 `python3 "$SKILL_DIR/scripts/kg.py" selftest --work /app/work`，写 `work/selftest_report.json`，`fail_count` 须为 0。五类操作各留一条可复核日志：

- `scan_source` 源扫描：`per_source` 分源块数 + `cross_doc`（两篇齐全、不串源）。
- `entity_dedupe` 实体去重：归一化 label 唯一，`duplicate_labels` 应为空（同名已由 S2 合并或 distinct_from 区分）。
- `alias_conflict` 别名冲突：`distinct_from` 引用节点存在、未被误合并，列出 `distinct_pairs`。
- `lookup` 回查：节点→`mentions`+关联边、边→两端节点、虚 id→`not_found`（诚实降级不报错）。
- `export_determinism` 重复导出：两次序列化确定性，附 `sha256`。

## 5. 输出契约（/app/output）

主产物（全部文本格式，由 graph.json 同源渲染，禁止两处各写一份）：
- `result.json`：含 `case.json.output_contract` 要求的**全部字段** + `case_id` + `status` + 图谱主结果。若 output_contract 未提供字段，用默认契约：
  `{case_id, status, graph{nodes[], edges[], queries[], alignment_notes[], incremental_update{}}, sources[], uncertainty[], change_log[], assumptions[]}`。
- `nodes.csv`、`edges.csv`、`graph.jsonl`：由脚本从 graph.json 导出。
- `graph.json`：Agent 维护的源图谱（也可作为交付物）。
- `query_results.json`（work/ 目录）：`query` 命令实际执行的查询结果（命中+排序+证据）；S4 导出时并入 `result.json` 的 `graph.queries` 与顶层 `executed_queries`。

`status` 取值优先级：`blocked`（无可用输入）> `insufficient_evidence`（关键结论无证据）> `source_conflict`（来源互斥未解释）> `degraded`（模块降级）> `partial`（字段级缺口）> `ok`。

**诚实**：未报告 → `"not_reported"`；不适用 → `"not_applicable"`；不确定 → 写 `uncertainty[]`，不得推断未报告的数值（尤其正文线性化公式/上下标、无图像像素、无底层临床/实验数据处，不得补造）。

## 6. 执行纪律与预算

- 预算（读 `case.json` 的 `requests_budget/time_budget/context_limit`，缺省 64 请求 / 900s / 16384 token/响应）：S1/S2/S3 是 Agent 段（占模型请求），S0/S4 是脚本段（0 请求）。
- **启动 3 分钟内必须落盘合法 `graph.json` 骨架**（含空 `nodes/edges/queries` 与 `status`），其后只做增量合并，任何中途异常都不留空产物。
- 预算不足按序降级：①定向抽样段落（优先 Results/表/图注与方法段）→ ②减少次要实体/关系覆盖 → ③压缩 quote 与 rationale 长度；**S2 对齐与 S4 导出不可砍**。降级写 `uncertainty[]`/`degradations[]` 并置 `partial`。
- 材料存在同篇多格式（json/xml）**不算跨篇证据**；同篇内容以 `primary-material.json` / `secondary-material.json` 为准，`secondary-publisher.xml` 仅用于核对被线性化的公式/上下标。

## 7. 异常与降级

| 异常 | 动作 | status |
|---|---|---|
| 空输入目录 | 写骨架 + gaps | blocked |
| 坏 JSON / 坏编码 | 容错读取 + 记录错误 | degraded |
| 找不到段落 ID 字段 | 用文件内稳定 ID（DOI/文件顺序），记 assumptions | degraded |
| 脚本不可用 | 直接用 Python 内联等价逻辑，产物照常 | degraded |
| 关系证据冲突 | 双方各留证据，`conflicts[]` 并列陈述，不静默取舍 | source_conflict |
| 证据不足 | 不下结论，写 `uncertainty[]` | insufficient_evidence |
| 写盘失败 | 重试 3 次后写最小骨架到 /app/work 并在 stdout 声明 | degraded |

一律退出码 0，显式记录降级，绝不编造。

## 8. 质量自检（提交前对照，≥73 分才过）

- **抽得准**：[ ] 每个实体都是原文真实出现的科研对象，非模型常识补全 [ ] 作者自述与他人转述已区分（转述标 `quote` 来源为转述句，不标为直接主张）
- **连得对**：[ ] 每条边类型/方向/条件与原文一致 [ ] 无"共现当关系""综述转述当直接证据"
- **对得齐**：[ ] 缩写/全称/大小写已归一 [ ] 同名不同对象未误合并 [ ] 合并依据可查
- **查得到回得去**：[ ] ≥3 个固定查询文本由 `query` 命令真实执行（非空转），命中节点/边+排序+证据+未决项齐备 [ ] `--lookup` 回查能取回证据 [ ] 每个节点/边能回到 `source_id+paragraph_id+quote` [ ] 无命中返回空而非报错
- **可靠体验**：[ ] 正常/空/坏输入都能产出合法 result.json [ ] 骨架先行，增量合并 [ ] 异常显式登记
- **生态**：[ ] schema 定义齐全（references/graph_schema.md）[ ] examples 为真实文本产物 [ ] 导出命令真实存在

## 9. 常见失败模式

| 现象 | 根因 | 修复 |
|---|---|---|
| 同实体多个节点 | 未做别名归一 | S2 合并 + 记录依据 |
| 边无出处 | 漏绑证据 | 每条边必填 evidence |
| 把摘要/综述当结论 | 未区分转述 | 转述不标直接证据 |
| 合成跨篇结论 | 把两篇条件/样本/数值合并 | 分节点分边，条件写清 |
| 页码当定位 | 误用 PDF 页码 | 一律 `paragraph_id` |
| 产物为空 | 未先落骨架 | S0 强制写骨架 |
| 推断未报告数值 | 补默认值 | `not_reported` + uncertainty |
