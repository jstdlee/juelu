# sim4primary 架构与内容模型拆解 → 佛学系列学习迁移调研

> 调研对象：`work/sim4primary`（jstdlee/sim4primary，只读分析）。
> 目的：为「佛学系列学习产品」提炼可复用的架构、内容模型与质量保障模式，并给出佛学版的改造与新增清单。
> 本文引用的具体文件名、字段名均来自源码；引用格式 `文件:行为` 便于回查。

---

## 0. 项目一句话画像

sim4primary 是一个**静态、零构建、单页 + 内容包注册**的视觉小说式品格学习游戏（P3–P6，56 章、175 张知识卡），部署在 Cloudflare Workers 静态资产上，前面套 Turnstile 人机验证门。核心设计决策（见 `docs/DESIGN.md` 开头）：

1. **Node-graph 内容包**（每章一个 `content/chapters/*.js`，`SIM4P.registerChapter({...})` 注册，纯数据、无逻辑）——章节编辑永不破坏旧存档；
2. **带迁移的版本化存档**（`js/engine.js` 的 `SCHEMA_VERSION` + `migrations`，按稳定 node id 恢复）。

引擎（`js/engine.js`，2540 行）是**内容无关**的：角色、背景、知识卡、章节全部从 `content/` 注册表读取，引擎不硬编码任何名字。

---

## 1. 内容模型

### 1.1 章节数据结构（`content/chapters/*.js`）

每章是一个纯数据对象，顶层字段（以 `g3t1-c01.js` 为实例）：

| 字段 | 类型/含义 |
|---|---|
| `id` | `'g3t1-c01'`，**append-only 永久 id**（年级+学期+序号），存档靠它寻址 |
| `version` | 章节自身版本号（重写章节时 bump） |
| `title` | 玩家可见标题（源语言简体中文） |
| `calendar` | `{ grade: 3, term: 1, week: 3 }` 故事时间 |
| `topics` | `['friendship', 'culture-faith', ...]` 主题标签 |
| `start` | 起始 node id |
| `nodes` | `{ nodeId: {...} }` 有向图节点表 |
| `endings` | `[{ id, if: 条件, title, text }]`，**第一个命中的生效**；validator 强制最后一个无条件（默认结局） |
| `reflect` | `{ prompt, options: [{ t, reply }] }` 章末反思（开放式，无对错） |
| `notes` | `[{ id, title, body, if? }]` 成长笔记卡（Growth Notes），`if` 命中才发 |

**Node 结构**（每 node 必须恰好有 `go` / `choice` / `end` 三者之一，validator 强校验）：

```js
nodeName: {
  bg: 'classroom',              // 背景 id（cast.backgrounds 的 key）
  bgm: 'reflect',               // 可选，覆盖背景默认 BGM
  time: { day: 1, period: '早上' }, // 周几(1-7)+时段，驱动 HUD 周条/光色 tint（engine 的 PERIOD_TONE 表）
  perspective: 'aisyah',        // 视角切换节点标记（styled interlude）
  lines: [ ...line ops ],
  go: 'nextNodeId'              // 或 choice: {...} 或 end: true
}
```

**Line ops（行操作，两类：舞台指令 + 台词）**：

- 台词类（会显示、会被打字机播放、会被逐行存档）：
  - `{ n: '旁白' }`
  - `{ s: 'aisyah', e: 'happy', t: '台词' }` — `s`=说话者 id，`e`=表情（cast.sprites 的 key），`t`=文本
  - `{ me: '我说……' }` — 玩家台词
  - `{ think: '内心独白' }` — 虚线文本框
  - `{ tip: '提示', e: 'happy' }` — 吉祥物（mascot）说的话
- 舞台/状态类（不显示，顺序执行）：
  - `{ show: 'meiqi', at: 'left|center|right' }` / `{ hide: 'meiqi'|'all' }`
  - `{ bg: 'street' }`、`{ prop: 'gummy' }`（道具层，`content/props.js`）
  - `{ fx: { kindness: 2, rel: { aisyah: 5 } } }` — 属性与关系值增减
  - `{ flag: 'greeted' }` 或 `{ flag: { name: value } }` — 置 flag（引擎自动加章节 id 命名空间前缀 `flagKey()`）
  - `{ know: 'halal' }` — 解锁知识卡（已解锁则静默跳过）
  - `{ note: 'n1' }` — 记入 journal
  - `{ if: <cond>, then: [...lines], else: [...lines] }` — 条件嵌套（纯数据条件，见 1.5）

**Choice 结构**：

```js
choice: {
  prompt: '你想怎么跟爱莎打招呼？',
  options: [
    { t: '选项文本',              // 支持 {name}/{ta} 模板 token
      if: { flag: 'knows_reason' },   // 可选：条件选项（不满足不显示）
      fx: { kindness: 2, rel: { aisyah: 8 } },
      flag: 'greeted_warm',
      know: 'fact_vs_hearsay',    // 选项奖励知识卡
      reply: [ ...lines ],        // 选中后的即时反馈台词
      go: 'recess_ask' }          // 可选：覆盖 choice 级 go
  ],
  go: 'recess'                    // 默认去向
}
```
关键规则：**即时反馈是角色台词/内心独白，不是裁判判语**；每个选择 2–4 个，validator 要求 ≥2 个无条件选项、无死路。

