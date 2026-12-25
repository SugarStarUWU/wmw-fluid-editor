# 工程与关卡

- 默认保留输入 APK 的关卡；不替换第一关时，XML/PNG 两项均留空。
- 替换第一关时配套选择 XML 和 PNG。保存工程会复制显式选择的关卡文件，工程中使用相对路径。
- 图片和导入音效嵌入工程 JSON。用户工程和素材不应提交到本仓库。
- PNG 映射色与液体显示色不同；各材质区域使用准确色值。

关卡 XML 根节点为 `Objects`。对象属性使用真实的 Property 结构：

```xml
<Properties>
  <Property name="Filename" value="/Objects/touch_spout_generic.hs"/>
  <Property name="Type" value="spout"/>
  <Property name="SpoutType" value="TouchSpout"/>
  <Property name="FluidType" value="DemoFluid"/>
</Properties>
```

转换器使用 `FluidType0`、`FluidType1` 等和 `StartingFluidType`；喷口通过 `ConnectedConverter` 指向转换器对象名。其它机关应参考输入 APK 自带对象的实际属性。

浴室目标需要真实排水口和连接，例如 `SpoutType=DrainSpout`、`Goal=1`、`GoalPreset=Swampy`、`ConnectedSpout0=SWAMPY_SPOUT`。只放 Room 不够。

自定义鸭子的 `duck_placements` 会在构建时应用；移动对应鸭子时同步修改工程坐标，避免覆盖 XML 中的位置。原生兼容占位属性不等于自定义鸭子的真实接受列表。

目前没有任意 HS/sprite/texture 文件导入面板；可以引用 APK 里已有的对象资源，图片和声音使用工坊提供的导入功能。
