#!/bin/sh
# Kindle 每日收藏：開始
# 放進 Kindle 的 documents 資料夾，在書庫點它就會開始。
# 第一版：保持喚醒、每小時固定時間抓一次圖。請讓 Kindle 一直插著電。

# ====== 只要改這一行 ======
URL="https://ourage.github.io/kindle-quotes/today.png"
# ==========================

FETCH_MINUTE=20   # 每小時第 20 分鐘抓圖（GitHub 約在第 7 分鐘產圖，留一點緩衝）
DIR=/mnt/us/kindle-quotes
IMG="$DIR/today.png"
LOG="$DIR/log.txt"
PIDFILE="$DIR/pid"

mkdir -p "$DIR"

# 已經在跑就先停掉舊的
[ -f "$PIDFILE" ] && kill "$(cat "$PIDFILE")" 2>/dev/null

loop() {
  lipc-set-prop com.lab126.powerd preventScreenSaver 1
  while true; do
    lipc-set-prop com.lab126.cmd wirelessEnable 1
    # 等 Wi-Fi 連上，最多 60 秒
    i=0
    while [ $i -lt 30 ]; do
      ping -c 1 -W 2 github.io >/dev/null 2>&1 && break
      sleep 2; i=$((i+1))
    done
    # Kindle 內建的憑證庫很舊，驗證失敗時才退回不驗證
    if curl -fsSL --max-time 60 -o "$IMG.tmp" "$URL" 2>>"$LOG" || \
       curl -fsSLk --max-time 60 -o "$IMG.tmp" "$URL" 2>>"$LOG"; then
      mv "$IMG.tmp" "$IMG"
      eips -c
      eips -f -g "$IMG"
      echo "$(date) ok" >> "$LOG"
    else
      echo "$(date) 下載失敗" >> "$LOG"
    fi
    # 睡到下一個整點的第 FETCH_MINUTE 分
    M=$(date +%M | sed 's/^0//'); S=$(date +%S | sed 's/^0//')
    WAIT=$(( ( (FETCH_MINUTE - M + 60) % 60 ) * 60 - S ))
    [ $WAIT -le 60 ] && WAIT=$(( WAIT + 3600 ))
    sleep $WAIT
  done
}

loop >/dev/null 2>&1 &
echo $! > "$PIDFILE"
