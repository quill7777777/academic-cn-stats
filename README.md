# 中文学术写作数据工具 v1.0.0

> 我做分组实验统计不想开一堆软件：CSV 进去，t 检验 / ANOVA、效应量、中文学术报告（Markdown/HTML/LaTeX 表）出来。纯标准库，离线，数据不外发。
>
> 我在本地跑通了 30 个测试（`python -m unittest discover -s tests -v`，scholarpdf 需先 `pip install -r requirements.txt`）。觉得有用麻烦点个 Star ⭐，这是我继续做下去的动力；有问题直接开 Issue。


面向独立分组实验的离线统计与学术报告命令行工具。MIT 许可证。程序只依赖 Python 3.10 或更新版本的标准库，不访问网络，不需要 pip install，不使用 numpy、scipy、pandas 或 R。数据不外发。报告中的统计分析不是实验设计或领域结论的替代。

## 1. 安装及快速运行

将 ZIP 解压，进入 `academic-cn-stats/`（能看到本文件的目录）。Linux/macOS/Windows 均可使用。Windows 若只有 `py` 命令，可将下列 `python` 换成 `py -3`。

```bash
python --version
python -m cnstats --help
python demo.py
python -m unittest discover -s tests -v
```

`demo.py` 一键从附带的两份样本生成三个完整报告（默认 Welch、显式 Student、三组 ANOVA 并指定 A 对 C），输出到 `example_output/` 的三个子目录。ZIP 已附实际生成的示例。再次运行会覆盖同名输出文件，不修改原 CSV。

## 2. CSV 输入格式

UTF-8（包括 BOM）为默认编码，逗号分隔；第一条非空记录为表头。每行代表**一个独立观测**，至少有分组列、数值列，其余列忽略。默认列名 group、value：

```csv
group,value
control,1.2
control,1.8
treatment,2.1
treatment,2.5
```

中文列名与分组支持：

```bash
python -m cnstats samples/two_groups.csv --group 组别 --value 测量值 --out output
python -m cnstats samples/two_groups.csv --group 组别 --value 测量值 --t-method student --out output_student
python -m cnstats samples/three_groups.csv --compare A C --bins 5 --out output_anova
python -m cnstats my_data.csv --encoding gb18030
```

- 表头和分组去首尾空白，分组区分大小写；按首次有效出现的顺序输出。
- 数值使用 Python float，支持负数、小数和科学计数法；不自动转换带单位、千分位或百分号数值。
- 空行、列数不符、缺少分组、缺失值（空字符串、NA、N/A、null、none、NaN、-、缺失；忽略英文大小写）、非数值、无穷大与数值溢出行被排除，不插补；详细原因和物理结束行号在 JSON 中。空行计入排除数；表头前空行另计。多行引用字段合法时，记录的行号为该记录的物理结束行。
- 空表头、重复列名、缺少必要列、编码不匹配、CSV 引号语法错误、无有效观测或不存在的比较组均终止并给出提示；错误退出码为 2，正常生成报告为 0（部分检验不可计算也可生成描述统计）。
- 有效组只有一个观测时仍给出 n、均值等可计算统计；SD、SE、CI 为 null/破折号，不计算涉及该组的 t 检验，经典 ANOVA 要求每组 n≥2。两个组内方差均为零时 t 检验不可定义；ANOVA 组内均方为零时 F 不可定义。不可计算的检验用 status=unavailable 与 reason 说明，不造出假 p 值。

## 3. 命令行与 Python 调用

| 参数 | 说明 |
| --- | --- |
| INPUT.csv | 必填，逗号分隔长表 |
| --group NAME | 分组列，默认 group |
| --value NAME | 数值列，默认 value |
| --t-method welch/student | 默认 Welch，支持设 Student |
| --compare 前组 后组 | 明确两组比较方向；恰有两组时默认按首次出现顺序比较，多组不自动进行所有两两检验 |
| --bins N | 图表直方图共同分箱数，1–500，默认 10 |
| --encoding ENCODING | 默认 utf-8-sig，如 gb18030 |
| --out DIR | 输出目录，默认 report_output |

也可导入（从项目根目录运行）：

```python
from cnstats.__main__ import analyze
from cnstats.report import write_outputs

report, charts = analyze(
    "samples/two_groups.csv", group_col="组别", value_col="测量值",
    method="welch", bins=10
)
print(report["t_test"])
write_outputs(report, charts, "my_report")
```

