# Glance for Dopame OS

将 [Glance v0.8.8](https://github.com/glanceapp/glance/releases/tag/v0.8.8) 的原版 Go 服务与面板移植到 Dopame OS。面板保留原版模板、主题和部件，应用内提供中文配置页。上游及本仓库适配代码采用 AGPL-3.0，迁移使用 OpenAI Codex。[固定上游源码](https://github.com/glanceapp/glance/tree/53aec7f392ca72143870dcb45526ec7c80a68f32)

## 安装

在 Dopame OS 打开构建输出目录 `.acde` 即可使用。也可从 [构建记录](https://github.com/0x00-Migration/app-glance-sunjx3316-cell/actions/workflows/check.yml) 下载 `glance-linux-x86_64`，解开外层 ZIP 和内层 TAR，再在 Dopame OS 打开包含 `package.json` 的目录。安装包随附校验过的 Linux x86-64 Glance。

## 复测清单

1. 打开应用。**首页**显示 Glance 原版面板及默认书签。
2. 点顶部的 **编辑面板**，点 **使用内置示例**，再点 **保存面板**。返回面板并打开 **订阅**，应看到 **本机 RSS 验收示例**。可改用不含账号密码的公网 HTTPS RSS 地址。
3. 在编辑面板填写分组名称、书签名称和 HTTP 或 HTTPS 网址，点 **添加书签组** 后保存。回到首页，检查新分组和书签。
4. 用顶部的 **首页** 和 **订阅** 切换页面。关闭应用全部窗口、重新打开后，重复检查书签分组和 RSS 订阅；两者应保留。

编辑时可删除订阅、书签和分组。变更在点击保存后生效。同一份旧配置在两个窗口分别修改时，先成功保存的版本会保留，后保存的窗口会提示版本冲突并保留该窗口的草稿。

## 数据与原版差异

设置写入应用私有数据目录下的 `settings.json`。适配层根据设置生成供原版 Glance 读取的配置，用 Go 服务通过动态的 127.0.0.1 回环端口提供渲染。Dopame 页面只访问应用自己的私有后端。当前配置界面支持 RSS 与书签分组；内置 RSS 可断网复测，公网 RSS 取决于订阅源和网络可达性。

面板由原版 Glance 服务生成 HTML 和部件内容，适配层在服务端组装页面，原生窗口无需加载上游浏览器模块。编辑面板的不同版本会先启动并核对原版服务，再替换当前设置。当前页面采用安装包默认主题。

## 从源码构建

Linux x86-64 构建机使用 Node.js 24、Bun 1.4.5 和 acdev 0.1.3。

```sh
bun install --frozen-lockfile
node tools/stage-linux.mjs
acdev check --platform linux
acdev build
node --test tests/config.test.mjs
bun tests/integration.mjs
acdev test tests/native.e2e.ts --timeout 150000
```

`tools/stage-linux.mjs` 从 Glance 官方发布下载二进制并校验 SHA-256，随应用保留上游许可和固定版本源码链接。缺少汉字字形的设备从安装包加载 GNU Unifont 17.0.05，字体许可随包保留。集成测试隔离数据目录并完整重启 Glance，核对设置恢复以及外部来源、无效配置和旧版本保存均被拒绝。原生测试通过界面操作走一遍四项清单。[GNU Unifont 原始发布与源码](https://unifoundry.com/pub/unifont/unifont-17.0.05/)