**条件（纯数据 DSL，engine `test()` 与 validate 同步实现）**：
`{flag} {not} {all:[]} {any:[]} {stat:[k,op,n]} {rel:[id,op,n]} {know:id} {completed:chapterId}`，比较运算 `>= <= > < == !=`。

**自由作答（free answer）**：每个 choice 节点同时有 textarea（`index.html` 的 `#freeAnswer`，maxlength 280）；孩子可以用自己的话代替点按钮。回应文本不是逐字复述，而是 `content/free.js` 里按 `"chapter/node"` 注册的**世界观内引导台词**（`{ go, lines }`），**不打分、不置 flag、原文只留在本地 history**（engine `submitFree()`）。

### 1.2 视角切换（perspective，"换个角度看"）

node 上 `perspective: 'aisyah'` + `bgm: 'reflect'`。引擎 `setPerspective()` 给舞台加 sepia 滤镜、文本框换成信纸样式（css），显示 `#perspectiveTag`。内容上就是「同一事件的对方视角日记」，且**内部用 `if`/`flag` 分叉**：玩家在本章做过什么（`joined_gossip` / `knows_reason` / `asked_zixuan`），对方日记里就出现对应段落——视角节点读玩家的选择，这是最强的教学杠杆。`STORYLINE.md` 规定**每章必须有且至少一个 perspective 节点**。

### 1.3 Cast 结构（`content/cast.js`）

```js
SIM4P.registerCast({
  characters: {
    aisyah: { name: '爱莎', color: '#3fa58f',   // 说话名牌色
      h: 0.86,                                   // 舞台相对身高（成人 1，孩子更矮）
      sprites: { neutral: 'assets/chars/aisyah_neutral.webp', happy: ..., sad: ... },
      outfits: { school: {...}, home: { body: 'full', fit: 1.12 } }  // 可选服装包
    }, ...
  },
  mascot: { name: '团团', faces: { neutral, happy, think, aha } },  // 讲 tip + 发知识卡
  backgrounds: { classroom: { src: 'assets/bg/classroom.webp', name: '三年级二班教室', bgm: 'school' } },
  friends: ['meiqi', 'aisyah', 'zixuan', 'arjun', 'chloe']   // 笔记本关系页展示顺序
});
```
配套注册表：`content/heads.js`（每个 sprite 的头像裁剪框 `{x,y,w}` 分数坐标，供对话头像/好友圈裁头肩）、`content/props.js`（`props: { gummy: {src} }` + `scenes: { 'g3t1-c01/recess': { id, holder } }` 按节点摆道具）、`content/wardrobe.js`（每章主角服装映射）。

### 1.4 知识卡 + 测验（`content/knowledge.js`，175 条）

```js
SIM4P.registerKnowledge({
  categories: [ { id: 'life', name: '生活小知识', color: '#f2a93b' }, ... ],  // 4 类
  entries: [
    { id: 'halal', cat: 'culture', icon: 'halal',      // icon 必须在 js/icons.js 注册表
      title: '清真（Halal）是什么意思？',
      text: '……儿童语正文解释……',
      remember: '……一句话"记住"要点……',
      quiz: { q: '……', options: ['A','B','C'], answer: 1, why: '答错的解释，不责备' } }
  ]
});
```
解锁链路：正文行 `{ know: id }` → `unlockKnowledge()` 弹卡 + 音效 + 飞入 HUD 笔记本按钮（NEW 角标）→ 写入存档 `knowledge[]` 与**设备级 codex**（`sim4primary.codex`，独立于存档槽，删档不清，标题页可浏览）。笔记本三 tab：卡片（按类分组、未解锁显示剪影）/ 成长（属性+关系+笔记）/ 复习测验（3 题抽答，星级，答错解释不训斥）。validator 强制：每卡必须有 title/text/remember、3 选项 quiz + answer 索引 + why、**且必须被至少一个章节解锁**。

### 1.5 存档结构（`js/engine.js` `newSave()` / DESIGN.md §6.2）

```json
{
  "schemaVersion": 4,             // SCHEMA_VERSION，migrations 逐级升级
  "contentVersion": "2026.11.1",
  "profile": { "name": "小明", "avatar": "player_boy" },
  "calendar": { "grade": 3, "term": 1, "week": 3 },
  "position": { "chapter": "g3t1-c01", "node": "recess", "line": 4 },  // node id + 行号恢复
  "scene": { "bg": null, "chars": [], "time": null },
  "chapterStart": { "stats": {...}, "journal": n, "knowledge": [...] },  // 章首快照（回滚用）
  "stats": { "kindness": 50, "courage": 50, "honesty": 50, "curiosity": 50, "safety": 50 },
  "relations": { "aisyah": 50 },
  "flags": { "g3t1-c01.greeted": true },       // flag 自动按章 id 命名空间
  "journal": ["g3t1-c01/n1"],
  "knowledge": ["gelatin", "halal"],
  "completed": { "g3t1-c01": { "at": 0, "ending": "kind" } },
  "caughtUp": null,                            // 玩到最新章后的指针（见 §2.7）
  "history": [ {kind, prompt, answer} ]        // v4：自由作答历史（仅本地）
}
```
- localStorage 键稳定无哈希：`sim4primary.slot.<auto|1|2|3>`、`sim4primary.codex`、`sim4primary.locale`、`sim4primary.age`、`sim4primary.audio`；永不 `localStorage.clear()`。
- 恢复策略：node 不存在 → 回退 node 起点 → 章起点；**半途换章先 `rollbackPartialChapter()` 回滚属性/journal/本章 flags，防止双计**。
- base64 导出/导入备份码跨设备搬家。

