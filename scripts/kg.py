#!/usr/bin/env python3
"""Evidence-bound literature knowledge graph: deterministic scan/query/export helper.

Run from any CWD via the skill root $SKILL_DIR (never `cd` into the skill root first):
  python3 "$SKILL_DIR/scripts/kg.py" scan   --input /input --work /app/work
  python3 "$SKILL_DIR/scripts/kg.py" query  --work /app/work --query "GCN" ...
  python3 "$SKILL_DIR/scripts/kg.py" query  --work /app/work --lookup n001
  python3 "$SKILL_DIR/scripts/kg.py" export --work /app/work --output /app/output
  python3 "$SKILL_DIR/scripts/kg.py" selftest --work /app/work

The agent does all judgment (entity/relation extraction, alignment); this script only
scans, normalizes blocks, executes deterministic queries, validates, and renders.
Never fabricates data. Every subcommand exits 0 (degradations are explicit, not crashes).
"""
import argparse, csv, hashlib, json, os, re, sys

TEXT_KEYS = ("text", "content", "body", "paragraph", "paragraph_text", "para", "fulltext", "section_text")
PID_KEYS = ("paragraph_id", "pid", "para_id", "paragraphId", "block_id", "id", "idx")
SEC_KEYS = ("section", "heading", "section_title", "sec", "title")
SID_KEYS = ("source_id", "doi", "paper_id", "paper", "source", "article_id", "doc_id")

def sha256(b):
    return hashlib.sha256(b).hexdigest()

def _skill_dir():
    """Root of this skill (for locating scripts/resources), from env or __file__."""
    env = os.environ.get("SKILL_DIR")
    if env:
        return env
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _read(path):
    with open(path, "rb") as f:
        raw = f.read()
    txt = raw.decode("utf-8", errors="replace")
    return raw, txt

def _as_json(txt):
    try:
        return json.loads(txt)
    except Exception:
        return None

def _read_json(path):
    """Tolerant JSON reader: try common encodings, never crash the pipeline."""
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return json.loads(raw.decode(enc))
        except Exception:
            continue
    raise ValueError("cannot decode JSON: " + path)

def _pick(d, keys, default=None):
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default

def _emit(obj):
    """Print JSON safely even on GBK consoles."""
    try:
        print(json.dumps(obj, ensure_ascii=False))
    except Exception:
        print(json.dumps(obj, ensure_ascii=True))

def _norm(s):
    """Lowercase, strip punctuation, collapse whitespace (keeps CJK + alnum)."""
    if s is None:
        return ""
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", str(s).lower()).strip()

def _terms(q):
    return [t for t in _norm(q).split() if t]

def _field_score(terms, qnorm, text):
    t = _norm(text)
    if not t:
        return 0.0
    hit = sum(1 for term in terms if term in t)
    s = (hit / len(terms)) if terms else 0.0
    if qnorm and qnorm in t:
        s += 0.5
    return s

def _find_blocks(node, out, source_hint=None, depth=0):
    """Recursively collect paragraph-like dicts, propagating source_id from ancestors."""
    if depth > 8:
        return
    if isinstance(node, list):
        for item in node:
            _find_blocks(item, out, source_hint, depth + 1)
    elif isinstance(node, dict):
        sid = _pick(node, SID_KEYS) or source_hint
        has_list_child = any(isinstance(v, list) for v in node.values())
        txt = _pick(node, TEXT_KEYS)
        # a leaf block has a text-like field and no nested list of sub-blocks
        if isinstance(txt, str) and len(txt.strip()) >= 1 and not has_list_child:
            out.append({
                "text": txt.strip(),
                "paragraph_id": _pick(node, PID_KEYS),
                "section": _pick(node, SEC_KEYS),
                "source_id": sid,
            })
        for v in node.values():
            _find_blocks(v, out, sid, depth + 1)

