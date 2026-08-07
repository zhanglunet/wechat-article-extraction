# wechat-article-extraction

将微信公众号文章（`mp.weixin.qq.com/s/...`）提取为结构化内容，并整理成可直接交付的飞书文档。既是一套**可复用的 Hermes 技能**，也是一份**给人类阅读的操作指南**。

处理过 10+ 篇真实公众号文章，覆盖反爬、`content_noencode` 编码解码、飞书权限转移、批量处理等所有常见坑。

---

## 这是什么

你在飞书/微信里收到一篇公众号链接，想要全文提取 + 深度分析 + 整理成飞书文档？这个项目提供了端到端的现成方案：

1. **抓取** —— 用 curl 正确反爬抓取微信页面
2. **提取** —— 解码微信特有的 `content_noencode`，输出干净 Markdown（[技术原理见指南](GUIDE.md#技术原理为什么-content_noencode-是关键)）
3. **分析** —— 深度分析模板（增量判断 / 可迁移洞察 / 审慎标注）
4. **交付** —— 一键创建飞书 docx + 所有权转移 + 公开 + 快捷方式归档

---

## 项目结构

```
wechat-article-extraction/
├── README.md             ← 你现在看的这个（仓库首页）
├── GUIDE.md              ← 📖 给人类的完整操作指南（推荐先读这个）
├── SKILL.md              ← 🤖 Hermes 技能定义（供 Agent 加载采用）
└── scripts/
    └── extract_wx.py     ← 通用微信正文提取脚本（核心）
```

| 文件 | 读者 | 用途 |
|------|------|------|
| `GUIDE.md` | 人类 | 完整操作手册：流程、命令、常见问题、技术原理 |
| `SKILL.md` | Hermes Agent | 结构化技能定义，让 Agent 通过 `skill_view` 加载采用 |
| `extract_wx.py` | 人类 + Agent | 通用提取脚本，一条命令完成下载 + 解码 + Markdown 转换 |

---

## 快速开始

### 依赖

```bash
# macOS 上如缺 bs4：
python3 -m venv /tmp/wxenv && /tmp/wxenv/bin/pip install beautifulsoup4 lxml
```

### 抓取 + 提取一条命令（核心用法）

```bash
# 1. 抓取（必须用浏览器 UA）
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
curl -sL --compressed -A "$UA" -H "Accept-Language: zh-CN,zh;q=0.9" \
  "https://mp.weixin.qq.com/s/<TOKEN>" -o article.html   # 正常 2-4MB

# 2. 提取为 Markdown
python3 scripts/extract_wx.py article.html article.md
# 输出: TITLE: <标题> | AUTHOR: <作者> | MD_LEN: <字节数>
```

### 交付到飞书

```bash
# 创建文档（--content 用相对路径）
lark-cli docs +create --api-version v2 --as bot \
  --doc-format markdown --content @analysis.md

# 权限三步走 + 公开 + 归档，详见 GUIDE.md
```

> **给人类：** 完整的分步命令、URL 校验、权限转移脚本、批量处理、常见问题都在 **[GUIDE.md](GUIDE.md)**。
>
> **给 Agent：** 让 Hermes 直接 `skill_view(name='wechat-article-extraction')` 加载完整技能。

---

## 为 Hermes 使用（Agent 版）

任意 Hermes 实例安装后即可加载：

```bash
cp -r wechat-article-extraction ~/.hermes/skills/
```

然后在 Hermes 里：

```
skill_view(name='wechat-article-extraction')
```

Agent 就能获得完整的抓取→提取→分析→飞书交付流程。

---

## 核心难点（为什么需要专门脚本）

微信文章正文**不直接渲染在 DOM 里**，而是编码在 `content_noencode` 这个 JS 变量中：

```javascript
window.cgiDataNew = {
  content_noencode: '\x3c\x70\x3e\xE6\x9C\x80...'
}
```

中文被编码为 `\xHH` 十六进制 UTF-8 序列。直接用 `curl + grep` 或 `BeautifulSoup` 解析原始 HTML 只会得到标题和空 body。**必须先逐字符解码 `content_noencode`**，`extract_wx.py` 已封装这一步。详见 [GUIDE.md 技术原理章节](GUIDE.md#技术原理为什么-content_noencode-是关键)。

---

## 已验证的真实处理案例

这套流程实战处理过的文章方向（均可复现）：

- **AI 组织/人才**：月之暗面去科层制、Jeff Dean 创业路演、AI Native 组织工作坊
- **推理硬件/成本**：AMD 收购 Taalas（模型权重直刻硅片）
- **商业/技术路线**：SpaceX 对手 Hughes 破产
- **Agent 执行真实任务**：GoDaddy 面向 Agent 的付费 API、Polymarket 交易机器人
- **个人方法论**：百日修禅

---

## License

MIT
