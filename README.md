# wechat-article-extraction

提取微信公众号文章（mp.weixin.qq.com/s/...）为结构化内容并交付飞书文档的 Hermes 技能。

## 功能

- curl 抓取公众号文章（自动处理反爬/浏览器 UA）
- 解码微信特有 `content_noencode`（JS 转义字符串，含 `\xHH` 十六进制 UTF-8）
- 转换为干净 Markdown
- 深度分析（增量判断、可迁移洞察、审慎标注）
- 创建飞书 docx + 所有权转移 + 公开设置
- 批量处理 + 快捷方式归档
- 完整的 URL 校验、常见问题与踩坑经验

## 安装（任意 Hermes 实例）

```bash
# 将本技能目录复制到 Hermes 技能目录
cp -r wechat-article-extraction ~/.hermes/skills/
# 或用 tar 打包分发
tar czf wechat-skill.tar.gz wechat-article-extraction/
```

装好后，你的 Hermes 即可通过 `skill_view(name='wechat-article-extraction')` 加载采用。

## 依赖

- `curl`（需支持 `-L`, `-A`, `--compressed`）
- `python3` + `beautifulsoup4`（即 bs4）
- `lark-cli`（飞书文档交付；可选）

## 使用

见 [SKILL.md](wechat-article-extraction/SKILL.md) 完整流程说明。

## License

MIT
