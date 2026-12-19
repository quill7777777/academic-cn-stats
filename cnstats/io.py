"""CSV 读取与图表数据；不进行隐式插补。"""
import csv
import math
from collections import Counter
from pathlib import Path

MISSING = {"", "na", "n/a", "null", "none", "nan", "-", "缺失"}


def read_csv(path, group_col, value_col, encoding="utf-8-sig"):
    if group_col == value_col:
        raise ValueError("分组列和数值列不能相同。")
    groups, counts, issues = {}, Counter(), []
    with Path(path).open(encoding=encoding, newline="") as stream:
        reader = csv.reader(stream, strict=True)
        # 允许表头前有空行。
        for header in reader:
            if any(v.strip() for v in header):
                break
            counts["blank_before_header"] += 1
        else:
            raise ValueError("CSV 为空或没有表头。")
        header = [h.strip() for h in header]
        if len(set(header)) != len(header) or not all(header):
            raise ValueError("CSV 表头含空列名或重复列名。")
        for name in (group_col,value_col):
            if name not in header:
                raise ValueError(f"CSV 缺少列 {name!r}；实际表头：{', '.join(header)}")
        gi,vi = header.index(group_col),header.index(value_col)
        for row in reader:
            counts["rows_seen"] += 1
            line = reader.line_num
            if not row or all(not c.strip() for c in row):
                kind, reason = "blank", "空行"
            elif len(row) != len(header):
                kind, reason = "bad_width", f"列数不匹配（实际 {len(row)}，预期 {len(header)}）"
            elif row[gi].strip().casefold() in MISSING:
                kind, reason = "missing_group", "分组缺失"
            elif row[vi].strip().casefold() in MISSING:
                kind, reason = "missing_value", "数值缺失"
            else:
                try:
                    value = float(row[vi].strip())
                except ValueError:
                    kind, reason = "non_numeric", "无法解析为数值"
                else:
                    if math.isfinite(value):
                        groups.setdefault(row[gi].strip(), []).append(value)
                        counts["valid"] += 1
                        continue
                    kind, reason = "nonfinite", "数值非有限（inf/溢出）"
            counts[kind] += 1
            issues.append({"line":line,"kind":kind,"message":reason})
    counts["discarded"] = counts["rows_seen"]-counts["valid"]
    if not groups:
        raise ValueError(f"CSV 没有有效观测（读取 {counts['rows_seen']} 行，"
                         f"排除 {counts['discarded']} 行：{dict(counts)}）。")
    return groups, {"counts":dict(counts),"issues":issues}


def chart_data(groups, descriptions, bins):
    """各组使用相同的直方图边界；左闭右开，最后一箱含右端点。"""
    if not 1 <= bins <= 500:
        raise ValueError("直方图箱数必须在 1–500 之间。")
    lo = min(min(x) for x in groups.values())
    hi = max(max(x) for x in groups.values())
    if lo == hi:
        edges = [lo,hi]
    else:
        edges = [(1-i/bins)*lo+(i/bins)*hi for i in range(bins+1)]
        edges[0],edges[-1] = lo,hi
        # 尺度接近浮点精度时去掉重复边界。
        edges = sorted(set(edges))
    import bisect
    histogram = []
    for g, values in groups.items():
        frequencies = [0]*(len(edges)-1)
        for value in values:
            index = min(len(frequencies)-1,max(0,bisect.bisect_right(edges,value)-1))
            frequencies[index] += 1
        for i,count in enumerate(frequencies):
            histogram.append(dict(group=g, bin=i+1,left=edges[i],right=edges[i+1],
                                  right_inclusive=i==len(frequencies)-1,count=count))
    return {
        "means_ci95":[{k:d[k] for k in ("group","n","mean","ci95_low","ci95_high")} for d in descriptions],
        "boxplot_five_number":[{k:d[k] for k in ("group","n","min","q1","median","q3","max")} for d in descriptions],
        "histogram":histogram,
        "histogram_notes":"共同分箱；左闭右开，最后一箱右闭。常数数据使用一个零宽箱。五数概括的须为极值，不是 Tukey 1.5 IQR 须。"
    }
