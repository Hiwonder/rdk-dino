#!/bin/bash
# TLV320AIC3104 mixer setup. The kernel codec driver handles PLL / DAC / line
# output configuration via the devicetree overlay; this script only applies the
# default mixer levels and microphone routing on top.

# 旧板使用 Mic3R，X5 扩展板的 MIC1 接在 AIC3104 的 Mic2R。
if [[ $# -gt 1 || ( $# -eq 1 && $1 != --mic2r ) ]]; then
    printf '用法：%s [--mic2r]\n' "$0" >&2
    exit 2
fi

sleep 2

# The ALSA card may not be registered immediately after boot — retry a few
# times if amixer can't find it yet. The window is generous because on the
# Radxa the card probe is deferred until the DKMS codec module autoloads.
for i in $(seq 1 15); do
    if amixer -c aic3104 info >/dev/null 2>&1; then
        if [[ ${1:-} == --mic2r ]]; then
            # 在 ALSA 恢复后应用 X5 的采集设置，避免开机恢复旧路由或旧增益。
            set -e
            for side in Left Right; do
                amixer -q -c aic3104 cset "name=$side PGA Mixer Mic2R Switch" on
                for input in Mic2L Line1L Line1R; do
                    amixer -q -c aic3104 cset "name=$side PGA Mixer $input Switch" off
                done
            done
            amixer -q -c aic3104 cset name='PGA Capture Volume' 50,50
            amixer -q -c aic3104 cset name='PGA Capture Switch' on,on
            amixer -q -c aic3104 cset name='Line DAC Playback Volume' 83,83
            amixer -q -c aic3104 cset name='ADC HPF Cut-off' '0.0045xFs','0.0045xFs'
            echo 'AIC3104：板载 MIC1（Mic2R）已接入左右采集通道，采集增益已设为 24 (+12dB)'
            exit 0
        fi

        # Speaker path: the speaker amp hangs off the codec's line outputs
        # (LEFT_LOP/RIGHT_LOP). 'Line Playback Switch' is the LOP output-stage
        # MUTE (not a line-in bypass — this script used to set it off, which
        # silences the robot; the Pi only worked because alsa-restore happened
        # to re-apply an old saved state with it on). 'Line Playback Volume'
        # is the LOP stage gain, 0..9 dB.
        amixer -c aic3104 cset name='PCM Playback Volume'      127,127 >/dev/null
        amixer -c aic3104 cset name='Line DAC Playback Volume' 83,83 >/dev/null
        amixer -c aic3104 cset name='Line Playback Switch'     on,on   >/dev/null
        amixer -c aic3104 cset name='Line Playback Volume'     9,9     >/dev/null

        # Onboard microphone: route Mic3R → Right PGA only
        amixer -c aic3104 sset 'Right PGA Mixer Mic3R'  on  >/dev/null
        amixer -c aic3104 sset 'Left PGA Mixer Mic3R'   off >/dev/null
        amixer -c aic3104 sset 'Left PGA Mixer Mic3L'   off >/dev/null
        amixer -c aic3104 sset 'Right PGA Mixer Mic3L'  off >/dev/null
        amixer -c aic3104 sset 'Right PGA Mixer Line1R' off >/dev/null
        amixer -c aic3104 sset 'Right PGA Mixer Line1L' off >/dev/null
        amixer -c aic3104 sset 'Left PGA Mixer Line1R'  off >/dev/null
        amixer -c aic3104 sset 'Left PGA Mixer Line1L'  off >/dev/null
        amixer -c aic3104 sset 'Right PGA Mixer Line2R' off >/dev/null
        # Capture path: enable PGA capture switch and set gain (0-119)
        amixer -c aic3104 cset name='PGA Capture Switch' on,on >/dev/null
            amixer -q -c aic3104 cset name='ADC HPF Cut-off' '0.0045xFs','0.0045xFs'
        amixer -c aic3104 cset name='PGA Capture Volume' 50,50 >/dev/null

        echo "TLV320AIC3104 mixer levels set"
        exit 0
    fi
    sleep 1
done

printf 'AIC3104：等待 ALSA 声卡超时\n' >&2
exit 1
