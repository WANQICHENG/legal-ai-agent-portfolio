<template>
  <div class="demo-landing">
    <header class="landing-header">
      <router-link to="/" class="brand" aria-label="法律智能审查助手 首页"><span class="brand-mark">审</span><strong>法律智能审查助手</strong></router-link>
      <nav aria-label="产品导航"><a href="#review-capabilities">审查能力</a><router-link to="/dashboard">合同工作台 ↗</router-link></nav>
    </header>
    <main>
      <section class="landing-hero" aria-labelledby="hero-title">
        <div class="hero-copy">
          <p class="landing-eyebrow">专业合同审查 · 从风险发现到修改建议</p>
          <h1 id="hero-title">发现合同关键风险，<br><em>形成可执行的修改建议。</em></h1>
          <p class="hero-subtitle">看清问题，读懂条款，再决定如何修改。</p>
          <p class="hero-description">上传合同，围绕关键风险与法律助手连续讨论，对照原文完善修改方案。重要操作由您人工确认。</p>
          <div class="outcome-pillars"><span>合同风险识别</span><span>智能条款分析</span><span>AI合同助手</span></div>
          <div class="hero-actions"><router-link to="/documents/upload" class="start-review" data-testid="start-review">开始合同审查 <span aria-hidden="true">→</span></router-link><a href="#review-capabilities">查看审查流程 ↓</a></div>
          <p class="hero-footnote">文本型 PDF / TXT · 支持三类合同 · 需要登录</p>
        </div>
        <aside class="review-preview" aria-label="审查流程示意，不是真实报告">
          <div class="preview-heading"><span>从合同到可读报告</span><small>五项核心能力 · 流程示意</small></div>
          <ol>
            <li><span class="preview-number">01</span><div><strong>上传合同</strong><p>上传合同 · 明确类型、范围与视角</p></div></li>
            <li><span class="preview-number">02</span><div><strong>识别合同风险</strong><p>阅读报告评级与已有风险事项</p></div></li>
            <li><span class="preview-number">03</span><div><strong>核对证据与引用</strong><p>对照合同定位、引用与实际验证状态</p></div></li>
            <li><span class="preview-number">04</span><div><strong>继续询问</strong><p>原文旁连续讨论条款，形成修改建议</p></div></li>
            <li><span class="preview-number">05</span><div><strong>人工审核</strong><p>需要人工确认时，查看请求并批准或拒绝</p></div></li>
          </ol>
          <div class="preview-boundary">依据缺失时明确标记，不把“有来源”当作“已验证”。</div>
        </aside>
      </section>
      <section id="review-capabilities" class="landing-capabilities" aria-labelledby="capability-title">
        <div class="capability-heading"><div><p class="landing-eyebrow">为不同合同场景而设计</p><h2 id="capability-title">专业场景，清晰范围。</h2></div><p>综合审查 / 甲乙方视角 / 条款专项<br>可用配置以审查页面为准</p></div>
        <div class="capability-grid">
          <article><span>01 / SaaS 服务合同</span><h3>SaaS 服务合同</h3><p>关注费用、服务水平、终止、责任与数据保护。</p></article>
          <article><span>02 / NDA</span><h3>保密协议</h3><p>关注保密范围、义务期限、返还销毁与违约责任。</p></article>
          <article><span>03 / 商业服务协议</span><h3>服务协议</h3><p>关注付款、交付、终止与责任分配。</p></article>
        </div>
      </section>
    </main>
    <footer class="landing-footer"><p>辅助法律分析，不替代律师判断。推荐入口不自动发送问题；请在会话中确认发送。</p><small>仅在有限验收场景中完成验证，不构成生产规模可靠性证据。</small></footer>
  </div>
</template>