### 1.6 Manifest 结构（`content/manifest.js`）

```js
SIM4P.registerManifest({
  contentVersion: '2026.11.10a',   // 每次内容部署必 bump（也用于 i18n 字典 ?v= 缓存失效）
  chapters: [
    { id: 'g3t1-c01', title: '新同学', grade: 3, term: 1, week: 3 },
    { id: 'g3t4-c04', title: '数学卷子上的空白', grade: 3, term: 4, week: 7, added: '2026.11.10' }, // 插入章
    { id: 'g3t9-c01', ..., planned: true }   // 计划中未发货（"coming soon"）
  ]
});
```
**规则**：章 id append-only，永不改名/复用/重排；**允许在日历位置插入新 id**（存档存 id 不存索引所以安全）；新条目带 `added: '<date>'` 供列表标"新"；`planned: true` 占位。

### 1.7 最小 schema 示意（佛学版可直接照抄的骨架）

```js
{ id, version, title, calendar: {stage, module, seq}, topics: [],
  start, nodes: { [id]: { bg?, bgm?, time?, perspective?, lines: LineOp[], go|choice|end } },
  endings: [{ id, if?, title, text }],        // 最后一个必须无条件
  reflect: { prompt, options: [{t, reply}] },
  notes: [{ id, title, body, if? }] }
```

---

## 2. 引擎机制（`js/engine.js`）

### 2.1 章节流程图

```
章节卡(chapterCard) → start node ──lines──► ┬ go ─────► 下一 node
                                            └ choice ──► options[if 过滤] ─► reply 台词 ─► go
node{end:true} ─► endChapter():
  1) endings 首个命中条件 → ending
  2) notes 按 if 发卡
  3) completed[ch.id] = {at, ending}
  4) nextUnplayed() 找下一未玩章 → position 指向它 / 无则 caughtUp
  5) renderEnd：属性成长条动画 + 本章新知识卡 strip + reflect 问答 + 笔记卡 + 反应按钮(😊/😐)
```

### 2.2 关键机制逐条

- **编译与恢复**：`compileLines()` 把嵌套 `if/then/else` 展平成带 `jumpUnless/jump` 的 op 序列（确定性），存档只存 `{chapter, node, line}` 行号，**每个显示行即时 autosave**（`run(ops, pc, persist)`），刷新即原地续。
- **fx/属性**：`applyFx()` 夹取 0–100，正向变化浮出 "+n" 动画 + 音效；STATS 五值渲染为温和进度条（`statRank`），**永不锁内容，只染色台词与结局**。
- **flag 持久化**：`flagKey()` 给裸 flag 名加 `<chapterId>.` 前缀；跨章读取须写全名（如 `aisyah.trusts_player` 模式）；条件可读 `completed`、`stat`、`rel`、`know`。
- **知识卡解锁**：`unlockKnowledge(id)` → 弹卡 → `flyToNotebook` 飞入动画 → 存档 + codex 双写（`codexAdd`/`mergeSaveIntoCodex`）；重复解锁静默。
- **视角切换**：见 §1.2；`perspectiveBanner()` 单独横幅。
- **反思 reflect**：章末固定一题开放式提问（"哪个时刻让你想得最多？"），选项各配一句回应；**没有对错、不打分**，`pushHistory({kind:'reflect'})`。
- **自由作答**：见 §1.1 末段。
- **i18n**：中文为源语言；`content/i18n/en/*.js` 是 `{ 中文原文: 英文 }` 字典（`SIM4P.addStrings('en', {...})`），**按内容单元一文件**（cast/knowledge/manifest/free/每章）。英文 locale 时 `localizeContent()` 深度遍历把所有含 CJK 字符串替换（`period` 例外——它是光色 tint 的 key，显示时翻译）。存档只存 id 不存文本 → **一份存档双语通用，切语言无需改 schema**。代词 token `{ta}/{Ta}/{him}/{his}` 按 avatar 性别解析（`pronoun()`）。
- **append-only 追更**（DESIGN §6.7，工程上最精彩的部分）：
  - `nextUnplayed(save, afterId)`：从 afterId 之后按 manifest 顺序找首个可玩未完成章（找不到则从头绕）；`resume()`/`endChapter()` 都走它。
  - `chapterUnlocked(save, id)` 三规则开放：已完成 / 前面全完成 / 存档位置已在它之后（给被插入的旧位置章开锁）。
  - `caughtUp` 指针：玩完最新章 → `position.node=null` + `caughtUp={after,at}` → "You're caught up" 屏（笔记本+回顾+主页，**什么都不重置**）；新章部署后 Continue 自动进入，属性/关系/flag/知识卡全保留。
  - 存储卫生：不 clear、无 Service Worker、无 Clear-Site-Data；门内文件 `Cache-Control: private, no-cache` + ETag；字典带 `?v=contentVersion`。
- **其他**：typewriter 26ms（`?fast` 关）、Auto 模式、BGM 每场景轨 + 交叉淡出（`js/audio.js` WebAudio 合成）、语音朗读/麦克风（可选）、章节列表/存档槽/年龄自声明门（MIN_AGE 7）、反馈面板（Worker KV + Turnstile，`reactionKeyFor` 生成匿名随机 token）。

