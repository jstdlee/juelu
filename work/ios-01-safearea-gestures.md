# 《觉路》iOS 交互调研：安全区、边缘手势、触控与弹窗

日期：2026-12-30  
范围：单文件离线 HTML，iOS Safari 与“添加到主屏幕”后的 standalone，兼顾鼠标和键盘。只调研，不改 `work/app/template.html`。  
证据标记：**[官方]** Apple / WebKit / MDN / W3C；**[实测]** 真机经验、设备数据或成熟项目 issue；**[建议]** 针对本应用选择的参数，并非系统标准。

## 先给《觉路》的落地顺序

1. 保留现有 `viewport-fit=cover`，把安全区变量集中定义；顶栏补顶部 inset，页面与全屏层补左右 inset，底部控件补底部 inset。
2. 顶栏采用 `top: 0 + padding-top: env(safe-area-inset-top)`；不要再给 `top` 加一次 inset。
3. 所有输入控件计算字号至少 `16px`。当前模板里 `15px / 14px / 13px / 12px` 的输入框、搜索框、下拉框和 textarea 都会触发 iPhone 聚焦放大。
4. 触控目标以 `44×44 CSS px` 为最低线，主要操作建议 `48×48`，相邻目标留 `8px` 左右。当前若干净按钮、标签页和菜单按钮只有 38–42px 高。
5. 弹窗打开时锁定背景滚动并保存滚动位置；只设 `body { overflow:hidden }` 在 iOS 上不够稳。弹窗自身保留纵向滚动。
6. 全屏层用 `100dvh` 并保留 `100vh` 回退；键盘弹出时不能指望 `dvh` 跟着缩小，需要时用 `visualViewport`。
7. 若以后增加“左右滑动翻章”，左右各 `32px` 不启动自定义手势；识别基线用 `|dx| ≥ 56px`、`|dy| ≤ 40px`、时长 `≤ 600ms`。
8. 横滑区设 `touch-action: pan-y pinch-zoom`，用 Pointer Events；不在 `document` 上拦截 `touchmove`，也不全局禁用文本选择、双击缩放或浏览器返回。
9. 桌面保留显式“上一章 / 下一章 / 返回”按钮；方向键只在无弹窗、无文本选择、焦点不在控件时生效，绝不拦截 `Alt+Left/Right`。
10. 最后必须用真机测 Safari、standalone、横屏和键盘。桌面设备模拟无法复现安全区、边缘手势和键盘的实际行为。

---

## 0. 对现有模板的快速审计

已通读 `work/app/template.html`。以下是调研发现，尚未修改文件。

| 位置 | 现状 | 判断 |
|---|---|---|
| viewport meta | 已有 `width=device-width, initial-scale=1, viewport-fit=cover` | 正确，保留；不要添加 `user-scalable=no` 或 `maximum-scale=1` |
| `body` | 只有 `min-height:100vh` 和底部 safe-area padding | 正文文档可滚动，问题不严重；应用壳/全屏层应优先 `100dvh` |
| `#topbar` | `position:sticky; top:0`，无顶部安全区 padding | standalone 或内容延伸到状态栏下时，品牌与菜单可能进入状态栏区域 |
| `#app` | 固定左右 `12/16px`，未使用左右 safe-area | 横屏刘海/圆角侧可能压住正文和顶栏 |
| `#toast` | `bottom:calc(26px + env(safe-area-inset-bottom))` | 已正确处理底部安全区 |
| 移动端 `.modal-card` | 已用 `100dvh`，只有底部 safe-area padding | 还缺顶部和左右；桌面 `86vh` 可改为 `86dvh` 并保留回退 |
| `openModal/closeModal` | 只切换 `hidden` | 没有背景滚动锁定、焦点恢复；iOS 上背景可能跟着滚 |
| 输入控件 | textarea `15px`，搜索/下拉 `13px`，设置输入 `14px`，备份 textarea `12px` | 均低于 iPhone 的 16px 自动放大阈值 |
| 点击目标 | `.menu-btn` 高 40，`.nb-tab` 40，`.quiz-opt` 42，`.slot-actions button` 38，`.seg button` 42；顶部小按钮也可能不足 44 | 统一最低 44px；视觉图标可以小，实际 hit area 不能小 |
| 手势 | 当前没有 touch/pointer 横滑实现 | 不需要为“有手势”而加；若加翻章，必须同时保留按钮与键盘 |
| 正文点击 | `stageCard` 点击会推进正文 | 若加横滑，成功滑动后要吞掉随后的一次 `click`，否则可能滑页又推进一行 |
| 键盘 | Space / Enter 只排除 input、textarea、select | 还应排除 button、a、contenteditable，避免聚焦按钮时全局处理器与原生激活重复 |
| 可点击非按钮 | `.brand` 是 div，`.chap-row` 也是 div + onclick | 桌面键盘不可达；应使用 button，或补角色、Tab 焦点和 Enter/Space 行为 |

