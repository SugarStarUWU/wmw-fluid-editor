# 0.9.1 / APK v147：自定义石头腐蚀卡顿修复

fish 消除 Stone1 时，旧实现每成功修改一格就同步调用一次 `_calculateCollisionGrid`，随后原生脏分区流程还会再算一次；`soil_redraw` 同时令所有自定义地形的整块轮廓缓存失效。连续液体接触会重复做大量工作。

本次修改：

- 接触地形后只调用原生 `_flagCellForRedraw`。沿用 Lava 腐蚀泥土的“修改格子 → 标脏分区 → postUpdate 统一更新”流程，不在粒子碰撞遍历中反复重算地形。
- 自定义地形轮廓缓存按 32×32 格分区。修改前记录旧地形身份，只使附近相关材质的分区失效；三格 halo 覆盖密度采样、原生泥土接缝及分区交界。最后一格被删除也会更新。
- 地形依然采用原有四倍采样平滑轮廓和整关大图 UV。分区用于缓存，不会把图片改为一格一张。原有重复贴图模式也保留。
- 原生材质多边形生成时，临时隐藏/恢复自定义地形改为只处理当前分区及十二格 halo。返回原生代码前恢复物理材质，不再为每个脏分区遍历两次整关。
- 转换到已经相同的地形时不重复装饰和刷新。石头不可挖及原生碰撞平滑作用域保护仍然保留。

## 原生调用依据

以下均是 ELF 虚拟地址，经段映射读取，不假定 VA 等于文件偏移。输入是本工程既有修改样本。

| 函数/数据 | ARM64 | ARMv7 |
| --- | --- | --- |
| World::_resolveParticleCollisions | 0x40100c | 0x4906a8 |
| World::_flagCellForRedraw | 0x4166a0 | 0x4a851c |
| World::postUpdate | 0x40397c | 0x49341c |
| World::createPolygonsForGrid() | 0x403e14 | 0x493940 |
| World::calculateCollisionForGrid | 0x41a190 | 0x4ac32c |
| World::_calculateCollisionGrid | 0x416c7c | 0x4a8a88 |
| VIS_BLOCK_SHIFT_SIZE | 0x5bdc3c | 0x779f9c |

ARM64 0x402240 检查 Lava=4；0x402320–0x402338 清除 MaterialInfo 的物质/碰撞字节并调用 `_flagCellForRedraw`，该段没有逐格调用 `_calculateCollisionGrid`。`postUpdate` 尾部调用 `createPolygonsForGrid()`，后者按脏分区调用 `calculateCollisionForGrid`、碰撞轮廓和材质多边形生成函数。自定义腐蚀复用这一更新调度；腐蚀规则及粒子消耗仍由工程配置控制，未把 fish 的身份替换成 Lava。

## 内存与 ABI

- 每个 Fluids 的 Land 头仍占 64 字节，既有字段偏移不变。`native_rebuild_depth` 仍位于 ARM64 +60、ARMv7 +36。
- 原 `meshes` 指针现在拥有 SoilCache：8 字节头（列数、行数）加分区数组。每个分区包含 16 个 SoilMesh 和 dirty 掩码，ARM64 步长 264、ARMv7 步长 196 字节。顶点缓冲仍分开存放位置、UV、颜色。
- `calloc/free` 经现有 API 表调用；网格替换与 Fluids 析构释放全部分区缓冲、缓存头和 tags；接触流程不增加跨帧粒子指针。
- Config 从 1304 扩展到 1308 字节，末尾 +1304 为原 ELF 中读取的 VIS_BLOCK_SHIFT_SIZE（此样本为 5）。旧字段位置不变。源码、两个 ABI blob 和 Python 注入配置必须配套更新。
- 新入口 `soil_mesh_region(World*, int material, GridCell block, Config*)`：material 为 0 时恢复；AAPCS64 的 Cell 打包在 x2，Config 在 x3；AAPCS32 的 Cell 在 r2/r3，Config 在栈上。桥同时保留原生方法的 Cell.y / material 栈参数。
- 原有 `soil_mesh_begin/end` 保留用于开发检查，实际 APK 桥使用局部分区入口。所有运行时 blob 无导入、无重定位，ARM64 按 4096 字节对齐移动。

## 构建与局部检查

在源码目录安装 requirements.txt 中的依赖后：

```powershell
python native/build_runtime.py C:/path/to/zig.exe
.\tools\build_editor.ps1 -PythonExe python -SkipDependencies
python tools/package_release.py --destination C:/path/to/release
```

在编辑器导入原有 APK，再一键生成即可应用此修复；无需重新导入关卡或改写流体反应。APK v147 是用 v146 导入、保留工程配置后构建的版本，固定包名 `com.Mystery.oil`、测试签名不变，可直接更新测试版。

仅针对本次变化做必要局部检查：

```powershell
# Windows x64 本地 C 检查，原生引擎 API 使用桩函数
zig cc -O2 -fno-builtin native/tests/check_corrosion.c -o check_corrosion.exe
.\check_corrosion.exe
# 开发环境另需 pyelftools、Unicorn；执行 APK 中两套真实桥和运行时
python native/tests/check_corrosion_abi.py C:/path/to/SixFish_Puzzle_v147.apk
```

100 个成功腐蚀接触的局部执行中，立即碰撞重建为 0 次（旧版代码每次接触一次，共 100 次；旧版数量为源码计数）。一次局部修改只更换 24 个测试分区/材质缓存中的 1 个；另外 23 个缓存保留。检查了四分区交界的 halo、整关 UV、内部无伪边框、最后一格消除、内存释放、不可挖 Rock 及平滑清格作用域。

两套 ARM 桥局部执行检查了原生参数、ARMv7 栈参数、局部隐藏及恢复、碰撞重建作用域。原生碰撞扫描和渲染服务使用桩函数；这些结果不代表 Android 游戏运行或 FPS 测量。没有运行手机或 MuMu 游戏。v146/v147 的第一关 XML/PNG 逐字节比较一致，流体、地形、目标和反应配置一致。

记录：`evidence/corrosion_091_host.json`、`corrosion_091_abi.json`、`corrosion_native_addresses.json`、`portable_091.json`。每个实际 APK 的完整注入地址见旁边 `.build.json`。未做 SHA256 验证。
