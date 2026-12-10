# -*- coding: utf-8 -*-
"""Run the body-audit matcher from the project root.

The implementation lives in 工作_si_main/audit_body_candidates.py; this wrapper
only fixes the working directory and forwards arguments, so the skill and the
live pipeline cannot drift apart.
"""
import os
import runpy
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    '..', '..', '..', '..'))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
sys.argv[0] = os.path.join(ROOT, '工作_si_main', 'audit_body_candidates.py')
runpy.run_path(sys.argv[0], run_name='__main__')
