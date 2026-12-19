"""生成 JSON 与可供中文论文引用的 Markdown/LaTeX 表格。"""
import json
import html
from pathlib import Path


def _format(value, is_p=False):
    if value is None:
        return "—"
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return str(value)
    if is_p:
        if value == 0:
            return "<0.001"  # 可能是浮点下溢
        return "<0.001" if value < .001 else f"{value:.3f}"
    if value and (abs(value)<.0005 or abs(value)>=1e6):
        return f"{value:.3e}"
    return f"{value:.3f}"


def _md(s):
    return str(s).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("|","&#124;").replace("\n"," ").replace("\r"," ").replace("\\","&#92;").replace("!","&#33;").replace("[","&#91;").replace("]","&#93;").replace("*","&#42;").replace("_","&#95;").replace("`","&#96;")


def _tex(s):
    chars = {"\\":r"\textbackslash{}", "&":r"\&", "%":r"\%", "$":r"\$",
             "#":r"\#", "_":r"\_", "{":r"\{", "}":r"\}",
             "~":r"\textasciitilde{}", "^":r"\textasciicircum{}",
             "<":r"\textless{}", ">":r"\textgreater{}", "\n":" ", "\r":" "}
    return "".join(chars.get(c,c) for c in str(s))


def _md_table(headers, rows):
    return "\n".join(["| "+" | ".join(map(_md,headers))+" |",
                      "| "+" | ".join(["---"]*len(headers))+" |"]+
                     ["| "+" | ".join(map(_md,row))+" |" for row in rows])


def _tex_table(caption, headers, rows):
    # xelatex + ctex + booktabs；长分组/超宽表格可手工调整排版。
    return "\n".join([r"\begin{table}[htbp]",r"\centering",r"\small",
        r"\caption{"+_tex(caption)+"}",r"\begin{tabular}{l"+"r"*(len(headers)-1)+"}",
        r"\toprule"," & ".join(map(_tex,headers))+r" \\",r"\midrule"]+
        [" & ".join(map(_tex,row))+r" \\" for row in rows]+
        [r"\bottomrule",r"\end{tabular}",r"\end{table}"])


def tables(report):
    desc = report["descriptive"]
    yield "各组描述统计（均值、离散程度与置信区间）", ["组别","n","均值","SD","SE","95% CI"], [
        [d["group"],d["n"],_format(d["mean"]),_format(d["sd"]),_format(d["se"]),
         "—" if d["ci95_low"] is None else f"[{_format(d['ci95_low'])}, {_format(d['ci95_high'])}]"]
        for d in desc]
    yield "各组分布五数概括", ["组别","最小值","Q1","中位数","Q3","最大值"], [
        [d["group"]]+[_format(d[key]) for key in ("min","q1","median","q3","max")] for d in desc]
    t = report["t_test"]
    if t["status"] == "ok":
        yield "独立样本 t 检验（双侧）", ["方法","均值差","t","df","p","Cohen's d","Hedges' g"], [
            [t["method"]]+[_format(t[key],key=="p") for key in ("difference","t","df","p","cohen_d","hedges_g")]]
        yield "两组均值差的估计", ["比较（前组减后组）","SE","95% CI"], [
            [f"{t['group1']} − {t['group2']}",_format(t["se"]),
             f"[{_format(t['ci95_low'])}, {_format(t['ci95_high'])}]"]]
    a = report["anova"]
    if a["status"]=="ok":
        yield "单因素方差分析", ["变异来源","SS","df","MS","F","p"], [
            ["组间",_format(a["ss_between"]),a["df_between"],_format(a["ms_between"]),_format(a["f"]),_format(a["p"],True)],
            ["组内",_format(a["ss_within"]),a["df_within"],_format(a["ms_within"]),"—","—"],
            ["总计",_format(a["ss_total"]),a["df_total"],"—","—","—"]]
    if a.get("eta_squared") is not None:
        yield "方差分析效应量", ["指标","估计值"], [
            ["eta-squared",_format(a["eta_squared"])],
            ["partial eta-squared",_format(a["partial_eta_squared"])],
            ["omega-squared（未截断）",_format(a["omega_squared"])]]


