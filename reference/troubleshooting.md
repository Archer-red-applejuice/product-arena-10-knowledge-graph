# 排障手册

## 脚本

| 症状 | 原因 | 处置 |
|-|-|-|
| `scan` blocks=0 | 段落列表字段名与 TEXT_KEYS/PID_KEYS 不符 | 先读材料头部识别实际字段名，回填到 SID_KEYS/PID_KEYS 或调整 _find_blocks |
| `export` status=blocked | work/graph.json 缺失 | S1-S3 抽取后先写 graph.json 再 export |
| `export` 报 cannot decode JSON | 材料编码非 utf-8 | _read_json 已容错 gb18030/latin-1，仍失败则转码 |
| `query` matched=0 | 查询词与节点 label/alias/quote 均不匹配 | 换同义/缩写查询词，或确认 graph.json 已含该实体；空命中返回 `unresolved` 非报错 |
| `query` 找不到 graph.json | work 目录未写入 graph.json 或路径错 | 先 scan + S1 抽取写 graph.json，再执行 query |
| 控制台乱码 | 终端 GBK | `python3 kg.py ... > out.json` 重定向读文件，勿直接看中文输出 |

## 内容

| 症状 | 原因 | 处置 |
|-|-|-|
| node has no label/mentions | 抽取缺 label 或 mentions | 补 label + 至少一条 mentions |
| edge has no evidence | 边缺 evidence | 补三件套 |
| edge source/target not in nodes | 边指向不存在节点 | 先建节点或改边指向 |
| 同实体两个节点 | 对齐遗漏 | 合并 + aliases + alignment_notes |

## 合同

| 症状 | 处置 |
|-|-|
| contract_covered < contract_total | 检查 work/contract.json 是否写入 output_contract 字段 |
| result.json 缺 case_id | 先写 work/case_id.txt（scan 时注入） |
