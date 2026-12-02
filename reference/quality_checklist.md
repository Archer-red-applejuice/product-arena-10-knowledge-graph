# 质检清单（提交前逐项过）

## 抽取
- [ ] 六类实体（researcher/material/method/task/metric/conclusion）全覆盖
- [ ] 五类关系（uses/compares/outperforms/supports/contradicts）按需抽取
- [ ] 无"关键/主要/核心/代表性"概括式省略

## 连接
- [ ] 每条边 source/target 都是已存在节点 id
- [ ] 方向正确（主语→谓语→宾语）
- [ ] condition 写明适用场景

## 对齐
- [ ] 同一实体跨篇只保留一个节点
- [ ] 别名进 aliases
- [ ] 同名不同物进 distinct_from

## 证据
- [ ] 每节点 ≥1 mentions（source_id+paragraph_id+quote 三件套）
- [ ] 每边 ≥1 evidence（同三件套）
- [ ] quote 逐字原文
- [ ] 位置用 JATS paragraph_id，非 PDF 页码

## 查询
- [ ] ≥3 条查询
- [ ] 每条带 result_nodes/result_edges/evidence/unresolved

## 合同与状态
- [ ] output_contract 字段全部出现在 result.json
- [ ] case_id 从 case.json 读入
- [ ] status 诚实（problems→partial，材料缺失→blocked）
