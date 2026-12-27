# Folio 页间

**在电脑上整理 EPUB，在 Kindle 上阅读，把划线带回当天的 Markdown 日记。**

页间是一个自托管的私人阅读工具。用 Windows 电脑运行本地服务，电脑和手机共用一个网页，Kindle 上的 KOReader 插件负责收书和回传划线。每个人从空书架开始。日常检查和同步都在本地完成，无需注册页间账号或配置 AI 密钥。

| 入口 | 能做什么 |
| --- | --- |
| 书房 | 查看最近阅读、待传书籍和今日划线数 |
| 书架 | 查看 Kindle 最近一次 USB 快照，在收件箱确认同名版本 |
| 寻书 | 查询可选的公开书目，导入多个 EPUB，对比目录、抽样正文与排版 |
| 摘录 | 接收新划线，口述感想，写入按天命名的 Markdown 文件 |
| 设备 | 预览和收藏中英文排版，设置 Kindle 的 USB 行为，配对手机、查看回执、停止服务 |

## Windows 一键安装

**[下载 Windows 10 / 11 x64 安装包](https://github.com/Dongmei6661/folio-kindle/releases/latest)**　展开 Assets，选择文件名以 `Windows-x64-Setup.exe` 结尾的安装程序。安装包内置运行环境，无需另外安装 Python、Git 或其他依赖。安装程序尚未进行代码签名，请从本仓库下载，并核对 Release 中的 SHA-256。

1. 双击安装包，点击「安装」。程序仅为当前用户安装，在桌面和开始菜单创建快捷方式。安装完成后启动「Folio 页间」，默认浏览器会打开本机界面。
2. 在网页「设备 → 页间设置」或开始菜单「页间设置」中，可以选择自己的 Obsidian 日记目录，或点击「更新中英文书目」。只用本地 EPUB 可以跳过下载。
3. 如需无线传书，勾选「启用家庭网络」，确认电脑家庭网卡的 IPv4 地址，保存后把弹出文件夹中的 `bookdrop.koplugin` 整个复制到 Kindle 的 `koreader/plugins/`。重启 KOReader。详细条件见下方「连接 Kindle 和手机」。
4. 更改设置后，在网页「设备」中关闭电脑端服务，再双击桌面图标。浏览器关掉后，服务仍会继续运行。电脑不会自动开机启动页间。

升级前先停止服务，运行新版安装包即可。卸载请使用 Windows 的「已安装的应用」，个人数据目录和外部日记会保留。此前已运行源码版的用户请先关闭旧服务，避免端口冲突。以下命令只供源码安装和开发使用。

## 阅读排版与 USB

在**电脑端的「设备 → 阅读排版与 USB」**打开编辑器。没有连接 Kindle 时也能调节、预览和收藏。内置「页间 · 宋体微松 / Bookerly 舒展」包含两套设置。

| 正文 | 字体 | 字号 | 目标行高 | 段后距 | 缩进 | 字距 | 墨色 γ | 对齐 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 中文 | 霞鹜新致宋＋ | 24 | 1.75 | 0.65 em | 2 em | 0.02 em | 1.70 | 两端 |
| 英文 | Bookerly | 23 | 1.62 | 0.65 em | 1.2 em | 0.01 em | 1.25 | 左侧 |

1. 切换「中文 / English」，选择字体、调节滑块或墨色。还可以调整分隔线留白和英文词距。点击「恢复中文默认」或「恢复英文默认」只重置当前语言。
2. 给组合命名，点「☆ 收藏模板」。同名覆盖需要确认。模板保存在这台电脑上，USB 开关单独设置。预览会尝试使用电脑或已连接设备上的字体，找不到时提示使用替代字体。请自行将有权使用的字体放入 Kindle 的 `koreader/fonts/`，发行包不含第三方阅读字体。
3. 先退出 KOReader，用数据线连接一台 Kindle。等 Windows 出现可移动盘符后点「重新检测」。需要已安装并运行过 KOReader 的 Kindle，暂不支持 MTP。仅在本机授权页面可以读写设备补丁。
4. 选择模板和 USB 选项，点「应用到 Kindle」，核对两种语言及开关后确认。等页面提示写入完成，再从 Windows 安全弹出、拔线并启动 KOReader。安装或升级页间本身不会改动 Kindle。
5. 如需撤销，用同一台电脑重新连接，点击「恢复上次备份」。页间会先核对当前设备和补丁内容。恢复针对上次写入前的补丁文件，单本书已保存的阅读参数不会回滚。

**显示效果**　补丁针对 KOReader 2026.07.1 的可重排正文，按书籍的语言信息选择样式。中文和英文使用 146% 和 135% 的 CSS 行高，配合 KOReader 120% 的行距倍率。新的参数在下次打开对应书籍时应用，字体未安装时保留可用字体。请开启 KOReader 的样式微调。书内样式、语言标记、墨水屏和浏览器都会影响实际效果。扫描版 PDF 和图片无法这样重排。

**实验性 USB 开关**　仅在识别为 Kindle Paperwhite 5 时可启用。新设备默认关闭。开启「插线自动连接」后，KOReader 识别到电脑会保存进度并退出，交由 Kindle 系统连接。无法判定时可选「传文件」或「只充电」。开启自动连接后还可勾选「拔线自动续读」，需要已能用 KPM 启动 KOReader。正常传文件、安全弹出并拔线后，补丁等待存储重新挂载，尝试重开原书并沿用 KOReader 保存的位置。若未自动打开，请手动启动 KOReader。不同固件和启动方式可能影响结果。

页间只管理 `koreader/patches/` 下的 `2-reading-type.lua`、`2-folio-usb.lua`、`1-folio-resume.lua` 和 `9-folio-resume.lua`。关闭开关并应用会移除对应的页间 USB 补丁。写入前在电脑备份，写入后回读校验。请勿在写入过程中拔线。

## 从源码运行

准备 Windows 10/11、Python 3.12 和 Git。只想先体验选版和日记功能，可以先不连接 Kindle。用 PowerShell 执行以下命令。也可以用 GitHub 的 **Code → Download ZIP**，解压后在项目目录从第三行开始。

```powershell
git clone https://github.com/Dongmei6661/folio-kindle.git
cd folio-kindle
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe desk.py
```

浏览器会自动打开并完成本机授权。保持终端运行，关闭网页后服务仍可收书。用「设备 → 关闭电脑端服务」或在终端按 Ctrl+C 停止。下次只需运行最后一行。若提示未授权，用同一条命令重新打开。

**先试一本**　打开「书架 → 收件箱 → 打开文件夹」，放入一个自己有权使用的 EPUB。等待两轮扫描。书籍会出现在收件箱里，设备连接前会留在待传队列。也可以从「书架 → 导入 EPUB」手动检查和试读。

### 收件箱怎样决定是否传书

- 只处理 Inbox 第一层已经写完的 EPUB，单个文件最多 36 MiB。保留原文件。
- 新书至少 90 分、作者与标题齐全、目录可跳转、有可抽样的正文、语言符合中英文预设且没有明显风险时自动排队。
- 同名不同版本或有质量疑点的文件留在「待确认」。完全相同的文件只处理一次。结构损坏、固定版式和检测到受保护的文件会被拒绝。
- 评分衡量文件结构，无法证明内容完整、译文准确或来源可信。只打开可信文件。检查通过的文件会在本地缓存，取消排队不会删除缓存。

### 可选书目

```powershell
.\.venv\Scripts\python.exe catalog.py
```

重启页间后，「寻书 → 可传 EPUB」可以本地检索 [Project Gutenberg 目录](https://www.gutenberg.org/ebooks/offline_catalogs.html)的中英文条目。建索引只下载公开元数据。检查远程候选、试读或发送时才会请求对应的 EPUB，部分条目可能没有可用文件。请遵守所在地版权规则和来源的使用条款。

「在线书目」会将搜索词提交给 [Open Library](https://openlibrary.org/)，其他外站链接由你自己打开。已有的合法下载可以直接保存到 Inbox。只用本地导入时可以跳过联网检索。

## 连接 Kindle 和手机

需要一台已能运行 [KOReader](https://github.com/koreader/koreader) 的 Kindle。插件使用 Kindle 的 `/mnt/us` 目录布局。原厂阅读器无法直接运行此插件。

1. 停止页间。在家庭 Wi-Fi 下运行 `ipconfig`，找到电脑当前网卡的 IPv4 地址。建议在家用路由器中为这台电脑保留地址。
2. 在项目目录执行以下命令，按提示输入**电脑**的家庭 IPv4 地址。

```powershell
$homeIP = Read-Host 'PC IPv4'
.\.venv\Scripts\python.exe config.py --host $homeIP
```

3. 退出 KOReader，使用 USB 连接 Kindle。备份已有插件。在 Kindle 存储根目录创建 `Books` 文件夹。把命令输出的 **device 目录下的整个 bookdrop.koplugin** 复制到 Kindle 的 `koreader/plugins/` 下。确认能看到 `koreader/plugins/bookdrop.koplugin/pair.lua`。仓库里的同名源码目录缺少这个本机生成的配对文件。
4. 安全弹出设备。重新运行 `.\.venv\Scripts\python.exe desk.py`，让电脑和 Kindle 连接同一个可信家庭网络。打开 KOReader 菜单中的「页间 · 收书与同步划线」。收到回执后网页会显示「已送达」，书在 Kindle 的 `Books` 目录。KOReader 也会在运行期间约每 75 秒尝试一次，每次收一本。
5. 手机在同一 Wi-Fi 下扫描电脑右上角「手机扫码」生成的二维码。二维码三分钟内有效且限用一次。浏览器配对最长保留 180 天，在「设备」可以撤销。电脑本机可通过支持的浏览器安装 PWA。手机使用家庭 HTTP 地址时可收藏，离线只提供界面缓存，业务操作依赖电脑。

**网络边界**　默认只监听本机回环地址。家庭模式额外绑定指定的私有 IPv4，使用 TCP 18746。若 Windows 防火墙拦截，只应对专用网络、所选地址和家庭子网开放该端口。不要关闭防火墙、配置公网转发或公开配对码。HTTP 没有传输加密，签名不能隐藏书籍和笔记。离开可信网络前停止服务，或运行以下命令再重启以关闭局域网入口。

```powershell
.\.venv\Scripts\python.exe config.py --local
```

地址变化时重新执行 `config.py --host` 并更新插件。关闭监听会保留原配对信息。不要将同一份配对插件分发给其他人。

## 连接 Obsidian

默认写入个人数据目录里的 `daily/YYYY-MM-DD.md`。要接入自己的 Obsidian 库，先备份笔记，选择库中**已有的日记文件夹**，并把日记文件名格式设为 `YYYY-MM-DD`。停止页间，执行以下命令再启动。

```powershell
$daily = Read-Host 'Daily folder'
.\.venv\Scripts\python.exe config.py --daily $daily
```

- 新划线和新增批注按原划线日期追加，重复回传去重。离线记录先保留在 Kindle，联网、唤醒或新增划线时尝试补传。历史划线不会全量回填，删除或修改原文不会追溯改写日记。
- 在「摘录」用手机键盘的语音输入记录感想，提交后写入电脑当天的日记。电脑上的 Obsidian 可以关闭。手机 Obsidian 仍需自行同步同一笔记库。
- 晚间复盘只生成可复制的提示词，其中含本地日记路径。页间不会自动调用 AI。分享前请检查路径与引用的笔记内容。

## 换电脑、更新与隐私

代码和私人数据分开存放。运行 `.\.venv\Scripts\python.exe config.py` 可以查看路径。默认位置为 `%USERPROFILE%\.folio-kindle`，可在首次启动前设置环境变量 `FOLIO_HOME` 指向仓库外的专用目录。

| 个人数据目录中的内容 | 用途 |
| --- | --- |
| `Inbox/`、`library/` | 原始来书和检查过的 EPUB 缓存 |
| `daily/`、`daily-path.txt` | 默认日记或指向外部日记目录的设置 |
| `device/`、`pair.json`、`trusted-browsers.json`、`desk.url` | 设备密钥与本机授权信息，请保密 |
| `reading-favorites.json`、`reading-backups/` | 本机模板和历次补丁备份，可能含自定义内容，请勿公开 |
| 其他 JSON、日志、索引 | 阅读进度、书目、传书和收件箱状态等 |

**换电脑**　从 GitHub 重新安装即可获得空白环境。先在旧电脑完成未同步划线的回传，再关停旧服务。书籍和日记请通过自己的私密渠道迁移，重新配置日记路径、导出新插件并配对手机。无需把个人目录放进 Git。USB 快照只读 Kindle 的 `Books` 第一层 EPUB 和 KOReader 进度，不会从 GitHub 恢复私人书库。

**更新**　停止页间，在仓库执行 `git pull --ff-only`，重新运行安装依赖命令。如果插件有更新，重新执行 `config.py --host` 并复制新插件。原电脑沿用本机密钥。仓库采用逐文件允许列表，新加源码时请同步检查 `.gitignore`。提交前用 `git diff --cached` 复核，避免分享私人文件、浏览器授权链接、二维码或设备快照。

## 可选的阅读设置

- `extras/patches/` 包含排版和 USB 补丁的源文件。建议通过上方「阅读排版与 USB」按需应用，避免手动覆盖已有设置。
- 浏览器试读使用系统替代字体。如有使用权，可在个人数据目录的 `fonts/` 下放入 `LXGWNeoZhiSongPlus.ttf` 和 `Bookerly-Regular.ttf`。这些文件会提供给已配对的浏览器。
- `extras/bookends/onepage.lua` 是可供已安装 Bookends 的用户参考的进度条预设。可在 KOReader 手势设置中将长按右上角绑定到快捷菜单，加入目录、书签、全书搜索、历史记录、夜间模式和「收书与同步划线」。固定屏保请在 KOReader 休眠屏幕中选择自己的图片。
- `extras/sendtokindle.koplugin/` 是实验性个人文档导入源码，供开发者参考。需另行准备适配设备的 ARM Python 运行时、lxml 和兼容的 kfxlib，目录布局见 `run.sh`。仅面向可直接读取、获授权的个人文档，不处理 DRM。普通传书无需此扩展。

## 开发与排查

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试用临时目录和程序生成的样本验证收件箱、配对、HTTP 收书、日记去重，以及模拟设备上的排版写入、冲突保护和恢复。桌面入口为 `desk.py`，排版管理在 `reading.py` 和 `reading.js`，质量检查在 `books.py` 和 `edition.py`，同步双方为 `daily_sync.py` 和 `bookdrop.koplugin/`。

| 现象 | 先检查 |
| --- | --- |
| 只有本机模式 | 家庭地址是否仍分配在电脑上，端口是否已被另一个实例占用 |
| 书一直待传 | 电脑是否唤醒、插件是否含配对文件、设备是否在访客网络、家庭防火墙是否放行 |
| 书已收到但网页书架为空 | 用 USB 连接后等待约 45 秒。自动扫描要求 Windows 将 Kindle 挂载为可移动盘符，MTP 设备不支持此扫描 |
| 划线未出现 | 检查设备时间、日记目录写权限，手动执行「收书与同步划线」 |

[MIT License](LICENSE) 适用于本仓库原创代码。KOReader、第三方插件、字体、公开书目及书籍各自遵循原许可。项目与 Amazon 和 Obsidian 无隶属关系。

### 构建安装包

维护者使用干净的 Windows x64 检出目录、官方 Python 3.12（带 Tcl/Tk）和 Inno Setup 7。先按源码步骤建立虚拟环境并安装依赖，再执行以下命令。程序将安装包和独立构建目录写入被 Git 忽略的 dist。

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3 Pillow==13.0.0
$compiler = Read-Host 'Path to ISCC.exe'
.\.venv\Scripts\python.exe windows\build.py $compiler
```