---

## 1. 安全区与视口高度

### 1.1 必配组合

`viewport-fit=cover` 让页面布局延伸到整个屏幕；四个 `env(safe-area-inset-*)` 再告诉页面哪些边缘不能放关键内容。只有前者而没有 padding，刘海、灵动岛、圆角和 Home 指示条会遮内容。[S4][S7]

```html
<meta name="viewport"
      content="width=device-width, initial-scale=1, viewport-fit=cover">
```

```css
:root {
  --safe-t: env(safe-area-inset-top, 0px);
  --safe-r: env(safe-area-inset-right, 0px);
  --safe-b: env(safe-area-inset-bottom, 0px);
  --safe-l: env(safe-area-inset-left, 0px);
}

.app-shell {
  min-height: 100vh;   /* 老浏览器回退 */
  min-height: 100dvh;
  padding-left: max(16px, var(--safe-l));
  padding-right: max(16px, var(--safe-r));
}

.app-header {
  position: sticky;
  top: 0;
  padding-top: calc(10px + var(--safe-t));
}

.bottom-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  padding:
    12px
    max(16px, var(--safe-r))
    calc(12px + var(--safe-b))
    max(16px, var(--safe-l));
}
```

要点：

- `env()` 的值是 **CSS px**。在 iPhone 默认显示缩放、`width=device-width`、页面初始缩放为 1 时，可近似按“原生 1pt 对应 1 CSS px”理解；不要写成 CSS `44pt`，也不要乘 @2x/@3x。
- `max(16px, env(...))` 表示“设计间距和安全区取较大者”。若想在安全区之外再留 16px，则用 `calc(16px + env(...))`。两种视觉结果不同，按组件选择。
- 安全区不是普通 margin 的替代品。竖屏左右 inset 常为 0，仍需自己的 12–16px 页边距。[S4]
- 同一条边只由一个层级负责。若 `#app` 已加左右安全区，内部顶栏不要重复加；若 `body` 已加顶部安全区，顶栏也不要再加。

### 1.2 尺寸参考：用于验收，不用于硬编码

下表是常见机型的典型值。实际值会随机型、显示缩放、方向、Safari 工具栏及 standalone 状态变化，布局只能读 `env()`。[S3][S15]

| 设备/区域 | 竖屏典型值 | 横屏典型值 | 说明 |
|---|---:|---:|---|
| 有实体 Home 键的 iPhone | 顶部约 20pt，底部 0 | 视状态栏而定 | 没有 Face ID Home 指示条保留区 |
| iPhone X / XS 等早期刘海机 | 顶部 44pt，底部 34pt | 左右各 44pt，底部约 21pt，顶部常为 0 | X 的刘海本体约 209×30pt；顶部安全区大于刘海高度 |
| iPhone 11–14 等刘海机 | 顶部约 44–50pt，底部 34pt | 左右约 44–50pt，底部约 21pt | iPhone 12/13/14 常见 47pt，mini 等机型可能 50pt |
| 灵动岛机型 | 顶部常见 59pt，部分新 Pro/Air 为 62pt；底部 34pt | 左右随机型，底部常见 21pt | 14 Pro / 15 系列常见状态栏约 54pt、顶部安全区 59pt |
| Home 指示条本体 | 早期 X 类机型视觉条约 134×5pt | 机型不同 | 布局看 34/21pt 的底部安全区，不要按 5pt 线条留白 |
| 灵动岛本体 | 常见约 125×36.7pt | 随方向变化 | 仅帮助理解遮挡关系，不要据此定位顶栏 |

**结论：不要在 CSS 里写 `padding-top:59px` 或 `padding-bottom:34px` 作为机型判断。** 这些数字只适合检查真机读数是否合理。

### 1.3 Safari 与 standalone 的差别

- 普通 Safari 的地址栏、标签栏会改变可见视口；某些方向上浏览器已经替页面避开状态栏，因此某个 `env()` 读到 0 并不表示可以删除安全区代码。
- standalone 没有 Safari 的地址栏，但仍有系统状态栏、Home 指示条和屏幕圆角。
- Apple 的旧版 meta 文档说明：`apple-mobile-web-app-status-bar-style: default/black` 时网页位于状态栏下；`black-translucent` 时网页可延伸到状态栏后面。后一种模式必须处理顶部 inset。[S5]
- 若不需要 standalone 的状态栏下绘制，保持默认样式即可；不要为了“全屏”盲目加 `black-translucent`。它在不同系统外观下还可能影响状态栏文字可读性。
- `theme-color` 只负责颜色，不负责留白。

