"""所有参考值均可从封闭形式、定义或独立积分复算，无 SciPy 依赖。"""
import math
import unittest
from cnstats.statistics import describe, independent_t, anova, t_pvalue, f_pvalue, t_critical, regularized_beta


def reference_t_tail(t, df, steps=20000):
    """独立数值积分：t=√df tan θ 后密度 ∝ cos(θ)^(df-1)；
    Simpson 积分尾部，未使用实现中的 Beta 函数/连分式。
    适用本测试所选 df>=2 的光滑积分。
    """
    a,b=math.atan(abs(t)/math.sqrt(df)),math.pi/2
    h=(b-a)/steps
    def integrand(theta):
        return max(0.,math.cos(theta))**(df-1)
    total=integrand(a)+integrand(b)
    total+=4*math.fsum(integrand(a+i*h) for i in range(1,steps,2))
    total+=2*math.fsum(integrand(a+i*h) for i in range(2,steps,2))
    norm=2*math.exp(math.lgamma((df+1)/2)-math.lgamma(df/2))/math.sqrt(math.pi)
    return norm*total*h/3


class DescriptiveTests(unittest.TestCase):
    def test_basic_hand_values(self):
        d=describe([5,1,3,2,4])
        expected=dict(n=5,mean=3,sd=math.sqrt(2.5),se=math.sqrt(.5),
                      min=1,max=5,q1=2,median=3,q3=4)
        for k,v in expected.items():
            self.assertAlmostEqual(d[k],v,places=12)
        # df4 双侧 .05 临界值，通过 t 密度积分独立验证。
        half=d["ci95_high"]-3
        self.assertAlmostEqual(reference_t_tail(half/d["se"],4),.05,places=10)
        self.assertAlmostEqual(d["ci95_low"],3-half,places=12)

    def test_type7_two_points_ci_exact(self):
        d=describe([1,3])
        self.assertEqual((d["q1"],d["median"],d["q3"]),(1.5,2,2.5))
        self.assertAlmostEqual(d["ci95_low"],2-math.tan(.475*math.pi),places=10)
        self.assertAlmostEqual(d["ci95_high"],2+math.tan(.475*math.pi),places=10)

    def test_singleton(self):
        d=describe([8])
        self.assertEqual(d["median"],8)
        for k in ("sd","se","ci95_low","ci95_high"):
            self.assertIsNone(d[k])

    def test_constant(self):
        d=describe([5,5,5])
        self.assertEqual((d["sd"],d["se"],d["ci95_low"],d["ci95_high"]),(0,0,5,5))

    def test_empty(self):
        with self.assertRaises(ValueError):
            describe([])


class DistributionTests(unittest.TestCase):
    def test_beta_uniform(self):
        self.assertAlmostEqual(regularized_beta(.31,1,1),.31,places=13)
        self.assertAlmostEqual(regularized_beta(.3,2,3),6*.3**2-8*.3**3+3*.3**4,places=13)
        self.assertEqual(regularized_beta(0,2,3),0)
        self.assertEqual(regularized_beta(1,2,3),1)

    def test_t_cauchy_df1(self):
        for t in (0,.1,1,5,30):
            self.assertAlmostEqual(t_pvalue(t,1),1-2/math.pi*math.atan(t),places=13)

    def test_t_df2(self):
        for t in (-10,-1,0,1,10):
            self.assertAlmostEqual(t_pvalue(t,2),1-abs(t)/math.sqrt(t*t+2),places=13)

    def test_t_critical(self):
        self.assertAlmostEqual(t_critical(1),math.tan(.475*math.pi),places=10)
        # df2 p=1−t/sqrt(t²+2)，令 p=.05 得 t²=2*.95²/(1−.95²)。
        self.assertAlmostEqual(t_critical(2),math.sqrt(2*.95**2/(1-.95**2)),places=11)

    def test_f_df2_closed_form(self):
        for df2 in (1,3,10,100):
            for f in (0,.1,1,4,30):
                self.assertAlmostEqual(f_pvalue(f,2,df2),(df2/(df2+2*f))**(df2/2),places=12)

    def test_fractional_df_and_small_tail(self):
        for t,df in ((1.8973665961010275,100/17),(3.6,14.2),(12,1000)):
            expected=reference_t_tail(t,df)
            self.assertTrue(math.isclose(t_pvalue(t,df),expected,rel_tol=3e-8,abs_tol=0))

    def test_invalid_distribution_params(self):
        with self.assertRaises(ValueError): t_pvalue(1,0)
        with self.assertRaises(ValueError): f_pvalue(-1,2,3)
        with self.assertRaises(ValueError): t_critical(2,1)


