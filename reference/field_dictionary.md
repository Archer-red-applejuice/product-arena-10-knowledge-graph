# 字段字典

## 节点字段

| 字段 | 类型 | 说明 |
|-|-|-|
| id | string | 唯一，如 n1/n2 |
| type | enum | researcher / material / method / task / metric / conclusion |
| label | string | 显示名 |
| aliases | string[] | 跨篇别名 |
| paper | string | primary / secondary |
| mentions | object[] | 证据，每项 {source_id, paragraph_id, quote} |
| confidence | number | 0-1 |
| distinct_from | string[] | 同名不同物（可选） |

## 边字段

| 字段 | 类型 | 说明 |
|-|-|-|
| id | string | 唯一，如 e1 |
| type | enum | uses / compares / outperforms / supports / contradicts |
| source / target | string | 节点 id，方向=主→宾 |
| condition | string | 适用条件 |
| evidence | object[] | {source_id, paragraph_id, quote} |

## 查询字段

| 字段 | 类型 | 说明 |
|-|-|-|
| id / question | string | 查询 ID + 问句 |
| result_nodes / result_edges | string[] | 命中的节点/边 |
| evidence | object[] | 三件套 |
| unresolved | string[] | 未解决点 |

## 位置口径（强制）

证据定位 = `source_id` + `paragraph_id`（JATS 段落 ID），**不是 PDF 页码**。本包无 PDF 页码，禁止自造页码。
