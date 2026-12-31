# 《觉路》导航、History API 与左右滑动调研

> 日期：2026-12-30  
> 范围：只做调研与实施设计，不修改应用代码。  
> 调研对象：`work/app/template.html`。  
> 目标：明确的后退/前进按钮（含禁用态）、左右滑动切页、浏览器/系统返回键一致、桌面与键盘可用、离线单文件可运行。

## 0. 结论先行

建议采用 **“小型 state 路由 + 统一 `goBack()/goForward()` + Pointer Events”**：

- 初始进入时用 `replaceState` 给当前历史项补上应用状态；标题 → 阅读、阅读 → 章末、切换到另一章、打开弹窗用 `pushState`；阅读节点/逐行推进不新增历史项。
- 每个历史项保存很小的 `{ app, version, index, max, view }`。`index` 是当前应用历史位置，`max` 是当前分支最高位置；按钮禁用条件分别为 `index <= 0`、`index >= max`。**不要用 `history.length` 判断能否前进/后退**。[S1][S2][S3]
- 页面内后退/前进只调用 `history.back()/forward()`；浏览器、Android 系统返回、iOS 边缘返回最终都走同一个 `popstate` 渲染入口。`pushState()` 自身不会触发 `popstate`，主动导航后要立即渲染。[S1][S2]
- 弹窗进历史：打开弹窗 `pushState`，返回先关弹窗；菜单 → 地图等弹窗互换用 `replaceState`，避免返回时重开菜单。弹窗内 Tab、筛选、搜索不入栈。
- 手势只映射历史：**右滑 = 后退，左滑 = 前进**；没有目标时不做其他动作，尤其不要把“左滑”暗中变成“下一章”。
- 推荐起始参数：左右边缘各排除 **24 CSS px**；**12 px** 后锁定方向；横向至少 **64 px**，或快速滑动达到 **32 px + 0.5 px/ms**；最终横向位移至少为纵向的 **1.5 倍**。这些是项目建议值，不是 Apple/浏览器标准。
- 使用 Pointer Events 统一触摸、笔、鼠标；`touch-action: pan-y pinch-zoom` 保留纵向滚动和缩放，处理 `pointercancel`。桌面保留按钮和 `Alt+←/→`，不拦截触控板 `wheel`。
- 历史状态只描述“显示哪个视图”；`localStorage` 的学习进度仍是事实源。后退不是撤销，不回滚闻/思/修、选项、卡片或笔记。

---

## 1. 对现有模板的具体观察

现有实现有几个直接影响导航设计的点：

1. `showScreen()`（约 379 行）只切换三个 section 并滚动到顶部；没有路由状态。
2. `startChapter()`（约 503 行）同时修改学习状态、渲染、保存；`fresh=true` 还会清本章部分状态。因此 **不能在 `popstate` 中直接调用 `startChapter(cid, true)`**，否则后退可能变成重读/清状态。
3. `enterNode()`、`revealNext()` 会持续推进节点并保存 `state.positions`；若每个节点都 `pushState`，几十次点击后返回键会显得“失效”——要按几十次才离开本章。
4. `showEnd()`（约 728 行）负责章末渲染；下一章直接调用 `startChapter()`。
5. `openModal()/closeModal()`（约 776–783 行）只切 `hidden`；菜单里会先关菜单再开另一个弹窗。若简单改成“关闭 = `history.back()`、打开 = `pushState()`”，异步历史遍历可能造成竞态，弹窗互换应直接 `replaceState`。
6. `stageCard` 的 click 监听（约 1225 行）会在非表单区域点击时推进正文。滑动结束后浏览器可能仍派发 click，所以必须吞掉滑动后的那一次 click。
7. 现有键盘监听（约 1231 行）在弹窗打开时提前 return，只处理 Escape。`Alt+←/→` 应放在这个提前 return 之前，或整合进同一处理器，否则弹窗打开时快捷键失效。
8. 顶栏已经是 sticky，适合放导航按钮；移动端 HUD 会换到第二行，导航组放品牌之后、菜单之前，不需要悬浮遮住正文。
9. 已有 `body.reduce-motion`，但还应同时响应系统 `@media (prefers-reduced-motion: reduce)`。
10. 当前弹窗是 `div.modal`，尚需完整的 `role="dialog"`、`aria-modal`、焦点圈定与焦点恢复；仅加 ARIA 不会自动产生这些行为。[S12][S13]

---

## 2. History API 导航栈

### 2.1 三种操作的分工

| 操作 | 在《觉路》中何时用 | 是否新增历史项 |
|---|---|---:|
| `history.replaceState(state, "")` | 初始化当前项；修正当前项的 `max`；弹窗 A → 弹窗 B；必要时更新当前视图元数据 | 否 |
| `history.pushState(state, "")` | 标题 → 阅读；阅读 → 章末；切换到不同章节；从基础视图打开弹窗 | 是 |
| `history.back()/forward()` | 页面按钮、快捷键、应用内滑动 | 遍历已有项 |
| `popstate` | 浏览器/系统返回、前进、上述按钮与滑动后的统一恢复入口 | 不新增，纯渲染 |

要点：

- 首次加载的原始历史项没有应用 state，必须先 `replaceState`，否则第一次返回到初始项时 `event.state` 可能为 `null`，无法恢复标题页。[S1]
- `pushState` 的第二个参数传空字符串；本应用不需要改 URL，**省略第三个 `url` 参数**。URL 必须同源；`file://` 下改路径/query 更容易遇到安全限制。[S2][S15]
- state 必须可结构化序列化，且有浏览器大小限制。只存路由，不存章节全文、DOM、函数或整个学习存档。[S2]
- `pushState()` 不触发 `popstate`；所以 `navigate()` 内要“写入历史 + 渲染”，而 `popstate` 内只“读取历史 + 渲染”。[S1][S2]
- `history.length` 是整个标签页会话历史的条目数，包含当前项，也可能包含进入《觉路》之前的页面；它既不是应用 index，也不提供前进项数量。[S3]

