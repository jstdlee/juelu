# 觉路 · 佛学入门

五卷 25 章的交互式佛学入门课，成人通识，中文。单文件离线 HTML，手机和电脑都能直接打开；进度只存在本机浏览器。

**在线地址**：https://juelu.jstdlee.workers.dev/

## 内容

- **卷一 · 历史线「法从哪里来」**：沙门时代 → 初转法轮 → 结集与口传 → 部派、阿育王、大乘
- **卷二 · 义理线 I「世界与我」**：无常与三法印 → 五蕴 → 缘起与十二因缘 → 业与轮回
- **卷三 · 义理线 II「空与解脱」**：无我 → 空与色 → 中观/唯识/如来藏 → 涅槃与无为
- **卷四 · 路径线「路怎么走」**：戒定慧 → 南传四果与十六观智 → 菩萨道十地 → 汉传藏传
- **卷五 · 宗派地图「谁怎么看」**：有部 vs 经部 → 中观 vs 唯识 → 佛性/一阐提/顿渐 → 八宗四派与近现代
- **扩充章（2026-12-31）**：v1c5 僧团与律、v1c6 法到汉地：译经三百年、v1c7 印度晚期与消亡、v4c5 日常修法、v5c5 雪域法脉：前弘与后弘

规模：25 章 × 12–15 分钟；134 张知识卡（概念 64 / 对照 38 / 譬喻 20 / 人物 11 / 经典 1）；75 道小测；75 个巴利/梵文术语条；25 个「换个角度看」宗派并置节点。

## 特点

- 每章：故事 → 选择（只记理解路径，不判对错）→ 经文引用（经名 + 大正藏号）→ 譬喻 → 宗派并置 → 反思 + 可选练习。
- 闻 / 思 / 修三条累计轴，只增不减；没有总分、没有排名、没有果位自测。
- 争议处并列不同宗派与学界的说法，标「有争议 / 学界未定」；课程不裁决谁对。
- 进度、笔记、设置只写入浏览器 localStorage；无账号、无服务器、无统计、无外部资源。
- 手机友好：折叠菜单、44px 触控目标、全屏弹窗、点正文推进、字号可调。
- 存档：三个手动槽位 + 自动保存 + 备份码 / JSON 导入导出。

## 目录

```
outputs/juelu.html          成品（单文件离线应用）
outputs/README.md           成品说明
outputs/buddhism-series-design.md   设计文档
outputs/sample-chapter.md   样例章节文字脚本
work/content/               25 章内容源 JSON + SCHEMA.md
work/tools/                 validate_content.py + build_app.py
work/app/template.html      应用模板（构建时注入内容）
work/swarm-*.md             五路调研笔记（历史/概念/路径/譬喻/架构）
site/                       Cloudflare Workers 静态部署目录
wrangler.jsonc              Workers 配置
index.html                  本地预览入口（跳转到 outputs/juelu.html）
```

## 本地打开

双击 `outputs/juelu.html` 即可；或 `python3 -m http.server 8080` 后打开 `http://localhost:8080/`。

## 重新构建

```bash
python3 work/tools/validate_content.py   # 校验 25 章内容
python3 work/tools/build_app.py          # 生成 outputs/juelu.html
```

改内容只需编辑 `work/content/v{1..5}/*.json`，再跑上面两条命令。内容格式见 `work/content/SCHEMA.md`。

## 部署

```bash
wrangler deploy --config wrangler.jsonc
```

## 说明

- 引用经文以通行大正藏与公开学术文献为准；发现错误以原典为准。
- 课程是独立学习材料，不是宗教权威，也不代表任何宗派或机构。
- 如果你正经历持续的心理困扰，请找医生或信任的人；这门课不能替代专业帮助。
- 架构参考了 `sim4primary` 的章节式内容协议（节点图、append-only 章节、存档迁移、校验器），内容与实现均为本项目独立编写。

## License

MIT