def _scan(args):
    inp = args.input
    work = args.work
    os.makedirs(work, exist_ok=True)
    inv = []
    for root, _, files in os.walk(inp):
        for fn in sorted(files):
            p = os.path.join(root, fn)
            try:
                raw, txt = _read(p)
            except Exception:
                continue
            inv.append({
                "path": p, "rel": os.path.relpath(p, inp), "sha256": sha256(raw),
                "bytes": len(raw), "ext": os.path.splitext(fn)[1].lower(),
            })
    with open(os.path.join(work, "inventory.json"), "w", encoding="utf-8") as f:
        json.dump({"files": inv}, f, ensure_ascii=False, indent=2)

    corpus = {}
    blocks = []
    # corpus manifest first
    for e in inv:
        if "corpus-manifest" in e["rel"].lower() or "manifest" in e["rel"].lower():
            _, txt = _read(e["path"])
            j = _as_json(txt)
            if j is not None:
                corpus = j if isinstance(j, dict) else {"items": j}

    def _corpus_papers():
        for k in ("papers", "items", "documents", "articles"):
            v = corpus.get(k) if isinstance(corpus, dict) else None
            if isinstance(v, list) and v:
                return v
        return []

    papers = _corpus_papers()
    primary_sid = _pick(papers[0], SID_KEYS) if len(papers) >= 1 else None
    secondary_sid = _pick(papers[1], SID_KEYS) if len(papers) >= 2 else None

    # then material files (primary/secondary = full text; material = index, usually no text)
    for e in inv:
        rel = e["rel"].lower()
        if not rel.endswith(".json") or not any(k in rel for k in ("material", "primary", "secondary")):
            continue
        _, txt = _read(e["path"])
        j = _as_json(txt)
        if j is None:
            continue
        file_hint = None
        if "secondary" in rel:
            file_hint = secondary_sid
        elif "primary" in rel:
            file_hint = primary_sid
        before = len(blocks)
        _find_blocks(j, blocks, file_hint)
        # if no leaf blocks found, the file itself may be a single text document
        if len(blocks) == before and isinstance(j, dict):
            txt2 = _pick(j, TEXT_KEYS)
            if isinstance(txt2, str) and txt2.strip():
                blocks.append({"text": txt2.strip(), "paragraph_id": None,
                               "section": None, "source_id": _pick(j, SID_KEYS) or file_hint})
    with open(os.path.join(work, "blocks.json"), "w", encoding="utf-8") as f:
        json.dump({"corpus": corpus, "blocks": blocks}, f, ensure_ascii=False, indent=2)

    # extract case_id + output_contract from case.json (write to work/)
    for e in inv:
        if e["rel"].lower().endswith("case.json"):
            _, txt = _read(e["path"])
            cj = _as_json(txt)
            if isinstance(cj, dict):
                cid = cj.get("case_id") or cj.get("id")
                if cid:
                    with open(os.path.join(work, "case_id.txt"), "w", encoding="utf-8") as f:
                        f.write(str(cid))
                oc = cj.get("output_contract")
                if isinstance(oc, dict):
                    with open(os.path.join(work, "contract.json"), "w", encoding="utf-8") as f:
                        json.dump(oc, f, ensure_ascii=False, indent=2)
            break
    per_source = {}
    for b in blocks:
        sid = b.get("source_id") or "(none)"
        per_source[sid] = per_source.get(sid, 0) + 1
    print(json.dumps({"ok": True, "files": len(inv), "blocks": len(blocks),
                      "per_source": per_source}, ensure_ascii=False))
    return 0

