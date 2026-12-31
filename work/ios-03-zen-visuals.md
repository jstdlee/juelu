# iOS-03 · 《觉路》东方禅意视觉点缀调研笔记

> 目标：在暖米色纸面 + 棕金强调的单文件离线 HTML 应用中加入佛学器物、松、寺等禅意元素，作为低透明度背景/Widget 装饰。不遮挡文字与交互，纯离线，桌面 + iOS WebView 兼容。
> 状态：**调研**，不含任何对 `work/app/template.html` 的改动。
> 调研对象：`work/app/template.html`（61KB 单文件，配色变量、`.stage-card`/`.modal` 结构、`body.reduce-motion` 开关、720px 断点均已确认）。

---

## 0. 现状盘点（装饰为什么"安全"）

- 正文几乎全部落在**不透明卡片**上：`.stage-card{background:var(--paper2)}`、`.persp`/`.reflect-box`/`.card-item`/`.note-item` 均为不透明浅底。 ⇒ 页面级背景装饰天然被卡片屏蔽，只出现在页边、卡片间隙和标题屏——这是本方案最大的安全垫。
- `body` 已有两个极淡的 radial-gradient（白 65%→透明、accent2 12%→透明），说明现有设计已接受"大面积 4%–12% 级别的色块晕染"，新装饰只需延续这个强度带。
- 已有 `body.reduce-motion *{animation:none!important}`（设置里的开关）——CSS 动画的装饰会被它顺带关掉，只需再补 `@media (prefers-reduced-motion:reduce)` 系统级兜底。
- topbar 已用 `backdrop-filter:blur(6px)` + `rgba(245,239,225,.94)` 半透明底——iOS 需 `-webkit-backdrop-filter`（现状已兼容，装饰层不覆盖 topbar 即可）。

---

## 1. 元素清单：什么放哪、多透明、多大

透明度分两档理解：**A 档 = 与正文同屏**（必须极淡）；**B 档 = 卡片外/留白区**（可以稍清楚）。文字压上去的只有 A 档。

| 元素 | 建议位置 | 档位 | 透明度 | 建议尺寸 | 备注 |
|---|---|---|---|---|---|
| 远山（双层剪影） | 整页背景，视口底部 fixed | A | fill-opacity .05 / .08 两层 | 高 15–20vh，宽 100vw | 最安全的整页元素；落在页脚留白带 |
| 水墨晕染 | 整页背景（body 渐变） | A | rgba alpha .04–.06 | 大 radial，300–500px 半径 | 替换/叠加现有两个 radial-gradient 即可 |
| 云纹平铺 | 标题屏上方横带（不整页） | A | .05–.07 | 平铺单元 60–80px | 整页平铺在长文章页易显噪，只用于 titleScreen |
| 古松枝（带松针） | 角落点缀：titleScreen 左下 / 章末卡右下 | B（不与文字重叠） | stroke opacity .22–.30 | 120–180px | 放"边角留白区"，不出现在正文卡片区 |
| 寺庙飞檐/塔影 | titleScreen 顶部居中或右上角 | B | .25–.35 | 140–180px 宽 | 作为 Logo 区背景衬景，位于文字上方留白 |
| 月亮（弦月/满月） | titleScreen 右上角 | B | .15–.25（月晕）/ .3（月体描边） | 60–90px | 与飞檐二选一，同屏不要都放 |
| 莲花（线描） | Widget 装饰：章末 `.end-stat` 区、呼吸练习框角 | B | .3–.4 | 48–80px | 尺寸小可稍清楚 |
| 香炉 + 烟 | Widget 装饰：呼吸练习 `.practice` 行左侧 | B | 炉 .45 / 烟 .3–.5 | 炉 28×20px，烟 40×90px | 唯一建议做动画的元素，时长 ≥6s |
| 窗棂/格栅条纹 | 卡片头部装饰条（`.end-card`、`.modal-head` 下沿） | A | .12–.18 | 高 6–10px 横条 | 替代/伴随现有 1px 分割线 |
| 经卷/书页小图 | `.chapter-head` 卷号标记旁 | B（非文字区域，纯图标级） | .5–.6 | 18–24px | 图标级元素走正常图标透明度 |
| 木鱼 / 念珠 | 功能图标位（设置、静心按钮） | 图标级 | .8–1（实色 currentColor） | 20–24px | 属图标不是背景，不降透明度 |
| 云纹/回纹分隔线 | `.end-cards h4`、`.vol-title` 下的小分隔 | B | .35–.45 | 高 12–16px，宽 60%–100% | 线条元素，低透明即淡雅 |

