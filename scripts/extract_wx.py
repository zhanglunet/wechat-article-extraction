#!/usr/bin/env python3
"""通用微信文章提取：python3 extract_wx.py <in.html> <out.md>
依赖: pip install beautifulsoup4

微信正文编码在 content_noencode 变量里，是 JS 转义字符串（含 \\x 十六进制 UTF-8）。
本脚本解码 content_noencode → 按 HTML 结构解析为 Markdown；内置验证页硬停检测（不产出空/伪造内容）。

已知坑：content_noencode 有时是纯文本正文（URL 简翻/短评类文章，不含 <section/<p/<img>），
此时走 BeautifulSoup 统一解析（裸文本节点 + <a> 链接 + <br> 换行），不再二元分支。
"""
import sys, re, html
from bs4 import BeautifulSoup

def extract(pat, text, flags=0):
    m = re.search(pat, text, flags)
    return html.unescape(m.group(1).strip()) if m else None

def is_verification_page(raw, body=""):
    """检测是否命中微信验证页（风控拦截）。命中返回 True。"""
    signals = [
        'wappoc_appmsgcaptcha',     # 验证页重定向
        '当前环境异常',             # 验证提示（常用）
        '完成验证后即可继续',       # 验证提示
        '请完成验证',               # 验证提示变体
    ]
    for s in signals:
        if s in raw or s in body:
            return True
    # 页面过小且无正文（正常文章 2-4MB，验证页 ~18KB）
    if len(raw) < 100000 and 'content_noencode' not in raw and not body:
        return True
    return False

raw = open(sys.argv[1], 'r', encoding='utf-8', errors='ignore').read()

# 提取标题和作者（含 og:title fallback，用于纯文本动态类文章）
title = html.unescape(extract(r'<h1[^>]*>(.*?)</h1>', raw, re.S) or
         extract(r'var msg_title\s*=\s*["\']([^"\']+)["\']', raw) or
         extract(r'og:title"\s+content="([^"]*)"', raw) or '')
# og:title 有时含整段正文，截取第一个句号/换行前的部分
if title and len(title) > 80:
    for sep in ['。', '：', '，', '\n', '——', '｜']:
        idx = title.find(sep)
        if 10 < idx < 80:
            title = title[:idx]
            break
author = (extract(r'id="js_name"[^>]*>\s*([^<]+?)\s*<', raw) or
          extract(r'var nickname\s*=\s*["\']([^"\']+)["\']', raw) or '')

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
    # 统一用 BeautifulSoup 解析（无论纯文本还是结构化 HTML）
    body_html = html.unescape(raw_content)

# 硬停检测：命中微信验证页则明确报错，不产出伪造成功
if is_verification_page(raw, body_html or ''):
    print("!!! 微信风控验证拦截：无法提取正文。")
    print("    应对：换『完整浏览器 headers + cookie jar』重试 / 换 IP / 稍后再试 / 手机微信手动复制。")
    print("TITLE:", title or "(无标题)")
    print("AUTHOR:", author)
    sys.exit(2)

# 解析正文为 Markdown
if body_html is not None:
    soup = BeautifulSoup(body_html, 'html.parser')
    for tag in soup(['script', 'style']): tag.decompose()
    # 把 <br> 替换为换行符（让纯文本中的 <br> 正确分段）
    for br in soup.find_all('br'):
        br.replace_with('\n')
    # 把 <a> 转成 [text](href) 文本节点（保留链接信息）
    for a in soup.find_all('a'):
        href = a.get('href', '')
        t = a.get_text(strip=True)
        # 过滤微信内部跳转链接
        if href and t and 'mp.weixin.qq.com/mp/readtemplate' not in href:
            a.replace_with(f'[{t}]({href})')
        elif t:
            a.replace_with(t)
    # 按块级标签分段，提取纯文本
    lines = []
    for elem in soup.descendants:
        if getattr(elem, 'name', None) is None:
            # 裸文本节点（含上面替换出的 [text](href) 和 \n）
            if isinstance(elem, str) and elem.strip():
                lines.append(elem.strip())
            continue
        if elem.name == 'img':
            src = elem.get('data-src') or elem.get('src')
            if src: lines.append(f'\n![图片]({src})\n')
        elif elem.name in ['h1','h2','h3','h4','h5']:
            t = elem.get_text(strip=True)
            if t: lines.append('\n' + '#' * int(elem.name[1]) + ' ' + t + '\n')
        elif elem.name == 'p':
            t = elem.get_text('\n', strip=True)
            if t: lines.append(t + '\n')
        elif elem.name == 'li':
            t = elem.get_text(strip=True)
            if t: lines.append('- ' + t)
        elif elem.name == 'section':
            t = elem.get_text('\n', strip=True)
            if not elem.find_all(recursive=False) and t: lines.append(t + '\n')
    md = '\n'.join(lines)
else:
    # fallback: content_noencode 缺失时找 js_content 容器
    soup_full = BeautifulSoup(raw, 'html.parser')
    jc = soup_full.find('div', id='js_content') or soup_full.find('div', class_='rich_media_content')
    if jc:
        for tag in jc(['script', 'style']): tag.decompose()
        md = jc.get_text('\n', strip=True)
    else:
        print("!!! 未能定位正文（content_noencode 缺失且无 js_content/rich_media_content）。")
        sys.exit(3)

md = re.sub(r'\n{3,}', '\n\n', md)
md = re.sub(r'!\[圖片\]\(\)', '', md)

# 清理标题里的 HTML 标签（如 <span class="js_title_inner">）
title = re.sub(r'<[^>]+>', '', title).strip()
if not title:
    # 无标题且正文也接近空 → 可能是纯图片文章/异常结构
    if len(md.strip()) < 50:
        print("!!! 未能提取到正文标题与内容（可能是纯图片文章或页面结构异常）。")
        sys.exit(3)
    title = '未知标题'

with open(sys.argv[2], 'w', encoding='utf-8') as f:
    f.write('# ' + title + '\n\n' + md)

print("TITLE:", title)
print("AUTHOR:", author)
print("MD_LEN:", len(md))
