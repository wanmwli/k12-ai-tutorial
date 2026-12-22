# AGENTS.md — k12-ai-tutorial 项目说明（v2 六阶螺旋 30 图精编版）

本文件是 `E:\claudecode\k12-ai-tutorial` 的项目级补充规则，与根目录 `E:\claudecode\AGENTS.md` 同时生效；冲突时本文件优先。

## 项目定位

按中小学生真实认知与动手节奏打造的**六阶螺旋、30 幅高清图文**《中小学生 AI 成长全图解教程》（v2 精编版）：
`起飞安检前置 → ①发现与初体验 → ②好提问速赢 → ③拆盒懂原理 → ④辨伪防骗守界 → ⑤全学科赋能 → ⑥动手造 AI 与创意项目 → 附录百宝袋`

## 目录结构

```text
k12-ai-tutorial/
├── AGENTS.md / README.md
├── chapters/                        # 8 篇分章源文档（相对链接 ../assets/...）
├── assets/
│   ├── images/                      # 10 幅场景插画（00–02 PNG + 03–09 SVG，无文字）
│   └── diagrams/                    # 20 张中文秒懂矢量知识图示（d01–d20 SVG）
├── scripts/build_tutorial.py        # 零第三方依赖构建与 30 图校验脚本
├── 中小学生AI全链路成长教程.md       # 自动汇总完整合订本
├── index.html                       # 离线互动网页版（学段聚焦+复制+自评实时计分+A4打印）
└── 中小学生AI全链路成长教程.pdf      # 无头 Edge 导出的可打印电子书
```

## 构建与导出

```powershell
python scripts/build_tutorial.py
```

合规要求：CSS/SVG 不硬编码微软雅黑为主字体（优先思源黑体/阿里巴巴普惠体）；如实标注 `00–02` PNG 由生成式 AI 辅助生成（GB 45438-2025），其余 27 幅为原创矢量作品；全书不使用极限宣传词。