**取舍原则**：整页只选 **远山 + 水墨晕染** 两样；角落点缀每屏最多 **1 个**（松枝或飞檐，与月亮不共存）；Widget 装饰每卡最多 1–2 个。参照 Apple HIG 的层级原则——背景与装饰必须"defer to content"（让位于内容），内容永远是最显眼的一层（参考：Apple HIG → Layout / Visual hierarchy）。

---

## 2. 实现方式取舍

### 2.1 三种技术路线对比

| 路线 | 适用 | 优点 | 缺点 |
|---|---|---|---|
| **内联 SVG（symbol/use sprite）** | 主推。松枝、山、檐、莲、烟 | 可用 `currentColor` 继承主题色；复用 `<use>` 省字节；无请求；可任意缩放 | 首屏 DOM 多几个节点；需要一次性 sprite 块 |
| **CSS 渐变/纯 CSS 图案** | 水墨晕染、格栅条纹、月晕 | 零 DOM、零图片、性能最好 | 表现力有限，画不出松/檐 |
| **data URI 图片** | ❌ 基本不用 | 可做 CSS `background-image` 平铺 | 必须硬编码颜色（不能用变量）；URL 编码体积膨胀 ~30%；无法 `currentColor`；修改成本高。离线虽可行但维护差 |

**结论**：SVG sprite（内联，放在 `<body>` 开头的隐藏 `<svg>` 里）+ CSS 渐变。每个图形用 `<symbol>` 定义一次，页面各处 `<use href="#z-xxx"/>` 引用，整体增量控制在 **6–8KB**。

### 2.2 装饰层骨架（不拦截任何交互）

```html
<!-- ① 一次性 sprite，紧跟 <body> 开标签 -->
<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false">
  <defs>
    <symbol id="z-mountain" viewBox="0 0 900 180">…</symbol>
    <symbol id="z-pine"     viewBox="0 0 140 140">…</symbol>
    <symbol id="z-eave"     viewBox="0 0 160 90">…</symbol>
    <symbol id="z-lotus"    viewBox="0 0 100 60">…</symbol>
    <symbol id="z-smoke"    viewBox="0 0 60 130">…</symbol>
  </defs>
</svg>

<!-- ② 固定背景装饰层：山 + 晕染 -->
<div class="bg-decor" aria-hidden="true">
  <svg class="bg-mountains" preserveAspectRatio="xMidYMax slice"><use href="#z-mountain"/></svg>
</div>
```

```css
.bg-decor{
  position:fixed; inset:0; overflow:hidden;
  pointer-events:none; user-select:none;      /* 双保险：不挡点击、不挡选择 */
  z-index:0;                                  /* 在内容之后 */
  color:var(--accent2);                       /* 供 currentColor 继承 */
}
#app{ position:relative; z-index:1; }         /* 现有 #app 只需加这两行（落地时） */
.bg-mountains{
  position:absolute; left:0; right:0; bottom:0;
  width:100%; height:20vh; display:block;
}
```

关键点：
- `pointer-events:none` 保证点击穿透；`user-select:none` 防止装饰被划选进复制内容（装饰是独立图层，本来也不在文本流里，但显式声明更稳）。
- **不要用 `background-attachment:fixed`** 做背景——iOS Safari 不支持（会退化为 scroll 造成视觉跳动），用 `position:fixed` 的装饰层是 iOS 兼容做法。
- z-index 阶梯现状：`#app`(默认) < `#topbar`(20) < `.modal`(50) < `#toast`(80)。装饰层取 0，`#app` 提为 1，不触碰现有 20/50/80，modal 半透明遮罩依然盖住装饰（正确行为）。

### 2.3 小屏防过密

```css
@media (max-width:720px){
  .corner-pine,.corner-eave,.corner-moon{ display:none; }  /* 角落点缀全部退场 */
  .bg-mountains{ height:14vh; }                             /* 山压矮、再调淡 */
  .bg-mountains use{ opacity:.7; }
}
@media (min-width:721px){
  .bg-cloud-band{ display:block; }                          /* 云纹横带只在大屏 */
}
```

再加一层密度保险：装饰元素数量按视宽手动分级，而非依赖 `100vw` 平铺自适应——云纹横带 `max-width:980px` 与 `#app` 同宽对齐，避免超宽屏上无限重复。

---

## 3. 可读性红线

### 3.1 对比度账本（本项目是浅色单主题）

