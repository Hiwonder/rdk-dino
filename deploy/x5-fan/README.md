# RDK X5 Cooling Fan & Web-Audio Pause Scripts

Board-specific fan and audio wrapper scripts deployed on RDK X5 (`Wonderduck RDK X5 Module-EXP`):

- `rdkdino-fan-ctl`: Controls `FAN_CTRL` (`CON1 Pin 34` / `LSIO_GPIO0_PIN20` / `gpio399`, `1=ON`, `0=OFF`).
- `rdkdino-fan.service`: Systemd oneshot service turning the cooling fan ON at boot.
- `rdkdino-audio-fan-wrap`, `arecord`, `aplay`: Wrappers installed in `/usr/local/bin` & `/usr/local/libexec` that pause the fan (with 1.0s spindown wait) **only** for `webpadd` web recording/playback and restore it on exit.
- `rdkdino-denoise-ctl`: Manual toggle (`on` | `off` | `status`) for optional real-time `ffmpeg` RNNoise denoising (default `OFF`).
