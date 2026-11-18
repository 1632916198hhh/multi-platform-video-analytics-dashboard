<h1 align="center">多平台视频数据看板</h1>

<p align="center"><strong>抖音 · 视频号 · 小红书</strong></p>

<p align="center">在一个本地看板里查看三平台的作品表现、播放分布和历史记录。</p>

<p align="center">
  <img alt="Python 3" src="https://img.shields.io/badge/Python-3-356AA0?style=flat-square">
  <img alt="SQLite 存储" src="https://img.shields.io/badge/SQLite-%E6%9C%AC%E5%9C%B0%E5%AD%98%E5%82%A8-137C73?style=flat-square">
  <img alt="Windows 一键启动" src="https://img.shields.io/badge/Windows-%E4%B8%80%E9%94%AE%E5%90%AF%E5%8A%A8-5059A8?style=flat-square">
</p>

<p align="center">
  <a href="#看板预览">看板预览</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#平台支持">平台支持</a> ·
  <a href="#数据与备份">数据与备份</a>
</p>

---

## 看板预览

![新版多平台视频数据看板，显示示例数据](https://github.com/user-attachments/assets/44347ce9-d5a3-4368-b118-8dc1ec0b6ecb)

*截图使用示例数据。正式运行时会读取本机已采集的作品记录。*

## 看板功能

| 页面 | 能看到什么 |
| :--- | :--- |
| **数据总览** | 查看核心指标、累计播放趋势和平台播放分布，支持按平台筛选。 |
| **作品列表** | 按标题搜索作品，查看播放、点赞、评论、收藏、分享及采集时间。点击名称查看历史快照。 |
| **平台入口** | 打开各平台创作者中心。看板顶部可查看各平台的更新结果。 |

跨平台的同一作品关联和个人主页自动跳转仍在规划中。

## 快速开始

1. **准备环境**：安装 Python 3 和 ego lite，完成 ego lite 首次引导。Windows 安装 Python 时勾选 `Add Python to PATH`。
2. **登录平台**：在 ego lite 中打开对应平台的创作者后台并登录，更新期间保持 ego lite 打开。
3. **启动看板**：双击 [启动看板.cmd](%E5%90%AF%E5%8A%A8%E7%9C%8B%E6%9D%BF.cmd)，或在项目目录运行：

   ```bash
   python app.py
   ```

4. **查看与更新**：浏览器会自动打开 [本地看板](http://127.0.0.1:8766)。启动时会尝试采集，之后可点击 **更新平台数据** 手动刷新。

## 平台支持

| 平台 | 当前采集范围 |
| :--- | :--- |
| **抖音** | 从内容管理页读取作品，尝试自动翻页。采集数量与后台总数核对通过后才标记成功。 |
| **视频号** | 读取近期作品的第一页，历史作品和翻页仍待完善。 |
| **小红书** | 读取近期作品的第一页，历史作品和翻页仍待完善。 |

> [!NOTE]
> 平台未提供的指标显示为 `—`。累计播放趋势需要至少两个采集日的播放记录。图中每个点汇总各作品当时的最新快照。登录过期或后台页面变动可能导致更新失败，看板会保留上次成功获取的数据。

## 数据与备份

登录状态由 ego lite 管理。看板在本机运行，采集数据也保存在本机。GitHub 仓库用于保存代码。

| 目录 | 用途 |
| :--- | :--- |
| `data/` | 看板使用的本地 SQLite 数据库 |
| `reference/data/` | 平台采集的原始文件和入库数据 |

备份时先退出看板，再复制这两个目录。请将它们保留在本机，避免上传到 GitHub。

## 项目结构

| 文件或目录 | 用途 |
| :--- | :--- |
| [`app.py`](app.py) | 本地服务、数据存储和更新流程 |
| [`index.html`](index.html) | 看板界面 |
| [`启动看板.cmd`](%E5%90%AF%E5%8A%A8%E7%9C%8B%E6%9D%BF.cmd) | Windows 启动脚本 |
| [`reference/`](reference/) | 平台采集与入库代码 |

`reference/` 中的采集与入库代码改编自 [JaelChen/video-data-dashboard](https://github.com/JaelChen/video-data-dashboard)。原作者版权声明及 MIT 许可见 [`reference/LICENSE`](reference/LICENSE)。
