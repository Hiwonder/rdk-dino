#!/bin/bash
# 单独构建 X5 用户前缀的 webrtcbin，可使用现有预编译的媒体运行时。
set -euo pipefail
repo=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
sdk="$HOME/.local/share/wonderduck-dev"
work=${X5_MEDIA_BUILD_DIR:-"$HOME/.cache/wonderduck-dev/x5-media"}
source "$sdk/env.sh"
mkdir -p "$work/webrtcbin"
cd "$work/webrtcbin"
exec 8>build.lock
flock 8
# 这两份 Jammy 归档对应 1.20.3-0ubuntu1.1 的 ext/webrtc 源码和 0.1.18 的 libnice 头文件。
# 使用旧版的私有 webrtc 头、SDK 的公共库和运行时的 libnice SONAME，与原 Jammy 插件一致。
fetch() {
    # 每次检查缓存的散列，避免断点下载或旧版源码进入构建。
    local file=$1 digest=$2 url=$3
    if [[ ! -f $file ]]; then
        curl --fail --location --retry 2 "$url" -o "$file.part"
        printf '%s  %s\n' "$digest" "$file.part" | sha256sum -c -
        mv -- "$file.part" "$file"
    fi
    printf '%s  %s\n' "$digest" "$file" | sha256sum -c -
}
archive=gst-plugins-bad1.0_1.20.3.orig.tar.xz
headers=libnice-dev_0.1.18-2_arm64.deb
fetch "$archive" 7a11c13b55dd1d2386dd902219e41cbfcdda8e1e0aa3e738186c95074b35da4f \
    "https://ports.ubuntu.com/pool/universe/g/gst-plugins-bad1.0/$archive"
fetch "$headers" b4411a874c6113cade8875657d7fe2eb4cc3e3c9fa630a3ef323f2d5fb610a43 \
    "https://ports.ubuntu.com/pool/universe/libn/libnice/$headers"
src=gst-plugins-bad-1.20.3
tar -xf "$archive" "$src/ext/webrtc" "$src/gst-libs/gst/webrtc" "$src/gst-libs/gst/sctp"
dpkg-deb -x "$headers" nice-dev
patch --directory="$src" -p1 --batch --forward --fuzz=0 < "$repo/mediad/x5/webrtcbin-mdns.patch"
packages=(gio-2.0 gstreamer-{webrtc,sctp,sdp,rtp,app,base}-1.0)
cc -std=gnu11 -O2 -fPIC -fvisibility=hidden -shared -Wl,-z,defs -DGST_USE_UNSTABLE_API \
    '-DPACKAGE="gst-plugins-bad"' '-DVERSION="1.20.3"' \
    '-DGST_PACKAGE_NAME="GStreamer Bad Plug-ins (WonderDuck X5 async mDNS)"' \
    '-DGST_PACKAGE_ORIGIN="https://gstreamer.freedesktop.org"' \
    -I"$src/gst-libs" -Inice-dev/usr/include/nice -I"$repo/mediad/x5" \
    $(pkg-config --cflags "${packages[@]}") "$src"/ext/webrtc/*.c \
    $(pkg-config --libs "${packages[@]}") -L"$sdk/x5-media/lib" -l:libnice.so.10 \
    -o libgstwebrtc.so.new
mv -- libgstwebrtc.so.new libgstwebrtc.so
