"""验证 X5 启动器生成的媒体档位和相机标定配置。"""

import contextlib
import io
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

try:
    import tomllib
except ImportError:
    import tomli as tomllib

import x5_camera_launch as launcher


# 仅供测试，用不同的横纵焦距和非中心主点检查各字段没有交换。
MEASURED = '''[media.intrinsics]
width = 1280
height = 720
fx = 890.5
fy = 891.5
cx = 620.5
cy = 345.5
distortion = [-0.1, 0.01, 0.0, 0.0, 0.0]
'''


class MediaConfigTest(unittest.TestCase):
    def render(self, params, *, wide_params=None, test=False, warning=None):
        """走真实的配置生成入口，只替换子进程以免占用相机和端口。"""
        with tempfile.TemporaryDirectory() as directory, patch.object(launcher.subprocess, 'Popen') as spawn:
            state = Path(directory)
            path = state / 'robot.toml'
            if params is not None:
                path.write_text(params, encoding='utf-8')
            if wide_params is not None:
                path.with_name(path.name + '.imx219-wide.toml').write_text(wide_params, encoding='utf-8')
            args = SimpleNamespace(test=test, params=path, host='127.0.0.1', port=8443, web_port=18080)
            spawn.return_value.wait.return_value = 0
            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                self.assertEqual(launcher.run_media(args, state), 0)
            if warning is not None:
                self.assertIn(warning, stderr.getvalue())
            cmd = spawn.call_args.args[0]
            return tomllib.loads(Path(cmd[cmd.index('--config') + 1]).read_text())

    def test_real_camera_accepts_all_quality_presets(self):
        """用 RK3566 的标签作为独立预期，防止某个有效档位被意外降级。"""
        for quality in ('1080p30', '720p30', '720p15', '360p30'):
            with self.subTest(quality=quality):
                config = self.render(f'[media]\nquality = "{quality}"\n')
                self.assertEqual(config['media']['quality'], quality)

    def test_real_camera_defaults_to_720p30(self):
        """没有档位的旧参数应匹配 mediad 的默认规格。"""
        for params in (None, '', '[media]\ncongestion_control = "gcc"\n'):
            with self.subTest(params=params):
                config = self.render(params)
                self.assertEqual(config['media']['quality'], '720p30')

    def test_invalid_quality_keeps_calibration(self):
        """坏档位只影响画质选择，预览仍可使用实测标定。"""
        for quality in ('"unknown"', '720', 'true', '["1080p30"]'):
            with self.subTest(quality=quality):
                config = self.render(f'[media]\nquality = {quality}\n' + MEASURED,
                                     warning='[media].quality 无效')
                self.assertEqual(config['media']['quality'], '720p30')
                self.assertEqual(config['media']['intrinsics'], tomllib.loads(MEASURED)['media']['intrinsics'])

    def test_invalid_media_settings_keep_preview(self):
        """无法读取媒体设置时，仍能用默认档位和 Alpha 标定预览。"""
        for params in ('[media]\nquality =', 'media = "720p15"'):
            with self.subTest(params=params):
                config = self.render(params, warning='媒体参数无法加载')
                self.assertEqual(config['media']['quality'], '720p30')
                self.assertNotIn('intrinsics', config['media'])

    def test_real_camera_keeps_runtime_isolated(self):
        """X5 只接收档位与实测标定，防止机器人设置改变独立媒体进程的行为。"""
        config = self.render('[media]\nquality = "720p15"\nsource = "test"\ncongestion_control = "gcc"\n'
                             + MEASURED + '[duck_detector]\nenabled = true\n')
        self.assertEqual(config['media'], {'source': 'camera', 'quality': '720p15', 'congestion_control': 'disabled',
                                          'intrinsics': tomllib.loads(MEASURED)['media']['intrinsics']})
        self.assertEqual(config['duck_detector'], {'enabled': False})

    def test_unusable_calibration_keeps_preview(self):
        """缺文件、错误画幅和无效数字均须保留预览，不能把坏参数当作运动依据。"""
        for invalid in (None, '', MEASURED.replace('720', '960'), MEASURED.replace('890.5', 'nan'),
                        MEASURED.replace('620.5', 'true'), MEASURED.replace('-0.1, 0.01', '-0.1')):
            with self.subTest(invalid=invalid):
                self.assertNotIn('intrinsics', self.render(invalid)['media'])
        config = self.render('[media]\nquality = "720p15"\n' + MEASURED.replace('890.5', 'nan'))
        self.assertEqual(config['media']['quality'], '720p15')
        self.assertNotIn('intrinsics', config['media'])

    def test_wide_calibration_is_ignored(self):
        """两种裁剪都可输出 16:9，宽视场内参不能用于中心裁剪。"""
        self.assertNotIn('intrinsics', self.render(None, wide_params=MEASURED)['media'])

    def test_pattern_ignores_camera_params(self):
        """合成画面应独立于真机画质与镜头标定。"""
        config = self.render('[media]\nquality = "1080p30"\n' + MEASURED, test=True)
        self.assertEqual(config['media']['source'], 'test')
        self.assertEqual(config['media']['quality'], '360p30')
        self.assertNotIn('intrinsics', config['media'])
