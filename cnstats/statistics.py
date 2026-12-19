"""统计核心：样本方差、双侧 t 检验、单因素固定效应 ANOVA。"""
import math
import statistics

EPS = 3e-14
TINY = 1e-300


def _betacf(a, b, x):
    """修正 Lentz 连分式；达到收敛误差后停止。"""
    qab, qap, qam = a + b, a + 1, a - 1
    c = 1.
    d = 1 - qab * x / qap
    d = 1 / (d if abs(d) >= TINY else TINY)
    h = d
    for m in range(1, 10001):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        c = 1 + aa / c
        d = 1 / (d if abs(d) >= TINY else TINY)
        if abs(c) < TINY:
            c = TINY
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        c = 1 + aa / c
        d = 1 / (d if abs(d) >= TINY else TINY)
        if abs(c) < TINY:
            c = TINY
        delta = d * c
        h *= delta
        if abs(delta - 1) < EPS:
            return h
    raise ArithmeticError("不完全 Beta 函数未收敛，请检查数据尺度与自由度。")


def regularized_beta(x, a, b):
    """I_x(a,b)，对称变换避免直接积分的端点奇异性。"""
    if not (0 <= x <= 1 and a > 0 and b > 0):
        raise ValueError("不完全 Beta 函数参数超出范围。")
    if x in (0., 1.):
        return float(x)
    log_front = (math.lgamma(a+b) - math.lgamma(a) - math.lgamma(b)
                 + a*math.log(x) + b*math.log1p(-x))
    front = math.exp(log_front)
    if x < (a+1)/(a+b+2):
        v = front*_betacf(a,b,x)/a
    else:
        v = 1-front*_betacf(b,a,1-x)/b
    return max(0., min(1., v))


def t_pvalue(t, df):
    """双侧 p = I_(df/(df+t²))(df/2, 1/2)。"""
    if df <= 0:
        raise ValueError("t 分布自由度必须为正。")
    z = abs(t) / math.sqrt(df)
    if z < 1:
        # 仅在互补项较小时使用它，避免小尾概率被 1-1 消去。
        y = z*z/(1+z*z)
        if y < 1.5/(df/2+2.5):
            return 1. - regularized_beta(y, .5, df/2)
    return regularized_beta(1/(1+z*z), df/2, .5)


def f_pvalue(f, df1, df2):
    """右尾 p = I_(df2/(df2+df1*F))(df2/2, df1/2)。"""
    if f < 0 or df1 <= 0 or df2 <= 0:
        raise ValueError("F 分布参数超出范围。")
    r = f*(df1/df2)
    if r < 1:
        y = r/(1+r)
        if y < (df1/2+1)/((df1+df2)/2+2):
            return 1-regularized_beta(y, df1/2, df2/2)
    return regularized_beta(1/(1+r), df2/2, df1/2)


def t_critical(df, confidence=.95):
    """利用双侧尾概率单调性二分求临界值。"""
    if not 0 < confidence < 1 or df <= 0:
        raise ValueError("置信水平或自由度不合法。")
    target = 1-confidence
    lo, hi = 0., 1.
    while t_pvalue(hi, df) > target:
        hi *= 2
        if not math.isfinite(hi):
            raise ArithmeticError("无法确定 t 临界值。")
    for _ in range(90):
        mid = (lo+hi)/2
        if t_pvalue(mid, df) > target:
            lo = mid
        else:
            hi = mid
        if hi-lo <= 2e-13*max(1., hi):
            break
    return (lo+hi)/2


def _quantile(sorted_values, p):
    """R/Excel inclusive Type 7: h=(n-1)p。"""
    h = (len(sorted_values)-1)*p
    i = math.floor(h)
    a = sorted_values[i]
    if i+1 == len(sorted_values):
        return a
    w = h-i
    return (1-w)*a + w*sorted_values[i+1]


