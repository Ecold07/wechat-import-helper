# 微信公众号图文导入助手

把文稿和图片交给 Codex，得到一个可以双击打开的 HTML 文件。照片多时，点「复制上半篇」和「复制下半篇」，依次粘进同一篇微信草稿。每组横滑图集会完整地留在同一段。

[下载整个项目 ZIP](https://github.com/Ecold07/wechat-import-helper/archive/refs/heads/main.zip) · [查看示例稿件](examples/blue/article.json) · [查看 Codex 技能](skills/wechat-import-helper/SKILL.md)

![分两段复制、切换单栏和手机排版预览](docs/preview.png)

## 下载后，直接交给 Codex

1. 解压 ZIP。想先体验的话，用电脑 Chrome 打开 `examples/demo.html`，这一步不需要安装依赖。
2. 用 Codex 打开解压后的项目文件夹。把文稿和图片放进 `work/my-story/`，也可以在对话里提供素材并说明位置。
3. 把下面这段话发给 Codex。项目根目录的 [AGENTS.md](AGENTS.md) 会指向自带的技能，无需先全局安装。

> 用这个项目里的 wechat-import-helper 帮我制作公众号导入页。请读取 work/my-story 里的文稿和图片，保留原文与图序，按文章小节组织横滑图集，分两次粘贴。请你整理输入、准备运行环境、生成 HTML 并检查图片有没有漏。最后给我能直接打开的文件，不要上传或发布。

如果想在其他项目中调用，也可将整个 `skills/wechat-import-helper/` 文件夹放到个人 Codex 技能目录中，再用 `$wechat-import-helper` 指定它。

## 如何导入微信

- 在生成页单独复制标题和摘要。正文从第一段开始，等图片上传完毕，在同一篇草稿正文末尾另起一行，再粘贴下一段。
- 先检查手机预览，尤其是横滑图集的最后一张。如果微信过滤了横滑样式，切换成「单栏图片」重新复制。不同平台与编辑器版本可能保留不同样式。
- 如果粘贴后图片空白，可先在微信临时草稿按顺序上传本段图片，复制这些图片到助手的匹配框，再复制该段。匹配按位置进行，预览仍使用本地图片，请核对顺序。
- 保存后可以把草稿正文复制回助手，核对识别到的图片和图集数量。该检查无法验证手机上的实际手势效果。

工具在本地生成导入页，不登录公众号，也不会自动发布。页面含完整文稿与图片，请妥善保存。使用 Codex 处理素材时，请遵循自己的数据共享要求。

## 手动运行

准备 Python 3.10 或更高版本。在仓库根目录执行以下命令。Windows 用户可将第一行的 python3 换成 py，将其余命令的 .venv/bin/python 换成 .venv/Scripts/python.exe。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r skills/wechat-import-helper/scripts/requirements.txt
.venv/bin/python skills/wechat-import-helper/scripts/build.py examples/blue/article.json --parts 2 -o dist/import.html
```

用浏览器打开 `dist/import.html`。生成页可以单独移动，无需启动服务器。换成自己的稿件时，参考 [完整示例](examples/blue/article.json)。图片路径相对于 JSON 文件，正文为纯文本。

```json
{
  "title": "我的文章",
  "summary": "这是一条可选摘要。",
  "blocks": [
    {"image": "images/01.jpg"},
    "开篇段落。",
    {"heading": "第一节"},
    {"gallery": ["images/02.jpg", "images/03.jpg"], "caption": "图集说明"},
    "结尾段落。"
  ]
}
```

| 参数 | 用途 |
| --- | --- |
| `--parts 2` | 固定两段。改为 1 可一次复制，省略则自动分段 |
| `--target-mb 8` | 自动分段的估算目标，单位 MB。默认值是工具经验值 |
| `--width 1080` | 图片最大宽度，单位像素。小图不放大 |
| `--quality 82` | JPEG 导出质量，可调至 30–95 |
| `--force` | 允许覆盖已有的输出 HTML |

自动分段按编码后体积估算，先确定段数，再平衡各段大小。单个图集和紧接小标题的内容保持在一起，因此可能超出目标。超大图集可以降低导出尺寸或调整分组。支持静态 JPEG、PNG、WebP，透明区域转白底。输入原图不修改。

## 本地验证

```sh
.venv/bin/python -m unittest discover -s tests -v
```

测试覆盖分段、图集顺序、图片处理、路径限制和特殊字符。请把私有素材放在已忽略的 `work/`，把生成稿放在 `dist/`。公开示例仅使用项目自制插画。

本项目是独立的辅助工具，与微信官方无隶属关系。
