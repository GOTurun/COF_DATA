# -*- coding: utf-8 -*-
"""Dry-run or apply 数据文件/_audit_body_apply.json to the COF database.

Implementation: 工作_si_main/apply_body_audit.py (verbatim quote check, name
check, coverage ≥ 0.8, timestamped backup before any write).
"""
import os
import runpy
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    '..', '..', '..', '..'))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
sys.argv[0] = os.path.join(ROOT, '工作_si_main', 'apply_body_audit.py')
runpy.run_path(sys.argv[0], run_name='__main__')