---

## 3. 质量保障（`tests/` + `tools/`）

### 3.1 `tests/validate.js`（`npm test`，CI 第一道门）

在 vm 里加载 index.html 引用的全部脚本后静态校验：

1. **资产存在性**：每个 sprite/outfit/background/mascot face/prop/ui 图路径真实存在；每个 bg 的 `bgm` 音轨存在；`heads.js` 每图有头像框且头在圆内、居中；ui face 框不露到肚子。
2. **图完整性**：manifest 无重复 id；非 planned 必有 pack；每章在 manifest；start node 存在；**每 node 恰有一个 go/choice/end**；go 目标存在；choice ≥2 选项且 ≥2 无条件；条件选项不造成死路；**穷举路径模拟**（深度上限 200 防环）统计每结局可达次数、每路径行数/选择数/知识卡数区间；不可达 node 报错；测过但从未 set 的 flag 报错；无默认结局报错。
3. **知识卡**：id 唯一、cat 存在、icon 注册、quiz 三选项+answer+why 完整、**每张卡必须被某章解锁**。
4. **i18n**：每个 locale 文件存在；所有含 CJK 的玩家字符串有译文、译文无 CJK 残留、**`{token}` 集合一致**（含 ta→him/his 代词等价）；UI 键 zh/en 双向对齐；index.html `data-i18n` 引用的键存在；`js/engine.js` 无中文直译（PERIOD_TONE 除外）；代码注释英文。
5. **公开页**：`build-pages.js` 输出与磁盘一致（stale 检查）；sitemap/llms.txt/页面内链全部解析到真实文件；privacy 必须如实列出 localStorage 键、Turnstile、cookie；**任何 "endors/认可" 措辞附近必须有否定词**（防政府背书暗示）。
6. **迁移冒烟**：v0/v1/v2/v3 → 当前各跑一遍断言；free 回复不破坏沉浸（禁词正则）、不复述按钮文本、必须有英文；debug 模式不写真实槽位。

### 3.2 Playwright 动线

- `tests/playthrough.js`：脚本路线（best/gossip/promise 三条选择路径）玩样例章 + 截图 + **reload 恢复到同一行**验证 + 笔记本全流程（解锁/详情/测验/标题页打开）；支持 `--mobile`（390×844）、`--url` 打线上。
- `tests/play-all.js`：新开档按固定策略（`--pick=first|last|alt`）**玩完所有章**，验证卡数、caught-up 屏、旧 v2 存档续入新章；过 Turnstile 门+年龄门；`--lang=en` 全英文跑。
- `tests/continuity.js`：**追更协议专项**——请求时向 manifest 响应注入 dummy 章（不写仓库），验证 caught-up 存档 Continue 进新章且数值无损；移除后未知章 id 落 caught-up 屏不崩；缺 node id 回滚重开；v0/v1/v2 迁移；静态审计存储/缓存策略。
- `tests/inserted-chapters.js`：**插入章专项**——mid-P5 存档看插入的 P3/P4 章开锁标"新"、原章仍 Done、Continue 仍回当前章；frontier 存档从 caught-up 进插入章；完成一切后仍 caught-up（无最终结局）。
- 其余：`feedback-worker.mjs`（Worker 反馈 API）、`shots/real-shots/scale-shots/ui-faces/friend-faces`（截图/头像回归）。

### 3.3 `tools/i18n-extract.js`

加载全部内容 + 现有 en 字典，按内容单元输出 `.i18n-todo/<unit>.json = [{zh, ctx}]`（ctx 含说话者），列**所有还缺英文的中文字符串**——翻译工作流的核心工具。

### 3.4 `tools/build-pages.js`

从 `content/pages/{en,zh}/*.md`（front matter + 极简 markdown 子集）构建：`/en|zh/<page>.html` + `.md` 双胞胎、`/robots.txt`、`/sitemap.xml`、`/llms.txt`、`/llms-full.txt`、`/well-known/agent.json`，带 hreflang/OG/JSON-LD/keywords。**validator 会因输出 stale 而失败**——构建即校验。

---

## 4. 视觉与资产管线

- **主题**（`css/style.css`）：沉浸式故事书 VN——全屏背景+慢漂移/交叉淡出、立绘进出+表情 hop、非说话者变暗、chunky 描边按钮（`--ink:#2b3a67` 描边 + `0 4px 0` 硬阴影）、奶油色面板、说话彩带、26ms 打字机、周条 HUD、时段光色 tint（`body[data-period]`）、perspective 的 sepia+信纸样式、知识卡弹层。桌面+移动同一 CSS。
- **资产规格**（`docs/ART.md`）：
  - 角色 800×1200 透明 WebP，`assets/chars/<id>_<expr>.webp`；`body:'full'` 文件由 CSS `clip-path` 裁成半身（不裁文件）。
  - 背景 1920×1080，`assets/bg/<name>.webp`。
  - 吉祥物 600×600；道具 512×512 透明独立层；反馈/表情卡 640×640 奶油底。
