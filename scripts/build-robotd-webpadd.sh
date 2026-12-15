#!/bin/sh
set -eu

repo_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
cd "$repo_dir"

webpadd_manifest=extensions/wonderduck_studio/webpadd/Cargo.toml
if [ ! -f "$webpadd_manifest" ]; then
    printf '%s\n' '缺少 Studio 子模块，请先运行 git submodule update --init --recursive -- extensions/wonderduck_studio' >&2
    exit 1
fi

host_target=$(rustc -vV | awk '$1 == "host:" { print $2 }')
: "${host_target:?无法识别 Rust 本机目标}"
jobs=${CARGO_BUILD_JOBS:-2}
build_dir=$repo_dir/target/studio-build
release_dir=$repo_dir/target/release
mkdir -p -- "$build_dir" "$release_dir"

# 锁覆盖构建和更新，避免同时运行的脚本混用彼此的产物。
exec 9>>"$build_dir/build.lock"
flock 9

for binary in robotd webpadd; do
    destination=$release_dir/$binary
    if [ -e "$destination" ] && [ ! -f "$destination" ] && [ ! -L "$destination" ]; then
        printf '产物路径已被目录或特殊文件占用 %s\n' "$destination" >&2
        exit 1
    fi
done

# 两个清单各自使用锁文件，独立构建目录让旧二进制保留到两次构建都通过。
cargo build --locked --release --jobs "$jobs" --target "$host_target" \
    --target-dir "$build_dir" -p robotd --bin robotd
cargo build --locked --release --jobs "$jobs" --target "$host_target" \
    --target-dir "$build_dir" --manifest-path "$webpadd_manifest" --bin webpadd

stage_dir=$(mktemp -d -- "$release_dir/.studio-build.XXXXXX")
publishing=0

# 两个文件要分别重命名，因此在第二次替换前保留旧 robotd，以便失败或中断时恢复。
cleanup() {
    if [ "$publishing" -eq 1 ] && [ ! -e "$stage_dir/robotd" ] && [ -e "$stage_dir/webpadd" ]; then
        if [ -e "$stage_dir/previous-robotd" ] || [ -L "$stage_dir/previous-robotd" ]; then
            mv -fT -- "$stage_dir/previous-robotd" "$release_dir/robotd" || return 1
        else
            rm -f -- "$release_dir/robotd" || return 1
        fi
    fi
    rm -f -- "$stage_dir/robotd" "$stage_dir/webpadd" "$stage_dir/previous-robotd"
    rmdir -- "$stage_dir"
}

trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

artifact_dir=$build_dir/$host_target/release
install -m 0755 -- "$artifact_dir/robotd" "$artifact_dir/webpadd" "$stage_dir/"
if [ -e "$release_dir/robotd" ] || [ -L "$release_dir/robotd" ]; then
    cp -a -- "$release_dir/robotd" "$stage_dir/previous-robotd"
fi

# 同一文件系统内用重命名替换，避免覆盖运行中进程仍在使用的文件内容。
publishing=1
mv -fT -- "$stage_dir/robotd" "$release_dir/robotd"
mv -fT -- "$stage_dir/webpadd" "$release_dir/webpadd"
printf '已更新 %s\n' "$release_dir/robotd" "$release_dir/webpadd"
