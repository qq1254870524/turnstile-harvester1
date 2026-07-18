# Turnstile Harvester

Cloudflare Turnstile 人机验证 token 采集方案（从 grok-regkit 浏览器自动化流程抽离）。

## Turnstile 是什么？

Cloudflare Turnstile 是 Cloudflare 的人机验证（CAPTCHA 替代品）。页面嵌入 `cf-turnstile` 组件后，浏览器侧 JS 会产出一串 `cf-turnstile-response` token；后端拿这个 token 去 Cloudflare siteverify 校验，通过后才允许继续登录/注册/提交。

它“厉害”的原因不是魔法，而是多层信号组合：

1. **浏览器环境指纹**：WebGL/Canvas/字体/时区/硬件并发等。
2. **行为与挑战流程**：可见/隐形 widget、交互、加载时序。
3. **网络与 IP 信誉**：代理质量、ASN、历史滥用。
4. **站点侧绑定**：sitekey + 域名 + action 场景绑定。
5. **短时有效 token**：token 通常只能用一次/短时间，协议重放困难。

因此自动化里最稳的路径通常是：**真实浏览器上下文通过 Turnstile → 读取 token → 立刻用于同会话后续协议请求**，而不是离线硬解。

## 本项目做什么

从真实页面读取已通过的 Turnstile token，并处理常见卡住场景：

- 读取 `input[name=cf-turnstile-response]`
- 调用 `window.turnstile.getResponse()`
- 必要时 `turnstile.reset()` 后重试
- 识别 Cloudflare interstitial（Just a moment / Attention Required）并等待放行
- 提交前若仍卡住，复用/重取 token（限次）

## 关键约束

- 需要真实浏览器页面上下文（DrissionPage / CDP / Playwright 等可替换）。
- token 绑定当前站点 sitekey 与会话，不能跨站复用。
- 不内置任何破解 Cloudflare 的 exploit；这是“页面通过后采集 token”的工程方案。
- 仅用于你有权测试的系统与本地联调。

## 文件

- `turnstile_harvester.py`：核心采集与 CF 等待逻辑
- `example_usage.py`：伪代码示例
- `CHANGELOG.md`：版本记录

## 最小用法

```python
from turnstile_harvester import get_turnstile_token, wait_cloudflare_passthrough

# page 为已打开目标站的浏览器页面对象，需支持 run_js / ele
wait_cloudflare_passthrough(page, timeout=45, log=print)
token = get_turnstile_token(page, log=print)
print(len(token), token[:16])
```

## 来源

抽离自本机 `grok-regkit` 的 `grok_register_ttk.py` 中：

- `page_is_cloudflare_challenge`
- `wait_cloudflare_passthrough`
- `getTurnstileToken`

以及注册提交前的 Turnstile 卡住复用策略。

版本：turnstile-harvester1（2026-07-18）
