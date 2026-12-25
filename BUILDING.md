# 从源码运行与构建

Windows x64 开发环境；当前本地检查使用 Python 3.13。普通用户使用 Releases 的 Windows 便携包即可。

## 安装依赖和运行

在仓库根目录打开 PowerShell：

```powershell
python -m pip install -r requirements.txt pyinstaller
python tools/fetch_runtime.py
python app/editor.py
```

`fetch_runtime.py` 下载未经修改的官方 Zulu OpenJDK 17 x64 JRE，放到 `runtime/java/`，保留完整许可及上游源码提供说明。该目录已被 Git 忽略。也可以在编辑器高级设置中选择本机 Java 17。

`build_tools/` 包含 APK 构建所需的 zipalign/apksigner 及通知文件。`test_signing/` 中的固定开发签名用于保持本项目测试包更新兼容。

## 构建 Windows EXE

```powershell
.\tools\build_editor.ps1 -PythonExe python -SkipDependencies
python tools/package_release.py --destination dist
```

生成 `dist/WMW_Fluid_Studio_0.9.3/`、Windows ZIP 和 Source ZIP。包名从 `VERSION` 读取，不受仓库目录名字影响。

仅生成源码包：

```powershell
python tools/package_release.py --source-only --destination dist
```

## 使用源码构建 APK

```powershell
.\BUILD_LOCAL.ps1 -InputApk C:/path/input.apk -Project examples/custom_fluid.json -OutputApk builds/example.apk -PythonExe python
```

这个步骤需要使用者自己提供兼容 APK。仓库和 GitHub Actions 不包含游戏输入。

## 修改原生 C

普通 APK 构建使用已经编译的 `native/*.bin`，不要求安装 C 编译器。修改 `native/ground_runtime.c` 后，需要 Zig：

```powershell
python native/build_runtime.py C:/path/to/zig.exe
```

脚本生成两套 ABI 的自有 blob 和导出偏移 JSON，拒绝遗留重定位。C、JSON 配置及 Python ABI 桥必须配套更新。

## 本地源码检查

```powershell
python tools/check_distribution.py --repository .
python -m compileall -q app tools
```

原生局部检查可使用 `native/tests/`。其中 ARM 桥执行检查还需要 Unicorn，以及使用者自己构建的 APK 和旁边的 `.build.json`；它不是 Android 游戏运行测试。
