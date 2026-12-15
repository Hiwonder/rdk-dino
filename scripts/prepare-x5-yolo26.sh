#!/bin/sh
# 在部署阶段准备权重，避免首次打开 Studio 物体检测时依赖网络。
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
name=yolo26s_detect_bayese_640x640_nv12.bin
url="https://archive.d-robotics.cc/downloads/rdk_model_zoo/rdk_x5/Ultralytics_YOLO_OE_1.2.8/$name"
sha256=fb31906ed8968d6fc84c79d7b9951b5d83521022cb0853b78a3923f8ab29de02
mkdir -p -- "$root/models"
cd "$root/models"

if [ -e "$name" ] || [ -L "$name" ]; then
    # 现有副本校验失败时留给部署者检查。
    printf '%s  %s\n' "$sha256" "$name" | sha256sum -c -
    exit 0
fi

partial=$(mktemp ".$name.XXXXXX")
trap 'rm -f -- "$partial"' EXIT
trap 'exit 1' HUP INT TERM
curl --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 120 \
    --output "$partial" "$url"
printf '%s  %s\n' "$sha256" "$partial" | sha256sum -c -
chmod 644 "$partial"
# 同目录硬链接让读者只看到完整文件，且并发准备时保护先安装的副本。
ln -- "$partial" "$name" || { printf '%s  %s\n' "$sha256" "$name" | sha256sum -c -; }
printf '已准备 %s/models/%s\n' "$root" "$name"
