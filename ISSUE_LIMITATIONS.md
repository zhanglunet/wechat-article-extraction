# WeChat Article Extraction Limitations Report

## ⚠️ Important Update (2026-08-08)

**Maintainer verification:** The two URLs reported below as "hard anti-bot barrier" (`eDSrSusdHLBBjWjyVprO_A`, `Prvh2twtiyS6em8Wk2JP0Q`) were **re-tested on 2026-08-08 and both extracted normally** (2-4MB, valid `content_noencode`, real article titles):

- `eDSrSusdHLBBjWjyVprO_A` → 《一天1100通售后电话，AI如何释放156 万元人工服务产能？》
- `Prvh2twtiyS6em8Wk2JP0Q` → 《OpenAI 疯狂白送，DeepSeek 反手涨价，GPT-6 下周见？》

**Conclusion:** The `wappoc_appmsgcaptcha` verification barrier is **conditional / intermittent** — triggered per IP / fingerprint / rate-limit thresholds, NOT a permanent property of specific articles. It can appear for any article under some environments and resolve under others. It is a real risk to handle, but it is **not** "completely unextractable."

**Resolution added (see matching code changes):**
1. `scripts/extract_wx.py` now includes hard-stop detection for verification pages — it prints a clear error and exits non-zero instead of emitting an empty/fake extraction.
2. `GUIDE.md` / `SKILL.md` gained a "微信验证页拦截" troubleshooting entry + user guidance.
3. Guidance: retry from a different IP / network, or manually copy in the WeChat app. Verification is often lifted on retry.

**Reported limitation (for historical context, describing the environment where it occurred):**

---

During testing and deployment of this skill for extracting WeChat MP (mp.weixin.qq.com/s/...) articles, I encountered severe limitations that affect the practical usability of automated extraction.

## Problem Description

Many WeChat articles return a verification page instead of actual content. This appears to be a new level of anti-bot protection.

### Affected URLs (Test Cases)

1. `https://mp.weixin.qq.com/s/eDSrSusdHLBBjWjyVprO_A`
2. `https://mp.weixin.qq.com/s/Prvh2twtiyS6em8Wk2JP0Q`

### Symptoms

- Page returns 18KB HTML instead of expected 2-4MB article
- Content is: "当前环境异常，完成验证后即可继续访问"
- Links lead to `mp.weixin.qq.com/mp/wappoc_appmsgcaptcha` page
- User must click "去验证" but this is not bypassable

## Investigation Results

### Testing Methods Attempted

| Method | Result |
|--------|--------|
| Desktop Chrome UA | ✗ Verification page |
| Android Pixel UA | ✗ Verification page |
| iPhone Safari UA | ✗ Verification page |
| MicroMessenger UA (WeChat app) | ✗ Verification page |
| curl with various headers | ✗ Verification page |
| BeautifulSoup parsing | ✗ No content_noencode field |
| browser_navigate | ✗ Verification page |
| jina.ai proxy | ✗ Verification page |
| Content extraction scripts | ✗ All return empty |

### Technical Details

The `wappoc_appmsgcaptcha` endpoint appears to be a hard barrier that:
1. Cannot be bypassed with User-Agent spoofing
2. Does not expose `content_noencode` field
3. Returns small HTML (~18KB) instead of full article (~2-4MB)
4. Browser automation loops back to same page

## Impact

- **Critical**: Many recent articles are completely inaccessible via automation
- **Workaround Required**: Users must manually copy text from mobile WeChat
- **False Negative**: Tools report successful HTTP requests but content is inaccessible

## Proposed Documentation Additions

1. **KNOWN LIMITATIONS section**: Document that some articles are unextractable
2. **Hard Stop detection**: Add detection for `wappoc_appmsgcaptcha` pages
3. **User guidance**: Provide clear instructions for when automated extraction fails
4. **Alternative workflows**: Suggest manual copying or title-based analysis fallback

## Related Issue Patterns

This matches the pattern described in:
- `web/web-content-extraction-umbrella` - "Hard Stop" situations
- WeChat "参数错误" barrier (similar but different error message)
- Anti-bot content stripping (returns large HTML but no content)

## Recommendation

Add prominent documentation that this skill may fail for articles protected by WeChat's latest anti-bot mechanisms, and provide clear user guidance for these cases.

---
*Reported via: Hermes Agent integration testing*  
*Date: 2026-08-07*