实测对比度：`--ink #2a241c` vs `--paper #f5efe1` ≈ **13.4 : 1**；vs `--paper2 #fbf7ec` ≈ 14 : 1。正文字号 17px（可到 20px），远高于 WCAG 2.2 SC 1.4.3 的 AA 4.5:1 / AAA 7:1（参考：W3C WCAG 2.2）。**头部空间很大**，但红线不在"比值跌破"，而在**文字下方出现可辨识的纹理**导致边缘发毛：

1. **正文卡片内不加任何装饰**（卡片本来就是不透明底，装饰物理上进不来——保持这个约束，卡片内背景保持纯色）。
2. 无卡片遮蔽处（标题屏 `.lede`、`.proto-note`、章末 `.continue-hint`）若与装饰同屏，装饰元素**整体有效对比 ≤ 0.08 alpha 当量**（A 档）；等效"装饰与纸面的明度差"控制在 8% 以内，人眼读作纸的肌理而非图形。
3. B 档元素（.2–.4）**只允许出现在没有任何文字的 64px 半径内**——边角、卡片间隙、图标旁。落地时用 padding 预留而不是事后挪。
4. 装饰自身不承载信息，因此不受 WCAG 1.4.11 非文本对比约束（3:1 只针对"功能性"图形）；反而要**主动压低**到 3:1 以下，明示其非功能性（参考：WCAG 2.2 SC 1.4.11、Apple HIG "differentiate without color/text"原则的反向应用）。

### 3.2 卡片半透明底色（若想让装饰从卡片下透出）

不建议全透。若要"隐约透出"，卡片底从 `var(--paper2)` 改为 `rgba(251,247,236,.92)` + 现有 1px `--line` 边框，有效对比仍 >12:1；再低就会在长文阅读中产生底噪。**默认建议保持不透明白卡**——禅意的"留白"本身就由卡片间隙的装饰承担。

### 3.3 暗色适配

本项目明确**只有浅色**，无需双主题。但 sprite 全部用 `currentColor` + 装饰层容器 `color:var(--accent2)` 的写法，等于把"换色"收敛到一个变量，未来若加暗色主题只需改 `.bg-decor{color:...}` 一处。

### 3.4 prefers-reduced-motion

```css
.smoke use{ animation:smoke-drift 7s ease-in-out infinite alternate; transform-origin:50% 100%; }
@keyframes smoke-drift{
  from{ transform:translateY(2px) scaleX(1);   opacity:.35; }
  to  { transform:translateY(-3px) scaleX(1.06); opacity:.6; }
}
@media (prefers-reduced-motion:reduce){
  .smoke use{ animation:none; }
}
```

- 应用已有的 `body.reduce-motion *{animation:none!important}` 会顺带关闭它（同一生效路径，天然联动）。
- 动画只用 `transform`/`opacity`（合成器属性，不触发重排/重绘主内容）；唯一动画元素是香烟，其余静态。参考：MDN `prefers-reduced-motion`、CSS 动画性能（compositor-friendly properties）。

---

## 4. 可直接使用的 SVG 草图（6 个，均 < 0.7KB 文本，单色/双色、可缩放）

均为 `fill:none + stroke:currentColor` 或 `fill:currentColor` 线稿，颜色由容器 CSS 决定。下面按 symbol 形式给出（落地时放进 §2.2 的 sprite）。

### 4.1 远山 `#z-mountain`（整页底部，两层同色不同透明度）

```html
<symbol id="z-mountain" viewBox="0 0 900 180">
  <path fill="currentColor" fill-opacity=".06"
    d="M0 180V96C80 62 160 70 240 92C330 116 420 96 500 64C560 41 640 52 700 78C780 112 860 104 900 84V180Z"/>
  <path fill="currentColor" fill-opacity=".10"
    d="M0 180V138C90 108 190 122 280 140C380 160 470 138 560 116C660 92 780 112 900 148V180Z"/>
</symbol>
```

### 4.2 古松枝 `#z-pine`（角落点缀，线描 + 松针簇）

```html
<symbol id="z-pine" viewBox="0 0 140 140">
  <g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <path d="M8 132C46 112 76 84 132 40"/>
    <path d="M56 96C70 96 80 92 92 84"/>
    <path d="M92 68C104 66 112 60 120 52"/>
    <path d="M36 110l-12-8M40 108l-4-15M44 106l10-13"/>
    <path d="M60 94l-8-14M64 92l2-16M68 90l12-10"/>
    <path d="M96 66l-6-14M100 64l4-15M104 62l14-8"/>
    <path d="M120 48l-2-14M124 46l8-12"/>
    <path d="M16 124l-14-6M20 122l-10-12M24 120l4-16"/>
  </g>
</symbol>
```