<style scoped>
.demo-landing { min-height: 100vh; background: #f6f7f5; color: #193648; }
.landing-header, main, .landing-footer { width: min(1200px, 100%); margin: auto; padding-left: 32px; padding-right: 32px; }
.landing-header { height: 82px; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #dce3e3; }.landing-header nav { display: flex; gap: 28px; font-size: 13px; color: #516b7a; }.brand strong { font-size: 17px; }
.landing-hero { display: grid; grid-template-columns: 1.13fr 1fr; gap: 64px; align-items: center; padding: 60px 0 50px; }.landing-eyebrow { font-size: 10px; font-weight: 700; letter-spacing: .15em; color: #537b84; margin: 0 0 18px; }
h1 { font-size: clamp(32px, 3.3vw, 45px); line-height: 1.5; letter-spacing: -.04em; }h1 em { font-style: normal; color: #38716f; }.hero-subtitle { font-size: 18px; color: #53727e; margin: 18px 0 12px; }.hero-description { font-size: 14px; color: #617581; line-height: 1.9; max-width: 480px; }
.hero-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 22px; margin-top: 28px; }.start-review { display: inline-flex; align-items: center; gap: 22px; color: #fff; background: #183e52; padding: 17px 22px; border-radius: 8px; font-size: 14px; font-weight: 650; box-shadow: 0 7px 18px #193e5212; }.start-review:hover { background: #24546a; }.start-review span { font-size: 12px; font-weight: 400; }.hero-actions > a:last-child { font-size: 12px; color: #55717f; }.hero-footnote { font-size: 11px; color: #718792; margin-top: 15px; }
.review-preview { background: #193e52; border: 1px solid #244b5c; border-radius: 16px; padding: 26px; color: #e3ecef; box-shadow: 0 18px 42px #193e5215; }.preview-heading { display: flex; align-items: center; justify-content: space-between; gap: 12px; border-bottom: 1px solid #416172; padding-bottom: 20px; font-size: 14px; }.preview-heading small { color: #aac0ca; font-size: 9px; letter-spacing: .09em; }
.review-preview ol { list-style: none; margin: 0; padding: 10px 0; }.review-preview li { display: flex; align-items: center; gap: 17px; padding: 15px 0; }.preview-number { display: grid; place-items: center; flex: 0 0 36px; height: 36px; border: 1px solid #587888; border-radius: 50%; color: #b7d4d8; font-size: 11px; }.review-preview strong { font-size: 14px; font-weight: 550; }.review-preview p { font-size: 12px; line-height: 1.7; color: #b3c7d0; margin: 5px 0 0; }.preview-boundary { padding: 14px; border-radius: 7px; background: #274c60; font-size: 11px; color: #c0d6dd; line-height: 1.7; }
.landing-capabilities { border-top: 1px solid #dce3e3; padding: 30px 0; scroll-margin-top: 24px; }.capability-heading { display: flex; justify-content: space-between; align-items: center; gap: 20px; }.capability-heading .landing-eyebrow { margin-bottom: 10px; }.capability-heading h2 { font-size: 23px; margin: 0; color: #213f50; }.capability-heading > p { font-size: 12px; color: #68808b; line-height: 1.8; }
.capability-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin-top: 24px; }.capability-grid article { border: 1px solid #dfe6e6; border-radius: 10px; padding: 22px; background: #fff; }.capability-grid span { font-size: 10px; color: #6b8894; letter-spacing: .05em; }.capability-grid h3 { margin: 12px 0 8px; font-size: 17px; }.capability-grid p { font-size: 12px; color: #6b7f89; line-height: 1.8; margin: 0; }
.landing-footer { padding-top: 10px; padding-bottom: 24px; color: #7b8c93; font-size: 11px; }.landing-footer p { margin: 0 0 7px; }.landing-footer small { font-size: 10px; }
@media (max-width: 900px) { .landing-hero { grid-template-columns: 1fr; gap: 30px; padding-top: 36px; }.capability-grid { grid-template-columns: 1fr; } }
@media (max-width: 600px) { .landing-header, main, .landing-footer { padding-left: 20px; padding-right: 20px; }.landing-header nav { gap: 12px; }.landing-header nav a:first-child { display: none; }.capability-heading { align-items: flex-start; flex-direction: column; }.review-preview { padding: 20px; } }

/* Light, readable showcase; no simulated report data or trust badges. */
.demo-landing { background: radial-gradient(ellipse at 76% 5%, #e7e5ff 0, transparent 48%), radial-gradient(ellipse at 9% 40%, #e5f1ff 0, transparent 44%), #fafbff; color: #202640; }
.landing-header, main, .landing-footer { width: min(1320px, 100%); }
.landing-header { border-bottom-color: #e7e8f3; height: 88px; }
.landing-hero { padding: 76px 0 62px; gap: 64px; }
.landing-eyebrow { color: #6861b4; letter-spacing: .1em; font-size: 12px; }
h1 { font-size: clamp(32px, 3.3vw, 48px); line-height: 1.5; letter-spacing: -.04em; }
h1 em { color: #5958c9; }.hero-subtitle { color: #555b78; font-size: 18px; }
.hero-description { font-size: 15px; color: #6c7189; }
.start-review { background: linear-gradient(120deg, #5168df, #7863d3); border-radius: 14px; padding: 19px 26px; box-shadow: 0 10px 28px #6261ce24; font-size: 15px; }
.start-review:hover { background: #5457c8; }.hero-actions > a:last-child { font-size: 14px; }
.review-preview { color: #353c5b; background: #ffffffd9; border: 1px solid #fff; border-radius: 26px; padding: 30px; box-shadow: 0 20px 70px #56508012; }
.preview-heading { border-color: #e8e8f4; }.preview-heading small { color: #75768e; letter-spacing: 0; font-size: 11px; }
.preview-number { border: 0; background: #efedff; color: #6960b8; border-radius: 12px; height: 40px; flex-basis: 40px; }
.review-preview li { padding: 16px 0; }.review-preview strong { font-size: 15px; }.review-preview p { color: #6e748c; }
.preview-boundary { background: #f3f4fb; color: #6c718d; border-radius: 12px; font-size: 12px; }
.capability-grid { gap: 22px; }.capability-grid article { padding: 28px; border-radius: 20px; border-color: #e8eaf5; box-shadow: 0 6px 24px #34395804; }
.capability-grid p { font-size: 14px; }.capability-grid h3 { font-size: 19px; }.landing-footer { line-height: 1.8; }
@media(max-width: 900px) { .landing-hero { padding-top: 36px; gap: 30px; } }
@media(max-width: 600px) { .landing-header .brand strong { font-size: 14px; }.landing-header nav { font-size: 12px; }.review-preview { padding: 20px; }.preview-heading { flex-wrap: wrap; } }
.outcome-pillars { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 22px; }.outcome-pillars span { padding: 8px 12px; background: #ffffffb8; border: 1px solid #e2e3f6; border-radius: 999px; font-size: 14px; color: #626291; }
.hero-description { font-size: 16px; line-height: 1.9; }.review-preview p { font-size: 14px; }.preview-heading small { font-size: 12px; }.hero-footnote { font-size: 12px; }.capability-grid p { font-size: 16px; }.landing-footer small { font-size: 12px; }
</style>
