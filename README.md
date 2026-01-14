# Instagram 公开账户图片下载工具

## ⚠️ 道德使用声明

**重要提醒：**
- ✅ 仅用于下载**公开可见**的内容
- ✅ 手动操作，不使用自动化工具
- ✅ 尊重速率限制，避免过度请求
- ✅ 如果遇到访问限制，立即停止
- ✅ 仅用于个人学习或合法用途
- ❌ 不要绕过任何访问控制或反机器人机制
- ❌ 不要使用登录凭证或自动化脚本

---

## 📋 工作流程概述

1. **手动浏览** Instagram 公开账户页面
2. **使用 Chrome DevTools** 收集图片 URL
3. **保存 URL** 到 `urls.txt` 文件
4. **运行下载脚本** 批量下载图片

---

## 🔧 第一步：使用 Chrome DevTools 收集图片 URL

### 1.1 打开 DevTools

1. 在 Chrome 浏览器中打开 Instagram 公开账户页面（例如：`https://www.instagram.com/username/`）
2. 按 `F12` 或 `Cmd+Option+I` (Mac) / `Ctrl+Shift+I` (Windows) 打开开发者工具
3. 点击 **Network（网络）** 标签页

### 1.2 配置网络过滤器

在 Network 标签页中：

1. **清除现有请求**：点击左上角的 🚫 清除按钮
2. **启用保留日志**：勾选 "Preserve log"（保留日志）复选框
3. **设置过滤器**：
   - 在过滤器栏输入：`Img` 或点击过滤器图标选择 "Img"
   - 或者使用过滤器：`Type:image` 或 `-is:document -is:stylesheet -is:script`

### 1.3 识别图片请求

**Instagram 图片 CDN URL 特征：**
- 域名通常包含：`instagram.com`, `cdninstagram.com`, `fbcdn.net`
- URL 格式示例：
  - `https://scontent-xxx.cdninstagram.com/v/...`
  - `https://instagram.com/p/xxx/media/?size=...`
  - `https://scontent.cdninstagram.com/v/t51.2885-15/...`
- 文件扩展名：`.jpg`, `.jpeg`, `.png`, `.webp`
- 请求类型：`GET`
- 状态码：`200` (成功)

**需要忽略的资源：**
- ❌ CSS 文件 (`*.css`)
- ❌ JavaScript 文件 (`*.js`)
- ❌ 字体文件 (`*.woff`, `*.ttf`)
- ❌ 图标文件 (`favicon.ico`)
- ❌ 小尺寸缩略图（通常 URL 中包含 `150x150`, `240x240` 等）
- ❌ 头像图片（通常 URL 中包含 `profile_pic`）

### 1.4 手动滚动页面加载图片

1. **开始滚动**：在 Instagram 页面上缓慢向下滚动
2. **观察 Network 标签**：新的图片请求会出现在列表中
3. **继续滚动**：直到加载完所有想要下载的图片
4. **等待加载完成**：确保所有图片请求都已完成（状态码为 200）

### 1.5 收集图片 URL

#### 方法 A：手动复制（推荐用于少量图片）

1. 在 Network 标签中，找到图片请求
2. 右键点击请求 → 选择 "Copy" → "Copy link address"
3. 将 URL 粘贴到 `urls.txt` 文件中（每行一个）

#### 方法 B：使用 HAR 导出（推荐用于大量图片）

1. 在 Network 标签中，右键点击任意请求
2. 选择 "Save all as HAR with content"
3. 保存 HAR 文件为 `instagram.har`（或任意名称）
4. 使用提供的 Python 脚本提取 URL：
   ```bash
   # 默认使用 instagram.har，输出到 urls.txt
   python extract_urls_from_har.py
   
   # 或指定自定义文件名
   python extract_urls_from_har.py instagram.har
   python extract_urls_from_har.py instagram.har --output urls.txt
   ```
   
   脚本会自动：
   - 提取所有唯一的图片 CDN URL
   - 过滤掉非图片资源（js/css/svg/mp4/json 等）
   - 排除缩略图、头像、图标等
   - 显示统计信息（总请求数、图片候选数、唯一图片数）

