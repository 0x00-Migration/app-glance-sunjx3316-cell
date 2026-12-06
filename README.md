# Glance for Dopame OS

将 Glance v0.8.8 的 Go 服务和面板移植到 Dopame OS，提供中文设置页管理 RSS 和书签。上游及本仓库适配代码采用 AGPL-3.0，迁移使用 OpenAI Codex。[上游版本](https://github.com/glanceapp/glance/releases/tag/v0.8.8) · [固定上游源码](https://github.com/glanceapp/glance/tree/53aec7f392ca72143870dcb45526ec7c80a68f32)

## 安装

安装包面向 **Linux x86-64 的 Dopame OS**，随包提供校验过的 Glance 程序和中文备用字体。下载完成后，可通过图形界面安装，首次打开无需联网、额外安装 Glance 或修改配置。

1. 打开仓库的构建记录，进入最新通过的运行，登录 GitHub 后在 **Artifacts** 下载 `glance-linux-x86_64`。[构建记录](https://github.com/0x00-Migration/app-glance-sunjx3316-cell/actions/workflows/check.yml)
2. 在 Dopame OS 的文件管理器解开外层 ZIP，再把 `glance-linux-x86_64.tar` 解到一个名为 `glance` 的文件夹。确认打开这一层就能看到 `package.json`，并保留包内所有文件。
3. 在文件管理器显示隐藏文件，从主目录进入 `.local/share/acde/packages/`。如果缺少子目录，使用文件管理器新建。把整个 `glance` 文件夹放进去，默认路径应为 `~/.local/share/acde/packages/glance/package.json`。下次进入 Dopame 桌面时，从应用列表打开 **Glance**。已有构建输出的情况下，可用 `.acde` 里的完整内容完成这一步。[Dopame 包目录说明](https://docs.dopame.ai/zh/guide/install/)

## 两轮复测

第一轮从刚安装的应用开始。第二轮在同一个用户下重新打开 Glance，沿用第一轮的数据。

| 步骤 | 第一轮 | 第二轮 |
| --- | --- | --- |
| 1. 打开首页 | 确认显示原版面板和默认的 **Glance 官方项目** 书签。 | 确认默认书签和第一轮新书签都在。 |
| 2. 配置订阅 | 进入 **编辑面板**，点 **使用内置示例**，再点 **保存面板**。回到 **订阅**，确认可见 **本机 RSS 验收示例**。 | 在 **订阅** 先确认第一轮的示例仍在。进入 **编辑面板**，删除这条订阅，再用 **使用内置示例** 加回并保存。回到 **订阅**，确认示例重新显示。 |
| 3. 配置书签 | 在 **编辑面板** 填写分组 `验收资料`、书签 `验收书签` 和网址 `https://example.org/guide`。点 **添加书签组** 后保存，回首页确认书签。 | 填写相同分组 `验收资料`，添加 `复测书签`，网址为 `https://example.org/retest`。保存后回首页确认同组的两条书签都在。 |
| 4. 重开检查 | 用顶部导航在 **首页** 和 **订阅** 间切换。关闭 Glance 的所有窗口，再从应用列表打开，确认新书签和内置 RSS 都保留。 | 重复切换、关闭和重开，确认两条书签和内置 RSS 都保留。 |

保存完成时会显示 **已保存。** 两轮操作中，窗口应能正常响应并切换页面。验收可全程使用内置 RSS，无需外部账号或订阅服务。

## 数据与原版差异

设置保存在 Dopame 分配给 Glance 的应用私有文件 `panel-settings.json` 中，无需访问共享文件夹。窗口打开时会比较设置版本，并在后端工作目录为空或版本较旧时恢复已保存的设置。适配层生成上游配置并在本机回环地址启动 Glance，取回原版 HTML 与部件内容后交给桌面窗口。默认使用随包主题，主题选择器及依赖原版浏览器脚本的交互功能未接入。应用提供固定的 **首页**、**订阅** 和中文编辑页，支持 RSS 与书签分组。任意 Glance YAML、额外页面和其他类型部件的配置未接入。

内置 RSS 可离线使用。外部 RSS 的地址需使用可达的公网域名和 HTTPS，且不含用户名或密码。支持在设置页删除订阅、书签和分组。多个窗口同时编辑时，先成功保存的版本会保留。后保存的窗口若遇到版本冲突，会保留草稿并显示提示。

## 自动化验证范围

GitHub Actions 在 Ubuntu x86-64 使用固定的 `acdev 1.2.3` 原生运行时。原生测试在同一个窗口中执行两轮界面操作，第二轮先检查已保存的 RSS 和书签分组，再为原分组添加一条书签。集成测试另行完整退出并重启适配层和原版 Glance 进程两次，沿用同一个数据目录，核对两轮的设置文件和渲染结果。集成测试还用空的后端数据目录验证私有副本恢复、旧版本保护，并覆盖跨来源请求、无效配置和保存版本冲突。

活动 FAQ 第 15 问推荐使用 acdev 1.2.3 稳定版。评委使用的干净 Dopame OS 上的图形安装和应用窗口关闭后重开，需按上面的步骤在评审环境核验。[活动 FAQ](https://0x00.community/zh-CN/events/star-hunter/) · [构建与测试记录](https://github.com/0x00-Migration/app-glance-sunjx3316-cell/actions/workflows/check.yml)

## 从源码构建

Linux x86-64 构建机使用 Node.js 24、Bun 1.4.5 和 acdev 1.2.3。

```sh
bun install --frozen-lockfile
node tools/stage-linux.mjs
acdev check --platform linux
acdev build
node --test tests/config.test.mjs
GLANCE_BIN="$PWD/.acde/web/vendor/glance" GLANCE_WEB_DIR="$PWD/.acde/web" bun tests/integration.mjs
acdev test tests/native.e2e.ts --timeout 210000
```

`tools/stage-linux.mjs` 从 Glance 官方发布下载二进制并校验 SHA-256，随应用保留上游许可和固定版本源码链接。缺少汉字字形的设备从安装包加载 GNU Unifont 17.0.05，字体许可随包保留。[GNU Unifont 原始发布与源码](https://unifoundry.com/pub/unifont/unifont-17.0.05/)