- **管线**：
  - `tools/cutout.py`：`assets/raw/*.jpg` → rembg（`isnet-anime` session）抠图 → 归一化画布 → `assets/chars|mascot|bg/*.webp`。命名约定驱动：`bg_*` 直接缩放，`otter_*` 居中 600²，其余 800×1200 贴底。
  - `tools/contact_sheet.py`：把处理完的资产拼 `docs/cast-sheet.png` / `docs/backgrounds-sheet.png` 审阅表（中英名+表情标注）。
  - `tools/make-music.py`：合成 BGM mp3（`assets/audio/<track>.mp3`）。
  - 人工环节：`content/heads.js` 每图手标头像框（validator 检查居中/范围）；新角色只需在 `cast.js` 注册 + 文件命名到位，**引擎零改动**。
- **图片接入链路**：cast.sprites → 引擎 `spriteSrc()`/`renderScene()` → 舞台；heads → 对话头像/好友圈裁剪；props → `propSpec(chapter,node)` 按节点摆件；bg → `bgDef()` → 背景+BGM 场景横幅。

---

## 5. 部署与公开页

- **Cloudflare Workers 静态资产**（`wrangler.jsonc`：`assets.directory:"."` + `run_worker_first:true`），`src/worker.js` 每请求先跑：
  - **Turnstile 门**：无/坏/过期 `s4p_pass` cookie（HMAC 签名的 7 天有效期）→ 导航请求给 gate 页、其余 403；`POST /__verify` 服务端 Siteverify（校验 hostname+action）后发 HttpOnly cookie。游戏文件 `private, no-cache`。
  - **反馈 API**：`/__feedback`（Turnstile 保护、匿名随机 id、字数上限）+ `/__feedback/board`（分类+章+状态，笔记需 owner 审后展示）+ `/__feedback/popular`（章完成匿名计数）→ KV namespace。
  - **公开页豁免**：`/en/ /zh/ /site/ /robots.txt /sitemap.xml /llms.txt /llms-full.txt /.well-known/agent.json`（目录 `well-known/` 映射，规避点目录不上传）；CSP `script-src 'none'`。
- **可发现性**：双语文档页（About/Privacy/Disclaimer）带 hreflang、OG、JSON-LD（VideoGame/EducationalApplication, ages 7-12, free）、keywords、sitemap；`llms.txt` 面向 AI 助手的结构化产品卡（受众/价格/隐私/联系方式/「家长可能这样问」的 prompt suggestions）+ `llms-full.txt` + agent.json。**明确声明独立项目、非 MOE 认可**（validator 强制措辞）。
- 本地零构建：`npm run serve`（python http.server）或直接开 `index.html`（JS 注册而非 JSON fetch 就是为 `file://` 可玩）。

---

## 6. 迁移建议（重点）：佛学系列学习

### 6.1 三张清单

**A. 直接复用（引擎/基建级，改品牌名即可）**

| 组件 | 复用方式 |
|---|---|
| `js/engine.js` 解释器骨架 | node-graph、compileLines/jump、`run(pc,persist)` 逐行存档、autosave、resume 回退链、choice/reply/go、`if` 条件 DSL、flag 命名空间、`fx`/`rel` 数值管线、perspective 舞台样式、`?fast`/Auto/打字机 |
| append-only 追更协议 | `nextUnplayed`/`chapterUnlocked`/`caughtUp`/`chapterStart` 快照回滚——佛学系列同样是长期连载课程，这是最大资产 |
| 存档 schema + migrations 模式 | 稳定 localStorage 键、版本化、base64 导出、codex 与存档分离 |
| `content/manifest.js` 模式 | contentVersion、`added`/`planned`、id append-only 规则 |
| cast 注册表模式 | 新讲者/新场景零引擎改动 |
| `tests/validate.js` 的骨架 | 资产存在性、图完整性、穷举路径、知识卡可达、flag set/test 对账、i18n token 一致性 |
| Playwright 测试三件套 | playthrough（reload 续行）/ play-all（全章+双语言）/ continuity+inserted（追更协议） |
| `tools/i18n-extract.js`、`tools/build-pages.js` | 原样可用（换 SITE/PAGES） |
| 资产管线 | `tools/cutout.py`（rembg isnet-anime）、contact_sheet、800×1200/1920×1080 规格、heads 头像框体系 |
| Worker + Turnstile + 公开页 | 门+豁免名单+KV 反馈+llms.txt/agent.json 全套（若佛学版面向成人可考虑去掉年龄门、保留防bot门） |
| 知识卡触发/UI | `{know:id}` 行操作、弹卡、飞入、codex、剪影锁定、三 tab 笔记本 |

**B. 需要改造（结构保留、语义重写）**

| 组件 | 佛学版改造 |
|---|---|
| 五属性 `STATS` | 换成「闻/思/修」三维或五根（信进念定慧）等佛教框架；见 §6.3-d，建议**三维阶段轴 + 不封顶计数**而非 0–100 条 |
| `endings` 的 if-命中制 | 结局应反映"理解的路径"而非"做得对不对"；保留机制，重写文案原则：不判对错，标示走到了哪一层 |
| 知识卡 `quiz.answer` | 三选一硬答案只适用于**事实性**卡（经名/人物/巴利术语含义）；义理卡需改成"对照/排序/无对错自评"，见 §6.2 |
| `reflect` | 从"哪个时刻想得最多"升级为闻思修的**思所成慧**环节：引用原文 + 开放问题 + 可选的自修练习（如一行呼吸练习），可复用 free-text + history 机制 |
| `perspective` 节点 | 从"对方感受"升级为**宗派/论师观点并置**（说一切有部 vs 经量部 vs 中观对同一问题的回答），机制（sepia+信纸+读 flag 分叉）完全够用，见 §6.3-c |
| `time:{day,period}` 周结构 | 改成适合课程的单元结构，如 `{ module: '四圣谛', seq: 2, stage: '闻|思|修' }`；PERIOD_TONE 光色表换成晨课/读经/禅坐/讨论等 |
| `cast.friends` 关系心 | 改为"师友/同修"或直接删除（孤独学习场景），`rel` 值可重定义为与各观点传统的熟悉度 |
| mascot 水獭团团 | 换成比丘/居士引导者或莲花意象；`tip` 行机制不变 |
| 年龄门 | 改为内容分级提示（依止/仪轨内容 vs 通识内容），或去掉 |
| 背景/立绘资产 | 教室→讲堂/祇园精舍/现代佛堂/图书馆；艺术方向从日系 kiddy 换成庄重可亲（见 §6.5） |

