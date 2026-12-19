"""命令行入口：python -m cnstats INPUT.csv。"""
import argparse
import csv
import math
import sys
from pathlib import Path
from . import __version__
from .io import read_csv, chart_data
from .statistics import describe, independent_t, anova
from .report import write_outputs


def finite_check(value):
    if isinstance(value,float) and not math.isfinite(value):
        raise ArithmeticError("统计结果超出浮点数表示范围；请重新缩放原始数值。")
    if isinstance(value,dict):
        for v in value.values(): finite_check(v)
    elif isinstance(value,list):
        for v in value: finite_check(v)


def analyze(source,group_col="group",value_col="value",method="welch",compare=None,bins=10,encoding="utf-8-sig"):
    groups, cleaning = read_csv(source,group_col,value_col,encoding)
    desc = [dict(group=g,**describe(x)) for g,x in groups.items()]
    if compare is not None:
        g1,g2 = compare
        if g1 == g2:
            raise ValueError("--compare 必须指定两个不同的组。")
        if g1 not in groups or g2 not in groups:
            raise ValueError(f"--compare 指定了不存在的有效组；可用组：{list(groups)}")
    elif len(groups)==2:
        g1,g2 = groups
    else:
        g1=g2=None
    if g1 is None:
        t = dict(status="unavailable",method=method,
                 reason="t 检验仅自动比较恰好两个组；多于两个组时使用 --compare 明确指定。")
    else:
        t = dict(group1=g1,group2=g2,**independent_t(groups[g1],groups[g2],method))
    report = dict(schema_version=1,tool_version=__version__,source=Path(source).name,
                  settings=dict(group_column=group_col,value_column=value_col,
                                t_method=method,confidence=.95,bins=bins,encoding=encoding),
                  cleaning=cleaning,descriptive=desc,t_test=t,anova=anova(list(groups.values())))
    charts = chart_data(groups,desc,bins)
    finite_check(report)
    finite_check(charts)
    return report,charts


def main(argv=None):
    p = argparse.ArgumentParser(description="中文学术写作数据工具：长表 CSV → 描述统计、t/ANOVA、论文三线表与图表数据")
    p.add_argument("csv",help="实验 CSV 路径")
    p.add_argument("--group",default="group",help="分组列名（默认 group）")
    p.add_argument("--value",default="value",help="数值列名（默认 value）")
    p.add_argument("--t-method",choices=["welch","student"],default="welch",help="t 检验类型（默认 Welch）")
    p.add_argument("--compare",nargs=2,metavar=("前组","后组"),help="指定 t 检验比较组；默认仅在恰好两个组时自动比较")
    p.add_argument("--bins",type=int,default=10,help="共同直方图箱数（1–500，默认 10）")
    p.add_argument("--encoding",default="utf-8-sig",help="CSV 编码，如 gb18030")
    p.add_argument("--out",default="report_output",help="输出目录")
    p.add_argument("--version",action="version",version=__version__)
    args=p.parse_args(argv)
    try:
        if not 1 <= args.bins <= 500:
            raise ValueError("直方图箱数必须在 1–500 之间。")
        # 防止输出覆盖输入文件（输入可能使用任意扩展名）。
        out=Path(args.out)
        if any(Path(args.csv).resolve()==(out/f).resolve() for f in ("report.json","chart_data.json","report.md","tables.tex","report.html")):
            raise ValueError("输入文件路径与固定输出文件冲突，请更改输出目录。")
        report,charts=analyze(args.csv,args.group,args.value,args.t_method,args.compare,args.bins,args.encoding)
        write_outputs(report,charts,args.out)
    except UnicodeError:
        print("错误：CSV 编码无法解码，请检查编码并使用 --encoding（例如 gb18030）。",file=sys.stderr)
        return 2
    except csv.Error as e:
        print(f"错误：CSV 引号或记录结构不合法：{e}；请修复后重试。",file=sys.stderr)
        return 2
    except FileNotFoundError as e:
        print(f"错误：找不到文件或目录：{e.filename}",file=sys.stderr)
        return 2
    except PermissionError as e:
        print(f"错误：无权读取或写入路径：{e.filename}",file=sys.stderr)
        return 2
    except LookupError as e:
        print(f"错误：未知编码或无法识别的字段：{e}",file=sys.stderr)
        return 2
    except (OSError,ValueError,ArithmeticError) as e:
        print(f"错误：{e}",file=sys.stderr)
        return 2
    c=report["cleaning"]["counts"]
    print(f"完成：{len(report['descriptive'])} 组，保留 {c['valid']} 条，排除 {c['discarded']} 条。")
    for issue in report["cleaning"]["issues"][:10]:
        print(f"提示：第 {issue['line']} 行：{issue['message']}",file=sys.stderr)
    if c["discarded"]>10:
        print("提示：其余排除明细见 report.json。",file=sys.stderr)
    for name,key in (("t 检验","t_test"),("ANOVA","anova")):
        if report[key]["status"]!="ok":
            print(f"提示：{name} 未计算：{report[key]['reason']}",file=sys.stderr)
    print(f"报告目录：{Path(args.out).resolve()}")
    return 0


if __name__=="__main__":
    sys.exit(main())
