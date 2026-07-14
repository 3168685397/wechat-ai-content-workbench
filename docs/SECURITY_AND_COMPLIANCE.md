# 安全与合规边界

## 不进入仓库的内容

- `.env` 和任何真实 API Key。
- 微信公众号后台原始抓取数据。
- 微信 access token、media id、draft media id。
- 未确认授权的图片素材。
- 用户个人隐私数据。

## 默认安全开关

`.env.example` 中默认：

```text
ENABLE_DEEPSEEK_ANALYSIS=false
ENABLE_VISION_ANALYSIS=false
ENABLE_IMAGE_GENERATION=false
ENABLE_AUTO_WRITING=false
WECHAT_DRAFT_ONLY=true
```

这意味着项目默认不会调用付费模型，也不会自动写入公众号草稿箱。

## 发布边界

允许：

- 分析自己有权限访问的数据。
- 分析公开可访问的竞品标题和链接。
- 使用官方 API 或授权 API。
- 生成草稿、提示词、排版文件和质检清单。

不允许：

- 绕过验证码、登录权限或平台限制。
- 抓取非公开数据。
- 未经确认自动发布或群发。
- 直接使用未确认授权的素材发公众号。

## 微信接口边界

`scripts/wechat_api_draft_upload.py` 只支持写入草稿箱，且要求：

```text
WECHAT_DRAFT_ONLY=true
```

项目不包含自动群发接口调用。
