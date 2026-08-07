#!/usr/bin/env python3
r"""通用微信文章提取脚本
用法: python3 extract_wx.py <input.html> <output.md>
依赖: pip install beautifulsoup4

从微信公众号文章 HTML 中提取标题、作者和正文，输出为 Markdown。
核心原理：微信正文编码在 content_noencode 变量里，是 JS 转义字符串（含十六进制 UTF-8）。

检测微信验证页（硬停）：当页面被微信风控拦截时输出明确错误而非空内容。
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
        r'window\.__maxiuniad__',   # 兜底
    ]
    for s in signals:
        if s in raw or s in body:
            return True
    # 页面过小且无正文（正常文章 2-4MB，验证页 ~18KB）
    if len(raw) < 100000 and 'content_noencode' not in raw and not body:
        return True
    return False

raw = open(sys.argv[1], 'r', encoding='utf-8', errors='ignore').read()

# 提取标题和作者
title = html.unescape(extract(r'<h1[^>]*>(.*?)</h1>', raw, re.S) or
         extract(r'var msg_title\s*=\s*["\']([^"\']+)["\']', raw) or '')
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
    if '<section' in raw_content or '<p' in raw_content or '<img' in raw_content:
        body_html = html.unescape(raw_content)

# 硬停检测：命中微信验证页则明确报错，不产出伪造成功
if is_verification_page(raw, body_html or ''):
    print("!!! 微信风控验证拦截：无法提取正文。")
    print("    该文章被微信验证页（wappoc_appmsgcaptcha）保护，自动化方法无法绕过。")
    print("    应对：请在手机微信中打开原文手动复制；或换个 IP/稍后再试（验证常为临时性）。")
    print("TITLE:", title or "(无标题)")
    print("AUTHOR:", author)
    sys.exit(2)

# fallback: 如果 content_noencode 不存在，尝试 rich_media_content
if not body_html:
    soup_full = BeautifulSoup(raw, 'html.parser')
    rm = soup_full.find('div', id='js_content') or soup_full.find('div', class_='rich_media_content')
    if rm:
        body_html = str(rm)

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

# 清理标题里的 HTML 标签（如 <span class="js_title_inner">）
_clean_title = re.sub(r'<[^>]+>', '', title).strip()
if not _clean_title:
    _clean_title = title
    if not _clean_title:
        # 既无标题又无正文且页面在 2-4MB？可能是纯图片文章
        if len(md.strip()) < 50 and not body_html:
            print("!!! 未能提取到正文标题与内容（可能是纯图片文章或页面结构异常）。")
            sys.exit(3)
title = _clean_title

with open(sys.argv[2], 'w', encoding='utf-8') as f:
    f.write('# ' + title + '\n\n' + md)

print("TITLE:", title)
print("AUTHOR:", author)
print("MD_LEN:", len(md))