class InferentialTests(unittest.TestCase):
    def test_student_and_hedges_exact(self):
        # 两组各 n=2，方差均为2、合并SD=√2、均值差=-2。
        r=independent_t([1,3],[3,5],"student")
        self.assertEqual(r["df"],2)
        self.assertAlmostEqual(r["t"],-math.sqrt(2),places=12)
        self.assertAlmostEqual(r["p"],1-1/math.sqrt(2),places=12)
        self.assertAlmostEqual(r["cohen_d"],-math.sqrt(2),places=12)
        self.assertAlmostEqual(r["hedges_g"],-math.sqrt(2/math.pi),places=12)
        self.assertAlmostEqual(r["se"],math.sqrt(2),places=12)

    def test_welch_unequal_sizes_analytic_df3(self):
        # x 方差2、n1=2；y 方差6、n2=3。a=1,b=2, df=(1+2)²/(1+2)=3。
        r=independent_t([0,2],[2-math.sqrt(6),2,2+math.sqrt(6)])
        self.assertAlmostEqual(r["df"],3,places=12)
        t=1/math.sqrt(3)
        self.assertAlmostEqual(r["t"],-t,places=12)
        expected=1-2/math.pi*(math.atan(t/math.sqrt(3))+t*math.sqrt(3)/(t*t+3))
        self.assertAlmostEqual(r["p"],expected,places=12)
        self.assertAlmostEqual(r["cohen_d"],-1/math.sqrt(14/3),places=12)

    def test_sample_welch_student_independent_integral(self):
        x,y=[1,2,3,4,5],[2,4,6,8,10]
        for method,df in [("welch",100/17),("student",8)]:
            r=independent_t(x,y,method)
            self.assertAlmostEqual(r["t"],-3/math.sqrt(2.5),places=12)
            self.assertAlmostEqual(r["df"],df,places=12)
            self.assertAlmostEqual(r["p"],reference_t_tail(r["t"],df),places=10)
            self.assertAlmostEqual(r["cohen_d"],-1.2,places=12)
            # J(8)=Γ(4)/(2 Γ(3.5))=6/(2 * 15√π/8)。
            self.assertAlmostEqual(r["hedges_g"],-1.2*8/(5*math.sqrt(math.pi)),places=12)
            self.assertAlmostEqual(reference_t_tail((r["ci95_high"]-r["difference"])/r["se"],df),.05,places=10)

    def test_anova_exact(self):
        r=anova([[1,3],[3,5],[5,7]])
        for k,v in dict(ss_between=16,ss_within=6,ss_total=22,df_between=2,df_within=3,
                        df_total=5,ms_between=8,ms_within=2,f=4,eta_squared=8/11,
                        partial_eta_squared=8/11,omega_squared=.5,p=(3/11)**1.5).items():
            self.assertAlmostEqual(r[k],v,places=12)

    def test_two_group_identity(self):
        x,y=[1,2,5],[4,6,8,9]
        t=independent_t(x,y,"student")
        a=anova([x,y])
        self.assertAlmostEqual(a["f"],t["t"]**2,places=12)
        self.assertAlmostEqual(a["p"],t["p"],places=12)

    def test_sign_and_reversal(self):
        x,y=[1,2,3],[4,5,6]
        a,b=independent_t(x,y),independent_t(y,x)
        self.assertAlmostEqual(a["cohen_d"],-b["cohen_d"])
        self.assertAlmostEqual(a["p"],b["p"])
        self.assertAlmostEqual(a["ci95_low"],-b["ci95_high"])

    def test_zero_mean_difference(self):
        a=anova([[1,3],[0,4]])
        self.assertEqual(a["f"],0)
        self.assertEqual(a["p"],1)
        self.assertEqual(a["eta_squared"],0)
        self.assertLess(a["omega_squared"],0)

    def test_unavailable(self):
        for result in (independent_t([1],[2,3]),independent_t([1,1],[2,2]),
                       anova([[1,1],[2,2]]),anova([[1,2]]),anova([[1],[2,3]])):
            self.assertEqual(result["status"],"unavailable")
            self.assertTrue(result["reason"])

    def test_one_constant_group(self):
        r=independent_t([2,2,2],[1,2,3])
        self.assertEqual(r["status"],"ok")
        self.assertAlmostEqual(r["df"],2)
        self.assertEqual(r["p"],1)