```html
<!-- 仅在确实需要 standalone 内容延伸到状态栏后时采用 -->
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
```

### 1.4 sticky / fixed 顶栏与弹窗如何留白

**顶栏：**背景可以延伸到屏幕顶，内容必须下移。使用 `top:0` 加 `padding-top:var(--safe-t)`。不要同时写 `top:var(--safe-t)` 和顶部 padding，否则会双重偏移，滚动时还可能露出一条背景缝。

**底部按钮 / toast：**`bottom:0`，把 `var(--safe-b)` 加到底部 padding 或 bottom 偏移中。可点击控件的整个 44px  hit area 都应在安全区之上。

**横屏：**全屏层、顶栏、正文容器都要处理 `safe-area-inset-left/right`。只处理竖屏顶部和底部不够。

**弹窗：**遮罩 `inset:0`；居中的卡片用安全区限制可用空间，全屏卡片则把 inset 加进自己的 padding。关闭按钮也要位于安全区内。

---

## 2. iOS 边缘手势冲突

### 2.1 系统手势与可用区域

| 系统手势 | 行为 | 网页该做什么 |
|---|---|---|
| 左边缘向右滑 | Safari 后退；有历史记录时显示上一页 | 左边缘约 32px 内不要启动自定义横滑，也不要放必须拖动的小控件 |
| 右边缘向左滑 | Safari 前进；仅有前进历史时才有实际导航 | 同样保留约 32px，不依赖“用户很少前进” |
| 底部向上滑 | 回主屏幕；上滑并停顿可进应用切换 | 底部安全区之上再放按钮；横滑区若贴底，可额外忽略底部约 48px 起点 |
| 横屏左右边缘 | 仍可能触发前进/后退，同时有刘海/圆角安全区 | 同时应用 32px 手势 guard 与 `env(safe-area-inset-left/right)` |

Apple 没有公布 Safari 边缘手势触发宽度的稳定 Web API 或保证值。**实测资料常见约 20–30 CSS px，25px 是常见的经验读数；32px 是本应用可采用的保守 guard，不是 Apple 标准。**[S16]

standalone 的历史边缘手势随 iOS 版本有差异：旧版本曾没有，iOS 18.4 起有主屏幕 Web App 出现系统返回手势的真机项目报告。因此同一套网页仍应避开左右边缘，并提供显式返回按钮，不能把 standalone 当作“没有系统手势”的环境。[S20]

### 2.2 CSS 能减少什么，不能减少什么

```css
/* 自定义横滑区：浏览器保留纵向滚动与双指缩放，横向交给应用 */
.swipe-surface {
  touch-action: pan-y pinch-zoom;
}

/* 弹窗内部滚到底后，不继续带动背景 */
.modal-card {
  overscroll-behavior: contain;
}

/* 仅在确实不需要页面回弹/下拉刷新时考虑；不要无脑全局添加 */
html {
  overscroll-behavior-x: none;
}
```

- `touch-action` 的值描述的是**浏览器仍可处理什么**。`pan-y` 表示浏览器保留纵向平移，应用处理横向手势。[S8]
- `touch-action:none` 会禁用该区域所有浏览器平移和缩放，可能损害滚动与无障碍；阅读应用不应全局使用。
- `overscroll-behavior` 从 Safari 16 起支持，主要控制滚动链和回弹。它不能作为禁用 iOS Safari 历史边缘手势的可靠办法。[S10][S16]
- 不要通过 `history.pushState` 造假历史来“堵住返回”。这会破坏浏览器返回、桌面按钮和用户预期。
- iOS 13.4+ 有在边缘 `touchstart` 上 `preventDefault()` 来抑制历史手势的实测做法，但它也会破坏点击、聚焦、滚动和文本选择，只适合游戏/裁剪器等局部表面，不适合《觉路》正文。[S16]

**本应用的推荐策略是避让，不是抢系统手势。** Apple 对手势的指导也要求提供多种操作方式，并尽量让系统边缘手势优先。[S2]

---

## 3. 触控目标、输入与点按细节

### 3.1 尺寸与间距

- Apple HIG：按钮 hit region 至少 **44×44pt**。[S1]
- Material 3：默认目标至少 **48×48 CSS px**；这是跨平台设计参考，不是 iOS 的额外强制要求。[S14]
- WCAG 2.2 AA 的最低要求是 **24×24 CSS px**，并有间距、行内链接等例外；它只能当无障碍底线，不能替代 44px 的舒适触控目标。[S14]

《觉路》建议：所有按钮、标签、关闭图标、存档操作至少 `44×44 CSS px`；主要按钮和章节选项用 48–50px 高；相邻小按钮留约 `8px` 间距。视觉图标可为 20px，但外层按钮仍要 44px。

