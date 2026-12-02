# 知识图谱 demo

端到端案例：两篇论文（GCN 主论文 + GAT 新增论文）构建证据绑定知识图谱。

## 复现

```bash
python3 scripts/kg.py scan   --input demo/kg_case --work demo/kg_case/work
# Agent 判断（S1-S3）写 demo/kg_case/graph.json
python3 scripts/kg.py export --work demo/kg_case --output demo/kg_case/out
python3 scripts/kg.py selftest --work demo/kg_case
```

## 输入

- `case.json`：output_contract
- `corpus-manifest.json`：两篇论文（source_id 10.1000/primary、10.2000/secondary）
- `primary-material.json` / `secondary-material.json`：JATS 段落化正文

## 输出（流水线生成）

- `graph.json`：节点/边/查询/对齐（Agent 判断产物）
- `out/result.json`：含 verification_counts + contract_check
- `out/nodes.csv` / `out/edges.csv` / `out/graph.jsonl`

## 要点

- 证据三件套 = source_id + paragraph_id + quote（逐字）
- 跨篇实体对齐：GCN/GAT 各自 aliases 归一
- 关系方向：GAT →outperforms→ GCN（主语-谓语-宾语）