### 2.2 `index/max` 模型与按钮禁用态

建议历史项结构：

```js
{
  app: "juelu",
  version: 1,
  index: 2,                 // 当前应用历史项的位置，从 0 开始
  max: 2,                   // 当前分支已知最高 index
  view: {
    screen: "play",        // "title" | "play" | "end"
    chapterId: "v1c01",    // title 时为 null
    modal: null             // null | "map" | "book" | "saves" | ...
  }
}
```

规则：

```text
初始化：       index = 0, max = 0
普通 push：    index = index + 1, max = index
               （浏览器同时截断原 forward 分支）
replace：      index 不变，max 不变
popstate：     index = event.state.index
               max = Math.max(内存 max, event.state.max, index)
               再 replaceState 写回修正后的 max
可后退：       index > 0
可前进：       index < max
```

为什么 `popstate` 后还要把 `max` 写回当前项：

```text
0 标题 → 1 阅读 → 2 章末
后退到 1：旧条目里可能仍存 max=1，但内存知道 max=2
此时 replaceState({...当前项, max:2})
即使马上刷新，前进按钮仍能正确启用
```

这样不必依赖 `sessionStorage`。可选地把 max 也放 sessionStorage 作为冗余，但要捕获存储异常；不要把它作为唯一来源。

示例：

| 当前位置 | index/max | 后退 | 前进 |
|---|---:|---|---|
| 初始标题 | 0/0 | 禁用 | 禁用 |
| 标题 → 阅读 | 1/1 | 可用 | 禁用 |
| 再返回标题 | 0/1 | 禁用 | 可用 |
| 标题重新进入另一章 | 1/1 | 可用 | 禁用（旧前进分支已被截断） |

注意：页面内按钮只遍历“应用内历史”。在 index 0 时页面内后退禁用，但浏览器自身返回仍可能离开《觉路》到外部页面；不应为了留住用户而制造虚假历史项或循环拦截。

### 2.3 统一浏览器/系统返回与页面按钮

```js
function goBack()    { if (canBack())    history.back(); }
function goForward() { if (canForward()) history.forward(); }

window.addEventListener("popstate", (event) => {
  if (!isValidNavState(event.state)) {
    // 防御性兜底：不尝试恢复陌生状态，也不清空学习存档。
    resetNavigationToTitle();
    return;
  }
  applyStateFromHistory(event.state); // 更新 index/max，纯渲染，不再 push
});
```

所有入口必须共用这两个函数：顶栏按钮、Alt 快捷键、右/左滑、弹窗关闭。不要在不同入口分别维护一套“当前页”变量。

### 2.4 刷新恢复与重置策略

推荐策略：**能恢复合法 state 就恢复；否则回到标题，但绝不清除学习进度。**

1. 先读取并校验 `localStorage` 学习存档。
2. 若 `history.state` 是合法的《觉路》状态，恢复其中的 `screen/chapterId/modal` 与 index/max。
3. 阅读页根据 `chapterId` 从 `state.positions[chapterId]` 取节点和行号；历史项不复制整份进度。
4. 若 state 缺失、版本未知、章节 ID 已不存在，则 `replaceState` 为标题根状态 `0/0`。
5. 弹窗也可随刷新恢复；若首版不想恢复弹窗，可在初始化时仅把 `modal` 改为 null 并 `replaceState`，index/max 不变。
6. 浏览器重启后是否恢复整个会话由浏览器决定；MDN 明确指出一些浏览器会把 state 写盘以便恢复，但应用不能承诺所有浏览器都恢复。[S2]

### 2.5 `file://` 单文件注意事项

- 最稳妥的调用是 `history.pushState(state, "")` / `replaceState(state, "")`，**不传第三个 URL**，保持当前文件 URL 完全不变。
- WebKit 曾修复本地文件调用 History API 修改 query/fragment 的问题；不同旧浏览器/嵌入式 WebView 的行为仍可能不同。[S15]
- 初始化时用一次 `try/catch` 做能力检测，后续写入也捕获 `SecurityError`/`DataCloneError`。失败时退化为内存栈，页面按钮和滑动仍可用；但内存栈无法接管浏览器/系统返回，刷新后也会重置导航栈。
- 不要把“启动本地 HTTP 服务”作为普通用户离线打开 HTML 的前置条件。

### 2.6 hash 路由 vs state 路由

| 维度 | state 路由（推荐） | hash 路由 |
|---|---|---|
| 单文件离线 | 不传 URL 时现代浏览器通常可用；仍需 try/catch | 通常最直接，兼容旧环境更有优势 |
| 状态表达 | 可存结构化的 screen/chapter/modal/index/max | 需编码成 `#/play/v1c01?modal=map` 等字符串 |
| 刷新/深链 | 当前 state 可恢复；无 URL 时不能分享视图链接 | 刷新和复制链接天然保留视图 |
| 事件 | `popstate` | 主要用 `hashchange`；遍历时也可能有 `popstate` |
| 副作用 | 不改 URL、不触发锚点滚动 | 可能触发锚点定位/滚动，需避免与真实锚点冲突 |
| index/max | 可直接放 state | 仍需额外 state/sessionStorage，不能只靠 hash 判断 forward |
| 适用结论 | 本应用无需分享深链，优先 | 若实测目标 WebView 的 state API 失败，再作为完整备用路由 |

`pushState/replaceState` 修改 hash 不会触发 `hashchange`；不要混用两套写路由方式，否则很容易重复渲染或重复入栈。[S2][S16]

---

## 3. 视图模型：screen、modal、章节与阅读进度

### 3.1 哪些变化入栈