#### 方法 C：使用控制台脚本（快速方法）

1. 在 DevTools 中切换到 **Console（控制台）** 标签
2. 运行以下 JavaScript 代码：
   ```javascript
   // 获取所有图片请求的 URL
   const imageUrls = [];
   performance.getEntriesByType('resource')
     .filter(entry => entry.initiatorType === 'img' || 
                     (entry.name.includes('cdninstagram.com') && 
                      (entry.name.match(/\.(jpg|jpeg|png|webp)/i))))
     .forEach(entry => {
       if (!imageUrls.includes(entry.name)) {
         imageUrls.push(entry.name);
       }
     });
   
   // 复制到剪贴板
   const text = imageUrls.join('\n');
   navigator.clipboard.writeText(text).then(() => {
     console.log(`已复制 ${imageUrls.length} 个 URL 到剪贴板`);
   });
   
   // 也在控制台显示
   console.log(imageUrls);
   ```
3. 将剪贴板中的内容粘贴到 `urls.txt`

---

## 📥 第二步：提取和准备 URL 文件

### 2.1 从 HAR 文件提取 URL（如果使用方法 B）

如果您使用 HAR 文件方法收集 URL，运行提取脚本：

```bash
python extract_urls_from_har.py instagram.har
```

这将：
- 读取 `instagram.har` 文件
- 提取所有唯一的图片 CDN URL
- 过滤非图片资源（js/css/svg/mp4/json 等）
- 保存到 `urls.txt`（每行一个 URL）
- 显示统计信息

### 2.2 准备 URL 文件

创建 `urls.txt` 文件，每行一个图片 URL：
```
https://scontent-xxx.cdninstagram.com/v/t51.2885-15/xxx.jpg
https://scontent-xxx.cdninstagram.com/v/t51.2885-15/yyy.jpg
...
```

## 📥 第三步：下载图片

### 3.1 安装依赖

```bash
pip install -r requirements.txt
```

### 3.2 运行下载脚本

**基本用法（必需参数）：**
```bash
python download_images.py urls.txt --account grapeot
```

脚本会自动：
- 创建目录结构：`downloads/grapeot/`
- 去重 URL（自动跳过重复项）
- 生成稳定的文件名（如果 URL 中没有文件名，使用 0001.jpg, 0002.jpg 等）
- 从 Content-Type 检测文件扩展名
- 跳过已下载的文件
- 生成下载报告：`report.json`

### 3.3 脚本选项

```bash
# 设置延迟（秒）- 避免请求过快（默认 1.0 秒，实际会随机增加 0-0.5 秒）
python download_images.py urls.txt --account grapeot --delay 1.5

# 显示详细输出
python download_images.py urls.txt --account grapeot --verbose

# 完整示例
python download_images.py urls.txt --account grapeot --delay 1.5 --verbose
```

### 3.4 脚本特性

- ✅ **自动去重**：自动跳过重复的 URL
- ✅ **稳定文件名**：
  - 如果 URL 包含文件名，保留原文件名
  - 否则生成稳定编号：0001.jpg, 0002.jpg 等
- ✅ **智能扩展名检测**：从 URL 或 Content-Type 头自动检测
- ✅ **重试机制**：自动重试失败的请求（最多 3 次）
- ✅ **速率限制**：随机延迟（1.0-1.5 秒），避免请求过快
- ✅ **进度跟踪**：实时显示下载进度
- ✅ **报告生成**：自动生成 `report.json` 包含下载统计和失败记录

---

## 🛡️ 道德使用指南

### 速率限制
- ✅ 在脚本中设置延迟（建议 1-2 秒/请求）
- ✅ 不要同时发起大量并发请求
- ✅ 如果遇到 429 (Too Many Requests) 错误，增加延迟时间