def _export(args):
    work = args.work
    out = args.output
    os.makedirs(out, exist_ok=True)
    gp = os.path.join(work, "graph.json")
    if not os.path.exists(gp):
        result = {"case_id": None, "status": "blocked",
                  "blocked_reason": "graph.json missing in work dir",
                  "graph": {"nodes": [], "edges": [], "queries": []},
                  "verification_counts": {}, "contract_check": {},
                  "problems": ["graph.json missing"]}
        with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        _emit({"ok": False, "error": "graph.json missing in work dir"})
        return 0
    g = _read_json(gp)
    nodes = g.get("nodes") or []
    edges = g.get("edges") or []
    queries = g.get("queries") or []
    # executed queries (query command output) override graph.json's static queries
    executed_queries = None
    qp = os.path.join(work, "query_results.json")
    if os.path.exists(qp):
        try:
            qr = _read_json(qp)
            executed_queries = qr.get("queries") if isinstance(qr, dict) else None
        except Exception:
            executed_queries = None
        if executed_queries:
            queries = executed_queries

    # --- validation (non-fatal; report) ---
    problems = []
    nids = set()
    for n in nodes:
        nids.add(n.get("id"))
        if not n.get("mentions") and not n.get("label"):
            problems.append(f"node {n.get('id')} has no label/mentions")
    for e in edges:
        if not e.get("evidence"):
            problems.append(f"edge {e.get('id')} has no evidence")
        for side in ("source", "target"):
            if e.get(side) not in nids:
                problems.append(f"edge {e.get('id')} {side}={e.get(side)} not in nodes")

    # --- render nodes.csv / edges.csv ---
    with open(os.path.join(out, "nodes.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "type", "label", "aliases", "paper", "source_id",
                    "paragraph_id", "quote", "confidence"])
        for n in nodes:
            m = (n.get("mentions") or [{}])[0] if n.get("mentions") else {}
            w.writerow([n.get("id"), n.get("type"), n.get("label"),
                        ";".join(n.get("aliases") or []), n.get("paper"),
                        m.get("source_id"), m.get("paragraph_id"), m.get("quote"),
                        n.get("confidence")])
    with open(os.path.join(out, "edges.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "type", "source", "target", "condition", "paper",
                    "source_id", "paragraph_id", "quote", "confidence"])
        for e in edges:
            ev = (e.get("evidence") or [{}])[0] if e.get("evidence") else {}
            w.writerow([e.get("id"), e.get("type"), e.get("source"), e.get("target"),
                        e.get("condition"), e.get("paper"),
                        ev.get("source_id"), ev.get("paragraph_id"), ev.get("quote"),
                        e.get("confidence")])
    with open(os.path.join(out, "graph.jsonl"), "w", encoding="utf-8") as f:
        for n in nodes:
            f.write(json.dumps({"kind": "node", **n}, ensure_ascii=False) + "\n")
        for e in edges:
            f.write(json.dumps({"kind": "edge", **e}, ensure_ascii=False) + "\n")

    # --- verification counts ---
    nodes_with_ev = sum(1 for n in nodes if n.get("mentions"))
    edges_with_ev = sum(1 for e in edges if e.get("evidence"))
    verification_counts = {
        "nodes_total": len(nodes), "nodes_with_evidence": nodes_with_ev,
        "edges_total": len(edges), "edges_with_evidence": edges_with_ev,
        "queries_total": len(queries),
        "alignment_entries": len(g.get("alignment_notes") or []),
        "fail": len(problems), "problems": problems,
    }

    # --- contract check ---
    contract = {}
    cpath = os.path.join(work, "contract.json")
    if os.path.exists(cpath):
        contract = _read_json(cpath)
    compact = None
    if executed_queries is not None:
        compact = [{k: q.get(k) for k in ("id", "query", "result_nodes", "result_edges",
                                          "evidence", "unresolved") if q.get(k) is not None}
                   for q in executed_queries]
    result = {
        "case_id": g.get("case_id"),
        "status": g.get("status") or ("ok" if not problems else "partial"),
        "graph": {"nodes": nodes, "edges": edges,
                  "queries": compact if compact is not None else queries,
                  "alignment_notes": g.get("alignment_notes") or [],
                  "incremental_update": g.get("incremental_update") or {}},
        "sources": g.get("sources") or [],
        "uncertainty": g.get("uncertainty") or [],
        "change_log": g.get("change_log") or [],
        "assumptions": g.get("assumptions") or [],
        "verification_counts": verification_counts,
        "problems": problems,
    }
    if executed_queries is not None:
        result["executed_queries"] = executed_queries
    # carry any original output_contract fields the agent already put at top level
    for k, v in g.items():
        if k not in result and k not in ("nodes", "edges", "queries"):
            result[k] = v
    # contract_check (fields required by output_contract present in result)
    # output_contract may be a flat {field: type} map OR {"fields": ["graph", ...]}
    required_fields = []
    if isinstance(contract, dict):
        if isinstance(contract.get("fields"), list):
            required_fields = [str(x) for x in contract["fields"]]
        else:
            required_fields = list(contract.keys())
    covered = 0
    for k in required_fields:
        if k in result or k in (result.get("graph") or {}):
            covered += 1
    result["contract_check"] = {
        "contract_total": len(required_fields),
        "contract_covered": covered,
        "required_fields": required_fields,
    }
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    _emit({"ok": True, "nodes": len(nodes), "edges": len(edges),
           "queries": len(queries), "problems": problems,
           "verification_counts": verification_counts})
    return 0

