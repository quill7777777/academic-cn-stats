import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from cnstats.io import read_csv, chart_data
from cnstats.statistics import describe
from cnstats.__main__ import analyze

ROOT=Path(__file__).resolve().parents[1]


class IOTests(unittest.TestCase):
    def test_dirty_csv(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"dirty.csv"
            p.write_text("\ufeff\n group , value ,note\n A ,1,x\nB,2,x\n\nA,NA,x\nA,no,x\n,3,x\nA,Infinity,x\nA,4\nB,3,x\n",encoding="utf-8")
            groups, quality=read_csv(p,"group","value")
            self.assertEqual(groups,{"A":[1.],"B":[2.,3.]})
            self.assertEqual(quality["counts"]["discarded"],6)
            self.assertEqual(quality["counts"]["blank_before_header"],1)
            self.assertEqual([i["line"] for i in quality["issues"]],[5,6,7,8,9,10])

    def test_bad_header(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"x.csv"
            for data, match in [("a,a\n1,2\n","重复"),("x,y\n1,2\n","缺少"),("group,value\nA,NA\n","没有有效")]:
                p.write_text(data,encoding="utf-8")
                with self.assertRaisesRegex(ValueError,match):
                    read_csv(p,"group","value")

    def test_histogram_edges_counts(self):
        groups={"A":[0,1,2,3],"B":[1,2,4]}
        charts=chart_data(groups,[dict(group=g,**describe(x)) for g,x in groups.items()],4)
        a=[r for r in charts["histogram"] if r["group"]=="A"]
        b=[r for r in charts["histogram"] if r["group"]=="B"]
        self.assertEqual([r["count"] for r in a],[1,1,1,1])
        self.assertEqual([r["count"] for r in b],[0,1,1,1])
        self.assertTrue(b[-1]["right_inclusive"])
        self.assertFalse(a[0]["right_inclusive"])
        self.assertEqual(charts["boxplot_five_number"][0]["median"],1.5)

    def test_constant_histogram(self):
        groups={"A":[-1,-1]}
        charts=chart_data(groups,[dict(group="A",**describe(groups["A"]))],10)
        self.assertEqual(len(charts["histogram"]),1)
        self.assertEqual(charts["histogram"][0]["count"],2)

    def test_three_group_compare_order(self):
        path=ROOT/"samples/three_groups.csv"
        r,_=analyze(path)
        self.assertEqual(r["t_test"]["status"],"unavailable")
        self.assertEqual(r["anova"]["f"],4)
        r,_=analyze(path,compare=["C","A"])
        self.assertAlmostEqual(r["t_test"]["t"],2**1.5)
        self.assertEqual(r["t_test"]["group1"],"C")
        with self.assertRaisesRegex(ValueError,"不存在"):
            analyze(path,compare=["A","Z"])


class CLITests(unittest.TestCase):
    def command(self,*args):
        return subprocess.run([sys.executable,"-m","cnstats",*map(str,args)],
                              cwd=ROOT,capture_output=True,text=True,encoding="utf-8")

    def test_sample_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            p=self.command("samples/two_groups.csv","--group","组别","--value","测量值","--out",td)
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertIn("保留 10 条，排除 5 条",p.stdout)
            self.assertIn("第 12 行",p.stderr)
            dst=Path(td)
            self.assertEqual({x.name for x in dst.iterdir()},{"report.json","chart_data.json","report.md","tables.tex","report.html"})
            report=json.loads((dst/"report.json").read_text())
            self.assertEqual(report["t_test"]["method"],"welch")
            self.assertAlmostEqual(report["anova"]["f"],3.6)
            self.assertEqual(report["cleaning"]["counts"]["discarded"],5)
            charts=json.loads((dst/"chart_data.json").read_text())
            self.assertEqual(sum(r["count"] for r in charts["histogram"]),10)
            tex=(dst/"tables.tex").read_text()
            self.assertIn(r"\toprule",tex)
            self.assertIn(r"\midrule",tex)
            self.assertIn(r"\bottomrule",tex)
            self.assertIn("对照组",(dst/"report.md").read_text())
            self.assertIn("border-top:2px solid",(dst/"report.html").read_text())

    def test_special_group_escape_and_singleton(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"x.csv"
            path.write_text("group,value\nA&_|,1\nB,2\nB,4\n",encoding="utf-8")
            out=Path(td)/"out"
            p=self.command(path,"--out",out)
            self.assertEqual(p.returncode,0,p.stderr)
            r=json.loads((out/"report.json").read_text())
            self.assertIsNone(r["descriptive"][0]["sd"])
            self.assertEqual(r["t_test"]["status"],"unavailable")
            self.assertIn(r"A\&\_|",(out/"tables.tex").read_text())
            self.assertIn("A&amp;&#95;&#124;",(out/"report.md").read_text())
            self.assertIn("A&amp;_|",(out/"report.html").read_text())

    def test_fatal_errors(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"bad.csv"
            path.write_text('group,value\nA,"unterminated\n',encoding="utf-8")
            p=self.command(path,"--out",Path(td)/"out")
            self.assertEqual(p.returncode,2)
            self.assertIn("CSV 引号",p.stderr)
            self.assertFalse((Path(td)/"out").exists())
            p=self.command("samples/three_groups.csv","--bins",0)
            self.assertEqual(p.returncode,2)
            self.assertIn("箱数",p.stderr)

    def test_missing_input_and_wrong_column(self):
        p=self.command("missing.csv")
        self.assertEqual(p.returncode,2)
        self.assertIn("错误",p.stderr)
        p=self.command("samples/three_groups.csv","--value","not_a_column")
        self.assertEqual(p.returncode,2)
        self.assertIn("缺少列",p.stderr)