### 访问控制
- ✅ 如果收到 403 (Forbidden) 或 401 (Unauthorized) 错误，立即停止
- ✅ 不要尝试绕过任何访问限制
- ✅ 仅访问公开可见的内容

### 内容使用
- ✅ 尊重版权和知识产权
- ✅ 不要重新分发或商业使用未经授权的内容
- ✅ 仅用于个人学习或研究目的

---

## 🔍 故障排除

### 问题：Network 标签中没有看到图片请求
**解决方案：**
- 确保已清除之前的请求记录
- 检查过滤器设置是否正确
- 尝试刷新页面并重新打开 DevTools

### 问题：下载的图片损坏或无法打开
**解决方案：**
- 检查 URL 是否完整
- 确保 URL 指向实际的图片文件（不是 HTML 页面）
- 尝试在浏览器中直接打开 URL 验证

### 问题：收到 403 或 429 错误
**解决方案：**
- 立即停止下载
- 增加延迟时间（至少 3-5 秒）
- 等待一段时间后再试
- 如果持续出现，停止使用此方法

---

## 📝 注意事项

1. **Instagram 可能会更改其 API 和 CDN 结构**，如果方法失效，请更新脚本
2. **URL 可能有时效性**，建议尽快下载
3. **大量下载可能触发限制**，请适度使用
4. **始终遵守 Instagram 的服务条款**

---

## 📚 相关资源

- [Chrome DevTools 文档](https://developer.chrome.com/docs/devtools/)
- [Instagram 服务条款](https://help.instagram.com/581066165581870)

## 🧠 Reflection

This project enabled me to achieve the intended learning objectives by combining ethical awareness, technical investigation, and AI-assisted development. Each objective below reflects a specific skill or understanding gained through practical implementation.

### 1. Learning to Navigate Platform Restrictions Ethically

Through this project, I learned how to work within platform-imposed restrictions without attempting to bypass them. Rather than using automated scraping tools, login credentials, or session cookies, I constrained the workflow to manual browsing of a public Instagram profile. Automation was applied only to resources that had already been publicly loaded by the browser.

This approach reinforced an important principle: ethical automation requires understanding not only what is technically possible, but also what is appropriate. Designing explicit safeguards such as rate limiting, manual interaction, and early termination on access errors helped ensure that the solution respected platform boundaries.

---

### 2. Gaining Experience with Browser Developer Tools for Network Analysis

I gained hands-on experience using Chrome DevTools, particularly the Network tab, to observe and analyze browser requests. By filtering and inspecting image requests, I learned how to identify content delivered through content delivery networks (CDNs) rather than relying on visible HTML structure.

This process demonstrated that dynamic web applications often separate presentation from data delivery. Understanding how to inspect network traffic allowed me to extract meaningful information from a complex web application in a controlled and transparent manner.

---

### 3. Understanding How to Handle Dynamically Loaded Content

Instagram’s use of infinite scrolling and dynamic content loading initially made traditional HTML-based scraping ineffective. Through this project, I learned to adapt by triggering content loading manually and capturing the resulting network requests instead of attempting to parse incomplete or continuously changing DOM structures.

This shift in approach helped me understand that handling dynamic content often requires monitoring runtime behavior rather than static page structure, which is a transferable skill for working with modern web applications.

---

### 4. Developing AI-Assisted Programming Skills for Automating Complex Tasks

AI tools were used throughout the project to support script generation, error interpretation, and interface design. Rather than delegating the entire solution to AI, I provided clear constraints, inputs, and expected outcomes, treating AI as a collaborative development assistant.

This experience improved my ability to use AI effectively for automating multi-step tasks, particularly in generating maintainable command-line tools with error handling, logging, and safety checks. The project highlighted that successful AI-assisted programming depends on precise problem framing and continuous human oversight.

---

Overall, this project strengthened my ability to design ethical automation workflows, analyze web application behavior, and apply AI tools responsibly in a real-world engineering context.
