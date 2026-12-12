# TokenizerHub

## 双击使用

完整解压到任意目录，双击 `TokenizerHub.html`。推荐 Chrome 或 Edge。词表、计数引擎及导出资源都嵌在网页里，可单独移动这一个文件，无需安装 Python、Node.js 或启动服务。

## 命令行和 Agent

CLI 和本地服务需要 Python 3.11+。Claude 计数还需要 PATH 中有 Node.js 22.13+。先用同一个 Python 安装依赖并执行命令。安装依赖需要联网，随 ZIP 的固定版本词表可在日常计数时直接使用。

把 `<工具目录>` 替换为解压后 `SKILL.md` 所在的目录。可从任意工作目录执行。输入文件路径相对于当前工作目录，也可用绝对路径。

```text
python -m pip install -r "<工具目录>/requirements.txt"
python "<工具目录>/tokenizerhub.py" --tokenizer list
python "<工具目录>/tokenizerhub.py" --file "prompt.txt" --tokenizer all --format json --offline
python "<工具目录>/main.py" --offline
```

如使用虚拟环境，以上命令统一使用该环境的 Python。移动整个工具目录后，可继续用全局或外置环境的 Python。工具目录内创建过的虚拟环境应在新位置重建。服务网页地址为 http://127.0.0.1:8766。

CLI 保留原文的空白和 CRLF，stdout 为 JSON，日志为 stderr。退出码 0 为成功、1 为文件读取或计数失败、2 为参数错误。缺少随包 `local-resources` 的源码副本，可以运行 `python "<工具目录>/main.py" --prepare` 联网准备词表。

## 开发和验证

```text
python -m unittest discover -s "<工具目录>/tests" -t "<工具目录>" -v
python "<工具目录>/scripts/build_single_html.py"
python "<工具目录>/scripts/prepare_offline_fixtures.py"
node "<工具目录>/scripts/verify_offline.cjs"
```

浏览器验证默认通过 Playwright 查找已安装的 Chrome。自定义安装或使用其他 Chromium 浏览器时，将 `TOKENIZERHUB_BROWSER` 设置为浏览器可执行文件的绝对路径。验证结果写到工具目录的 `.cache/`。如果准备的是缺少 `local-resources` 的源码副本，验证还需要在该目录的 `.cache/playwright-core` 放置 Playwright Core。