**C. 必须新增（sim4primary 没有的）**

1. **引文与出处系统**（最高优先级）：新行操作 `{ quote: { text, source: { text: '《杂阿含经》第 1 经', lang: 'zh', translator?, url? } } }`——排版成经文体（仿宋/衬线、缩进、出处脚注样式），存档无关、validator 校验 source 格式。sim4primary 的"no real brands/websites"安全规则对佛学版**反过来**：必须引真实藏经。
2. **术语层（glossary）**：巴利/梵文术语自动注音释义（行内 hover/tap `{term:'anicca'}`），术语注册表 `content/terms.js`（id、梵/巴/中/英四名、一行释义、首次出现自动弹 mini 卡）。sim4primary 的 `{know}` 机制可复用一半，但术语需要**行内嵌注**而非整卡弹层。
3. **五类知识卡结构**：概念卡/人物卡/经典卡/譬喻卡/对照卡（见 §6.2）——比 sim4primary 单一 `{title,text,remember,quiz}` 需要新增 `type`、`fields` 分型字段。
4. **多音轨朗读**：经文偈颂的巴利/梵文原音朗读（audio.js 已有 WebAudio，但需新增按需加载的 mp3 资产 + 行操作 `{ recite: url }`）。
5. **义理一致性评审门**：validator 之外，内容需经「法义审阅」（类似 sim4primary 的 parent read-through gate，但对象是僧团/学者审阅），在 AGENTS.md/workflow 里固化为 ship 前必过步骤；validator 可加机械检查（如每张义理卡必须带 ≥1 条 `sources[]`）。
6. **修的练习页**：章末除 reflect 外可挂 `{ practice: 'breath10' }`（定时器/计数器型禅修小工具），完成后只记"已尝试"不记分数。
7. **术语/引文的 i18n 三语**：中/英正文 + 巴利/梵罗马化术语不翻译（validate.js 的 CJK 检查逻辑要为拉丁术语开例外）。

### 6.2 佛学内容抽象度高 → 章节模板与知识卡结构

**章节模板**（保持 sim4primary 10–13 node / 3–4 choice / 1 perspective / reflect 的节奏，但内容形状分类）：

1. **经文章**（闻）：一段经/一个故事 → 逐段解读 → 概念卡+经典卡解锁 → reflect。
2. **义理章**（思）：一个论题（如"无我是什么意思"）→ 多 choice 的"你是怎么理解的" → perspective 并置各派回答 → 对照卡 → reflect。
3. **譬喻章**：盲人摸象/箭喻等 → 玩家先猜 → 揭示经文原文（quote 行）→ 概念卡。
4. **实践章**（修）：慈心/随息/念佛 → 引导式互动（practice 工具）→ 无对错 reflect。
5. **人物章**：佛陀/阿难/目犍连/龙树/世亲 → 生平场景剧（最接近 sim4primary 原味）→ 人物卡。

**知识卡五型**（`content/knowledge.js` 扩展）：

```js
{ id, cat, icon, type: 'concept|person|sutra|parable|contrast',
  title, text, remember,
  sources: [ { text: '《杂阿含·第 1 经》', url? } ],        // 所有卡必带
  // 分型字段：
  concept:  { term: 'anicca', pali: 'अनिच्च', sanskrit: 'अनित्य', en: 'impermanence' },
  person:   { dates: 'c. 5th c. BCE', tradition: '早期佛教' },
  sutra:    { canon: '《杂阿含经》', taisho: 'T99', sutraNo: 1 },
  parable:  { pointsTo: '概念卡id' },                      // 譬喻指向的概念
  contrast: { rows: [ {view:'说一切有部', claim:'...', source:...}, {view:'经量部', ...} ] },
  quiz: { q, options, answer?, why } }   // 仅 fact 型卡有 answer；contrast/义理卡用无 answer 的自评题
```

### 6.3 六个专项问题

**a) 抽象内容如何落地**：sim4primary 的解法是"具体场景+人物冲突"，佛学抽象义理没有现成冲突。对策：① 用**譬喻章**做第一层（每章先讲一个可感的故事）；② 用**多 choice 表达"你的理解"而非"你的行动"**——选项写成对义理的不同理解（"无常是说一切都会消失/一切都在变化所以无需执着/……"），回应台词是引导者追问而非判定；③ 知识卡承载术语精度，正文承载体验。