```css
button,
[role="button"],
.tab,
.icon-button {
  min-width: 44px;
  min-height: 44px;
}

.primary-action {
  min-height: 48px;
}

.button-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
```

### 3.2 iPhone 输入框聚焦自动放大

iPhone Safari 在输入控件计算字号 **小于 16px** 时通常会自动放大页面，失焦后不一定自动缩回。应把字号升到 16px，同时保留用户主动缩放页面的能力。[S18]

```css
input,
textarea,
select {
  font-size: max(16px, 1em);
}

/* 如果桌面确实需要更小字号，至少保证粗指针环境为 16px */
@media (pointer: coarse) {
  input,
  textarea,
  select {
    font-size: 16px;
  }
}
```

对当前模板，`.reflect-box textarea`、`.nb-tools input/select`、`.field input/select/textarea` 都要覆盖。`1rem` 只有在根字号仍为 16px 时才等于 16px，直接写 `max(16px, 1em)` 更稳。

不要使用：

```html
<!-- 不要采用：会损害低视力用户的缩放能力 -->
<meta name="viewport" content="maximum-scale=1, user-scalable=no">
```

### 3.3 双击缩放、点按高亮、文本选择、长按菜单

```css
button,
a,
[role="button"] {
  touch-action: manipulation; /* 保留平移/双指缩放，取消双击缩放等待 */
}

button,
[role="button"],
.tab,
.drag-handle {
  -webkit-user-select: none;
  user-select: none;
}

.control-link,
.control-image {
  -webkit-touch-callout: none; /* 非标准，仅用于作为控件的链接/图片 */
}

html {
  -webkit-tap-highlight-color: transparent;
}

button:active,
[role="button"]:active {
  /* 去掉系统高亮后，必须提供自己的按压反馈 */
  opacity: 0.82;
}

@media (hover: hover) and (pointer: fine) {
  button:hover {
    /* 桌面 hover 放这里，避免 iOS 点完后 hover 粘住 */
  }
}
```

- 当前 viewport 已有 `width=device-width`，WebKit 在初始缩放时本来就会启用快速点按；`touch-action:manipulation` 让控件在其他缩放级别也无需等待双击判定。它不会关闭双指缩放。[S12]
- `-webkit-tap-highlight-color:transparent` 是非标准但 Safari 常用的属性。去掉灰闪后要有 `:active` 反馈。[S19]
- `user-select:none` 只给控件。经文、解释、笔记、备份码和错误信息必须保留选择/复制能力；不要加到 `body`。
- `-webkit-touch-callout:none` 只抑制作为控件的链接/图片长按菜单，不要用于正文。输入框内的复制、粘贴、放大镜应保留。
- 点正文推进前，若 `window.getSelection().toString()` 非空，不应推进，否则桌面选择文字后可能误触课程内容。

---

## 4. 弹窗、全屏层、滚动锁定与键盘

### 4.1 `100dvh`、`100vh`、`100svh` 怎么选

| 单位 | 行为 | 本应用用途 |
|---|---|---|
| `100vh` | 移动 Safari 通常对应较大的布局视口，工具栏展开时可能超出可见区域 | 只作旧浏览器回退 |
| `100dvh` | 随浏览器工具栏展开/收起动态变化 | 应用壳、全屏弹窗、抽屉 |
| `100svh` | 对应工具栏展开时的小视口，较稳定 | 首屏 hero；不希望滚动时重排的内容 |
| `100lvh` | 大视口，接近旧 `vh` 行为 | 本应用基本不需要 |

Safari 15.4 起支持这些新视口单位。[S6]

```css
.modal {
  position: fixed;
  inset: 0;
  height: 100vh;
  height: 100dvh;
  padding:
    max(16px, var(--safe-t))
    max(16px, var(--safe-r))
    max(16px, var(--safe-b))
    max(16px, var(--safe-l));
}

.modal-card {
  max-height: 100%;
  overflow-y: auto;
  overscroll-behavior: contain;
  -webkit-overflow-scrolling: touch;
}

@media (max-width: 720px) {
  .modal {
    padding: 0;
  }

  .modal-card {
    width: 100%;
    height: 100vh;
    height: 100dvh;
    max-height: none;
    border-radius: 0;
    padding:
      calc(16px + var(--safe-t))
      max(14px, var(--safe-r))
      calc(24px + var(--safe-b))
      max(14px, var(--safe-l));
  }
}
```

`dvh` 解决 Safari 工具栏造成的视口变化，**不保证解决软键盘**。iOS 键盘常只缩小 visual viewport，布局视口、`100dvh` 和 fixed 元素的参照仍可能保持原样。[S13]

