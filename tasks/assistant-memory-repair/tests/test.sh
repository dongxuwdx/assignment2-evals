#!/bin/bash
set -uo pipefail

python /tests/test_outputs.py
status=$?
if [ $status -eq 0 ]; then
  echo 1 > /logs/verifier/reward.txt
elif [ $status -eq 1 ]; then
  echo 0 > /logs/verifier/reward.txt
else
  # The verifier itself could not run: report an error instead of a score.
  exit $status
fi