**b) 选择机制如何不把宗教观点当"正确答案"**：
- 硬事实（经名、术语、史实）才用 `quiz.answer`；
- 义理 choice 的 `fx` **不增减"对错"属性**，改为只记 flag（走过的理解路径）供 perspective/endings 分叉；
- 即时反馈（reply）永远是**追问或补充引文**（"经里还有另一种说法，你想看看吗？"），不是"你说得对/错了"——这恰好是 sim4primary "consequences, not punishment" 原则的推广；
- 每章保留无条件默认结局，结局文案写"你经过了哪几条思路"，不写评级。

**c) perspective 天然对应部派/宗派并置**：机制原样复用——`perspective: 'vasubandhu'` 让舞台切到该论师"视角"，用信纸样式读他对同一问题的回答，且用 `if:{flag}` 让**玩家先前的理解路径**影响论师回应（"你若持'一切有'，世亲会这样驳你……"）。对照卡（contrast）作为该节点的配套知识卡。安全线：沿用 sim4primary 宗教规则第 4 条的精神——**并置呈现、不判高下、注明各派传承出处**。

**d) 闻思修进度替代对错打分**：
- 三维阶段轴 `stats: { suta: n, cinta: n, bhavana: n }`：读经/答问解锁行为记 suta，reflect 完成记 cinta，practice 尝试记 bhavana——**只累加、不扣减、不设 0–100 上限**（去掉 applyFx 的 clamp 与负 fx）；
- 章末成长屏（renderEnd 的 bar 动画）改成"三慧足迹"累计条；
- 知识卡笔记本的星级 quiz 分数只对 fact 卡开放，且明示"复习用，非考核"。

**e) 引用与出处显示**：新增 `{quote}` 行操作 + 知识卡 `sources[]`；经文排版独立样式（`css` 里 `.quote` 仿宋/衬线、缩进、左侧金色边）；出处格式统一「藏經名 + 经号/品 + 译者 + 大正藏号」，validator 检查 sources 非空与格式；佛教学术习惯的行内引用（如 AN 3.65 / SN 12.1）做进 `terms.js`/`sources` 的规范化字段。

**f) 双语与多语言**：架构**非常适合**——中文为源、英文字典逐单元翻译、存档语言无关、token 一致性由 validator 保证。佛学版加第三层：巴利/梵术语在双语中都保持罗马化原形 + 天城体可选显示，经偈可加原文行（`{quote.lang:'pi'}` → 用不同字体/朗读音轨）。i18n-extract 需为术语开白名单例外。

---

## 7. 佛学版最小目录结构与示例章节骨架

### 7.1 目录树（`dharma4learn/` 命名示例）

```
dharma4learn/
├── index.html                    # 壳：title/profile/stage/end/saves/caughtup + overlays
├── css/style.css                 # 庄重暖色主题 + .quote 经文体 + .term 术语注
├── js/
│   ├── engine.js                 # 复用解释器/存档/追更（改 STATS→三慧、去 clamp）
│   ├── audio.js                  # BGM + { recite } 经文朗读
│   └── icons.js                  # SVG：莲/法轮/经卷/禅坐…
├── content/
│   ├── cast.js                   # 引导者(mascot: 比丘/居士)、讲者(阿难/龙树/现代法师…)、
│   │                             #   backgrounds: 讲堂/竹林精舍/现代佛堂/图书馆 + bgm
│   ├── terms.js                  # ★新增 术语注册表（pali/skt/zh/en/一行义）
│   ├── knowledge.js              # 五型卡 + sources[] + cat: 核心义理/人物/经典/譬喻/宗派
│   ├── manifest.js               # { contentVersion, chapters: [{id, title, module, seq, added?, planned?}] }
│   ├── free.js                   # 自由作答的引导回应
│   ├── heads.js / props.js / wardrobe.js
│   ├── chapters/                 # 每章一包：f1m1-c01.js（foundation1-module1-chapter1）
│   └── i18n/
│       ├── ui.js                 # 界面串 zh/en
│       └── en/                   # 每内容单元一字典 { 中文: 英文 }
├── assets/ { chars|mascot|bg|props|ui|audio|raw }
├── src/worker.js                 # Turnstile 门 + 反馈 KV（可去年龄门）
├── tools/ { cutout.py, contact_sheet.py, i18n-extract.js, build-pages.js, make-music.py }
├── tests/ { validate.js, playthrough.js, play-all.js, continuity.js, inserted-chapters.js }
├── docs/ { DESIGN.md, CURRICULUM.md, SOURCES.md }   # ★SOURCES.md：全部引文登记
├── content/pages/{en,zh}/*.md    # About/Privacy/Disclaimer
├── well-known/agent.json, llms.txt, llms-full.txt, sitemap.xml, robots.txt
└── wrangler.jsonc
```

### 7.2 示例章节骨架（`content/chapters/f1m2-c01.js`，"诸行无常"，伪代码）

