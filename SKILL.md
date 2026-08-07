---
name: wechat-article-extraction
description: 提取微信公众号文章（mp.weixin.qq.com/s/...）为结构化内容并交付飞书文档。完整覆盖 curl 抓取（需浏览器 UA）、content_noencode 解码、Markdown 转换、深度分析、飞书 docx 创建 + 所有权转移 + 公开设置、批量处理与快捷方式归档。
metadata:
  requires:
    bins: ["curl", "python3", "lark-cli"]
    files:
      - scripts/extract_wx.py
---

# 微信公众号文章提取与分析

## 触发条件
用户发送 `mp.weixin.qq.com/s/` 链接，或要求提取/分析/整理微信公众号文章内容。

## 概述
微信公众号文章是中文 AI/技术内容的重要来源。本技能提供一套经过反复验证的完整流程：从 URL 抓取 HTML → 提取正文 Markdown → 深度分析 → 飞书文档交付。支持批量处理、自动去重、增量分析。

> **把本技能分发给其他 Hermes 实例**（GitHub 仓库 / 飞书文档 / 发布时的 GH_TOKEN 与分支坑）：见 `references/github-distribution.md`。

## 完整流程

### 步骤 0：URL 校验（关键陷阱）

微信短链 `mp.weixin.qq.com/s/<hash>` 的 hash 通常 **22 位左右**。如果聊天里被截断、OCR 识别错误或用户复制不全，会出现 17 位左右的短链，访问返回 `参数错误` / `logicret: -2`。

**下载前先用 HEAD 探测：**
```bash
curl -L -s -I -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36" "$URL" | grep -i "logicret"
```
- 正常文章：`logicret: 0` 或不含 `logicret`
- 链接被截断/参数错误：`logicret: -2` → 检查 URL 是否被截断（对比上下文/session_search 找原始链接）
- 需要验证/反爬：`logicret: -6` 或 200 但返回验证页

**依赖检查（bs4）：**
```bash
python3 -c "import bs4" 2>/dev/null || { python3 -m venv /tmp/wxenv; /tmp/wxenv/bin/pip install --quiet beautifulsoup4 lxml; }
# 若缺 lxml，BeautifulSoup 的 html.parser 后端也能工作
```

### 步骤 1：抓取 HTML

```bash
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
curl -sL --compressed -A "$UA" -H "Accept-Language: zh-CN,zh;q=0.9" "https://mp.weixin.qq.com/s/<TOKEN>" -o /tmp/wx_articleN.html
```

**关键点：**
- **必须用浏览器 User-Agent**：微信服务器会拒绝 Python urllib 默认 UA（返回 403/空页面）
- **`--compressed`**：微信页面通常 gzip 压缩
- **文件编号**：处理多篇文章时用 `wx_articleN.html`（N=序号），避免覆盖
- **验证**：抓取后 `wc -c` 检查文件大小（正常 2-4MB），`grep -oP 'var msg_title\s*=\s*["\x27][^"\x27]*'` 确认标题

### 步骤 2：提取正文为 Markdown

微信文章正文编码在 `content_noencode` 变量里，是 JS 转义字符串（含 `\x` 十六进制 UTF-8 编码）。不能用 BeautifulSoup 直接解析原始 HTML——必须先解码 `content_noencode`。

**通用提取脚本**（保存为 `/tmp/extract_wx.py`，可复用）：