### 4.3 寺庙飞檐 `#z-eave`（titleScreen 衬景，双层檐 + 翘角 + 宝顶）

```html
<symbol id="z-eave" viewBox="0 0 160 90">
  <g fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
    <path d="M14 44C30 28 50 18 80 16C110 18 130 28 146 44"/>
    <path d="M14 44C8 42 4 38 2 32C10 34 14 36 16 40"/>
    <path d="M146 44C152 42 156 38 158 32C150 34 146 36 144 40"/>
    <path d="M34 40C48 30 62 25 80 24C98 25 112 30 126 40"/>
    <path d="M66 24V14C74 10 86 10 94 14V24"/>
    <path d="M60 52h40M70 52v10M90 52v10"/>
  </g>
</symbol>
```

### 4.4 莲花 `#z-lotus`（章末/Widget 角落，五瓣线描 + 底托）

```html
<symbol id="z-lotus" viewBox="0 0 100 60">
  <g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M50 6C56 18 58 30 54 44C50 48 50 48 46 44C42 30 44 18 50 6Z"/>
    <path d="M28 14C34 26 40 34 48 42"/>
    <path d="M72 14C66 26 60 34 52 42"/>
    <path d="M12 26C22 32 32 38 44 42"/>
    <path d="M88 26C78 32 68 38 56 42"/>
    <path d="M8 46C24 40 40 44 50 48C60 44 76 40 92 46"/>
    <path d="M50 48v8"/>
  </g>
</symbol>
```

### 4.5 云纹分隔线 `#z-clouddiv`（pattern 平铺，`stroke .35–.45`）

```html
<svg class="cloud-div" viewBox="0 0 480 22" width="240" height="11" aria-hidden="true" focusable="false">
  <defs>
    <pattern id="zyun" width="60" height="22" patternUnits="userSpaceOnUse">
      <g fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round">
        <path d="M8 13c0-5 6-7 8-3c2-4 8-2 7 3c-1 4-11 5-15 0Z"/>
        <path d="M28 13h8"/>
        <path d="M42 13c0-5 6-7 8-3c2-4 8-2 7 3c-1 4-11 5-15 0Z"/>
      </g>
    </pattern>
  </defs>
  <rect width="480" height="22" fill="url(#zyun)"/>
</svg>
```

（注意：`<pattern>` 的 `id` 全文档唯一，若多处使用则用同一个 id 复用，不要重复定义。宽度按容器 50%–100% 拉伸即可。）

### 4.6 香炉 + 烟 `#z-smoke`（呼吸练习 Widget，炉实色、烟双色）

```html
<symbol id="z-smoke" viewBox="0 0 60 130">
  <g fill="none" stroke="currentColor" stroke-linecap="round">
    <!-- 炉：一足一碗一沿 -->
    <path stroke-width="2" fill-opacity=".45" fill="currentColor"
      d="M22 112h16l3 10H19Z M18 96c0-6 6-10 12-10s12 4 12 10c0 8-5 16-12 16s-12-8-12-16Z"/>
    <!-- 烟：两缕，一浓一淡 -->
    <path stroke-width="1.6" opacity=".45"
      d="M31 84C27 70 37 62 33 48C29 34 41 28 37 14C34 4 43 -2 41 -10"/>
    <path stroke-width="1.2" opacity=".25"
      d="M27 84C32 72 21 64 26 50C31 36 19 30 24 16C27 6 18 0 20 -8"/>
  </g>
</symbol>
```

（`viewBox` 上越界 `-10` 无妨，SVG 默认不裁剪；落地时容器裁到呼吸 Widget 旁 60×110 即可。）

---

## 5. 配色与混合方式

与现有变量搭配的三条规则：

1. **底色装饰（山/晕染/云带）用 `--accent2 #c39a55`（浅金棕）而非 `--accent #8f5f2a`**。浅色纸上，accent2 的 5%–8% alpha 呈"旧纸泛金"，accent 同 alpha 会偏脏。远山也可以用 `--line #d9c9ad` 直接实色（它本身就是纸系LineColor，视觉强度≈6% alpha 的 accent2，且不用算 alpha）。
2. **线描装饰（松/檐/莲/云纹）用 `--accent #8f5f2a`，靠 stroke-opacity 0.22–0.4 压淡**；比 accent2 描边更"墨"，符合"金做底、墨做笔"的层次。两色并用即构成双色元素（如山：accent2 底 + accent 描边勾一痕脊线）。
3. **混合模式只用一个：`mix-blend-mode:multiply`**，加在 `.bg-decor` 上（可选）。纸色系下 multiply 让装饰像"洇进纸里"而不是"印在纸上表面"，与水墨气质一致；代价是创建合成层，性能影响可忽略（static、一层）。禁用 `overlay/soft-light`——会把暖米色推向脏橙。