def _note(r):
    c = r["cleaning"]["counts"]
    notes = [
        f"读取表头后记录 {c['rows_seen']} 条；保留 {c['valid']} 条；排除 {c['discarded']} 条（空行也计入排除数）。",
        "数值缺失、无法解析或非有限值按观测整行排除；未插补。分组按首次出现顺序。",
        "SD 为样本标准差，SE 为均值标准误，95% CI 使用组内 t 分布；n=1 时 SD、SE、CI 不可估计。四分位数按 Type 7 线性插值。",
        "p 为双侧 t 检验或 F 检验右尾概率。小于 0.001 的 p 在表中记为 <0.001；JSON 保留浮点值。0 可能表示浮点下溢，不表示概率数学上为零。",
        "Cohen's d、Hedges' g 为有符号标准化均值差（使用合并标准差，Welch 下也如此）；正值表示前组较高。eta-squared 表示样本总平方和中可归因于组间的比例；单因素模型中 partial eta-squared 与之相同，omega-squared 为偏差校正估计，可能为负。",
        "未实施正态性、方差齐性、独立性检验；不包含多重比较校正或事后检验。经典 ANOVA 和 Student t 假设等方差。效应量不要脱离领域背景解释。"
    ]
    for name,key in (("独立样本 t 检验","t_test"),("单因素 ANOVA","anova")):
        if r[key]["status"] != "ok":
            notes.append(f"{name}：未计算，{r[key]['reason']}")
    return notes


def write_outputs(report, charts, out):
    out = Path(out)
    # 先序列化，拒绝不合法的 JSON 数字，避免部分报告被保存。
    rjson = json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    cjson = json.dumps(charts,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    md = ["# 实验数据统计报告", "", f"数据：{_md(report['source'])}", ""]
    tex = [r"% 使用 XeLaTeX 编译（需要 ctex、booktabs）",r"\documentclass[UTF8,a4paper]{ctexart}",
           r"\usepackage{booktabs}",r"\usepackage[margin=2cm]{geometry}",r"\begin{document}",
           r"\section*{实验数据统计报告}", "数据："+_tex(report["source"])]
    for caption, heads, rows in tables(report):
        md.extend(["## "+caption,"",_md_table(heads,rows),""])
        tex.extend([_tex_table(caption,heads,rows),""])
    md.extend(["## 统计口径与数据质量",""]+["- "+_md(n) for n in _note(report)])
    tex += [r"\clearpage",r"\section*{统计口径与数据质量}",r"\begin{itemize}"]+[
        r"\item "+_tex(n) for n in _note(report)]+[r"\end{itemize}"]
    issues = report["cleaning"]["issues"]
    if issues:
        md.extend(["","## 排除明细","",_md_table(["CSV 物理结束行","原因"],[[i["line"],i["message"]] for i in issues]),""])
        tex.append(r"\paragraph{排除明细} 完整行号及原因见 report.json。")
    tex += [r"\end{document}",""]
    # Markdown 管线表无法保证 CSS 边框，另提供独立的真实三线表 HTML。
    h = ["<!doctype html><html lang='zh-CN'><meta charset='utf-8'>",
         "<meta name='viewport' content='width=device-width,initial-scale=1'>",
         "<title>实验数据统计报告</title><style>",
         "body{font-family:system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#222;line-height:1.65}",
         "h1{font-size:1.8rem}h2{font-size:1.2rem;margin-top:2rem} .scroll{overflow:auto}",
         "table{border-collapse:collapse;width:100%;border-top:2px solid;border-bottom:2px solid;font-variant-numeric:tabular-nums}",
         "thead{border-bottom:1px solid}th,td{padding:.5rem .65rem;text-align:right;white-space:nowrap}",
         "th:first-child,td:first-child{text-align:left}li{margin:.4rem 0}@media print{.scroll{overflow:visible}}",
         "</style><body><h1>实验数据统计报告</h1><p>数据："+html.escape(report["source"])+"</p>"]
    html_tables = list(tables(report))
    if issues:
        html_tables.append(("排除明细",["CSV 物理结束行","原因"],[[i["line"],i["message"]] for i in issues]))
    for caption, heads, rows in html_tables:
        h.append("<h2>"+html.escape(caption)+"</h2><div class='scroll'><table><thead><tr>"+
                 "".join("<th scope='col'>"+html.escape(str(c))+"</th>" for c in heads)+"</tr></thead><tbody>")
        h.extend("<tr>"+"".join("<td>"+html.escape(str(c))+"</td>" for c in row)+"</tr>" for row in rows)
        h.append("</tbody></table></div>")
    h += ["<h2>统计口径与数据质量</h2><ul>"]+["<li>"+html.escape(n)+"</li>" for n in _note(report)]+["</ul></body></html>"]
    out.mkdir(parents=True,exist_ok=True)
    for filename, contents in (("report.json",rjson),("chart_data.json",cjson),
                               ("report.md","\n".join(md)+"\n"),("tables.tex","\n".join(tex)),("report.html","\n".join(h)+"\n")):
        (out/filename).write_text(contents,encoding="utf-8")