```python
#!/usr/bin/env python3
"""通用微信文章提取：python3 extract_wx.py <in.html> <out.md>"""
import sys, re, html
from bs4 import BeautifulSoup

def extract(pat, text, flags=0):
    m = re.search(pat, text, flags)
    return html.unescape(m.group(1).strip()) if m else None

raw = open(sys.argv[1], 'r', encoding='utf-8', errors='ignore').read()

# 提取标题和作者
title = html.unescape(extract(r'<h1[^>]*>(.*?)</h1>', raw, re.S) or
         extract(r'var msg_title\s*=\s*["\']([^"\']+)["\']', raw) or '未知标题')
author = (extract(r'id="js_name"[^>]*>\s*([^<]+?)\s*<', raw) or
          extract(r'var nickname\s*=\s*["\']([^"\']+)["\']', raw) or '未知')

# 解码 content_noencode（关键步骤）
idx = raw.find('content_noencode')
body_html = None
if idx != -1:
    start = raw.find(':', idx) + 1
    while start < len(raw) and raw[start] in ' \t': start += 1
    quote = raw[start]
    i = start + 1
    content = []
    while i < len(raw):
        ch = raw[i]
        if ch == '\\' and i + 1 < len(raw):
            nxt = raw[i+1]
            # \xHH 十六进制 UTF-8 编码（微信特有）
            if nxt == 'x' and i + 3 < len(raw):
                try: content.append(bytes.fromhex(raw[i+2:i+4]).decode('utf-8', errors='replace'))
                except: pass
                i += 4; continue
            elif nxt == quote: content.append(quote); i += 2; continue
            elif nxt == '\\': content.append('\\'); i += 2; continue
            elif nxt == 'n': content.append('\n'); i += 2; continue
            elif nxt == 't': content.append('\t'); i += 2; continue
            elif nxt == 'r': content.append('\r'); i += 2; continue
            else: content.append(nxt); i += 2; continue
        elif ch == quote: break
        else: content.append(ch); i += 1
    raw_content = ''.join(content)
    if '<section' in raw_content or '<p' in raw_content or '<img' in raw_content:
        body_html = html.unescape(raw_content)

# 解析 HTML 为 Markdown
soup = BeautifulSoup(body_html, 'html.parser')
for tag in soup(['script', 'style']): tag.decompose()
lines = []
for elem in soup.descendants:
    if getattr(elem, 'name', None) is None: continue
    if elem.name == 'img':
        src = elem.get('data-src') or elem.get('src')
        if src: lines.append(f'\n![图片]({src})\n')
    elif elem.name == 'a':
        href = elem.get('href'); t = elem.get_text(strip=True)
        if href and t: lines.append(f'[{t}]({href})')
    elif elem.name in ['h1','h2','h3','h4','h5']:
        t = elem.get_text(strip=True)
        if t: lines.append('\n' + '#' * int(elem.name[1]) + ' ' + t + '\n')
    elif elem.name == 'p':
        t = elem.get_text(strip=True)
        if t: lines.append(t + '\n')
    elif elem.name == 'li':
        t = elem.get_text(strip=True)
        if t: lines.append('- ' + t)
    elif elem.name == 'section':
        t = elem.get_text(strip=True)
        if not elem.find_all(recursive=False) and t: lines.append(t + '\n')
md = '\n'.join(lines)
md = re.sub(r'\n{3,}', '\n\n', md)
md = re.sub(r'!\[圖片\]\(\)', '', md)

with open(sys.argv[2], 'w', encoding='utf-8') as f:
    f.write('# ' + title + '\n\n' + md)

print("TITLE:", title)
print("AUTHOR:", author)
print("MD_LEN:", len(md))
```

**运行：**
```bash
python3 /tmp/extract_wx.py /tmp/wx_articleN.html /tmp/wx_articleN.md
```

**依赖：** `pip install beautifulsoup4 pyyaml`（通常已预装）

**注意事项：**
- 图片 URL 用 `data-src` 而非 `src`（微信懒加载机制）
- `<span class="js_title_inner">` 标签会出现在标题里，需用 `html.unescape` 处理
- 部分文章有重复段落（微信编辑器产生），`re.sub(r'\n{3,}', '\n\n', md)` 清理
- 长文章（>500 行）用 `read_file` 分段读取

### 步骤 3：阅读与深度分析

用 `read_file` 读取提取出的 Markdown。分析时遵循以下原则：

**分析文档结构（写入 `/tmp/N_analysis.md`）：**
1. **核心事实**：提炼文章的关键事实、数据、结论（不复述全文）
2. **增量判断**：与用户之前处理过的同主题文章对比，指出这篇的**独特增量**是什么（不重复已有内容）
3. **给用户的洞察**：结合用户的已知关注点（AI原生系统、Agent Harness、FDE、模型路由优化、多智能体成本优化等），提炼 3-7 条可迁移的洞察
4. **一句话总结**：用 2-3 句话概括全文最锋利的洞见
5. **审慎标注**：厂商自述数据、营销文案、未经验证的主张要标注"参考价值在框架而非数字"

### 步骤 4：创建飞书文档

```bash
export PATH="/home/cbc/.npm-global/bin:$PATH"
cd /tmp   # <-- 必须 cd 到分析文件所在目录
# @file 必须用"当前目录内的相对路径"，绝对路径 @/tmp/x.md 会报 invalid file path
lark-cli docs +create --api-version v2 --as bot \
  --doc-format markdown --content @N_analysis.md
```

**提取返回的 `document_id` 和 `url`。**

### 步骤 5：权限转移（3 步必须全部完成）

```bash
export PATH="/home/cbc/.npm-global/bin:$PATH"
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

# 3. 设置公开访问（用 Python 脚本，lark-cli 不直接支持）
```

**设置公开访问的 Python 脚本**（保存为 `/tmp/set_public.py`，可复用）：

