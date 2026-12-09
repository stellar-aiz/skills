"""指標別サマリー、回答とスコアの横比較、計算、保存原文。"""
from collections import Counter
import math
from workbook import Formula as F, Header, Assumption, chunks, column

FACT = "Raw Data"
CALC = "Calc"


def first(value):
    part = chunks(value)[0]
    return "null" if part is None else part


def decision(row):
    return row["decision"] if row["run_status"] == row["score_status"] == "completed" else "unknown"


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def criterion(value):
    return "=" + str(value).replace("~", "~~").replace("*", "~*").replace("?", "~?")


def display_names(metrics, supplied=None):
    """仕様のname、reporting.label、報告設定、metric_idの順。同名は区別のためIDを添える。"""
    supplied = supplied or {}
    names = {mid: m.get("name") or (m.get("reporting") or {}).get("label") or supplied.get(mid) or mid
             for mid, m in metrics.items()}
    counts = Counter(names.values())
    return {mid: f"{name}（{mid}）" if counts[name] > 1 else name for mid, name in names.items()}


def provisional_notice(report):
    """選択batchの仕様がreadyでない構成の注記。該当なしは空文字。"""
    labels = [s["source"] for s in report["summaries"] if s["provisional"]]
    return f"仕様確定前の暫定結果：{'、'.join(labels)}。採用判断に使わない。" if labels else ""


def facts(report):
    rows, mapping, runs, metadata, seen = [], {}, [], {}, set()
    for r in report["records"]:
        mapping[r["source"], r["case_id"], r["metric_id"], r["trial_id"]] = 6 + len(rows)
        reference = r["reference"]
        rows.append([r["source"], r["case_id"], r["metric_id"], r["trial_id"], int(r["critical"]), r["decision"], r["run_status"], r["score_status"],
            first(r["input"].get("text") or r["input"]), first(reference.get("expected_output") if reference else None), first(r["output"]), first(r["reason"]),
            r["run_id"], r["task_type"], r["split"], r["batch_id"], first(r["value"]), first(r["evaluator"])])
    rows.extend([[], Header(["実行の事実（1行1試行）", "ケース", "試行", "実行ID", "実行状態", "費用値", "費用単位", "費用範囲", "時間値", "時間単位", "時間範囲"])])
    for r in report["records"]:
        key = r["source"], r["run_id"]
        if key in seen:
            continue
        seen.add(key)
        operations = r["run_evidence"].get("operations", {})
        values = []
        for kind in ("cost", "latency"):
            item = operations.get(kind, {}) if isinstance(operations, dict) else {}
            values += [item.get(k) if isinstance(item, dict) and item.get(k) is not None else "未取得" for k in ("value", "unit", "scope")]
        raw = [r["source"], r["case_id"], r["trial_id"], r["run_id"], r["run_status"], *values]
        runs.append((6 + len(rows), raw))
        rows.append(raw)
    rows.extend([[], Header(["実行条件の事実", "仕様版", "データ版", "選択元", "構成設定", "比較条件とhash", "最終イベントhash", "環境", "同条件検査", "採用方針", "不一致理由", "採用条件（原文）"])])
    summaries = {s["source"]: s for s in report["summaries"]}
    for s in report["sources"]:
        label = s["label"]
        metadata[label] = 6 + len(rows)
        rows.append([label, s["spec_version"], s["dataset_version"], first(s["selection"]), first(s["configuration"]), first(s["conditions"]),
            s["journal_sha256"], first(s["environment"]), int(summaries[label]["comparable"]), first(summaries[label]["release_policy"]),
            ", ".join(summaries[label]["mismatches"]) or "一致", summaries[label]["release_policy"]["rule"]])
    rows.extend([[], Header(["保存原文・証拠", "ケース", "指標", "試行", "判定", "属性", "分割番号", "保存値", "実行ID", "採点batch", "実行状態", "採点状態"])])
    for r in report["records"]:
        for name in ("input", "reference", "output", "value", "reason", "run_evidence", "score_evidence", "evaluator"):
            for part, value in enumerate(chunks(r[name]), 1):
                rows.append([r["source"], r["case_id"], r["metric_id"], r["trial_id"], r["decision"], name, part,
                    "null" if value is None else value, r["run_id"], r["batch_id"], r["run_status"], r["score_status"]])
    for s in report["sources"]:
        for part, value in enumerate(chunks(s), 1):
            rows.append([s["label"], None, None, None, None, "source_metadata", part, value])
    return rows, mapping, runs, metadata


