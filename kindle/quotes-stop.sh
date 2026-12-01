#!/bin/sh
# Kindle 每日收藏：停止，恢復成一般 Kindle
DIR=/mnt/us/kindle-quotes
[ -f "$DIR/pid" ] && kill "$(cat "$DIR/pid")" 2>/dev/null
rm -f "$DIR/pid"
lipc-set-prop com.lab126.powerd preventScreenSaver 0
eips -c