```css
.bg-decor{ color:var(--accent2); mix-blend-mode:multiply; }
.corner-pine, .corner-eave, .cloud-div{ color:var(--accent); opacity:.28; }
.zen-lotus{ color:var(--accent2); opacity:.5; }
```

对照 Material 3 的 tonal 原则：把装饰理解为一个**额外的低 tonal surface 层**（surface-container 级别的 4%–8% 色差），只在"表面层"里做文章，不新增强调色角色（参考：Material Design 3 → Foundations → Color roles / tonal surface）。这与 MUJI 无印良品"大量留白 + 近纸色微差"的艺术指导方向一致（禅意设计常见案例：MUJI 画册/店铺视觉、京都枯山水庭园的"借景与留白"手法——背景永远服务于前景主体）。

---

## 6. 无障碍与性能清单

**无障碍**
- 每个装饰元素：`aria-hidden="true"` + `focusable="false"`（旧 IE/Edge 需要 focusable，现代浏览器 SVG 默认不可聚焦）；sprite 容器 `width=0 height=0` 且 `position:absolute`，读屏与键盘双重不可达。
- 装饰全部走 `<div>/<svg>`，**绝不用 `<button>/<a>` 包裹**，天然不进 tab 顺序；不给装饰任何 `title/aria-label`（有标签反而会被读屏念出，制造噪音）。
- `pointer-events:none` + `user-select:none`（§2.2），点击与文本选择零干扰。

**性能**
- 装饰层 `position:fixed` 且静态：浏览器栅格化一次，滚动不重绘；唯一动画（香烟）只动 `transform/opacity`，跑在合成器线程，不触碰 layout/paint。
- 不给装饰加 `box-shadow`/`filter:blur`（都会强制大面积重绘）；"淡"全部用 opacity/alpha 表达。
- DOM 增量预算：sprite 1 个 `<svg>` + 装饰层 1 个 `<div>` + 各屏 1–3 个 `<use>` ≈ **<15 个节点**；字节预算 **≤8KB**（6 个 symbol 实测每个 0.3–0.7KB）。
- 不用 `will-change`（装饰层静态不需要 hint，用了反而常驻合成层浪费内存——iOS WebView 内存敏感）。

**大屏/小屏策略**
- 桌面（>720px）：远山 + 水墨晕染 + 角落点缀 1 个 + Widget 装饰 + 云纹分隔线，全量。
- 小屏（≤720px，即现有断点）：只留**压矮调淡的远山 + Widget 装饰（莲花/香烟）**，角落点缀与云纹横带 `display:none`——手机上"过密"的主要来源是角落元素与正文抢注意力，而非绝对像素不够。
- 超宽屏：装饰横带 `max-width:980px; margin:0 auto` 与 `#app` 内容列对齐，两侧留纯纸色，反而更"留白"。

---

## 7. 落地顺序建议（供后续任务参考，本任务不执行）

1. sprite + `.bg-decor` 骨架 + 远山（改动最小、收益最大的一步）；
2. 云纹分隔线替换 `.end-cards h4` / `.vol-title` 的下划线；
3. 呼吸 Widget 加香烟（含 reduce-motion 双保险）；
4. titleScreen 加飞檐或松枝（二选一）+ 月亮（可选）；
5. 小屏裁剪 media query 收尾。

## 参考来源

- Apple Human Interface Guidelines — Layout / Visual hierarchy（"defer to content"、内容永远是最突出层）：https://developer.apple.com/design/human-interface-guidelines/layout
- Material Design 3 — Foundations → Color（tonal surface / color roles，装饰≈低 tonal 表面层）：https://m3.material.io/styles/color/roles
- W3C WCAG 2.2 — SC 1.4.3（文本对比）、SC 1.4.11（非文本对比）：https://www.w3.org/TR/WCAG22/
- MDN — prefers-reduced-motion：https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion
- MDN — mix-blend-mode：https://developer.mozilla.org/en-US/docs/Web/CSS/mix-blend-mode
- Safari/iOS `background-attachment:fixed` 不支持（用 position:fixed 层替代）：https://developer.mozilla.org/en-US/docs/Web/CSS/background-attachment
- 禅意设计案例参照：MUJI 无印良品视觉艺术指导（留白 + 近纸色微差）；京都枯山水庭园（龙安寺、西芳寺）"借景与留白"的构图原则——背景元素永远衬而不抢。
