# 文献知识图谱构建 Skill（literature-knowledge-graph）

从科研论文构建**每个节点、每条边都能回到原文**的可查询知识图谱。

## 目录

- `SKILL.md`：技能主文件（frontmatter name/description + 硬规则 8 条 + 六阶段工作流）
- `scripts/kg.py`：确定性扫描/查询/导出脚本（scan/query/export/selftest；用 `$SKILL_DIR` 定位，不依赖 cwd）
- `templates/result.template.json`：输出 schema
- `reference/`：graph_schema / field_dictionary / quality_checklist / troubleshooting
- `demo/kg_case/`：GCN/GAT 两篇论文端到端案例
- `examples/graph.sample.json`：节点/边/查询示例
- `SELF_EVAL.md`：自评表

## 快速开始

```bash
python3 "$SKILL_DIR/scripts/kg.py" scan   --input /input --work /app/work
python3 "$SKILL_DIR/scripts/kg.py" query  --work /app/work --query "GCN" --top-k 10
python3 "$SKILL_DIR/scripts/kg.py" query  --work /app/work --lookup n001
python3 "$SKILL_DIR/scripts/kg.py" export --work /app/work --output /app/output
python3 "$SKILL_DIR/scripts/kg.py" selftest --work /app/work
```

## 核心约定

- 六类实体：researcher / material / method / task / metric / conclusion
- 五类关系：uses / compares / outperforms / supports / contradicts
- 证据三件套：`source_id` + `paragraph_id` + `quote`（逐字），位置用 JATS 段落 ID 非 PDF 页码
- 跨篇对齐：别名归一 + distinct_from 不误合并（仅跨文献同指概念强对齐，文内诚实保留）
- 查询：`query` 命令实际执行固定查询文本，返回命中节点/边 + 排序 + 证据；`--lookup` 做实体/证据回查