| 用户动作 | 历史策略 | 理由 |
|---|---|---|
| 标题 → 开始/继续阅读 | push | 明确的新视图 |
| 阅读 → 章末 | push | 可返回阅读，可前进回章末 |
| 章末 → 下一章 | push | 新章节是用户可感知的新页面 |
| 地图选择另一章 | 先把当前 modal 项 replace 为底层视图，再 push 新章 | 返回时回到打开地图前的视图，而不是意外重开地图 |
| 选择当前同一章 | 只关闭地图；不再 push | 避免同一视图重复项 |
| 品牌“回到首页” | 若已在标题则无操作；否则 push 标题 | 与可见视图变化一致 |
| 打开地图/知识本/存档/设置/关于/菜单 | push 一个带 modal 的项 | 返回键优先关闭弹窗 |
| 菜单 → 地图/知识本等 | replace 当前 modal 项 | 返回直接关弹窗，不回到菜单 |
| 知识本 Tab、筛选、搜索、小测答题 | 不入栈 | 属于弹窗内部瞬时 UI |
| 逐行揭示、节点推进、选择回复 | 不 push；学习进度正常 save | 防止历史爆炸 |
| 重读本章 | 若 screen 仍相同，通常 replace/不新增；学习操作与导航分开 | “重读”不是新页面 |
| 读取存档/导入 | 更新学习状态后导航到对应视图；不要恢复旧导航栈 | 存档不是历史快照 |

### 3.2 弹窗与返回键

```text
基础视图 A --打开地图(push)--> A + 地图
A + 地图 --返回--> A                 （只关弹窗）
A --前进--> A + 地图                 （可重开，符合浏览器前进语义）
A + 菜单 --点“知识本”(replace)--> A + 知识本
A + 知识本 --返回--> A               （不经过菜单）
```

关闭按钮、 backdrop、Escape、Android 返回、浏览器返回都调用同一个 `requestCloseModal()`：

```js
function requestCloseModal() {
  if (!currentView.modal) return;
  if (canBack()) goBack();
  else replaceRoute({ ...currentView, modal: null }); // 防御性兜底
}
```

不要在 `popstate` 里再次调用 `history.back()`；此时只需根据目标 state 渲染“弹窗已关闭”。

### 3.3 避免重复入栈与渲染回环

定义稳定的视图比较，不比较学习状态：

```js
function viewKey(v) {
  return [v.screen, v.chapterId || "", v.modal || ""].join("|");
}
function navigate(next, { replace = false } = {}) {
  next = validateAndNormalizeView(next);
  if (viewKey(next) === viewKey(currentView)) return false;
  // replace 或 push，然后 renderRoute(next)
}
```

最重要的架构约束：

```text
用户动作 → navigate() → 写历史 → renderRoute()
浏览器遍历 → popstate → renderRoute()
renderRoute() 永远不再调用 navigate()/pushState()
```

同时把现有 `startChapter()` 拆成概念上的两层（以下是设计，不要求本次改代码）：

- **动作层**：决定是否 fresh、是否修改学习状态、调用 `navigate()`。
- **渲染层**：根据 chapterId 和已保存 position 渲染，不清 flags、不发卡、不加统计、不再次入栈。

### 3.4 历史状态与保存进度的关系

- `history.state`：小型、临时的“视图地址”。
- `localStorage.state`：长期学习事实源，包括 `positions/flags/chosen/reflect/doneChapters/stats/cards`。
- 后退到旧章节时，从该章保存的 position 继续显示；**不回滚后续获得的知识卡和统计**。
- 若产品需要“撤销选择”，应另做明确的撤销功能，不要借用浏览器返回。
- 清空进度后可回标题并重建当前导航根，但浏览器不提供清空整个会话历史的 API；旧条目的路由必须经校验，且不得重新生成已删除的学习数据。

---

## 4. 左右滑动手势

### 4.1 建议阈值（首版可直接采用）

| 参数 | 建议值 | 说明 |
|---|---:|---|
| 左右边缘避让 | 各 **24 CSS px** | 从边缘开始交给系统/浏览器；这是工程值，不是 Apple 官方数值 |
| 最小方向锁定位移 | **12 px** | 小于它不判方向，保留点击与轻微抖动 |
| 横向锁定 | `abs(dx) > 1.25 × abs(dy)` | 到 12 px 后才判断 |
| 纵向放弃 | 非上述横向占优即取消 | 斜向手势宁可滚动，不误切页 |
| 普通成功距离 | **64 px** | 慢速、明确横滑也可成功 |
| 快速成功距离 | **32 px** | 还需满足速度与最终方向比 |
| 快速速度 | **0.5 px/ms** | 以总位移/总时长估算即可 |
| 快速路径最长时长 | **500 ms** | 防止很慢的短拖被速度路径误判 |
| 最终方向比 | `abs(dx) >= 1.5 × abs(dy)` | 抬指时再校验一次 |
| 指针数量 | 仅主指针/单指 | 多指、缩放直接取消 |

判定采用“普通距离 OR 快速滑动”：

```js
const enough =
  absDx >= 64 ||
  (absDx >= 32 && dt <= 500 && absDx / Math.max(dt, 1) >= 0.5);
const horizontal = absDx >= 1.5 * absDy;
```

这些值比 Hammer.js 的通用 swipe 默认值（threshold 10、velocity 0.3 px/ms）更保守，因为《觉路》有纵向长文、正文点击推进和文本选择，误触成本更高。[S17] 上线前应在 iPhone 小屏、iPad、Android 与桌面各测一次，再只调整常量，不改识别流程。

### 4.2 方向与行为

- `dx > 0`（手指向右）→ `goBack()`。
- `dx < 0`（手指向左）→ `goForward()`。
- 对应按钮禁用时，手势也不执行导航；不要改成下一章、关闭弹窗或推进正文。
- 首版建议“抬指后离散触发”，不做跟手拖拽，实现更稳，也符合 Apple 对离散 swipe 的说明。[S7]
- 一次手势最多导航一次；等待 `popstate` 前忽略新的手势，避免快速连滑跳过多个视图。

### 4.3 与滚动、点击、选择、按钮的冲突处理