def workbook_tables(report, metric_names=None):
    records, baseline = report["records"], report["baseline"]
    raw, mapping, runs, metadata = facts(report)
    summaries = {s["source"]: s for s in report["summaries"]}
    labels = [baseline] + [s for s in summaries if s != baseline]
    definitions = {s["label"]: {m["metric_id"]: m for m in s["conditions"]["metrics"]} for s in report["sources"]}
    metric_ids = list(dict.fromkeys(m for source in labels for m in definitions[source]))
    metrics = {mid: next(definitions[s][mid] for s in labels if mid in definitions[s]) for mid in metric_ids}
    names = display_names(metrics, metric_names)
    calc_headers = ["指標", "単位", *labels]
    # サマリー行を先に予約し、計算はこのシート内だけで行う。
    keys = [("metric", mid) for mid in metric_ids]
    operation_keys = sorted({(kind, g["unit"], g["scope"]) for s in report["summaries"]
                             for kind, stats in s["operations"].items() for g in stats["groups"]})
    keys += [("operation", k) for k in operation_keys]
    keys += [("missing_operation", k) for k in ("cost", "latency") if not any(g[0]==k for g in operation_keys)]
    calc = [[] for _ in keys]

    def add(values):
        pos = len(calc) + 6
        calc.append(values)
        return pos

    def section(headers):
        add([])
        add(Header(headers))

    def link(sheet, cell, value, percent=False):
        return F(f"'{sheet}'!{cell}", value, external=True, percentage=percent)

    def raw_ref(cell, value):
        return link(FACT, cell, value)

    section(["表示・判定の定義", "値"])
    constants = {}
    for name, value in (("blank", ""), ("done", "completed"), ("pass", "pass"), ("fail", "fail"),
                        ("na", "not_applicable"), ("higher", "higher"), ("lower", "lower"), ("missing", "未取得"),
                        ("same", "一致"), ("different", "不一致")):
        pos = add([name, F("T(0)", "") if name == "blank" else value])
        constants[name] = f"$B${pos}"
    blank = constants["blank"]
    # 指標IDの列（F）は集計式の検索キー。説明は末尾に足し、既存の列位置を変えない。
    section(["指標別の前提値", "単位", "良い方向", "要確認の閾値", "定義元", "指標ID", "説明"])
    settings = {}
    for mid, metric in metrics.items():
        config = metric.get("reporting")
        settings[mid] = add([names[mid],
                            config["unit"] if config else "%", config["direction"] if config else "higher",
                            Assumption(config["review_threshold"]) if config and config["review_threshold"] is not None else F("T(0)", ""),
                            "保存済み評価仕様。閾値は採点を変更せず、要確認の表示にだけ使う。", criterion(mid), metric["purpose"]])
    section(["構成の比較条件", "同条件（1/0）", "採用方針", "不一致理由"])
    source_rows = {}
    for label in labels:
        p = metadata[label]
        n = len(calc)+6
        source_rows[label] = add([label, raw_ref(f"I{p}", int(summaries[label]["comparable"])),
                                  raw_ref(f"L{p}", summaries[label]["release_policy"]["rule"]),
                                  raw_ref(f"K{p}", ", ".join(summaries[label]["mismatches"]) or "一致"), criterion(label),
                                  F(f'IF(B{n}=1,{constants["same"]},{constants["different"]})',"一致" if summaries[label]["comparable"] else "不一致")])
    section(["採点の計算", "ケース", "指標", "試行", "判定", "実行状態", "採点状態", "保存スコア", "数値として有効", "集計スコア", "合格", "対象外", "判定済み", "要確認", "不合格"])
    score_start = len(calc) + 6
    calculated = {}
    for record in records:
        source, cid, mid, trial = (record[k] for k in ("source", "case_id", "metric_id", "trial_id"))
        p = mapping[source, cid, mid, trial]
        n = len(calc) + 6
        effective = decision(record)
        valid = int(effective in ("pass", "fail") and number(record["value"]))
        threshold = metrics[mid].get("reporting", {}).get("review_threshold")
        direction = metrics[mid].get("reporting", {}).get("direction", "higher")
        flag = int(bool(valid and threshold is not None and
                   (record["value"] < threshold if direction == "higher" else record["value"] > threshold)))
        valid_formula = f'AND(F{n}={constants["done"]},G{n}={constants["done"]},OR(E{n}={constants["pass"]},E{n}={constants["fail"]}),ISNUMBER(H{n}))'
        setting = settings[mid]
        add([raw_ref(f"A{p}", source), raw_ref(f"B{p}", cid), raw_ref(f"C{p}", mid), raw_ref(f"D{p}", trial),
             raw_ref(f"F{p}", record["decision"]), raw_ref(f"G{p}", record["run_status"]), raw_ref(f"H{p}", record["score_status"]),
             raw_ref(f"Q{p}", first(record["value"])), F(f'--{valid_formula}', valid),
             F(f'IF(I{n}=1,H{n},{blank})', record["value"] if valid else None),
             F(f'--AND(F{n}={constants["done"]},G{n}={constants["done"]},E{n}={constants["pass"]})', int(effective == "pass")),
             F(f'--AND(F{n}={constants["done"]},G{n}={constants["done"]},E{n}={constants["na"]})', int(effective == "not_applicable")),
             F(f'--AND(F{n}={constants["done"]},G{n}={constants["done"]},OR(E{n}={constants["pass"]},E{n}={constants["fail"]}))', int(effective in ("pass", "fail"))),
             F(f'--AND(I{n}=1,ISNUMBER($D${setting}),OR(AND($C${setting}={constants["higher"]},H{n}<$D${setting}),AND($C${setting}={constants["lower"]},H{n}>$D${setting})))', flag),
             F(f'--AND(F{n}={constants["done"]},G{n}={constants["done"]},E{n}={constants["fail"]})', int(effective == "fail"))])
        calculated[source, cid, mid, trial] = (n, record, valid)
    section(["実測の計算", "ケース", "試行", "実行状態", "費用", "単位", "測定範囲", "時間", "単位", "測定範囲", "費用が有効", "時間が有効"])
    measurement_start = len(calc)+6
    measured = []
    for p, raw_run in runs:
        n = len(calc) + 6
        source, cid, trial, rid, status, cost, cu, cs, latency, lu, ls = raw_run
        valid_cost = int(status == "completed" and number(cost) and cost >= 0 and all(isinstance(x, str) and x.strip() and x != "未取得" for x in (cu, cs)))
        valid_latency = int(status == "completed" and number(latency) and latency >= 0 and all(isinstance(x, str) and x.strip() and x != "未取得" for x in (lu, ls)))
        add([raw_ref(f"{col}{p}", val) for col, val in zip(("A", "B", "C", "E", "F", "G", "H", "I", "J", "K"),
             (source, cid, trial, status, cost, cu, cs, latency, lu, ls))] +
            [F(f'--AND(D{n}={constants["done"]},ISNUMBER(E{n}),E{n}>=0,ISTEXT(F{n}),LEN(TRIM(F{n}))>0,F{n}<>{constants["missing"]},ISTEXT(G{n}),LEN(TRIM(G{n}))>0,G{n}<>{constants["missing"]})', valid_cost),
             F(f'--AND(D{n}={constants["done"]},ISNUMBER(H{n}),H{n}>=0,ISTEXT(I{n}),LEN(TRIM(I{n}))>0,I{n}<>{constants["missing"]},ISTEXT(J{n}),LEN(TRIM(J{n}))>0,J{n}<>{constants["missing"]})', valid_latency)])
        measured.append((n, raw_run, valid_cost, valid_latency))
    section(["指標・測定別の集計", "構成", "観測値数", "対象数", "合計", "平均／合格率", "欠損・未確定", "比較条件", "要確認数"])
    aggregate_cells = {}
    summary_values = {}
    for key in keys:
        kind, identifier = key
        metric = metrics[identifier] if kind == "metric" else None
        cfg = metric.get("reporting") if metric else None
        for source in labels:
            n = len(calc) + 6
            if kind == "metric":
                group = [v for k, v in calculated.items() if k[0] == source and k[2] == identifier]
                total = len(group) - sum(decision(r) == "not_applicable" for _, r, _ in group)
                valid_count = sum(v if cfg else int(decision(r) in ("pass", "fail")) for _, r, v in group)
                vals = [r["value"] for _, r, v in group if v] if cfg else [int(decision(r) == "pass") for _, r, _ in group]
                summed = sum(vals)
                col = "J" if cfg else "K"
                start, end = score_start, score_start+len(records)-1
                filters = f'$A${start}:$A${end},$E${source_rows[source]},$C${start}:$C${end},$F${settings[identifier]}'
                def sum_score(col):
                    return f'SUMIFS(${col}${start}:${col}${end},{filters})'
                value_sum = sum_score(col)
                count_col = "I" if cfg else "M"
                valid_sum = sum_score(count_col)
                na_sum, threshold_sum = sum_score("L"), sum_score("N")
                total_formula = f'COUNTIFS({filters})-{na_sum}'
                value = summed / total if total and (not cfg or valid_count == total) else None
                expr = f'IF(OR(D{n}=0,C{n}<>D{n}),{blank},E{n}/D{n})' if cfg else f'IF(D{n}=0,{blank},E{n}/D{n})'
                review_count = sum(calc[p-6][13].value for p, _, _ in group)
            elif kind == "operation":
                op, unit, scope = identifier
                vi, vc, nc, sc = (2, "K", "E", 7) if op == "cost" else (3, "L", "H", 10)
                group = [v for v in measured if v[1][0] == source and v[1][sc-1] == unit and v[1][sc] == scope]
                valid_count = sum(v[vi] for v in group)
                total = sum(r[1][0] == source for r in measured)
                vals = [v[1][5 if op == "cost" else 8] for v in group if v[vi]]
                summed = sum(vals)
                start, end = measurement_start, measurement_start+len(measured)-1
                unitcol, scopecol = ("F", "G") if op == "cost" else ("I", "J")
                filters = f'$A${start}:$A${end},$E${source_rows[source]},${unitcol}${start}:${unitcol}${end},J{n},${scopecol}${start}:${scopecol}${end},K{n}'
                valid_sum = f'SUMIFS(${vc}${start}:${vc}${end},{filters})' if measured else "0"
                value_sum = f'SUMIFS(${nc}${start}:${nc}${end},{filters},${vc}${start}:${vc}${end},1)' if measured else "0"
                total_formula = f'COUNTIF($A${start}:$A${end},$E${source_rows[source]})' if measured else "0"
                value = summed / valid_count if valid_count else None
                expr = f'IF(C{n}=0,{blank},E{n}/C{n})'
                threshold_sum, review_count = "0", 0
            else:
                total = sum(r[1][0] == source for r in measured)
                valid_count, summed, value = 0, 0, None
                valid_sum = value_sum = threshold_sum = "0"
                total_formula = str(total)
                expr = blank
                review_count = 0
            comparable = int(summaries[source]["comparable"])
            add([str(identifier), source, F(valid_sum, valid_count), F(total_formula, total), F(value_sum, summed),
                 F(expr, value, percentage=kind == "metric" and not cfg), F(f'D{n}-C{n}', total-valid_count),
                 F(f'B{source_rows[source]}', comparable), F(threshold_sum, review_count),
                 criterion(identifier[1]) if kind=="operation" else None,
                 criterion(identifier[2]) if kind=="operation" else None])
            aggregate_cells[key, source] = n
            summary_values[key, source] = value
    for i, key in enumerate(keys):
        kind, identifier = key
        if kind == "metric":
            config = metrics[identifier].get("reporting")
            name = names[identifier] + ("" if config else "：合格率")
            unit = config["unit"] if config else "%"
        elif kind == "operation":
            op, u, scope = identifier
            name = "平均生成コスト" if op == "cost" else "平均応答時間"
            if sum(k[0]==op for k in operation_keys)>1:
                name += "（" + scope + "）"
            unit = u + ("/試行" if op == "cost" else "")
        else:
            name, unit = ("平均生成コスト", "未取得") if identifier == "cost" else ("平均応答時間", "未取得")
        calc[i] = [name, unit, *[F(f'F{aggregate_cells[key, source]}', summary_values[key, source],
                                 percentage=kind == "metric" and "reporting" not in metrics[identifier]) for source in labels]]
    summary = [[link(CALC, f'{column(c+1)}{i+6}', v.value if isinstance(v, F) else v,
                     isinstance(v, F) and v.percentage) for c, v in enumerate(row)] for i, row in enumerate(calc[:len(keys)])]
    cf_summary, cf_compare = [], []
    for i, key in enumerate(keys, 6):
        kind, identifier = key
        direction = metrics[identifier].get("reporting", {}).get("direction", "higher") if kind == "metric" else "lower"
        for c, source in enumerate(labels[1:], 4):
            if not summaries[source]["comparable"]:
                continue
            target = f'{column(c)}{i}'
            for dxf, operator in ((0, "<" if direction == "higher" else ">"), (1, ">" if direction == "higher" else "<")):
                cf_summary.append((target, f'AND(ISNUMBER({target}),ISNUMBER($C{i}),{target}{operator}$C{i})', dxf))
    if len(labels)>1:
        legend_row = 6 + len(summary) + 1
        cf_summary.extend([(f'C{legend_row}',"1",0),(f'D{legend_row}',"1",1)])
        summary += [[], ["色の凡例", None, "基準より悪化（赤）", "基準より改善（緑）"]]
    if any(not summaries[s]["comparable"] for s in labels):
        summary += [["比較条件", None, *[link(CALC, f'F{source_rows[s]}', "一致" if summaries[s]["comparable"] else "不一致") for s in labels]]]
    # 1行1ケース1試行。構成ごとに回答と全指標をひとまとめにする。
    show_trial = any(r["trial_id"] > 1 for r in records)
    headers = ["ID", "入力"] + (["試行"] if show_trial else [])
    output_columns, metric_columns = {}, {}
    for source in labels:
        if source != baseline:
            headers.append(None)
        output_columns[source] = len(headers)
        headers += [source + "：出力"]
        for mid in metric_ids:
            cfg = metrics[mid].get("reporting")
            metric_columns[source, mid] = len(headers)
            headers += [source + "：" + names[mid] + ("" if cfg else "（合格=1）")]
    section(headers)
    detail = []
    case_trials = sorted({(r["case_id"], r["trial_id"]) for r in records})
    for cid, trial in case_trials:
        sample = next(r for r in records if r["case_id"] == cid)
        p = next(mapping[s, cid, m, trial] for s in labels for m in metric_ids if (s, cid, m, trial) in mapping)
        row = [raw_ref(f'B{p}', cid), raw_ref(f'I{p}', first(sample["input"].get("text") or sample["input"]))]
        if show_trial:
            row.append(raw_ref(f'D{p}', trial))
        for source in labels:
            if source != baseline:
                row.append(None)
            entries = [v for k, v in calculated.items() if k[0] == source and k[1] == cid and k[3] == trial]
            if entries:
                rec = entries[0][1]
                p = mapping[source, cid, rec["metric_id"], trial]
                row.append(raw_ref(f'K{p}', first(rec["output"])))
            else:
                row.append(F(blank, None))
            for mid in metric_ids:
                entry = calculated.get((source, cid, mid, trial))
                if not entry:
                    row.append(F(blank, None))
                    continue
                n, rec, valid = entry
                numeric = "reporting" in metrics[mid]
                value = rec["value"] if numeric and valid else int(decision(rec) == "pass") if not numeric and decision(rec) in ("pass", "fail") else None
                expr = f'J{n}' if numeric else f'IF(M{n}=1,K{n},{blank})'
                row.append(F(expr, value))
        n = add(row)
        outrow = len(detail) + 6
        detail.append([None if v is None else link(CALC, f'{column(c+1)}{n}', v.value if isinstance(v,F) else v) for c,v in enumerate(row)])
        for source in labels[1:]:
            if not summaries[source]["comparable"]:
                continue
            for mid in metric_ids:
                target = f'{column(metric_columns[source,mid]+1)}{outrow}'
                basecell = f'{column(metric_columns[baseline,mid]+1)}{outrow}'
                direction = metrics[mid].get("reporting",{}).get("direction","higher")
                for dxf, op in ((0,"<" if direction=="higher" else ">"),(1,">" if direction=="higher" else "<")):
                    cf_compare.append((target,f'AND(ISNUMBER({target}),ISNUMBER({basecell}),{target}{op}{basecell})',dxf))
    defined_names = []
    for i, mid in enumerate(metric_ids, 1):
        defined_names.append((f'eval_review_threshold_{i}', f"'{CALC}'!$D${settings[mid]}"))
    for (source, mid), col in metric_columns.items():
        config = metrics[mid].get("reporting")
        if config and config["review_threshold"] is not None:
            for i in range(len(case_trials)):
                cell = f'{column(col+1)}{i+6}'
                limit = f'eval_review_threshold_{metric_ids.index(mid)+1}'
                op = "<" if config["direction"] == "higher" else ">"
                cf_compare.insert(0,(cell,f'AND(ISNUMBER({cell}),ISNUMBER({limit}),{cell}{op}{limit})',0))
    widths = {0:16,1:42}
    if show_trial:
        widths[2] = 8
    for c in output_columns.values():
        widths[c] = 55
    for c in metric_columns.values():
        widths[c] = 17
    for c, header in enumerate(headers):
        if header is None:
            widths[c] = 3
    return [
        ("Output_Summary", calc_headers, summary,
         "空欄は未取得・未確定。" + provisional_notice(report), {0:30,1:14,**{i:24 for i in range(2,len(calc_headers))}}, (), cf_summary),
        ("Output_Comparison", headers, detail,
         "赤：基準より悪化、または要確認閾値を逸脱。緑：基準より改善。" + ("独立試行番号は統計的な対ではない。" if show_trial else ""), widths, (), cf_compare),
        (CALC, calc_headers, calc,
         "指標別サマリー、前提値、採点・実測の有効性、集計、ケース別計算。閾値の変更は正式な採点を変えない。", {0:42,1:24,2:22,3:22,**{i:22 for i in range(4,len(headers))}}, (), (), defined_names),
        (FACT, ["構成","ケースID","評価項目ID","試行","重要指標","保存判定","実行状態","採点状態","質問","期待する回答","回答","採点理由","実行ID","タスク","split","採点batch","値","評価器"], raw,
         "出所: events.jsonl / inputs。判定・実行・条件・原文を保持。数式なし。長文の全文は保存原文の分割番号順。", {8:45,9:45,10:55,11:50,12:38,17:55}, (), ())]