分析函数返回两个 Python 字典；底层可直接导入 `cnstats.statistics.describe`、`independent_t`、`anova`、`t_pvalue`、`f_pvalue` 等。底层接口假定输入为非空（或按函数要求足够样本）的有限数值序列，不负责 CSV 清洗。

## 4. 输出文件

每次生成五个文件（UTF-8）：

- **report.json**：schema_version、输入文件名、设置、清洗计数与逐条原因、descriptive（各组统计）、t_test 和 anova（检验、自由度、p 值、平方和、效应量、状态）。保留计算的浮点数，不做论文显示舍入；null 表示不可定义，status=unavailable 时缺少的统计字段不可使用。
- **chart_data.json**：means_ci95 提供均值、CI 上/下界和 n；boxplot_five_number 提供最小值、Q1、中位数、Q3、最大值（须为极值而非 Tukey 1.5 IQR 须）；histogram 给出共同分箱的左/右边界、是否含右端点、频数及组别。左闭右开、最后一箱右闭；完全相同的数据使用一个零宽箱；浮点精度导致重复边界时会合并。直方图每组频数和等于 n。
- **report.md**：中文论文风格的表题、表体、统计口径与排除清单。Markdown 原生管线表不能控制边框，具体三线样式取决于渲染器。可将数据复制到 Word 或转换排版。
- **tables.tex**：独立 LaTeX 源文件，使用 ctexart 和 booktabs 的 top/mid/bottomrule 实现无竖线三线表；可直接纳入中文论文，将 tabular 片段拷入论文。需要安装标准 TeX 发行版、ctex、booktabs 及中文字体，再使用 `xelatex tables.tex`；超长组名或极端数值需要手工调整表格宽度。Python 生成本文件不依赖 LaTeX。
- **report.html**：无外部资源、离线打开的三线表预览（顶线、表头分隔线、底线），带数据清洗明细。

表中数值通常显示三位小数，极小非零值/大数以科学计数法呈现；p<0.001 表示小于阈值而不是等于 0.001。JSON 更适合二次分析。Markdown/LaTeX/HTML 含相同研究统计表，LaTeX 仅以说明指向 JSON 排除明细。

## 5. 统计方法与公式

### 描述统计

对每组有效观测 x₁,…,xₙ：

- 均值 m = Σxᵢ/n，样本方差 s² = Σ(xᵢ−m)²/(n−1)，SD = √s²，SE = s/√n。
- 95% CI = m ± t(0.975,n−1)·SE。n=1 时不可计算；恒定组 CI 形式上退化为一个点，不是无测量不确定性的证据。
- 最小值与最大值为观测极值。中位数和四分位数采用 Type 7：将排序数组从下标 0 开始，h=(n−1)p，i=floor(h)，在 xᵢ 与 xᵢ₊₁ 之间线性插值；p=0.25、0.5、0.75。
- CI 为均值的置信区间，不是覆盖 95% 个体数据的区间。

### 独立样本 t 检验（双侧）

零假设 H₀：两个总体均值相等。默认 Welch，因为它不强制两组方差相等，对样本量和方差不平衡更稳健；不使用先检验方差齐性再择 t 检验的策略。若实验设计/专业判断支持共同总体方差，可指定 Student。

设组大小 n₁,n₂，均值 m₁,m₂，样本方差 s₁²,s₂²，均值差 Δ=m₁−m₂。

Student：
- 合并方差 sₚ²=((n₁−1)s₁²+(n₂−1)s₂²)/(n₁+n₂−2)。
- SEΔ=sₚ√(1/n₁+1/n₂)，t=Δ/SEΔ，df=n₁+n₂−2。

Welch：
- a=s₁²/n₁，b=s₂²/n₂，SEΔ=√(a+b)，t=Δ/SEΔ。
- df=(a+b)²/[a²/(n₁−1)+b²/(n₂−1)]，可能非整数。
- 两种检验的差值 CI 均为 Δ±t(0.975,df)·SEΔ。p 值按同一自由度的双侧尾概率得到。