1. **纵向滚动**：在 `main` 上预设 `touch-action: pan-y pinch-zoom`；纵向占优就放弃，收到 `pointercancel` 就清理，不导航。[S4][S5]
2. **点击**：未达 12 px 不拦截；一旦识别为横向拖动，吞掉随后一次 click。否则现有 `stageCard` 会把切页同时当“继续”。
3. **文本选择**：鼠标拖拽若产生非折叠选区，取消导航；不要对 `pointerdown` 一律 `preventDefault`，否则会破坏选择和表单。
4. **交互控件**：起点位于 `button,a,input,textarea,select,summary,[contenteditable],[role=button],.no-swipe` 时不识别。顶栏导航按钮自身也不触发滑动。
5. **弹窗**：弹窗在 `main` 之外，且识别器额外检查 `modal.hidden`；弹窗内横滑只操作弹窗内容，不切底层视图。
6. **多指/缩放**：只接受 `e.isPrimary`；第二指出现或 `pointercancel` 时放弃。保留 `pinch-zoom`，不要使用全局 `touch-action:none`，以免破坏缩放可访问性。[S4]
7. **边缘**：起点 `clientX < 24` 或 `clientX > innerWidth - 24` 时不启动自定义触摸识别。系统边缘返回仍可能触发，这是预期行为。

### 4.4 Pointer Events、Touch Events 与 passive

**首选 Pointer Events。** 它用一套模型覆盖鼠标、触摸和笔，并提供 `pointerType`、`pointerId`、`isPrimary`、`pointercancel`。[S5][S6]

- 监听 `pointerdown/move/up/cancel`，按 `pointerId` 跟踪一个手势。
- 横向锁定后可 `setPointerCapture(pointerId)`，保证指针移出元素仍收到 up；不需要在 down 时立刻捕获。
- 浏览器接管滚动/缩放时可能发送 `pointercancel`，必须视为取消而不是成功。[S5]
- `touch-action` 在 gesture 开始前由浏览器计算，开始后再改 CSS 对本次手势无效；所以静态写好 `pan-y pinch-zoom`。[S4]
- Pointer Events 方案主要靠 `touch-action` 声明浏览器行为，不靠每次 move 的 `preventDefault()`。

**Touch Events 只作为旧环境回退。** 不要同时注册 Pointer 和 Touch 两套识别器，否则一次触摸可能导航两次。回退时用 `touch.identifier` 跟踪单指，并处理 `touchcancel`。

passive 注意：

- `passive:true` 的监听器调用 `preventDefault()` 无效并可能产生警告。[S8]
- 在 `Window/Document/documentElement/body` 上，`touchstart/touchmove`（以及 wheel）未显式指定 passive 时，浏览器可能默认按 passive 处理；需要取消默认行为的 Touch 回退必须显式 `{ passive:false }`。[S8]
- 推荐 `touchstart` 保持 `{ passive:true }`；`touchmove` 若必须阻止横向默认行为则 `{ passive:false }`，且只在已锁定横向、`event.cancelable` 时调用 `preventDefault()`。纵向路径不要阻止滚动。
- 不要为了“保险”在 document 上全局非 passive 拦截所有 touchmove，这会损害滚动性能与可用性。

### 4.5 鼠标拖拽与触控板

- Pointer Events 可同时支持鼠标左键拖拽，但桌面首版以按钮和快捷键为主；鼠标路径必须排除控件并检测文本选择。
- 触摸/笔启用 24 px 边缘避让；鼠标可沿用同一规则，减少分支差异。
- **不监听触控板 `wheel` 来实现切页。** 横向 wheel 既可能是正常滚动，也可能已是浏览器后退/前进；自定义累加器容易双重导航。浏览器自己的触控板历史手势会自然进入 `popstate`。
- WebKit 对 `overscroll-behavior-x`、`touch-action:none` 与历史滑动的处理曾有专门问题和变化，不能保证靠 CSS 禁止 Safari 的历史手势；必须实机测试，而不是宣称可完全接管。[S18][S19]

---

## 5. 后退/前进按钮 UI 与桌面快捷键

### 5.1 放置与尺寸

推荐放在现有 sticky `#topbar` 内，**品牌之后、HUD/菜单之前**：

```html
<nav class="history-nav" aria-label="视图导航">
  <button id="navBack" type="button"
          aria-label="后退到上一视图" aria-keyshortcuts="Alt+ArrowLeft"
          title="后退（Alt+←）" disabled aria-disabled="true">←</button>
  <button id="navForward" type="button"
          aria-label="前进到下一视图" aria-keyshortcuts="Alt+ArrowRight"
          title="前进（Alt+→）" disabled aria-disabled="true">→</button>
</nav>
```

理由：

- 顶栏已吸顶，不遮正文、选项或章末按钮；比左右悬浮按钮更适合长文。
- 两个按钮至少 **44×44 CSS px**，间距 4–8 px。Apple HIG 对通用按钮建议至少 44×44 pt 的命中区域；Web 中可用 44 CSS px 作为对应实现目标。[S14]
- 移动端保留图标，桌面可用 title 提示快捷键；图标按钮必须有 aria-label。
- 不建议把前进/后退放在底部悬浮：会遮挡“继续”、与 iOS Home 指示区域竞争，也增加安全区处理。

### 5.2 禁用态

原生 `<button disabled>` 优先，因为它会真正阻止点击并移出 Tab 顺序；`aria-disabled` 可同步用于明确语义和样式钩子，但单独使用它不会禁用功能。[S9][S10]

```js
function syncNavButtons() {
  const backOff = !canBack();
  const forwardOff = !canForward();
  navBack.disabled = backOff;
  navForward.disabled = forwardOff;
  navBack.setAttribute("aria-disabled", String(backOff));
  navForward.setAttribute("aria-disabled", String(forwardOff));
}
```

在初始化、push/replace、每次 popstate 后都调用。若希望禁用按钮仍可被 Tab 发现，可改用 `aria-disabled` + JS 拦截而不用 native disabled，但本应用没有必要增加这套复杂度。

### 5.3 键盘

