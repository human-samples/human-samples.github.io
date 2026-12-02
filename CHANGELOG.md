# 更新日志

> **只记「功能 / 板块 / 采集方式」的变化。每日新收的人物条目不写在这里**——那部分按 `source/data_public.json` 的 `date` 自动出现在站点「更新日志」视图里，写进这里只会过期。
>
> 这份文件的每个 `## vX.Y · 日期 · 标题` 小节 = 一个 GitHub Release。
> 发版用 `python3 scripts/release.py sync`（在本仓库根目录跑）：它会读这里最上面还没发过的版本，打 tag 并建 GitHub Release。

---

## v1.2.1 · 2026-12-02 · 发版脚本修正

- 修 `release.py` 读 `git status --porcelain` 时截掉路径首字符的问题（`scripts/…` 被读成 `cripts/…`）
- Release 正文不再吞掉开头的列表符
- 发布前先把 tag 推到远端、短 SHA 补成完整 SHA，避免 tag 与 release 对不上

## v1.2 · 2026-12-02 · 发版流程接入 Release

- 新增 `CHANGELOG.md`：功能/板块级变化的唯一记录，一条 = 一个版本
- 新增 `scripts/release.py`：`check` 判断有没有功能级改动，`sync` 打 tag 并建 GitHub Release
- 每日采集任务收尾加一步 `release.py check`：只加人物 → 静默跳过；动了板块/方法/构建 → 提示补日志并发版
- 从此站点变化可以在 GitHub Releases 页按版本回溯，不再只有一串 `site: update 日期` 的提交

## v1.1 · 2026-11-24 · 写作方法与角色配方独立页

<!-- target: 06cdac9 -->

- 新增 `/fangfa.html` 方法索引页
- 新增 `/m/<id>.html` 11 条写作方法页，每条挂库内实例
- 新增 `/r/<id>.html` 6 个角色配方页，配方三角色直接链到样本页
- 首页标题加「人物原型库」定位，WebSite 结构化数据补别名
- sitemap 扩到 123 条 URL

## v1.0 · 2026-11-23 · 开放收录改版

<!-- target: ff48a6b -->

- 首页改为服务端渲染，96 条全部可抓取，去掉首页 `noindex`
- 新增 `/p/<id>.html` 96 个样本页，标题 / 描述 / 结构化数据 / 内链各自独立
- 新增 `/c/` 6 个分类页与 `/yuanxing.html` 原型库索引
- 原型库 65 条全部脱敏：删真名、机构、精确金额与日期、一手引语
- 原交互版移为 `library.html`，内置数据同步脱敏
- `source/data.json`、`source/craft.json`（含真姓名）移出版本库
- 重建 sitemap（105 条 URL）与 robots，新增 IndexNow key
- 新增 `build.py`，站点由 `source/data_public.json` 一键生成

## v0.1 · 2026-11-12 · 主站迁到 GitHub Pages

<!-- target: 91c40ef -->

- 站点副本建库，主站固定为 https://human-samples.github.io/
- `robots.txt` / `sitemap.xml` / canonical 全部指向新域名
- 发布方式改为本机 `git push`，不再依赖 WorkBuddy 的应用发布能力

---

## 早期（2026-10-14 – 2026-11-12，未打 tag）

建站早期这些变化只记在站内「更新日志」视图里，没有对应的 Git 提交，因此不单独发 Release。

- **2026-11-12** 访问统计迁到 CloudBase：不再依赖 WorkBuddy 云服务，GitHub Pages 上也能显示「今日 N 人来过 · 累计 M 人」
- **2026-11-07** 采集逻辑改为「每天两个行业、六天一轮」；每条新增「小说四件套」`novel`
- **2026-11-04** 每条新增「想要 / 怕什么 / 哪里自相矛盾 / 压力下选了什么」
- **2026-10-21** 证书重做，印章落「结业」
- **2026-10-20** 炸裂榜拆成独立页面；加「舒适 / 紧凑」两种密度；写作方法改成三条轨道 + 结业证书；去掉日期分组条和左侧序号
- **2026-10-19** 标题下加访问统计；条目标题改成媒体原标题
- **2026-10-17** 新增「顶级人类」分类（第一批 8 位成果或署名被拿走的女性创造者）
- **2026-10-14** 站点上线：单文件页面，21 条人物样本、18 条写作方法、5 个角色配方