### 4.2 背景滚动锁定

桌面只设 `overflow:hidden` 往往足够；iOS Safari 的历史行为和弹窗边界滚动并不稳定。可靠模式是：保存 `scrollY` → fixed body → 弹窗内部滚动 → 关闭后恢复样式与滚动位置。[S17]

```js
let scrollLockCount = 0;
let savedScrollY = 0;
let savedBodyStyle = null;

function lockBodyScroll() {
  if (scrollLockCount++ > 0) return;

  savedScrollY = window.scrollY;
  const s = document.body.style;
  savedBodyStyle = {
    position: s.position,
    top: s.top,
    left: s.left,
    right: s.right,
    width: s.width,
    overflow: s.overflow
  };

  Object.assign(s, {
    position: "fixed",
    top: `${-savedScrollY}px`,
    left: "0",
    right: "0",
    width: "100%",
    overflow: "hidden"
  });
}

function unlockBodyScroll() {
  if (scrollLockCount === 0 || --scrollLockCount > 0) return;

  Object.assign(document.body.style, savedBodyStyle);
  savedBodyStyle = null;
  window.scrollTo(0, savedScrollY);
}
```

配套要求：

- 打开弹窗时调用 lock，所有关闭路径都调用 unlock，包括遮罩点击、关闭按钮和 Escape。
- 弹窗内容自身必须 `overflow-y:auto`；不要给整个 `document` 加 `touchmove.preventDefault()`。
- 桌面可用 `html { scrollbar-gutter:stable; }` 减少锁定后滚动条消失造成的横向跳动。
- 打开时把焦点移到弹窗，关闭后还给触发按钮；背景设为 inert 或做焦点圈定。现有模板只切 `hidden`，键盘焦点仍可能留在背景。
- body fixed 与输入框聚焦组合必须在真机测试，避免键盘弹出时页面跳顶。

### 4.3 键盘弹出时保持输入区可见

优先让浏览器把聚焦输入滚入可见区域，弹窗内容保持可滚动。若有必须贴键盘上方的底部工具栏，再用 `visualViewport` 估算遮挡：

```js
const vv = window.visualViewport;

function syncKeyboardInset() {
  const inset = vv
    ? Math.max(0, window.innerHeight - vv.height - vv.offsetTop)
    : 0;
  document.documentElement.style.setProperty("--keyboard-inset", `${inset}px`);
}

vv?.addEventListener("resize", syncKeyboardInset);
vv?.addEventListener("scroll", syncKeyboardInset);
document.addEventListener("focusin", syncKeyboardInset);
document.addEventListener("focusout", syncKeyboardInset);
syncKeyboardInset();
```

```css
.keyboard-aware-footer {
  position: fixed;
  bottom: max(var(--safe-b), var(--keyboard-inset, 0px));
}
```

这是近似布局值，不是专门的 Keyboard API。双指缩放也会改变 visual viewport，因此只在输入聚焦或相关弹窗打开时应用，不要在双指缩放时强行移动整个页面。iOS 的键盘动画期间事件时机也可能滞后，需要真机验收。[S13]

---

## 5. 自定义横滑的实现细节

### 5.1 参数建议

这些是本应用的产品参数，不是 iOS 系统标准：

| 参数 | 建议值 | 目的 |
|---|---:|---|
| 左右边缘 guard | 各 32 CSS px | 避开 Safari 后退/前进 |
| 可选底部 guard | 48 CSS px | 横滑区贴屏幕底时避开 Home 上滑 |
| 方向锁定 slop | 12px | 手指微动不急着判定 |
| 横向位移 | `abs(dx) ≥ 56px` | 降低误翻页 |
| 纵向容差 | `abs(dy) ≤ 40px` | 与纵向滚动区分 |
| 方向比 | 结束时 `abs(dx) ≥ 1.5 × abs(dy)` | 斜滑不翻页 |
| 最长时长 | 600ms | 慢拖正文不视为 swipe |
| 触点 | 仅 primary 单指触摸 | 双指缩放交给浏览器 |

如果实测发现翻章太难触发，可先把横向位移降到 48px；不要先把边缘 guard 降到 10px。阅读应用宁可少触发一次，也不要误翻页。

### 5.2 推荐：Pointer Events + CSS 方向声明

Pointer Events 在 iOS/iPadOS 13 已可用，iPadOS 13.4 又补齐鼠标/触控板场景。WebKit 明确建议采用 Pointer Events，因为鼠标和触控板不会发送 Touch Events。[S9]

```css
.swipe-surface {
  touch-action: pan-y pinch-zoom;
}
```