- `Alt+ArrowLeft` → 后退；`Alt+ArrowRight` → 前进。
- 只在对应操作可用时 `preventDefault()` 并调用统一导航函数，避免浏览器原生快捷键又执行一次。
- 输入框、textarea、select、contenteditable 中不拦截；带 Ctrl/Meta/Shift 的组合不拦截。
- 弹窗打开时 Alt+← 仍应通过历史返回关闭弹窗，所以要放在现有“modal 打开则 return”的逻辑之前。
- **不绑定裸 `ArrowLeft/ArrowRight`**：它们应保留给滚动、光标、控件和屏幕阅读器。现有空格/回车推进正文保持不变。
- macOS 用户也可使用浏览器自身的前进/后退快捷键；不要为了统一而覆盖 Cmd+方向键等文本编辑组合。

---

## 6. 可访问性

### 6.1 名称、状态与提示

- 两个按钮使用原生 button、明确 `aria-label`、`aria-keyshortcuts`、disabled/aria-disabled。
- 添加一个视觉隐藏的 `role="status" aria-live="polite" aria-atomic="true"`，在导航完成后提示一次，例如“已返回标题页”“已进入第一章：……”“已关闭课程地图”。
- 不要在 pointermove 每一帧播报；只播报最终视图。
- 更新 `document.title` 与当前章节，方便浏览器历史和辅助技术识别。
- 保留清晰的 `:focus-visible`，不能只用 hover 表达可用性。

### 6.2 焦点管理

基础视图切换后：

- 给当前 screen 的 `h1/h2` 添加 `tabindex="-1"`，渲染完成后 `focus({preventScroll:true})`；首次页面加载不要主动抢焦点。
- 对按钮、键盘、滑动和 popstate 使用同一焦点策略；焦点失败时回退到当前 screen 容器。
- 当前 `showScreen()` 总是滚到顶部，首版可保持“新视图到顶部”的简单规则。若以后要恢复每个历史项的 scrollY，应设 `history.scrollRestoration = "manual"` 并自行保存/恢复，不要同时依赖浏览器自动恢复。[S20]

弹窗：

- 容器使用 `role="dialog" aria-modal="true" aria-labelledby="modalTitle"`；也可未来迁移到原生 `<dialog>.showModal()`。
- 打开时记录触发元素，焦点移到弹窗标题（`tabindex=-1`）或关闭按钮；Tab/Shift+Tab 圈定在弹窗内，背景设为 inert。
- 关闭后焦点回到触发按钮；若该按钮已因视图切换消失，则聚焦新视图标题。
- Escape 与返回键都走 `requestCloseModal()`。
- W3C APG 明确要求：打开时焦点进入、Tab 圈定、Escape 关闭、关闭后返回触发元素；`aria-modal` 本身不会实现这些行为。[S12][S13]

### 6.3 动画与 reduced motion

- 首版甚至可以不加滑动动画，直接切换最稳。
- 若加，仅做 160–200ms、12–16px 的小幅 opacity/transform；不要大幅横移整屏或跟手视差。
- 同时尊重应用内 `settings.reduceMotion` 和系统媒体查询；减少动效时取消动画，但保留即时导航和焦点/状态提示。[S11]

---

## 7. 关键代码骨架（JS 伪代码，接近可实现）

以下骨架强调控制流，不要求本次直接套入模板。`renderRoute()` 是应用需要提供的纯渲染适配层。

### 7.1 历史栈与按钮

```js
const NAV_APP = "juelu";
const NAV_VERSION = 1;
let nav = null; // { index, max, view }

function packNav(n) {
  return {
    app: NAV_APP, version: NAV_VERSION,
    index: n.index, max: n.max, view: n.view
  };
}
function validNavState(s) {
  return !!s && s.app === NAV_APP && s.version === NAV_VERSION &&
    Number.isInteger(s.index) && s.index >= 0 &&
    Number.isInteger(s.max) && s.max >= s.index &&
    validView(s.view);
}
function canBack()    { return !!nav && nav.index > 0; }
function canForward() { return !!nav && nav.index < nav.max; }

function renderAndSync({ initial = false, announce = true } = {}) {
  renderRoute(nav.view, { initial }); // 纯渲染；绝不 push/replace
  document.title = titleForView(nav.view);
  syncNavButtons();
  finishNavigation(); // 解除手势的 navigationPending，并清看门狗
  if (!initial) focusViewOrModal(nav.view);
  if (announce && !initial) announceRoute(nav.view);
}

function navigate(nextView, { replace = false } = {}) {
  nextView = validateAndNormalizeView(nextView);
  if (viewKey(nextView) === viewKey(nav.view)) return;

  if (replace) {
    nav = { ...nav, view: nextView };
    history.replaceState(packNav(nav), "");
  } else {
    const next = {
      index: nav.index + 1,
      max: nav.index + 1,       // 截断 forward 分支
      view: nextView
    };
    history.pushState(packNav(next), ""); // 不改 URL
    nav = next;
  }
  renderAndSync();
}

function goBack() {
  if (!canBack()) return;
  beginHistoryTraversal();
  history.back();
}
function goForward() {
  if (!canForward()) return;
  beginHistoryTraversal();
  history.forward();
}

window.addEventListener("popstate", (event) => {
  if (!validNavState(event.state)) {
    resetNavigationToTitle(); // 内部 replace 为 0/0；不清 localStorage
    return;
  }
  const max = Math.max(nav ? nav.max : 0, event.state.max, event.state.index);
  nav = { index: event.state.index, max, view: event.state.view };

  // 把高水位写回当前项，保证“后退后刷新”仍知道有 forward。
  if (max !== event.state.max) {
    history.replaceState(packNav(nav), "");
  }
  renderAndSync();
});

function initNavigation() {
  loadLearningStateFirst();
  if (validNavState(history.state)) {
    nav = {
      index: history.state.index,
      max: history.state.max,
      view: history.state.view
    };
  } else {
    nav = {
      index: 0, max: 0,
      view: { screen: "title", chapterId: null, modal: null }
    };
    history.replaceState(packNav(nav), "");
  }
  renderAndSync({ initial: true, announce: false });
}
```