def describe(data):
    if not data:
        raise ValueError("无法描述空组。")
    x = sorted(data)
    n = len(x)
    mean = statistics.mean(x)
    sd = statistics.stdev(x) if n > 1 else None
    se = sd/math.sqrt(n) if sd is not None else None
    half = t_critical(n-1)*se if se is not None else None
    return dict(n=n, mean=mean, sd=sd, se=se,
                median=_quantile(x,.5), q1=_quantile(x,.25), q3=_quantile(x,.75),
                min=x[0], max=x[-1],
                ci95_low=mean-half if half is not None else None,
                ci95_high=mean+half if half is not None else None)


def _skip(reason, **kwargs):
    return {"status": "unavailable", "reason": reason, **kwargs}


def independent_t(x, y, method="welch"):
    """差值方向 x - y；效应量使用样本量加权合并 SD。"""
    if method not in ("welch", "student"):
        raise ValueError("t 检验方法应为 welch 或 student。")
    base = dict(method=method, n1=len(x), n2=len(y))
    if min(len(x), len(y)) < 2:
        return _skip("每个比较组至少需要 2 个有效观测。", **base)
    n1,n2 = len(x),len(y)
    m1,m2 = statistics.mean(x),statistics.mean(y)
    s1,s2 = statistics.variance(x),statistics.variance(y)
    pooled_df = n1+n2-2
    pooled = math.sqrt((n1-1)/pooled_df*s1 + (n2-1)/pooled_df*s2)
    diff = m1-m2
    base.update(mean1=m1, mean2=m2, difference=diff)
    if pooled == 0:
        return _skip("两组组内方差均为零；t 检验及标准化效应量不可定义。", **base)
    if method == "student":
        df = float(pooled_df)
        se = pooled*math.sqrt(1/n1+1/n2)
    else:
        a,b = s1/n1,s2/n2
        # 比例形式避免直接平方方差造成溢出或下溢。
        total = a+b
        if total == 0:
            return _skip("均值差标准误发生数值下溢；请重新缩放数据。", **base)
        df = 1/((a/total)**2/(n1-1)+(b/total)**2/(n2-1))
        se = math.sqrt(total)
    t = diff/se
    half = t_critical(df)*se
    d = diff/pooled
    # 精确小样本校正 J(df)；不是常见近似式。
    j = math.exp(math.lgamma(pooled_df/2)-.5*math.log(pooled_df/2)
                 - math.lgamma((pooled_df-1)/2))
    return dict(base, status="ok", t=t, df=df, p=t_pvalue(t,df), se=se,
                ci95_low=diff-half, ci95_high=diff+half,
                cohen_d=d, hedges_g=j*d, pooled_sd=pooled)


def anova(groups):
    """经典独立样本、等方差单因素 ANOVA，非 Welch ANOVA。"""
    k = len(groups)
    n = sum(map(len,groups))
    if k < 2:
        return _skip("ANOVA 至少需要 2 个有效组。", k=k, n=n)
    if any(len(x)<2 for x in groups):
        return _skip("本工具要求 ANOVA 每组至少有 2 个有效观测。", k=k,n=n)
    means = [statistics.mean(x) for x in groups]
    grand = statistics.mean(v for x in groups for v in x)
    ssb = math.fsum(len(x)*(m-grand)**2 for x,m in zip(groups,means))
    ssw = math.fsum((v-m)**2 for x,m in zip(groups,means) for v in x)
    sst = ssb+ssw
    df1,df2 = k-1,n-k
    msb,msw = ssb/df1,ssw/df2
    base = dict(k=k,n=n,grand_mean=grand,ss_between=ssb,ss_within=ssw,ss_total=sst,
                df_between=df1,df_within=df2,df_total=n-1,ms_between=msb,ms_within=msw)
    if msw == 0:
        return _skip("组内均方为零；经典 ANOVA 的 F 检验不可定义。", **base,
                     eta_squared=ssb/sst if sst else None,
                     partial_eta_squared=ssb/sst if sst else None,
                     omega_squared=None)
    f = msb/msw
    eta = ssb/sst
    return dict(base,status="ok",f=f,p=f_pvalue(f,df1,df2),
                eta_squared=eta,partial_eta_squared=eta,
                omega_squared=(ssb-df1*msw)/(sst+msw))
