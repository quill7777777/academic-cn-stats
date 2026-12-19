"""一键运行全部样本（可在任意工作目录调用）。"""
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
for case, args in [
    ("two_welch",["samples/two_groups.csv","--group","组别","--value","测量值"]),
    ("two_student",["samples/two_groups.csv","--group","组别","--value","测量值","--t-method","student"]),
    ("three_groups",["samples/three_groups.csv","--compare","A","C","--bins","5"]),
]:
    subprocess.run([sys.executable,"-m","cnstats",*args,"--out",f"example_output/{case}"],cwd=ROOT,check=True)