`file://` 降级包装：

```js
let historyMode = "native";
function safeWriteHistory(kind, state) {
  try {
    history[kind](state, ""); // kind: pushState / replaceState
    return true;
  } catch (err) {
    historyMode = "memory";
    return false;
  }
}
// memory 模式：stack = [state...]，index/max 同样维护；
// goBack/goForward 改为修改内存 index 并 renderAndSync()。
// 明确限制：系统/浏览器返回无法由内存栈接管，刷新后导航栈重置。
```

实际实现中应让 `navigate/init/popstate` 都通过同一 adapter，而不是 native 写一半后才零散降级。若初始化 native 检测失败，直接从内存根栈开始。

### 7.2 弹窗与章节动作

```js
function openModalRoute(kind) {
  const next = { ...nav.view, modal: kind };
  // 已有一个弹窗时互换，不让返回键重开菜单。
  navigate(next, { replace: !!nav.view.modal });
}

function requestCloseModal() {
  if (!nav.view.modal) return;
  if (canBack()) goBack();
  else navigate({ ...nav.view, modal: null }, { replace: true });
}

function chooseChapterFromMap(chapterId) {
  if (nav.view.screen === "play" && nav.view.chapterId === chapterId) {
    requestCloseModal();
    return;
  }
  if (nav.view.modal) {
    // 同步 replace 当前 modal 项，避免 close=back 与紧接 push 的竞态。
    navigate({ ...nav.view, modal: null }, { replace: true });
  }
  navigate({ screen: "play", chapterId, modal: null });
}

function renderRoute(view, options) {
  // title：refreshTitle + showScreen("title")
  // play：state.current = view.chapterId；读取 positions[chapterId] 后纯渲染
  // end：纯渲染该章章末；不重复发放统计/卡片
  // modal：按 kind 调用对应 renderer；null 则隐藏
  // 不调用 startChapter(cid, true)，不调用 navigate()
}
```

### 7.3 Pointer Events 手势识别

```js
const SWIPE = {
  edge: 24,
  slop: 12,
  distance: 64,
  fastDistance: 32,
  fastVelocity: 0.5, // px/ms
  fastMaxTime: 500,
  lockRatio: 1.25,
  finalRatio: 1.5
};
const surface = document.querySelector("main");
let gesture = null;
let suppressNextClick = false;
let navigationPending = false;
let navigationWatchdog = 0;

function beginHistoryTraversal() {
  navigationPending = true;
  clearTimeout(navigationWatchdog);
  navigationWatchdog = setTimeout(finishNavigation, 500);
}
function finishNavigation() {
  navigationPending = false;
  clearTimeout(navigationWatchdog);
}

function isExcludedStart(target) {
  return target.closest(
    'button,a,input,textarea,select,summary,[contenteditable],' +
    '[role="button"],.no-swipe'
  );
}
function swallowFollowingClick() {
  suppressNextClick = true;
  setTimeout(() => { suppressNextClick = false; }, 0);
}

surface.addEventListener("pointerdown", (e) => {
  if (!e.isPrimary || navigationPending || !modal.hidden) return;
  if (e.pointerType === "mouse" && e.button !== 0) return;
  if (isExcludedStart(e.target)) return;
  if (e.clientX < SWIPE.edge || e.clientX > innerWidth - SWIPE.edge) return;

  gesture = {
    id: e.pointerId, x0: e.clientX, y0: e.clientY, t0: e.timeStamp,
    dx: 0, dy: 0, axis: null
  };
});

surface.addEventListener("pointermove", (e) => {
  const g = gesture;
  if (!g || e.pointerId !== g.id) return;
  g.dx = e.clientX - g.x0;
  g.dy = e.clientY - g.y0;
  const ax = Math.abs(g.dx), ay = Math.abs(g.dy);

  if (!g.axis && Math.max(ax, ay) >= SWIPE.slop) {
    if (ax > ay * SWIPE.lockRatio) {
      g.axis = "x";
      surface.setPointerCapture?.(e.pointerId);
    } else {
      gesture = null; // 纵向或斜向：交给滚动
      return;
    }
  }
  if (g.axis === "x") {
    const selection = window.getSelection();
    if (selection && !selection.isCollapsed) gesture = null;
  }
});

surface.addEventListener("pointerup", (e) => {
  const g = gesture;
  gesture = null;
  if (!g || e.pointerId !== g.id || g.axis !== "x") return;

  const ax = Math.abs(g.dx), ay = Math.abs(g.dy);
  const dt = Math.max(1, e.timeStamp - g.t0);
  const velocity = ax / dt;
  const enough = ax >= SWIPE.distance ||
    (ax >= SWIPE.fastDistance && dt <= SWIPE.fastMaxTime &&
     velocity >= SWIPE.fastVelocity);
  const horizontal = ax >= ay * SWIPE.finalRatio;

  // 横向拖动即使未达导航阈值，也不应再触发 stageCard 的“点击继续”。
  if (ax >= SWIPE.slop) swallowFollowingClick();
  if (!enough || !horizontal) return;

  const direction = g.dx > 0 ? "back" : "forward";
  if (direction === "back") goBack();
  else goForward(); // goForward 内部会检查 canForward
});

surface.addEventListener("pointercancel", () => { gesture = null; });

// 捕获阶段吞掉 swipe 后的 click，必须先于 stageCard 的冒泡监听。
document.addEventListener("click", (e) => {
  if (!suppressNextClick) return;
  suppressNextClick = false;
  e.preventDefault();
  e.stopPropagation();
}, true);

```

`goBack()/goForward()` 在遍历前启动 500ms 看门狗，`renderAndSync()` 在 popstate 渲染后解除锁定；若浏览器异常地没有给出事件，看门狗会恢复手势。`pointerup` 后浏览器会自动释放 pointer capture，无需再用 `lostpointercapture` 清空手势。

