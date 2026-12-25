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

地形 Config 为 1356 字节。原有字段不移动，+1304 是输入 ELF 的 VIS_BLOCK_SHIFT_SIZE，+1308 追加 12×4 字节的原版 Rock 规则；原版 Dirt 仍在原 rules 表第 0 列。

材质 1 为 Dirt，2/3/4 共用原版 Rock 规则；有效自定义 tag 优先使用自身规则。表面反应门在 ARM64 VA 0x402094、ARMv7 VA 0x491b30，位于原生边线距离判定之后，Mud 支撑门继续保留。选中的 MaterialInfo 可能属于空格；根据该边线的最近投影和朝实体的法线，采样 1/4、3/4 网格距离，遇到第一个非空材质后停止，不跨越绿藻／炭去找石头。ARM64 保存 x0–x18、LR、q0–q7、q16–q31；低半 v8–v15 由 C ABI 保存。ARMv7 保存 r0–r12、LR、d0–d7；d8–d15 由 C ABI 保存。

自有 blob 不包含游戏库，要求 4096 字节移动对齐；ABI 及生命周期记录见 [0.9.1 地形修复](history/UPDATE_0.9.1_zh.md)。

分层是原生邻域中的受限局部排序，不是连续密度力。当前没有任意脚本、完整燃烧系统或所有地形身份的中途存档机制。编辑器可选项和局部执行通过都不能替代完整游戏验证。
