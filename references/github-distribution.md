# 发布/分发本技能（发到 GitHub + 飞书文档）

本技能的目的就是分发给其他 Hermes 实例采用。首发发布于 2026-08：

- **GitHub 公开仓库**: `zhanglunet/wechat-article-extraction`
  (https://github.com/zhanglunet/wechat-article-extraction, main 分支)
- **飞书文档**（含完整 SKILL.md + extract_wx.py + README）: 见文件夹
  「AI 与行业文章精读」中同名文档。

## 分发方式

```bash
git clone https://github.com/zhanglunet/wechat-article-extraction
cp -r wechat-article-extraction ~/.hermes/skills/
# 对方 Hermes 即可 skill_view(name='wechat-article-extraction') 加载
# 或打包分发
tar czf wechat-skill.tar.gz wechat-article-extraction/
```

## 首次发布新仓库的坑（GitHub PAT / GH_TOKEN）

- 用户提供带 `repo` scope 的 PAT 即可推送。若 `gh auth login --with-token` 报
  `missing required scope 'read:org'`，不要重生成 token —— 用
  `export GH_TOKEN=<token>` 环境变量驱动 gh（`gh api`/`gh repo create`/`gh auth setup-git`
  全都能用），绕过 gh 对 login 路径的 scope 校验。
- `git init` 默认在 `master` 分支，`git push -u origin main` 会报
  `src refspec main does not match`。修正顺序：
  `git branch -m master main` → `git push -u origin main` →
  `gh api -X PATCH repos/<o>/<r> -f default_branch=main` → `git push origin --delete master`。
- 发布后务必用 **无 token 的公网请求**验证仓库可见：
  `curl -sL -o /dev/null -w "%{http_code}" https://raw.githubusercontent.com/<o>/<r>/main/SKILL.md`
  返回 200 才算成功。

## 发布到飞书的坑

`lark-cli docs +create --content @file` 的 `@file` 必须用**当前目录内的相对路径**
（`@wechat_skill_doc.md`），绝对路径 `@/tmp/x.md` 会报 `invalid file path`。先 `cd` 到
文件所在目录再用相对路径。

## 更新后同步

每次大幅修订 SKILL.md / extract_wx.py 后：`git add -A && git commit && git push`
到 GitHub，并把变更同步进飞书文档（重新生成或 patch），让"学习采用"的实例拿到最新版。

## 维护：审查 / 合并仓库的 PR

- **先亲自复测，不要盲信报告。** PR/issue 声称"完全无法绕过/硬墙"时，先按报告给的 URL 自己跑一遍抓取+提取。本技能 PR#1 声称两个 URL 被验证页永久拦截，我实测两者都能正常提取（3MB、有 content_noencode）——真实情况是**条件性/间歇性风控**，不是永久屏障。
- **在 PR 分支里落地解决，再合并，而不是只收下报告。** checkout 出 PR 分支（`git fetch origin` → `git checkout -b <branch> origin/<branch>`）→ 改脚本/文档 → commit → `git push origin <branch>` → `gh pr merge <N> --squash --delete-branch`。
- **报告未过度的部分仍保留为历史记录**，顶部加"Important Update/维护者更正"块说明复核结论，正文降为 historical context，不要整篇删掉。
- 自己提的 PR 无法 `gh pr review --approve`（报 `Can not approve your own pull request`），直接 `gh pr merge` 即可。