### 7.4 键盘

```js
document.addEventListener("keydown", (e) => {
  const target = e.target;
  if (target.closest('input,textarea,select,[contenteditable]')) return;
  if (!e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;

  if (e.key === "ArrowLeft" && canBack()) {
    e.preventDefault();
    goBack();
  } else if (e.key === "ArrowRight" && canForward()) {
    e.preventDefault();
    goForward();
  }
  // 其余逻辑再接现有 Escape / Space / Enter 处理。
});
```

---

## 8. CSS 骨架

```css
/* 顶栏内，不使用悬浮覆盖正文 */
.history-nav {
  display: flex;
  gap: 6px;
  flex: 0 0 auto;
}
.history-nav button {
  width: 44px;
  height: 44px;
  padding: 0;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--paper2);
  color: var(--accent);
  font-size: 20px;
  line-height: 1;
  touch-action: manipulation;
}
.history-nav button:hover:not(:disabled) {
  border-color: var(--accent2);
  background: #fff8ea;
}
.history-nav button:disabled,
.history-nav button[aria-disabled="true"] {
  opacity: .38;
  cursor: not-allowed;
  color: var(--muted);
  background: transparent;
  box-shadow: none;
  transform: none;
}
.history-nav button:focus-visible {
  outline: 3px solid var(--accent2);
  outline-offset: 2px;
}

/* 只保留纵向平移和双指缩放；不要全局 touch-action:none */
main {
  touch-action: pan-y pinch-zoom;
}
/* 弹窗是独立滚动区，不参与底层切页 */
.modal, .modal-card {
  touch-action: pan-y pinch-zoom;
}

.sr-only {
  position: absolute;
  width: 1px; height: 1px;
  padding: 0; margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

/* 可选：仅导航完成后的小幅过渡，不做跟手大动画 */
.screen.nav-enter {
  animation: nav-enter 180ms ease-out;
}
@keyframes nav-enter {
  from { opacity: .72; transform: translateX(12px); }
  to   { opacity: 1;   transform: none; }
}

body.reduce-motion .screen.nav-enter {
  animation: none !important;
}
@media (prefers-reduced-motion: reduce) {
  .screen.nav-enter { animation: none !important; }
}

@media (max-width: 720px) {
  .history-nav { gap: 4px; }
  .history-nav button { width: 44px; height: 44px; }
  /* 沿用现有 HUD 第二行；导航组留在品牌与菜单之间 */
}
```

---

## 9. 常见坑与规避清单

1. **初始项没有 state**：首次返回到标题时无法恢复。初始化必须 `replaceState`。[S1]
2. **用 `history.length` 控制按钮**：它包含外部页面且无法表示 forward 分支。只用应用 index/max。[S3]
3. **在 `popstate` 里再 push**：会形成回环或重复项。popstate 只纯渲染。
4. **每个阅读节点都 push**：返回键需要几十次才离开本章。逐行/节点只保存学习进度，不新增视图历史。
5. **后退调用 `startChapter(cid, true)`**：可能清 flags/choices，破坏“导航不等于撤销”。
6. **把完整学习 state 塞入 history.state**：体积大、有序列化限制，还会让旧历史快照与当前存档冲突。[S2]
7. **弹窗 close=back 后立即 open=push**：历史遍历异步，容易竞态。弹窗互换用 replace；地图选章先 replace 掉 modal，再 push 新章。
8. **同一视图重复 push**：点击当前章、重复打开同一弹窗会产生“假返回”。用 `viewKey` 去重。
9. **滑动后触发正文 click**：切页同时推进一行。捕获阶段吞掉随后一次 click。
10. **未处理 `pointercancel`**：浏览器接管纵向滚动后仍可能误切页。cancel 必须放弃。[S5]
11. **passive 监听器里 preventDefault**：无效并可能警告；Touch 回退显式设置 passive，且只在横向锁定后取消。[S8]
12. **全局 `touch-action:none`**：破坏纵向滚动/双指缩放，也不能保证禁止 iOS/Safari 历史手势。使用 `pan-y pinch-zoom`。[S4][S19]
13. **与 iOS 边缘返回争抢**：系统手势优先，Web 页面没有可靠 API 全面接管；左右各留 24 px，并接受系统返回仍会发生。[S7][S18]
14. **弹窗内滑动误触底层**：弹窗打开时禁用手势，监听表面限定在 main。
15. **鼠标拖动选中文本却切页**：排除交互控件，检测 selection；桌面始终有按钮/键盘替代。
16. **触控板双重导航**：不自定义 wheel 切页；让浏览器历史手势进入 popstate。
17. **只设置 `aria-disabled`**：看起来禁用但仍能点击。原生 button 同时设置 disabled。[S9]
18. **弹窗只加 `aria-modal`**：不会自动圈定焦点或让背景 inert。必须实现行为，或用原生 dialog。[S12][S13]
19. **快捷键被现有 modal return 吃掉**：Alt 导航处理放在 modal 提前 return 之前。
20. **忽略系统减少动效**：除应用设置外，加 `prefers-reduced-motion`；减少动效不等于禁用手势。[S11]
21. **后退后刷新导致前进误禁用**：popstate 时把内存高水位 max replace 回当前历史项。
22. **试图阻止根历史离开应用**：index 0 的浏览器返回可能离开，属于正常浏览器行为，不应堆假历史项困住用户。

---

## 10. 验收/实机测试矩阵

