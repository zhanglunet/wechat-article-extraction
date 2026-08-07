# WeChat Article Extraction Limitations Report

## Summary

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