效应量：Cohen's d=Δ/sₚ（两种检验均使用同一个合并 SD；在异方差条件下不一定存在唯一总体标准化效应量，解读须谨慎）。Hedges' g=J(ν)·d，ν=n₁+n₂−2，使用精确小样本校正 J(ν)=Γ(ν/2)/[√(ν/2)Γ((ν−1)/2)]，不使用近似 J=1−3/(4ν−1)。正负反映前组减后组方向，绝对值为以合并样本 SD 为单位的差异；不把固定阈值当作普适的科学意义标准。

### 经典单因素 ANOVA（非 Welch ANOVA）

使用所有有效组，固定效应独立样本等方差模型。k 个组、N 个观测、总体样本均值 M、组均值 mⱼ、组样本量 nⱼ：

- SS_between=Σ nⱼ(mⱼ−M)²
- SS_within=ΣⱼΣᵢ(xᵢⱼ−mⱼ)²
- SS_total=SS_between+SS_within
- df_between=k−1，df_within=N−k，df_total=N−1
- MS_between=SS_between/df_between，MS_within=SS_within/df_within
- F=MS_between/MS_within，p=P(F(df_between,df_within)≥观测 F)

效应量：
- η²=SS_between/SS_total，即样本总变异中由分组解释的比例（非因果证据）。
- partial η²=SS_between/(SS_between+SS_within)，在本单因素模型中等于 η²。
- ω²=(SS_between−df_between·MS_within)/(SS_total+MS_within)，试图减少 η² 的上偏；原始估计可为负，本工具保留未截断结果，负值不解释为真实负方差解释比例。
- ANOVA 显著只能表明至少一个均值不同，不能直接确定哪些组不同。两组等方差情况下 F=t_Student²、p 相等；Welch 的 p 不必与 ANOVA 相等。

### 纯 Python 数值计算

正规化不完全 Beta 函数 Iₓ(a,b) = Bₓ(a,b)/B(a,b)，Bₓ(a,b)=∫₀ˣ u^(a−1)(1−u)^(b−1)du。t 分布双侧尾概率 I_[ν/(ν+t²)](ν/2,1/2)，F 分布右尾概率 I_[d₂/(d₂+d₁F)](d₂/2,d₁/2)；两条关系来自密度换元。

`cnstats/statistics.py` 用修正 Lentz 连分式计算 I，使用 math.lgamma/log/log1p 与对称恒等式 Iₓ(a,b)=1−I_(1−x)(b,a) 选择数值稳定的分支（迭代阈值 3e−14，最多 10000 次）。t 临界值通过尾概率单调性扩张括区间再二分求解。没有统计库或预制分布表。

## 6. 数值验证

```bash
python -m unittest discover -s tests -v
```

参考值来自封闭式推导、手算以及独立的 Simpson 积分，不引用外部软件输出。详情见 `VALIDATION.md` 与测试代码。

## 7. 局限性与使用建议

- 用户须自行确认独立性（不允许把同一受试者重复测量直接作为独立记录）、正态性及适用时的方差齐性。未自动做 Shapiro-Wilk、Levene 等检验；小样本、离群值、重尾及缺失非随机时推断尤其不稳健。Student 和经典 ANOVA 另需共同方差；默认 Welch 只放宽等方差假设。
- 不含配对/重复测量、多因素或非参数检验、Welch ANOVA、协变量、加权、多重比较校正、事后检验、效应量 CI、因果推断。多组指定一对 t 检验后仍对所有组做全局 ANOVA；比较宜事先计划。
- 单个观测组无法可靠估计样本方差；本工具保守地要求所有 ANOVA 组至少两个观测。零残差均方时不声称有限 F/p。
- 缺失值仅整行排除，不执行异常值自动清除或缺失机制分析；group 列中与缺失标记相同的合法名称也会被排除，需重命名。
- 使用 IEEE 754 双精度浮点，极端尺度、超大自由度或极小尾概率可能损失精度、下溢为 0 或引发中文计算错误；建议在保持物理意义的尺度下预先缩放。并非任意精度的统计计算器。
- 数据会载入内存（每组排序，清洗详细记录也驻留）；不面向超大数据流。输入是逗号 CSV 而非 Excel、分号 CSV 或宽表。
- Markdown 表格样式随渲染器改变；真实三线样式见 HTML/LaTeX。TeX 编译需要额外环境，不属于 Python 依赖。本次环境缺少有效 xelatex.fmt、ctex/booktabs，因此仅验证 LaTeX 源结构，并未成功编译 PDF。