```js
DHARMA.registerChapter({
  id: 'f1m2-c01', version: 1,
  title: '会变化的东西',
  calendar: { module: '基础·四法印', seq: 1 },       // 替代 grade/term/week
  topics: ['impermanence', 'parables'],
  stage: '闻',                                       // 闻|思|修 —— 章节属于哪个阶段
  start: 'open',
  nodes: {
    open: {                                          // ① 譬喻开场（可感化）
      bg: 'riverside', time: { stage: '闻' },
      lines: [
        { n: '雨停了，你和朋友在河边散步。' },
        { show: 'guide', at: 'center' },
        { s: 'guide', t: '有个人说，他 never 踏进同一条河两次。你觉得他在说什么？' },
        { term: 'anicca' }                           // ★术语行：行内弹出 mini 注解
      ],
      choice: {
        prompt: '你觉得他是什么意思？',
        options: [                                   // 不同的"理解"，不是对错
          { t: '河水一直在流，所以每次的河水都不一样。', flag: 'read_flux',
            reply: [{ s: 'guide', e: 'happy', t: '这是最直接的一种读法。佛经里还有别的读法，往下看。' }] },
          { t: '是说他自己变了，不再是刚才那个人。', flag: 'read_self',
            reply: [{ s: 'guide', t: '有意思——把"变"放回自己身上。这在后面"无我"一课会再遇到。' }] },
          { t: '他只是在说俏皮话吧？', flag: 'read_joke',
            reply: [{ s: 'guide', t: '也可能。两千多年前克里特岛的哲人也说过类似的话。' }] }
        ],
        go: 'sutra'
      }
    },
    sutra: {                                         // ② 经文与出处（quote 行）
      bg: 'hall', bgm: 'sutra',
      lines: [
        { hide: 'all' },
        { n: '佛经里这样写：' },
        { quote: { text: '诸行无常，是生灭法；生灭灭已，寂灭为乐。',
                   source: { text: '《大般涅槃经》偈', ref: 'T1.204c', lang: 'zh' } } },
        { recite: 'assets/audio/anicca_pi.mp3' },    // ★可选巴利原音
        { know: 'k_impermanence' },                  // 概念卡
        { if: { flag: 'read_flux' },
          then: [{ s: 'guide', t: '你说的"河水在流"，正对应"诸行"两个字——一切因缘所生的事物。' }],
          else:  [{ s: 'guide', t: '先别急着对应，我们再看看"诸行"指的是什么。' }] }
      ],
      go: 'perspective'
    },
    perspective: {                                   // ③ 宗派并置（换个角度看）
      perspective: 'nagasena',                        // 《弥兰陀王问经》那先比丘视角
      bgm: 'reflect',
      lines: [
        { n: '换个角度看——弥兰陀王问那先比丘："什么是无常？"' },
        { quote: { text: '……（那先的回答）……', source: { text: '《弥兰陀王问经', ref: 'Mil 3.4' } } },
        { know: 'k_impermanence_contrast' }           // 对照卡
      ],
      go: 'reflectNode'
    },
    reflectNode: {                                   // ④ 思（reflect + 可选 practice）
      end: true, bgm: 'reflect',
      lines: [{ hide: 'all' }]
    }
  },
  endings: [                                          // 描述路径，不评级
    { id: 'flux_path', if: { flag: 'read_flux' }, title: '从流水看见生灭',
      text: '你从"河水"进入，最后停在"生灭灭已"。这条路从具体走向寂静。' },
    { id: 'open_path', title: '带着问题继续',                       // 无条件默认结局
      text: '无常这个字，你已经在心里转了几圈。下一课，我们看"苦"怎么说。' }
  ],
  reflect: {                                          // 思所成慧：开放问题
    prompt: '今天这一课，哪一句你想再读一遍？',
    options: [
      { t: '"他 never 踏进同一条河两次"', reply: '希腊人的河和佛经的"诸行"，都从观察变化开始。' },
      { t: '"生灭灭已，寂灭为乐"', reply: '这句偈的重点在后半。不妨抄下来，下一课回来再看。' }
    ],
    practice: { id: 'breath5', label: '试着观察五次呼吸里有没有"变化"' }  // ★修（可选，只记已尝试）
  },
  notes: [
    { id: 'n_anicca_daily', title: '今天的一件无常',
      body: '回想今天一样"和早上不一样"的东西——天气、心情、一杯茶的温度。', if: { flag: 'read_self' } }
  ]
});
```

新增/改动的字段小结：`stage`（闻思修归属）、`{term}`（术语注）、`{quote:{text,source:{text,ref,lang}}}`（经文+出处）、`{recite}`（原音）、`perspective` 指向讲者id（宗派观点）、`practice`（章末修习）、choice 选项**只带 flag 不带对错性 fx**、endings 文案为路径描述。存档端：`stats:{suta,cinta,bhavana}` 只增不减。

---

## 8. 关键结论（给产品设计的要点）

1. sim4primary 的核心竞争力不是美术而是**内容协议**：纯数据 node-graph 包 + append-only id + 版本化存档迁移 + 逐行寻址恢复 + caught-up 追更指针，四件套让内容可以安全连载数年，全部可直接搬给佛学课程。
2. 引擎内容无关（注册表驱动），换题材只需换 `content/`，`js/engine.js` 改动集中在 STATS 定义、clamp 去除、新增 quote/term/recite 三个行操作。
3. 质保三环（静态 validate 穷举路径 → Playwright 全章双语言 → continuity/inserted 追更专项）是佛学系列同等规模连载的必备护栏，成本主要是移植文案。
4. 佛学版最大的**新增**工程量在：引文/出处系统、巴利梵术语层、五型知识卡、以及法义人工审阅门——这四样 sim4primary 没有，且决定产品的可信度。
5. 设计哲学上最值得继承的一条：**"参与而不说教 + 后果而非惩罚 + 视角切换 + 开放反思"**——映射到佛学即"多理解路径、不判教义对错、宗派并置、闻思修累计"，机制几乎一一对应，无需发明新交互。
