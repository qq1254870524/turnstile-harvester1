# CHANGELOG

## 2026-07-19 — stable-2026-07-19-docs-sync-18r28i

- Companion restore marker with grok-regkit 18r28i.

## turnstile-harvester1 - 2026-07-18
- 从 grok-regkit 抽离 Cloudflare Turnstile token 采集逻辑。
- 独立 README 说明 Turnstile 原理、为何有效、工程约束。
- API 改为注入 page 对象，不再依赖 grok 全局变量。