```python
#!/usr/bin/env python3
import json, urllib.request, os
env = {}
for line in open(os.path.expanduser('~/.hermes/.env')):
    line = line.strip()
    if not line or line.startswith('#') or '=' not in line: continue
    k, v = line.split('=', 1); env[k.strip()] = v.strip()

# 获取 tenant_access_token
req = urllib.request.Request(
    "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
    data=json.dumps({"app_id": env['FEISHU_APP_ID'], "app_secret": env['FEISHU_APP_SECRET']}).encode(),
    headers={"Content-Type": "application/json"})
token = json.loads(urllib.request.urlopen(req, timeout=15).read())["tenant_access_token"]

# 设置公开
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

如果已建好归档文件夹，用快捷方式将新文档加入（不用 move——move 对已转移所有权的文档会 403）：

```bash
FOLDER="<folder_token>"
lark-cli drive +create-shortcut --as bot \
  --file-token <document_id> --type docx --folder-token "$FOLDER"
```

### 步骤 7：批量处理

多篇文章可并行抓取和提取：

```bash
# 批量抓取
UA="Mozilla/5.0 ..."
curl -sL --compressed -A "$UA" "URL1" -o /tmp/wx_a.html
curl -sL --compressed -A "$UA" "URL2" -o /tmp/wx_b.html

# 批量提取
python3 /tmp/extract_wx.py /tmp/wx_a.html /tmp/wx_a.md
python3 /tmp/extract_wx.py /tmp/wx_b.html /tmp/wx_b.md
```

飞书文档的创建+授权+公开也可以用 Python 脚本批量处理（循环调用 lark-cli + API）。

## 常见问题

### Q: 抓取后遇到微信验证页拦截（wappoc_appmsgcaptcha）
**A:** 这是微信的**条件性/间歇性**风控验证——按 IP/设备指纹/请求频率触发，**不是某篇文章的固定属性**。症状：页面仅 ~18KB（正常 2-4MB）、内容为"当前环境异常，完成验证后即可继续访问"、无 `content_noencode`、重定向到 `mp/wappoc_appmsgcaptcha`。**脚本 `extract_wx.py` 已内置硬停检测**（命中即返回非零退出码并打印明确提示，不产出空/伪造内容 —— 避免"HTTP 200 但内容不可读"的 false negative）。**应对**：① 换网络/IP 重试（最常见有效，验证页多因 IP 被临时标记）② 稍后再试（风控常为短时）③ 控制抓取频率（同一 IP 高频批量抓取易触发）④ 在手机微信 App 手动复制兜底。

### Q: curl 抓取到的 HTML 只有几 KB
**A:** 可能是微信反爬。确保 User-Agent 正确（用 Chrome UA），加 `--compressed`。如果仍然为空，尝试加 `--cookie` 模拟登录态。

### Q: 提取出的 Markdown 内容不完整/只有标题
**A:** 检查 `content_noencode` 变量是否存在。部分文章用 `rich_media_content` 变量。用 `grep -c 'content_noencode' /tmp/wx_articleN.html` 确认。如果不存在，尝试用 `rich_media_content` 作为 fallback。

### Q: 图片链接打不开
**A:** 微信图片 URL（`mmbiz.qpic.cn`）通常有防盗链。直接访问可能 403。图片 URL 在文档里保留即可，用户点击会通过微信中转。

### Q: 标题包含 HTML 标签
**A:** 用 `html.unescape()` 处理。如果标题里有 `<span class="js_title_inner">...</span>`，BeautifulSoup 的 `get_text()` 会自动去除标签。

### Q: 飞书文档创建失败
**A:** 检查 lark-cli 是否已登录（`lark-cli auth status`）。bot 身份创建文档不需要用户登录，但转移所有权需要用户的 openid。

### Q: move 文档到文件夹报 403 "source parent no permission"
**A:** 文档所有权转移给用户后，bot 对该文档的权限受限。**改用 `+create-shortcut` 在文件夹里创建快捷方式**，效果等同归集且无权限问题。

### Q: 文章内容是纯图片（没有文字正文）
**A:** 部分公众号文章用长图发布。提取脚本会提取出图片 URL 列表。用 `browser_get_images` 或手动访问图片 URL 查看内容。

## 关键经验

1. **`content_noencode` 是微信正文的核心入口**——不是 `rich_media_content`，不是直接解析 HTML。它是一个 JS 转义字符串，含 `\xHH` 十六进制 UTF-8 编码。
2. **UA 必须是浏览器**——`curl` 默认 UA 会被微信拒绝。
3. **飞书权限三步走**：grant full_access → transfer_owner → set public。少任何一步用户都无法正常访问。
4. **用快捷方式归档，不用 move**——move 对已转移所有权的文档会 403。
5. **分析要有增量**——不复述全文，提炼独特增量 + 给用户的具体洞察。如果和之前处理过的文章有重叠，明确指出"这篇的新增内容是什么"。
6. **厂商数据要标注**——营销文/推广文的数据是厂商口径，参考价值在框架而非数字。
7. **批量处理提效**——多篇文章并行抓取+提取，飞书授权用 Python 脚本批量调 lark-cli。
