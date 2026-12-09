# 飞机大战 · Plane War

一款单文件 HTML5 Canvas 纵版射击游戏：零依赖、零构建，`index.html` 打开即玩。

**在线试玩 / Play online:** https://baiyu98.one/games/planewar/

![share](share.jpg)

## 玩法与内容

- 18 个关卡推进，多名 BOSS：重炮机、蜂群机、引力之喉、双生核心……
- 4 架可选战机：流浪者 / 疾风 / 堡垒 / 幻影
- 4 种主武器：标准弹（平行曳光弹流）、贯穿激光（脉冲光柱）、追踪导弹、散弹炮（扇形霰弹）
- 专武「紫色闪电」：持续光束 + 电弧链跳跃，拾取升级可进化 Lv1 → Lv3 形态
- 遗物系统、精英怪、深渊难度与随机事件
- 全网排行榜 + 本地排行榜双榜

## 操作

- 桌面：鼠标拖动或键盘移动
- 移动端：触摸拖动
- 武器自动开火，专注走位与拾取

## 运行

直接用浏览器打开 `index.html`，或用任意静态服务器托管本目录：

```bash
python3 -m http.server 8000
```

排行榜接口为相对路径 `/api/planewar/*`；没有后端时游戏会自动回退到本地排行榜，不影响游玩。**全网排行榜的后端代码就在 [`server/`](server/) 里**（纯 Python 标准库单文件 + SQLite，与线上 https://baiyu98.one 实际在跑的是同一份），自托管步骤见 [`server/README.md`](server/README.md)。

## 技术

- 原生 JavaScript + Canvas 2D，单文件实现（约 260 KB）
- 特效帧动画在 `fx/` 目录（JSON 描述 + PNG 图集，运行时按需加载）
- 无构建步骤、无第三方依赖
- 排行榜后端在 `server/`：Python 3 标准库单文件 + SQLite，同样零依赖

## License

MIT