```js
const surface = document.querySelector(".swipe-surface");
const EDGE = 32;
const BOTTOM_GUARD = 48; // 仅横滑区贴底时需要
const SLOP = 12;
const MIN_DX = 56;
const MAX_DY = 40;
const MAX_MS = 600;

let gesture = null;
let swallowNextClick = false;

surface.addEventListener("pointerdown", (e) => {
  if (e.pointerType !== "touch" || !e.isPrimary || e.button !== 0) return;
  if (e.target.closest("button,a,input,textarea,select,[contenteditable]")) return;

  // 让 Safari 处理左右历史手势；贴底时让系统处理 Home 手势
  if (e.clientX < EDGE || e.clientX > window.innerWidth - EDGE) return;
  if (e.clientY > window.innerHeight - BOTTOM_GUARD) return;

  gesture = {
    id: e.pointerId,
    x: e.clientX,
    y: e.clientY,
    time: performance.now(),
    dx: 0,
    dy: 0,
    axis: null
  };
}, { passive: true });

surface.addEventListener("pointermove", (e) => {
  if (!gesture || e.pointerId !== gesture.id) return;

  gesture.dx = e.clientX - gesture.x;
  gesture.dy = e.clientY - gesture.y;
  const ax = Math.abs(gesture.dx);
  const ay = Math.abs(gesture.dy);

  if (gesture.axis || Math.max(ax, ay) < SLOP) return;

  // 纵向或明显斜向：放弃自定义手势，浏览器继续滚动
  if (ay > ax || ax < ay * 1.25) {
    gesture = null;
    return;
  }

  gesture.axis = "x";
  surface.setPointerCapture?.(e.pointerId);
}, { passive: true });

surface.addEventListener("pointerup", (e) => {
  if (!gesture || e.pointerId !== gesture.id) return;

  const g = gesture;
  gesture = null;
  g.dx = e.clientX - g.x;
  g.dy = e.clientY - g.y;
  const ax = Math.abs(g.dx);
  const ay = Math.abs(g.dy);
  const elapsed = performance.now() - g.time;

  if (g.axis !== "x" || elapsed > MAX_MS) return;
  if (ax < MIN_DX || ay > MAX_DY || ax < ay * 1.5) return;
  if (window.getSelection()?.toString()) return;

  // 当前《觉路》正文有“点击推进”，成功滑动后不能再次触发该 click
  swallowNextClick = true;
  setTimeout(() => { swallowNextClick = false; }, 0);

  if (g.dx > 0) {
    // goPreviousChapter(); 示例占位
  } else {
    // goNextChapter(); 示例占位
  }
}, { passive: true });

surface.addEventListener("pointercancel", () => { gesture = null; });
surface.addEventListener("lostpointercapture", () => { gesture = null; });

surface.addEventListener("click", (e) => {
  if (!swallowNextClick) return;
  swallowNextClick = false;
  e.preventDefault();
  e.stopPropagation();
}, true);
```

这段示例没有在 `pointerdown/move` 上调用 `preventDefault()`，因此不会提前破坏点击、输入聚焦、文本选择和纵向滚动。浏览器接管纵向滚动时可能发 `pointercancel`，必须清理状态。[S8]

如果横滑只是轮播，不需要手写手势：优先 `overflow-x:auto + scroll-snap-type:x mandatory`，让浏览器负责惯性、边界和无障碍。

### 5.3 Touch Events 与 passive listener

只有需要支持很老的 iOS 时才另写 Touch Events fallback；不要同时让 Touch 和 Pointer 两套处理器执行一次滑动。

```js
// 仅观察、不取消默认行为：明确 passive，避免阻塞滚动
element.addEventListener("touchstart", onStart, { passive: true });
element.addEventListener("touchmove", onMove, { passive: true });

// 确实需要 preventDefault 时才使用 passive:false，并检查 cancelable
element.addEventListener("touchmove", (e) => {
  if (e.cancelable && gesture?.axis === "x") e.preventDefault();
}, { passive: false });
```

注意：

- 现代 Safari/Chrome 在 `window`、`document`、`body` 等根级对象上的 `touchstart/touchmove` 默认可能为 passive；其中调用 `preventDefault()` 无效并可能报警。需要取消时必须显式 `{passive:false}`。[S11]
- passive listener 里调用 `preventDefault()` 不会“偶尔有效”，规范上就是不能取消。
- 不要在 `touchstart` 阶段全局 `preventDefault()`，也不要等方向锁定后才开始在 document 上监听并指望阻止滚动；Safari 有事件取消时机问题。
- 优先用 `touch-action` 在触摸开始前声明意图，JS 只做识别。这样性能和滚动行为都更可控。[S8]

---

## 6. 桌面鼠标与键盘兼容

