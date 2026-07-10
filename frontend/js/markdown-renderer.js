/**
 * Markdown 渲染器 — 备用渲染模块。
 * 主 app.js 中使用 marked（通过 CDN），此文件保留为可扩展接口。
 *
 * 当前使用 marked 4.3.0 直接渲染，见 app.js 中的 renderMarkdown() 方法。
 * 如需自定义渲染逻辑（如 LaTeX 公式、mermaid 图表），在此文件扩展。
 */
