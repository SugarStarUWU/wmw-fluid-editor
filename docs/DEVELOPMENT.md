# 开发入口

| 模块 | 作用 |
| --- | --- |
| app/editor.py | Tk 编辑器、工程读写与构建任务 |
| tools/studio_shell.py / studio_ui.py / studio_ground_ui.py | 界面、导航、图片/鸭子及地形设置 |
| tools/studio_config.py | schema2、兼容迁移、类型及规则校验 |
| tools/studio_builder.py / studio_cli.py | APK 导入、资源打包、清单/启动包名和固定开发签名 |
| tools/studio_native.py / elf_patch.py | ELF 映射、N 类扩容、描述表和跳板 |
| tools/studio_reactions.py / studio_world.py | 碰撞、事件与机关配置 |
| tools/studio_ground.py / studio_soil_textures.py | 原生地形 ABI 桥与渲染 |
| native/ground_runtime.c | 自有的地形身份、湿度、沉积和局部轮廓缓存 |
| tools/studio_media.py / studio_custom_audio.py | 图片图集、鸭子资源、音效导入与嵌入 |
| tools/package_release.py / check_distribution.py | 发布清单和源码目录检查 |

历史命名的 `patch_oil6` 等模块是当前实现的依赖，不表示 GUI 只能创建 Oil，也不表示用编号 4 替换原有 Lava。

原五类的 FluidDescription 含非平凡 C++ 成员；新增记录复用原生拷贝构造、赋值及析构，避免把拥有资源的对象简单 memcpy。碰撞表按 N×N 扩容，索引使用 N*a+b。

| 布局 | ARM64 | ARMv7 |
| --- | --- | --- |
| Fluid 步长 | 240 | 200 |
| FluidDescription 步长 | 224 | 192 |
| 粒子集指针 | +0xe0 | +0xc0 |
| 活跃标志 | +0xe8 | +0xc4 |
| 粒子步长 | 0x90 | 0x90 |
| Land 头 | 64 | 64 |
| native_rebuild_depth | +60 | +36 |

地形 Config 为 1308 字节，末尾 +1304 是输入 ELF 的 VIS_BLOCK_SHIFT_SIZE。自有 blob 不包含游戏库，要求 4096 字节移动对齐；ABI 及生命周期记录见 [0.9.1 地形修复](history/UPDATE_0.9.1_zh.md)。

分层是原生邻域中的受限局部排序，不是连续密度力。当前没有任意脚本、完整燃烧系统或所有地形身份的中途存档机制。编辑器可选项和局部执行通过都不能替代完整游戏验证。
