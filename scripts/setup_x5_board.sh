#!/bin/sh
# 在使用同款 IMX219 镜头的 X5 上安装本机验证过的 1080p ISP 标定。
set -eu

deploy=$(CDPATH= cd -- "$(dirname -- "$0")/../deploy" && pwd)
iq=imx219-1080p-local.json
profile=/etc/robot/camera/$iq
target=/usr/hobot/lib/sensor/imx219_1920x1080_tuning.json
unit=usr-hobot-lib-sensor-imx219_1920x1080_tuning.json.mount
unit_file=/etc/systemd/system/$unit
vendor_sha=4523d2121340335664b83cbfcb5ba3b808d2b5355681bfd588f89f08cbaccd8d

# 单元处于 active 时仍可能挂着旧 inode，同时核对模板、挂载来源与只读状态。
installed() {
    cmp -s "$deploy/camera/$iq" "$profile" &&
        cmp -s "$deploy/systemd/$unit" "$unit_file" &&
        [ "$target" -ef "$profile" ] &&
        findmnt -rn -M "$target" -O ro >/dev/null &&
        systemctl is-active --quiet "$unit" && systemctl is-enabled --quiet "$unit"
}

case "$#:${1:-}" in
    0:|1:--check) ;;
    *) echo "用法：$0 [--check]" >&2; exit 2 ;;
esac
if installed; then
    echo 'IMX219 1080p 标定与项目一致，只读挂载已生效并启用开机加载。'
    exit 0
fi
if [ "${1:-}" = --check ]; then
    echo '安装文件、只读挂载或开机状态与项目配置不一致。' >&2
    exit 1
fi
if [ "$(id -u)" != 0 ]; then
    echo '请在 X5 上使用 sudo 运行安装，或用 --check 查看当前状态。' >&2
    exit 1
fi

# 完整 IQ 绑定于该版 BSP。已有挂载必须属于本机标定，首次安装则核对厂商原件。
if mountpoint -q "$target"; then
    [ "$target" -ef "$profile" ] || { echo "已有其他挂载占用 $target" >&2; exit 1; }
else
    printf '%s  %s\n' "$vendor_sha" "$target" | sha256sum --check --status || {
        echo "厂商 1080p IQ 文件缺失或版本不匹配：$target" >&2; exit 1;
    }
fi
# 两个目的文件先一起检查，避免只安装一半才发现板上已有专属配置。
for dest in "$profile" "$unit_file"; do
    case "$dest" in
        "$profile") src=$deploy/camera/$iq ;;
        *) src=$deploy/systemd/$unit ;;
    esac
    if [ -e "$dest" ] || [ -L "$dest" ]; then
        cmp -s "$src" "$dest" || { echo "请先核对板上已有的不同配置：$dest" >&2; exit 1; }
    fi
done
[ -f "$profile" ] || install -D -o root -g root -m 0644 "$deploy/camera/$iq" "$profile"
[ -f "$unit_file" ] || install -D -o root -g root -m 0644 "$deploy/systemd/$unit" "$unit_file"
systemctl daemon-reload
systemctl enable --now "$unit"
installed || { echo '请检查 ISP 挂载来源、只读属性和 systemd 状态。' >&2; exit 1; }
echo 'IMX219 1080p 标定已安装。下次打开相机时 ISP 会读取新标定。'
