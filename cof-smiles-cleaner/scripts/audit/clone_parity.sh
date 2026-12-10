#!/usr/bin/env bash
# Reproducibility check: run the two guards inside a fresh clone, in a folder
# tree that has never seen 工作_si_main/, run them again against this machine's
# corpus, and compare the four reports with parity_compare.py. Nothing here may
# read a machine-only file - that is the whole point.
#
#   bash 工作_si_main/clone_parity.sh [keep]
#
# The clone goes to $TEMP/cof_clone_parity/COF; pass "keep" to leave it for
# inspection. The two clone reports are copied to OUT_DIR as *_clone_test.json -
# those are the numbers a reviewer gets, and REPRODUCING.md's parity table cites
# them - and also refreshed in 数据文件/ so a stale copy cannot mislead a later
# comparison. The previous batch's clone reports stay where they were written, so
# the table can be re-measured without losing the history of what it claimed.
# Exit code 1 means a verdict-bearing number did not reproduce; differences that
# are only "a clone holds fewer working copies" are named and excused by the tool.
set -euo pipefail

REAL="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${TMPDIR:-${TEMP:-/tmp}}/cof_clone_parity"
# one folder per round, so a re-measure cannot overwrite the reports an earlier
# REPRODUCING.md table cites; OUT_DIR=... pins it when a round must be re-filed
OUT_DIR="${OUT_DIR:-data/audit_$(date +%Y%m%d)}"
KEEP="${1:-}"
STAMP="$(date +%Y%m%d_%H%M%S)"

rm -rf "$WORK"
mkdir -p "$WORK/COF"

# Step 0, and it is not decoration: parity of a folder that still holds uncommitted
# work proves nothing about a reviewer's checkout, because the machine has the file
# and the repo does not. repo_lint.py --strict fails here when the repo folder has
# never-been-added artefacts or when a written row names a cache no clone can open -
# which is exactly the five-Elsevier-cache drift that used to be noticed by eye.
cd "$REAL"
python 工作_si_main/repo_lint.py --strict --show 6 \
    --out "数据文件/_repo_lint_parity_${STAMP}.txt" | tail -12

# LFS pointers are enough: the verifier only opens .txt caches, and every cache
# it needs is committed as a plain git object.
GIT_LFS_SKIP_SMUDGE=1 git clone -q "$REAL/_repo" "$WORK/COF/_repo"
mkdir -p "$WORK/COF/数据文件" "$WORK/COF/工作_si_main"
# The DB comes from the CLONE, not from this machine: data/cof_data_smiles_dois.json
# is committed, and a reviewer's checkout is what must be enough. (It is also
# byte-identical to 数据文件/cof_data_smiles_dois.json here - sha256 ace587a93cee -
# so swapping the source changes nothing but the strength of the claim.)
cp "$WORK/COF/_repo/cof-smiles-cleaner/data/cof_data_smiles_dois.json" "$WORK/COF/数据文件/"
# the scripts are the repo's; the working folder is only a checkout of them
cp "$WORK/COF/_repo/cof-smiles-cleaner/scripts/audit/"*.py "$WORK/COF/工作_si_main/"

cd "$WORK/COF"
python 工作_si_main/naming_regression.py \
    --out 数据文件/_naming_regression_clone_test.json
VERIFY_OUT=数据文件/_evidence_verify_clone_test.json \
    python 工作_si_main/verify_evidence.py

# one stamp for the whole run: the lint report and the parity reports must name the
# same batch, or the artefacts cannot be lined up afterwards
CLONE_DIR="$WORK/COF/数据文件"
for f in _naming_regression_clone_test.json _evidence_verify_clone_test.json; do
    mkdir -p "$REAL/_repo/cof-smiles-cleaner/$OUT_DIR"
    cp "数据文件/$f" "$REAL/_repo/cof-smiles-cleaner/$OUT_DIR/$f"
    # also refresh this machine's copy: a *_clone_test.json that is two batches
    # old is worse than none, because comparing against it reports a difference
    # that the commit already fixed
    cp "数据文件/$f" "$REAL/数据文件/$f"
    echo "updated _repo/cof-smiles-cleaner/$OUT_DIR/$f"
done

# Run the same two guards against THIS machine's corpus, so the comparison has a
# live left-hand side instead of whatever the last batch left behind.
cd "$REAL"
python 工作_si_main/naming_regression.py --out "数据文件/_naming_regression_local_parity.json" >/dev/null
VERIFY_OUT="数据文件/_evidence_verify_local_parity.json" \
    python 工作_si_main/verify_evidence.py >/dev/null

# The comparison is a tool, not a read-through: parity_compare.py decides which
# differences are "a clone holds fewer working copies" and which mean a reviewer
# cannot reproduce a verdict. It exits 1 on the second kind, which is how the
# five Elsevier caches whose documents were never committed would have been
# stopped at the gate instead of spotted later in a table.
rc=0
for pair in "naming_regression" "evidence_verify"; do
    echo "--- parity: $pair"
    python 工作_si_main/parity_compare.py \
        --local "数据文件/_${pair}_local_parity.json" \
        --clone "_repo/cof-smiles-cleaner/$OUT_DIR/_${pair}_clone_test.json" \
        --out   "数据文件/_parity_${pair}_${STAMP}.txt" || rc=1
done
[ "$rc" = 0 ] || echo "PARITY FAILED - a clone cannot reproduce a verdict-bearing number"

[ "$KEEP" = keep ] || rm -rf "$WORK"
echo "clone parity done"
exit "$rc"
