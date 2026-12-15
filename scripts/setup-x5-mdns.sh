#!/bin/sh
# X5 在线装板步骤。两个服务各自保存一层策略，Wi-Fi 配置可以继续继承默认值。
set -eu

if [ "$(id -u)" != 0 ]; then
    echo '请使用 sudo 运行 X5 mDNS 安装脚本。' >&2
    exit 1
fi
for service in NetworkManager systemd-resolved; do
    if ! systemctl is-active --quiet "$service"; then
        echo "X5 在线安装需要 $service 正在运行。" >&2
        exit 1
    fi
done

deploy=$(CDPATH= cd -- "$(dirname -- "$0")/../deploy" && pwd)
for file in systemd/resolved.conf.d/90-wonderduck-mdns.conf NetworkManager/conf.d/90-wonderduck-mdns.conf; do
    install -D -C --backup=numbered -o root -g root -m 0644 "$deploy/$file" "/etc/$file"
done

# Jammy 的 resolved 通过重启读取配置，NetworkManager 支持在线重载。
systemctl restart systemd-resolved
systemctl reload NetworkManager

# 已激活的 Wi-Fi 可能保留上一次激活时的策略。按 UUID 检查配置，保留用户显式设置。
active_connections=$(LC_ALL=C nmcli -t -e no -f UUID,TYPE,DEVICE connection show --active)
while IFS=: read -r uuid type device; do
    [ "$type" = 802-11-wireless ] && [ -n "$device" ] || continue
    policy=$(LC_ALL=C nmcli -g connection.mdns connection show uuid "$uuid")
    case "$policy" in
        -1|1) resolvectl mdns "$device" resolve ;;
    esac
done <<EOF
$active_connections
EOF
resolvectl mdns