1. **显式导航始终存在。** 左右滑动只是增强；上一章、下一章、课程地图、关闭弹窗都必须可点击。standalone 没有浏览器工具栏，更不能只靠边缘手势。
2. **鼠标拖动不翻页。** Pointer 示例已限定 `pointerType === "touch"`；鼠标仍用于点击和选择文字。
3. **不拦截系统快捷键。** `Alt+Left/Right` 留给浏览器后退/前进，`Cmd/Ctrl+R`、复制粘贴等也不碰。
4. **方向键有上下文。** 仅在无弹窗、焦点不在输入/按钮/链接、没有修饰键、没有文本选择时响应 Left/Right。
5. **Space / Enter 不抢原生按钮。** 当前模板的全局处理器还应排除 `button`、`a`、`[contenteditable]`；否则焦点在按钮上时可能触发两次不同动作。
6. **Escape 只关闭最上层弹窗。** 关闭后恢复触发按钮焦点；Tab 不应进入背景。
7. **保留滚轮和文本选择。** 不注册全局非 passive `wheel/touchmove`，不在 `body` 上 `user-select:none`，不在正文 `pointerdown` 上 `preventDefault()`。
8. **hover 按能力启用。** 使用 `@media (hover:hover) and (pointer:fine)`；触屏和鼠标可在同一设备共存，不用 UA 或屏宽猜测输入方式。

```js
document.addEventListener("keydown", (e) => {
  if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;

  if (!modal.hidden) {
    if (e.key === "Escape") closeModal();
    return;
  }

  if (!(e.target instanceof Element)) return;
  if (e.target.closest("input,textarea,select,button,a,[contenteditable]")) return;
  if (window.getSelection()?.toString()) return;

  if (e.key === "ArrowLeft") {
    // goPreviousChapter();
  } else if (e.key === "ArrowRight") {
    // goNextChapter();
  }
});
```

---

## 7. 真机验收清单

桌面 Chrome 的设备模式不能证明这些行为正确。至少用一台刘海/灵动岛 iPhone，通过 macOS Safari Web Inspector 检查。

- [ ] Safari 竖屏：工具栏展开/收起时，顶栏、正文和底部 toast 不被遮挡。
- [ ] Safari 横屏两个方向：正文与按钮避开左右刘海/圆角，底部 Home 区无关键操作。
- [ ] standalone 默认状态栏样式：顶栏不撞状态栏，页面没有多余的双重顶部留白。
- [ ] 若启用 `black-translucent`：状态栏下背景连续，顶栏内容完整位于安全区。
- [ ] 左边缘返回、右边缘前进可用；从 32px 之外横滑才触发自定义导航。
- [ ] 正文纵滑、双指缩放、长按选择经文、输入框复制粘贴均正常。
- [ ] 每个输入框聚焦不自动放大；键盘弹出时当前输入和完成按钮可见。
- [ ] 弹窗滚动到底不带动背景；关闭后回到原滚动位置，焦点回到触发按钮。
- [ ] 所有小图标按钮实际 hit area 至少 44×44px，快速连点无误触相邻按钮。
- [ ] 桌面鼠标可选择正文；Tab、Enter、Space、Escape、左右方向键和浏览器 Alt+Left/Right 各按预期工作。

调试时可用一个临时探针读取真实安全区，而不是猜机型：

```js
const probe = document.createElement("div");
probe.style.cssText = [
  "position:fixed",
  "visibility:hidden",
  "pointer-events:none",
  "padding:env(safe-area-inset-top,0px) env(safe-area-inset-right,0px) env(safe-area-inset-bottom,0px) env(safe-area-inset-left,0px)"
].join(";");
document.body.appendChild(probe);
console.log({
  safeAreaPadding: getComputedStyle(probe).padding,
  innerHeight: window.innerHeight,
  visualHeight: window.visualViewport?.height,
  visualOffsetTop: window.visualViewport?.offsetTop
});
probe.remove();
```

---

## 来源

- **[S1] Apple HIG — Buttons**：44×44pt hit region、按钮周围留白与按压状态。  
  https://developer.apple.com/design/human-interface-guidelines/buttons
- **[S2] Apple HIG — Gestures**：手势应符合预期、提供多种输入方式；系统边缘手势优先的原则亦见 UIKit 文档。  
  https://developer.apple.com/design/human-interface-guidelines/gestures  
  https://developer.apple.com/documentation/uikit/uiviewcontroller/preferredscreenedgesdeferringsystemgestures
- **[S3] Apple Developer — Positioning content relative to the safe area**：安全区用于避免状态栏、系统条和其他内容遮挡。  
  https://developer.apple.com/documentation/uikit/positioning-content-relative-to-the-safe-area
- **[S4] WebKit — Designing Websites for iPhone X**：`viewport-fit=cover`、四个 `env()`、`max()` 与安全区不是 margin 的替代品。  
  https://webkit.org/blog/7929/designing-websites-for-iphone-x/
