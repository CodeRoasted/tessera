#!/bin/bash
# run.sh <tree> <out> pytest-args
export PATH=/opt/tv/bin:$PATH; D=/tmp/claude-0/s/575538055764/scratchpad/j3-rule
t=$1; o=$2; shift 2; cd $D/$t; export PYTHONPATH=$PWD/src
flock ../../suite.lock timeout 580 pytest -p no:cacheprovider --tb=short -q "$@" > $D/$o 2>&1
echo exit $? >> $D/$o