| 场景 | 预期 |
|---|---|
| 初次打开标题页 | 后退、前进均禁用 |
| 标题 → 阅读 → 章末 | index 依次 0/1/2；按钮状态正确 |
| 浏览器返回、页面后退、Android 返回 | 三者显示同一目标视图 |
| 阅读页打开地图后返回 | 只关闭地图，不离开阅读页 |
| 关闭地图后前进 | 重新打开同一地图 |
| 菜单 → 知识本 → 返回 | 直接关闭知识本，不回到菜单 |
| 地图选择另一章后返回 | 回到打开地图前的底层视图，不重复入栈 |
| 连续点击当前章 | 不产生重复历史项 |
| 后退后再进入不同章 | 原 forward 分支被截断，前进禁用 |
| 后退后立刻刷新 | max 已写回，前进仍可用 |
| 逐行推进 20 次后返回 | 一次返回离开当前基础视图，而非逐行撤销 |
| 后退到旧章节 | 阅读位置可恢复；统计、卡片、笔记不回滚 |
| 纵向滚动/斜向滚动 | 不切页，正常滚动 |
| 横向慢滑 ≥64px | 按方向后退/前进一次 |
| 快速横滑 ≥32px、≥0.5px/ms、≤500ms | 成功一次 |
| 横向拖动但未达阈值 | 不切页，也不触发正文“继续” |
| 起点距屏幕左右边缘 <24px | 不启动应用自定义手势 |
| 弹窗内横滑 | 不切底层视图 |
| 鼠标选择正文 | 不导航，保留选区 |
| 按钮/输入框/textarea 上拖动 | 不触发切页 |
| 双指缩放、pointercancel | 取消手势，不导航 |
| Alt+←/→ | 与按钮一致；输入控件中不拦截 |
| VoiceOver/TalkBack | 按钮名称和禁用态可读；视图/弹窗焦点合理 |
| 系统减少动效 + 应用减少动效 | 无滑动动画，功能与提示仍正常 |
| `file://` 的 Safari/Chrome/Firefox | state 写入失败时进入内存降级，不白屏、不影响存档 |

---

## 11. 来源

- **[S1] MDN — Working with the History API**：SPA 的 push/replace/popstate 模式；初始项需 replaceState。  
  https://developer.mozilla.org/en-US/docs/Web/API/History_API/Working_with_the_History_API
- **[S2] MDN — History.pushState()**：state 可序列化及大小限制、URL 同源、省略 URL 时使用当前 URL、与 hash 的差异。  
  https://developer.mozilla.org/en-US/docs/Web/API/History/pushState
- **[S3] MDN — History.length**：会话历史条目总数，包含当前页。  
  https://developer.mozilla.org/en-US/docs/Web/API/History/length
- **[S4] MDN — CSS touch-action**：pan-y、pinch-zoom、pointercancel、手势开始前计算、全局 none 的缩放可访问性问题。  
  https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/touch-action
- **[S5] MDN — pointercancel**：浏览器接管平移/缩放、多指、方向变化等会取消指针序列。  
  https://developer.mozilla.org/en-US/docs/Web/API/Element/pointercancel_event
- **[S6] MDN — Pointer Events**：统一鼠标、笔、触摸模型。  
  https://developer.mozilla.org/en-US/docs/Web/API/Pointer_events
- **[S7] Apple HIG / Developer — Gestures、Handling swipe gestures、系统边缘手势**：提供非手势替代、避免与熟悉手势冲突；离散 swipe 适合结果明确的快速动作；系统边缘手势通常优先。  
  https://developer.apple.com/design/human-interface-guidelines/gestures  
  https://developer.apple.com/documentation/uikit/handling-swipe-gestures  
  https://developer.apple.com/documentation/uikit/uiviewcontroller/preferredscreenedgesdeferringsystemgestures
- **[S8] MDN — EventTarget.addEventListener()**：passive 语义及 Window/Document/body 上 touchstart/touchmove 的默认被动行为。  
  https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener
- **[S9] MDN — aria-disabled**：只表达语义，不会自动抑制功能或改变焦点。  
  https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-disabled
- **[S10] MDN — HTML disabled**：原生控件禁用、不可聚焦及事件行为。  
  https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/disabled
- **[S11] MDN — prefers-reduced-motion**：尊重系统减少非必要运动的设置。  
  https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion
- **[S12] W3C WAI-ARIA APG — Modal Dialog Pattern**：焦点进入、Tab 圈定、Escape、焦点返回、dialog/aria-modal/label。  
  https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/
- **[S13] MDN — aria-modal**：ARIA 只改变辅助技术呈现，不自动实现 modal 行为。  
  https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-modal
- **[S14] Apple HIG — Buttons**：一般按钮命中区域至少 44×44 pt。  
  https://developer.apple.com/design/human-interface-guidelines/buttons
- **[S15] WebKit Bug 183028 — pushState/replaceState on local file**：本地 file URL 的 History API 安全限制与修复背景。  
  https://bugs.webkit.org/show_bug.cgi?id=183028
- **[S16] MDN — hashchange**：fragment 改变时触发；pushState/replaceState 改 hash 不触发 hashchange。  
  https://developer.mozilla.org/en-US/docs/Web/API/Window/hashchange_event
- **[S17] Hammer.js — Swipe recognizer（常见实践参照）**：默认 threshold 10、velocity 0.3 px/ms；本文采用更保守的阅读应用阈值。  
  https://hammerjs.github.io/recognizer-swipe/
- **[S18] WebKit Bug 240183 / Changeset 291497**：Safari 横向历史滑动与 overscroll-behavior 的兼容背景。  
  https://bugs.webkit.org/show_bug.cgi?id=240183  
  https://trac.webkit.org/changeset/291497/webkit/
- **[S19] WebKit Bug 239416 — touch-action:none 与 page change gestures**：不能假定 touch-action 能禁止所有页面历史手势。  
  https://bugs.webkit.org/show_bug.cgi?id=239416
- **[S20] MDN — History.scrollRestoration**：auto/manual 的滚动恢复控制。  
  https://developer.mozilla.org/en-US/docs/Web/API/History/scrollRestoration

> 注：24 px 边缘、12 px 方向锁、64/32 px、0.5 px/ms、1.5 方向比均为本项目首版建议值，并非 MDN、WebKit 或 Apple 的规定；应以实机误触率为准微调。Apple 的 44×44 pt 是原生按钮命中区域指导，Web 骨架采用 44×44 CSS px 作为对应目标。
