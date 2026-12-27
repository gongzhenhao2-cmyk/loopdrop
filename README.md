# LoopDrop

[打开 X 动图下载器](https://gongzhenhao2-cmyk.github.io/loopdrop/)

粘贴公开的 X 或 Twitter 帖子链接，选择视频即可保存 MP4 或截取最长 20 秒的循环 GIF。支持带有 /photo/1 和 /video/1 的链接，也可直接输入 video.twimg.com 的 MP4 地址。

## GitHub Pages

静态版通过 FxTwitter 查询帖子编号，直接从 X 获取媒体，使用浏览器和 [gifenc](https://github.com/mattdesl/gifenc) 在设备上转换。需要网络能访问这两个服务。源文件上限为 250 MB，手机内存有限时建议选择较短的视频。请仅下载有权使用的内容。

使用 main 分支根目录发布。也可以在仓库根目录运行 python3 -m http.server 8000 --bind 127.0.0.1 测试静态版。

## Mac 版

双击「启动网站.command」，需要 Python 3，首次运行会安装 imageio-ffmpeg。在 8765 端口使用 Python 后端转换。若 en0 有内网地址，同一局域网的其他设备也能使用该服务，请仅在可信网络中启动，关闭终端即可停止。
