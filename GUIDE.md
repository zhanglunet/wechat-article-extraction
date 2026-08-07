# 微信公众号文章提取指南

> 从公众号 URL 到结构化飞书文档的完整操作手册。适用于 Hermes Agent 及任何想自动化处理微信公众号内容的场景。
>
> 本文档基于 10+ 篇真实文章的实战经验反复验证，覆盖了反爬、编码、飞书权限、批量处理等所有常见坑。

---

## 这份指南解决什么问题

你在飞书、微信、Telegram 等渠道收到一篇 `mp.weixin.qq.com/s/...` 链接，想要：
1. 提取全文内容（正文 + 图片 + 标题 + 作者）
2. 做深度分析（不是复述，而是提炼增量 + 给出可迁移的洞察）
3. 整理成飞书文档并交付给用户

这份指南就是一套端到端的操作流程。

---

## 前置依赖

| 工具 | 用途 | 安装 |
|------|------|------|
| `curl` | 抓取微信页面 | 系统自带 |
| `python3` | 运行提取脚本 | 系统自带 |
| `beautifulsoup4` | HTML 解析 | `pip install beautifulsoup4 lxml` |
| `lark-cli` | 飞书文档创建与权限 | [安装指南](https://github.com/nickthecook/lark-cli) |

**依赖检查：**
```bash
python3 -c "import bs4" 2>/dev/null || {
  python3 -m venv /tmp/wxenv
  /tmp/wxenv/bin/pip install --quiet beautifulsoup4 lxml
}
```

> 如果 `lxml` 安装失败，BeautifulSoup 的 `html.parser` 后端也能工作，但对脏 HTML 不够鲁棒。

---

## 完整流程

### 步骤 0：URL 校验

微信短链的 hash 通常 **22 位左右**。如果链接被截断（17 位等），访问会返回 `参数错误`。

**下载前先探测：**
```bash
curl -L -s -I \
  -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36" \
  "$URL" | grep -i "logicret"
```

| 返回值 | 含义 | 处理 |
|--------|------|------|
| `logicret: 0` 或不含 | 正常文章 | 继续下载 |
| `logicret: -2` | 链接被截断/参数错误 | 检查 URL 完整性，找原始链接 |
| `logicret: -6` | 需要验证/反爬 | 换 UA 或加 cookie 重试 |

### 步骤 1：抓取 HTML

```bash
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
curl -sL --compressed -A "$UA" -H "Accept-Language: zh-CN,zh;q=0.9" \
  "https://mp.weixin.qq.com/s/<TOKEN>" -o /tmp/wx_article.html
```

**关键点：**
- **必须用浏览器 User-Agent**——微信服务器会拒绝 Python urllib 默认 UA（返回 403/空页面）
- **`--compressed`**——微信页面通常 gzip 压缩
- **正常大小**：2-4MB；如果只有几 KB，说明被反爬了

### 步骤 2：提取正文为 Markdown

微信文章正文编码在 `content_noencode` 变量里，是 **JS 转义字符串**（含 `\xHH` 十六进制 UTF-8 编码）。不能用 BeautifulSoup 直接解析原始 HTML——**必须先解码这个变量**。

这是整个流程最关键的一步，也是最容易踩坑的地方。本仓库自带提取脚本：

```bash
python3 scripts/extract_wx.py /tmp/wx_article.html /tmp/wx_article.md
```

脚本会自动完成：
1. 定位 `content_noencode` 变量
2. 逐字符解码 `\xHH` 十六进制转义
3. 用 BeautifulSoup 解析为 Markdown
4. 提取图片 URL（用 `data-src` 而非 `src`，微信懒加载机制）
5. 清理标题里的 HTML 标签
6. 输出干净的 Markdown 文件

**注意事项：**
- 图片 URL 用 `data-src` 而非 `src`（微信懒加载机制）
- 部分文章有重复段落（微信编辑器产生），脚本会自动清理多余空行
- 长文章（>500 行）用 `read_file` 分段读取

### 步骤 3：阅读与深度分析

用 `read_file` 读取提取出的 Markdown，然后写分析文档（`/tmp/article_analysis.md`）。

**分析文档结构：**
1. **核心事实**——提炼文章的关键事实、数据、结论（不复述全文）
2. **增量判断**——与之前处理过的同主题文章对比，指出这篇的**独特增量**（不重复已有内容）
3. **给用户的洞察**——结合用户的已知关注点，提炼 3-7 条可迁移的洞察
4. **一句话总结**——用 2-3 句话概括全文最锋利的洞见
5. **审慎标注**——厂商自述数据、营销文案、未经验证的主张标注"参考价值在框架而非数字"

### 步骤 4：创建飞书文档

```bash
export PATH="/home/cbc/.npm-global/bin:$PATH"
lark-cli docs +create --api-version v2 --as bot \
  --doc-format markdown --content @/tmp/article_analysis.md
```

> **注意：** `--content` 需要相对路径（如 `@filename`），不支持绝对路径。

提取返回的 `document_id` 和 `url`。

### 步骤 5：权限转移（3 步缺一不可）

```bash
DOC="<document_id>"
USER="<用户的 openid>"

# 1. 授予用户 full_access
lark-cli drive permission.members create --as bot --yes \
  --params "{\"token\":\"$DOC\",\"type\":\"docx\",\"need_notification\":false}" \
  --data '{"member_type":"openid","member_id":"<USER>","perm":"full_access"}'

# 2. 转移所有权给用户
lark-cli drive permission.members transfer_owner --as bot --yes \
  --params "{\"token\":\"$DOC\",\"type\":\"docx\"}" \
  --data '{"member_type":"openid","member_id":"<USER>"}'

# 3. 设置公开访问（用 Python 脚本）
python3 /tmp/set_public.py
```

**设置公开访问的 Python 脚本：**
```python
#!/usr/bin/env python3
import json, urllib.request, os

env = {}
for line in open(os.path.expanduser('~/.hermes/.env')):
    line = line.strip()
    if not line or line.startswith('#') or '=' not in line: continue
    k, v = line.split('=', 1)
    env[k.strip()] = v.strip()

req = urllib.request.Request(
    "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
    data=json.dumps({"app_id": env['FEISHU_APP_ID'], "app_secret": env['FEISHU_APP_SECRET']}).encode(),
    headers={"Content-Type": "application/json"})
token = json.loads(urllib.request.urlopen(req, timeout=15).read())["tenant_access_token"]

DOC = "<document_id>"  # 替换为实际 document_id
headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=utf-8"}
body = json.dumps({
    "external_access_entity": "open",
    "security_entity": "anyone_can_view",
    "comment_entity": "anyone_can_view",
    "share_entity": "anyone",
    "link_share_entity": "anyone_readable",
    "invite_external": True,
    "manage_collaborator_entity": "anyone"
}).encode("utf-8")
req = urllib.request.Request(
    f"https://open.feishu.cn/open-apis/drive/v1/permissions/{DOC}/public?type=docx",
    data=body, headers=headers, method="PATCH")
resp = json.loads(urllib.request.urlopen(req, timeout=15).read())
print("PUBLIC:", resp.get("code"), resp.get("msg"))
```

### 步骤 6（可选）：归档到飞书文件夹

如果已建好归档文件夹，用快捷方式将新文档加入：

```bash
FOLDER="<folder_token>"
lark-cli drive +create-shortcut --as bot \
  --file-token <document_id> --type docx --folder-token "$FOLDER"
```

> **为什么用快捷方式不用 move？** 文档所有权转移给用户后，bot 对该文档的 move 权限受限（会报 403 "source parent no permission"）。快捷方式效果等同归集且无权限问题。

### 步骤 7：批量处理

多篇文章可并行抓取和提取：

```bash
# 批量抓取
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 ..."
curl -sL --compressed -A "$UA" "URL1" -o /tmp/wx_a.html
curl -sL --compressed -A "$UA" "URL2" -o /tmp/wx_b.html

# 批量提取
python3 scripts/extract_wx.py /tmp/wx_a.html /tmp/wx_a.md
python3 scripts/extract_wx.py /tmp/wx_b.html /tmp/wx_b.md
```

飞书文档的创建 + 授权 + 公开也可以用 Python 脚本批量处理（循环调用 lark-cli + API）。

---

## 常见问题

### 遇到微信验证页拦截（wappoc_appmsgcaptcha）

**症状：** 抓取后页面只有 ~18KB（正常 2-4MB），内容为"当前环境异常，完成验证后即可继续访问"，重定向到 `mp.weixin.qq.com/mp/wappoc_appmsgcaptcha`，且无 `content_noencode` 字段。

**性质（重要）：** 这个验证页是**条件性/间歇性触发**的——由微信按 IP / 设备指纹 / 请求频率等风控阈值触发，**不是某篇文章的固定属性**。同一篇文章可能此刻被拦截、换网络后又能正常提取。实测中部分"被拦截"的文章在稍后/其他网络重试即恢复。

**自动检测：** 本仓库的 `extract_wx.py` 已内置硬停检测——命中验证页时返回**非零退出码并打印明确提示**，而不是产出空/伪造内容（避免误以为成功）。

**应对：**
1. **换个网络/IP 重试**——最常见有效。验证页多因 IP 被临时标记，更换出口 IP 常能恢复。
2. **稍后再试**——风控往往是短时的，过一段时间重置。
3. **控制抓取频率**——不要在同一 IP 高频批量抓取，容易触发风控。
4. **手动复制**——在手机微信 App 中打开原文手动复制正文（最可靠兜底）。
5. **降级处理**——若仅需标题/摘要，可从页面残留的 `msg_title` 等元数据提取；但注意硬停检测下脚本已退出，应在确认非验证页时再走正常流程。

### curl 抓取到的 HTML 只有几 KB
微信反爬。确保 User-Agent 是浏览器 UA，加 `--compressed`。如果仍然为空，尝试加 `--cookie` 模拟登录态。

### 提取出的 Markdown 内容不完整/只有标题
检查 `content_noencode` 变量是否存在：`grep -c 'content_noencode' /tmp/wx_article.html`。如果不存在，部分文章用 `rich_media_content` 变量——脚本已内置 fallback。

### 图片链接打不开
微信图片 URL（`mmbiz.qpic.cn`）通常有防盗链。直接访问可能 403。图片 URL 在文档里保留即可，用户点击会通过微信中转。

### 标题包含 HTML 标签
脚本已自动清理。如果手动处理，用 `html.unescape()` + `re.sub(r'<[^>]+>', '', title)`。

### 飞书文档创建失败
检查 lark-cli 是否已配置（`lark-cli auth status`）。bot 身份创建文档不需要用户登录，但转移所有权需要用户的 openid。

### move 文档到文件夹报 403
文档所有权转移给用户后，bot 权限受限。**改用 `+create-shortcut` 在文件夹里创建快捷方式**。

### 文章内容是纯图片（没有文字正文）
部分公众号文章用长图发布。提取脚本会提取出图片 URL 列表。用 `browser_get_images` 或手动访问图片 URL 查看内容。

---

## 关键经验总结

1. **`content_noencode` 是微信正文的核心入口**——不是 `rich_media_content`，不是直接解析 HTML。它是一个 JS 转义字符串，含 `\xHH` 十六进制 UTF-8 编码。
2. **UA 必须是浏览器**——`curl` 默认 UA 会被微信拒绝。
3. **飞书权限三步走**：grant full_access → transfer_owner → set public。少任何一步用户都无法正常访问。
4. **用快捷方式归档，不用 move**——move 对已转移所有权的文档会 403。
5. **分析要有增量**——不复述全文，提炼独特增量 + 给用户的具体洞察。如果和之前处理过的文章有重叠，明确指出"这篇的新增内容是什么"。
6. **厂商数据要标注**——营销文/推广文的数据是厂商口径，参考价值在框架而非数字。
7. **批量处理提效**——多篇文章并行抓取 + 提取，飞书授权用 Python 脚本批量调 lark-cli。

---

## 技术原理：为什么 `content_noencode` 是关键

微信公众号文章的页面结构看似是普通 HTML，但正文内容实际上**不是直接渲染在 DOM 里的**。微信的页面模板把正文 HTML 编码成一个 JavaScript 变量赋值：

```javascript
window.cgiDataNew = {
  content_noencode: '\x3c\x70\x3e\xE6\x9C\x80\xE5\x90\x8E...\x3c\x2f\x70\x3e'
}
```

这段字符串的特点：
- 用单引号或双引号包裹
- 中文和特殊字符被编码为 `\xHH` 十六进制的 UTF-8 字节序列
- HTML entity（`&lt;`, `&amp;` 等）混编其中
- 如果直接用 BeautifulSoup 解析原始 HTML，你只能拿到标题和空 body

所以提取的**关键步骤**是：找到 `content_noencode` → 逐字符解码 `\xHH` → `html.unescape` → 得到正文 HTML → 再用 BeautifulSoup 解析为 Markdown。

这就是为什么需要一个专门的提取脚本，而不是简单地 `curl + grep` 或 `requests + BeautifulSoup`。

---

## License

MIT
