# 发布到 GitHub

建议仓库名：`wmw-fluid-studio`。

## 仓库 Code 页面

上传仓库目录里的内容，让 README.md、app/、tools/、native/、docs/、.github/ 等位于仓库根目录。不是把仓库 ZIP 本身当成唯一源码文件上传。

文件较多时，可使用 GitHub Desktop：先克隆自己创建的仓库，把这里的内容复制到克隆目录，检查变更、提交并 Push。也可以使用网页的 Add file → Upload files 上传文件夹内容。

.gitignore 会排除运行环境、APK、个人工程、导入素材、编辑器状态和本地构建输出。固定开发测试签名是明确保留的例外，见 test_signing/README.md。

## Releases 页面

创建 Release：

- Tag：`v0.9.3`
- 标题：`v0.9.3 · 原版泥土与石头反应`
- 正文：复制根目录 RELEASE_NOTES_v0.9.3.md。
- 附件：上传 Windows ZIP 和 Source ZIP。

普通用户下载 Windows ZIP；Source ZIP 和 GitHub 自动生成的 Source code 都是开发者源码。Windows ZIP 约 81 MB，放 Releases，不提交到代码历史。

仓库不需要用户的游戏 APK、个人工程、关卡、存档或旧版本素材归档。

## 许可证

当前没有替作者选择自有代码许可证。若希望按标准开源许可证授权，可由作者在仓库添加 LICENSE；已有第三方许可必须保留。未指定许可证本身不阻止整理或上传仓库。
