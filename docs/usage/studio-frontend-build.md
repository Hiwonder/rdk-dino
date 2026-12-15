# 构建 WonderDuck Studio 完整前端

完整 Studio 提供动作编辑、舵机调试、IMU 校准、模型管理和网络管理等功能，在设备的 `8090` 端口访问。

## 构建

构建需要 Node.js 和 npm。以下步骤已在 Node.js `24.22.3` 和 npm `11.19.1` 上验证。

如果尚未初始化 Studio 子模块，在 WonderDuck 仓库根目录执行以下命令。

```bash
git submodule update --init --recursive -- extensions/wonderduck_studio
```

从仓库根目录安装锁文件指定的依赖，再构建前端。`--include=dev` 确保安装构建所需的 Vite。

```bash
cd extensions/wonderduck_studio/console/web &&
  npm ci --include=dev &&
  npm run build
```

构建产物位于 `extensions/wonderduck_studio/console/web/build/`，其中包括首页 `index.html`、舵机调试页 `debug.html` 和 `assets/` 静态资源。Studio 服务直接读取该目录，服务已启动时刷新浏览器即可加载新页面。

## 验证

在浏览器访问 `http://设备IP:8090/`。启用 HTTPS 时，完整入口是 `https://设备IP:9443/`。也可以在设备上运行以下命令，预期返回 `HTTP 200`。

```bash
curl -fsS -o /dev/null -w 'HTTP %{http_code}\n' http://127.0.0.1:8090/
```

如果 `8090` 返回 `404`，检查构建输出目录中是否有 `index.html`。`8081` 提供独立操控页，页面标题也叫 WonderDuck Studio。