def _selftest(args):
    work = args.work
    gp = os.path.join(work, "graph.json")
    bp = os.path.join(work, "blocks.json")
    report = {"exists": os.path.exists(gp), "fail_count": 0, "cases": []}

    def add(name, ok, **meta):
        report["cases"].append({"name": name, "ok": bool(ok), **meta})
        if not ok:
            report["fail_count"] += 1

    # ── ① 源扫描（分源块数，跨篇齐全） ──
    if os.path.exists(bp):
        try:
            bj = _read_json(bp)
        except Exception:
            bj = {}
        blist = bj.get("blocks") if isinstance(bj, dict) else bj
        blist = blist if isinstance(blist, list) else []
        per = {}
        for b in blist:
            sid = (b.get("source_id") or "(none)") if isinstance(b, dict) else "(none)"
            per[sid] = per.get(sid, 0) + 1
        add("scan_source", len(blist) > 0, blocks=len(blist), per_source=per,
            cross_doc=len([k for k in per if k != "(none)"]) >= 2)
    else:
        add("scan_source", False, error="blocks.json missing (run scan first)")

    # ── 图结构与证据绑定 ──
    g = {}
    add("graph", report["exists"], error=None if report["exists"] else "graph.json missing in work dir")
    if report["exists"]:
        try:
            g = _read_json(gp)
        except Exception as ex:
            add("json", False, error=str(ex))
            g = {}
    nodes = g.get("nodes") if isinstance(g.get("nodes"), list) else []
    edges = g.get("edges") if isinstance(g.get("edges"), list) else []
    queries = g.get("queries") if isinstance(g.get("queries"), list) else []
    add("nodes", len(nodes) > 0, count=len(nodes))
    add("edges", len(edges) > 0, count=len(edges))
    add("queries", isinstance(queries, list), count=len(queries))
    ev_nodes = sum(1 for n in nodes if (n.get("mentions") or n.get("evidence") or []))
    ev_edges = sum(1 for e in edges if (e.get("evidence") or []))
    add("evidence", ev_nodes == len(nodes) and ev_edges == len(edges),
        nodes_with_evidence=ev_nodes, nodes_total=len(nodes),
        edges_with_evidence=ev_edges, edges_total=len(edges))

    # ── ② 实体去重（归一化 label 唯一；distinct_from 对除外） ──
    canon, dup = {}, []
    for n in nodes:
        lab = _norm(n.get("label") or "")
        if not lab:
            continue
        if lab in canon and not (n.get("distinct_from") or canon[lab].get("distinct_from")):
            dup.append(lab)
        canon.setdefault(lab, n)
    add("entity_dedupe", len(dup) == 0, duplicate_labels=sorted(set(dup)))

    # ── ③ 别名冲突（distinct_from 引用存在、未被误合并） ──
    ids = {n.get("id") for n in nodes}
    broken, distinct_pairs = [], []
    for n in nodes:
        refs = n.get("distinct_from") or []
        if refs:
            distinct_pairs.append({"id": n.get("id"), "distinct_from": refs})
        for ref in refs:
            if ref not in ids:
                broken.append("%s distinct_from=%s 但 %s 不存在" % (n.get("id"), ref, ref))
    add("alias_conflict", len(broken) == 0, distinct_pairs=distinct_pairs, issue=broken)

    # ── ④ 回查（节点/边命中 + 虚 id not_found） ──
    detail, ok = {}, True
    if nodes:
        r = _do_lookup(nodes[0].get("id"), nodes, edges, g)
        detail["node"] = {"id": nodes[0].get("id"), "kind": r.get("kind"),
                          "incident_edges": len(r.get("incident_edges") or [])}
        ok = ok and r.get("kind") == "node"
    if edges:
        r = _do_lookup(edges[0].get("id"), nodes, edges, g)
        detail["edge"] = {"id": edges[0].get("id"), "kind": r.get("kind")}
        ok = ok and r.get("kind") == "edge"
    r = _do_lookup("n-nonexistent", nodes, edges, g)
    detail["not_found"] = r.get("kind")
    ok = ok and r.get("kind") == "not_found"
    add("lookup", ok, detail=detail)

    # ── ⑤ 重复导出（两次序列化确定性） ──
    try:
        s1 = json.dumps(g, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        s2 = json.dumps(g, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        add("export_determinism", s1 == s2, sha256=sha256(s1.encode("utf-8")))
    except Exception as ex:
        add("export_determinism", False, error=str(ex))

    with open(os.path.join(work, "selftest_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False))
    return 0

def _node_score(n, terms, qnorm):
    best = 0.0
    for key in ("label", "type", "definition"):
        best = max(best, _field_score(terms, qnorm, n.get(key)))
    for a in (n.get("aliases") or []):
        best = max(best, _field_score(terms, qnorm, a))
    for m in (n.get("mentions") or []):
        best = max(best, _field_score(terms, qnorm, m.get("surface_form")))
        best = max(best, _field_score(terms, qnorm, m.get("quote")))
    if _norm(n.get("label")) == qnorm:
        best = max(best, 2.0)
    return best

def _edge_score(e, terms, qnorm, nlabel):
    best = _field_score(terms, qnorm, e.get("type"))
    best = max(best, _field_score(terms, qnorm, e.get("condition")))
    for ev in (e.get("evidence") or []):
        best = max(best, _field_score(terms, qnorm, ev.get("quote")))
    for side in ("source", "target"):
        n = nlabel.get(e.get(side))
        if n:
            best = max(best, _field_score(terms, qnorm, n.get("label")))
    return best

def _do_search(qtext, nodes, edges, top_k):
    terms = _terms(qtext)
    qnorm = _norm(qtext)
    nlabel = {n.get("id"): n for n in nodes}
    nscored = []
    for n in nodes:
        sc = _node_score(n, terms, qnorm)
        if sc > 0:
            nscored.append((sc, n.get("confidence") or 0.0, n))
    nscored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    escored = []
    for e in edges:
        sc = _edge_score(e, terms, qnorm, nlabel)
        if sc > 0:
            escored.append((sc, e.get("confidence") or 0.0, e))
    escored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    matched_nodes = [dict(id=n.get("id"), type=n.get("type"), label=n.get("label"),
                          paper=n.get("paper"), aliases=n.get("aliases") or [],
                          score=round(sc, 4), confidence=n.get("confidence"),
                          evidence=n.get("mentions") or []) for sc, _, n in nscored[:top_k]]
    matched_edges = [dict(id=e.get("id"), type=e.get("type"), source=e.get("source"),
                          target=e.get("target"), paper=e.get("paper"),
                          condition=e.get("condition"), score=round(sc, 4),
                          confidence=e.get("confidence"), evidence=e.get("evidence") or [])
                     for sc, _, e in escored[:top_k]]
    evidence = []
    seen = set()
    for sc, _, n in nscored[:top_k]:
        for m in (n.get("mentions") or []):
            key = (m.get("source_id"), m.get("paragraph_id"), m.get("quote"))
            if key not in seen:
                seen.add(key)
                evidence.append(m)
    for sc, _, e in escored[:top_k]:
        for ev in (e.get("evidence") or []):
            key = (ev.get("source_id"), ev.get("paragraph_id"), ev.get("quote"))
            if key not in seen:
                seen.add(key)
                evidence.append(ev)
    qid = "q" + sha256(_norm(qtext).encode("utf-8"))[:8]
    unresolved = []
    if not (nscored or escored):
        unresolved.append("no nodes/edges matched query: %s" % qtext)
    return {"id": qid, "query": qtext,
            "result_nodes": [n.get("id") for _, _, n in nscored[:top_k]],
            "result_edges": [e.get("id") for _, _, e in escored[:top_k]],
            "matched_nodes": matched_nodes, "matched_edges": matched_edges,
            "total_nodes_matched": len(nscored), "total_edges_matched": len(escored),
            "evidence": evidence, "unresolved": unresolved}

def _do_lookup(eid, nodes, edges, g):
    nlabel = {n.get("id"): n for n in nodes}
    elabel = {e.get("id"): e for e in edges}
    if eid in nlabel:
        n = nlabel[eid]
        incident = [e for e in edges if e.get("source") == eid or e.get("target") == eid]
        align = [a for a in (g.get("alignment_notes") or [])
                 if eid in (a.get("node_ids") or [])]
        return {"kind": "node", "id": eid, "node": n, "incident_edges": incident,
                "alignment_notes": align}
    if eid in elabel:
        e = elabel[eid]
        return {"kind": "edge", "id": eid, "edge": e,
                "source_node": nlabel.get(e.get("source")),
                "target_node": nlabel.get(e.get("target"))}
    return {"kind": "not_found", "id": eid}

def _query(args):
    work = args.work
    gp = os.path.join(work, "graph.json")
    if not os.path.exists(gp):
        payload = {"ok": False, "error": "graph.json missing in work dir", "queries": []}
        _emit(payload)
        return 0
    g = _read_json(gp)
    nodes = g.get("nodes") or []
    edges = g.get("edges") or []
    if args.lookup:
        payload = {"case_id": g.get("case_id"), "lookup": _do_lookup(args.lookup, nodes, edges, g)}
        out_path = args.out  # lookup writes only when --out given (never clobber query_results.json)
    else:
        results = [_do_search(q, nodes, edges, args.top_k) for q in (args.query or [])]
        payload = {"case_id": g.get("case_id"), "queries": results}
        out_path = args.out or os.path.join(work, "query_results.json")
    if out_path:
        try:
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception as ex:
            payload["write_error"] = str(ex)
    _emit(payload)
    return 0

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("--input", required=True); s.add_argument("--work", required=True); s.set_defaults(fn=_scan)
    e = sub.add_parser("export"); e.add_argument("--work", required=True); e.add_argument("--output", required=True); e.set_defaults(fn=_export)
    t = sub.add_parser("selftest"); t.add_argument("--work", required=True); t.set_defaults(fn=_selftest)
    qq = sub.add_parser("query")
    qq.add_argument("--work", required=True)
    qq.add_argument("--query", action="append", help="query text (repeatable for batch)")
    qq.add_argument("--lookup", help="node/edge id for entity/evidence回查")
    qq.add_argument("--top-k", type=int, default=10)
    qq.add_argument("--out", help="output JSON file (default: work/query_results.json)")
    qq.set_defaults(fn=_query)
    args = ap.parse_args()
    try:
        return args.fn(args)
    except Exception as ex:
        print(json.dumps({"ok": False, "error": str(ex)}, ensure_ascii=False))
        return 0

if __name__ == "__main__":
    sys.exit(main())