- **[S5] Apple Safari HTML Reference — Supported Meta Tags**：standalone 与状态栏 `default/black/black-translucent` 行为。  
  https://developer.apple.com/library/archive/documentation/AppleApplications/Reference/SafariHTMLRef/Articles/MetaTags.html
- **[S6] WebKit — New WebKit Features in Safari 15.4**：新视口单位支持。  
  https://webkit.org/blog/12445/new-webkit-features-in-safari-15-4/
- **[S7] MDN — `env()`**：safe-area 变量、fallback 与 `viewport-fit=cover`。  
  https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/env
- **[S8] MDN — `touch-action` / Pointer Events / pointercancel**：浏览器保留的手势、祖先交集、浏览器接管后取消 pointer。  
  https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/touch-action  
  https://developer.mozilla.org/en-US/docs/Web/API/Pointer_events  
  https://developer.mozilla.org/en-US/docs/Web/API/Element/pointercancel_event
- **[S9] WebKit — Safari 13 / 13.1**：Pointer Events、Visual Viewport 与 iPadOS 鼠标/触控板支持。  
  https://webkit.org/blog/9674/new-webkit-features-in-safari-13/  
  https://webkit.org/blog/10247/new-webkit-features-in-safari-13-1/
- **[S10] MDN / WebKit — Overscroll Behavior**：滚动链、`contain/none`；Safari 16 支持。  
  https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/overscroll-behavior  
  https://webkit.org/blog/13152/webkit-features-in-safari-16-0/
- **[S11] MDN / WebKit — passive listeners**：passive 中 `preventDefault()` 无效；WebKit 根级 touch listener 默认 passive 的变更。  
  https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener  
  https://bugs.webkit.org/show_bug.cgi?id=175869
- **[S12] WebKit — More Responsive Tapping on iOS**：350ms 历史背景、`width=device-width` 快速点按与 `touch-action:manipulation`。  
  https://webkit.org/blog/5610/more-responsive-tapping-on-ios/
- **[S13] MDN / CSSWG / WebKit — Visual Viewport 与键盘**：visual viewport 读数；键盘时 `dvh` 不必然等于可见高度。  
  https://developer.mozilla.org/en-US/docs/Web/API/VisualViewport  
  https://github.com/w3c/csswg-drafts/issues/7194  
  https://bugs.webkit.org/show_bug.cgi?id=265578
- **[S14] W3C WCAG 2.2 / Material 3**：24 CSS px AA 底线与间距例外；48×48 默认触控目标。  
  https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html  
  https://m3.material.io/foundations/layout/grids-spacing/density
- **[S15] 实测设备数据 — Use Your Loaf / safearea.info**：iPhone 14/15 的 47/59/34/21pt 等安全区数据，X 刘海与灵动岛尺寸示例。  
  https://useyourloaf.com/blog/iphone-14-screen-sizes/  
  https://useyourloaf.com/blog/iphone-15-screen-sizes/  
  https://safearea.info/iphone-x  
  https://safearea.info/iphone-14-pro
- **[S16] 实测经验 — 边缘手势**：约 25px 的经验阈值；iOS 13.4+ `touchstart.preventDefault()` 的局部绕过及其副作用；`touch-action` 不能可靠禁止 Safari 历史手势。  
  https://gist.github.com/MartijnHols/709965559cbdb6b241c12e5866941e69  
  https://pqina.nl/blog/blocking-navigation-gestures-on-ios-13-4/  
  https://bugs.webkit.org/show_bug.cgi?id=239416
- **[S17] 实测经验 — iOS 弹窗滚动锁定**：fixed body、保存/恢复滚动位置的成熟做法。  
  https://github.com/willmcpo/body-scroll-lock  
  https://github.com/mui/material-ui/pull/48665
- **[S18] 实测经验 — iOS 输入聚焦放大**：计算字号小于 16px 触发，16px 修复且保留用户缩放。  
  https://defensivecss.dev/tip/input-zoom-safari/  
  https://css-tricks.com/16px-or-larger-text-prevents-ios-form-zoom/
- **[S19] MDN — 非标准 WebKit UI 属性**：tap highlight、user-select；`-webkit-touch-callout` 应只作为局部增强。  
  https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/-webkit-tap-highlight-color  
  https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/user-select  
  https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/-webkit-touch-callout
- **[S20] 实测项目报告 — standalone 边缘返回**：iOS 18.4 主屏幕 Web App 出现系统返回手势，并与应用自绘返回动画叠加。  
  https://github.com/music-assistant/frontend/pull/2606  
  https://github.com/w3c/manifest/issues/1041
