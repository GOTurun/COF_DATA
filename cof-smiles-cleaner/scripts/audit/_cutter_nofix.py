"""The cutter with HEAD_BOUND disabled - the splitter as it was before the fix.

Exists only so `cut_heading_glue.py --ab` can measure the fix instead of assuming
it: `noquote_jobs.run_cutter` and `cut_heading_glue.verify` both invoke the cutter
as a subprocess, so patching the module in-process changes nothing. Same env
contract (DOI=, SRC=, ROWS=), same --out.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cut_si_jobs as C  # noqa: E402

C.HEAD_BOUND = re.compile(r'(?!x)x')

if __name__ == '__main__':
    C.main()
