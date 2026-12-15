#!/bin/bash
# 在用户前缀汇集 X5 图传依赖。Ubuntu 插件使用明确清单，Rust 插件针对本机 SDK 构建。
set -euo pipefail
repo=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
sdk="$HOME/.local/share/wonderduck-dev"
work=${X5_MEDIA_BUILD_DIR:-"$HOME/.cache/wonderduck-dev/x5-media"}
prefix="$sdk/x5-media"
[[ $(uname -m) == aarch64 && $(id -u) != 0 ]]
source "$sdk/env.sh"
mkdir -p "$work/packages" "$work/deps" "$prefix"/{plugins,lib}
exec 9>"$work/prepare.lock"
flock 9
cd "$work/packages"
apt-get download gstreamer1.0-{nice,plugins-ugly,plugins-bad} libnice10 libsrtp2-1 \
    libusrsctp2 libgupnp-igd-1.0-4 libgupnp-1.2-1 libgssdp-1.2-0
for package in ./*.deb; do dpkg-deb -x "$package" "$work/deps"; done
libs="$work/deps/usr/lib/aarch64-linux-gnu"
cp -a "$libs"/lib*.so.* "$prefix/lib/"
for plugin in nice sctp srtp dtls x264 videoparsersbad; do
    install -m644 "$libs/gstreamer-1.0/libgst$plugin.so" "$prefix/plugins/"
done
for plugin in rtp rtpmanager udp tcp videoconvert videoscale videorate videotestsrc playback typefindfunctions; do
    install -m644 "/usr/lib/aarch64-linux-gnu/gstreamer-1.0/libgst$plugin.so" "$prefix/plugins/"
done
# 新版 webrtcbin 链接成功后再原子替换，下一次启动 mediad 时加载。
bash "$repo/scripts/build-x5-webrtcbin.sh"
install -m644 "$work/webrtcbin/libgstwebrtc.so" "$prefix/plugins/libgstwebrtc.so.new"
mv -fT -- "$prefix/plugins/libgstwebrtc.so.new" "$prefix/plugins/libgstwebrtc.so"
cd "$work"
version=0.14.5
crate="gst-plugin-webrtc-$version"
if [[ ! -f "$crate.crate" ]]; then
    curl --fail --location --retry 2 "https://static.crates.io/crates/gst-plugin-webrtc/$crate.crate" -o "$crate.crate.part"
    printf '%s  %s\n' 81dcf7b73db298779b5216c02b1f862a010dcec9eac51799b10fbb89e447c0c9 "$crate.crate.part" | sha256sum -c -
    mv -- "$crate.crate.part" "$crate.crate"
fi
printf '%s  %s\n' 81dcf7b73db298779b5216c02b1f862a010dcec9eac51799b10fbb89e447c0c9 "$crate.crate" | sha256sum -c -
if [[ ! -f "$crate/Cargo.lock" ]]; then tar -xf "$crate.crate"; fi
# 用校验后的原始源码打补丁，复用 Cargo 缓存也不会叠加旧版本的补丁。
patched_imp="$work/webrtcsink-imp.rs"
crate_imp="$crate/src/webrtcsink/imp.rs"
tar -xOf "$crate.crate" "$crate_imp" > "$patched_imp"
patch --batch --forward --fuzz=0 "$patched_imp" < "$repo/mediad/x5/webrtcsink-x5-bitrate.patch"
if ! cmp -s "$patched_imp" "$crate_imp"; then install -m644 "$patched_imp" "$crate_imp"; fi
# 两个构建串行并限制并行度，避免在板上与控制进程争用内存。
(cd "$crate" && CARGO_INCREMENTAL=0 cargo build --locked --lib --no-default-features --config profile.dev.debug=0 -j1)
install -m644 "$crate/target/debug/libgstrswebrtc.so" "$prefix/plugins/"
# 采集插件只提供一路 VSE 输出，板载 libspcdev 负责中心裁剪采集。
cc -std=c11 -O2 -Wall -Wextra -Werror -fPIC -shared -o "$work/libgstx5imx219.so" \
    "$repo/mediad/x5/gstx5imx219.c" $(pkg-config --cflags --libs gstreamer-base-1.0) -lspcdev
install -m644 "$work/libgstx5imx219.so" "$prefix/plugins/libgstx5imx219.so.new"
mv -fT -- "$prefix/plugins/libgstx5imx219.so.new" "$prefix/plugins/libgstx5imx219.so"
# VPU 插件同样使用板端 SDK，仅 X5 的运行时能加载它。
cc -std=c11 -O2 -Wall -Wextra -Werror -fPIC -shared -o "$work/libgstx5h264.so" \
    "$repo/mediad/x5/gstx5h264.c" $(pkg-config --cflags --libs gstreamer-video-1.0) \
    -L/usr/hobot/lib -lmultimedia
install -m644 "$work/libgstx5h264.so" "$prefix/plugins/"
# 启动器直接读取仓库的 release 产物，重新构建后下次启动即可生效。
(cd "$repo" && cargo build --locked --release -j1 -p mediad --bin mediad)
export LD_LIBRARY_PATH="$sdk/gstreamer-1.22.12/lib:$prefix/lib"
export GST_PLUGIN_SYSTEM_PATH_1_0="$sdk/gstreamer-1.22.12/lib/gstreamer-1.0"
export GST_PLUGIN_PATH_1_0="$prefix/plugins"
export GST_REGISTRY_1_0="$prefix/registry.bin"
for element in x5imx219src x5h264enc webrtcsink webrtcbin nicesrc dtlssrtpenc sctpenc x264enc h264parse rtph264pay videotestsrc; do
    gst-inspect-1.0 --exists "$element" || { echo "缺少 $element" >&2; exit 1; }
done
timeout 10 gst-launch-1.0 -q videotestsrc num-buffers=5 ! \
    'video/x-raw,format=NV12,width=640,height=360,framerate=30/1' ! x5h264enc ! h264parse ! \
    'video/x-h264,stream-format=avc,profile=constrained-baseline' ! fakesink
gst-launch-1.0 -q videotestsrc num-buffers=5 ! videoconvert ! x264enc tune=zerolatency ! h264parse ! fakesink
