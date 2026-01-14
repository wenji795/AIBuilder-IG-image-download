# 快速开始指南

## 如何运行

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 准备 URL 文件

创建 `urls.txt` 文件，每行一个图片 URL：

```
https://scontent-xxx.cdninstagram.com/v/t51.2885-15/xxx.jpg
https://scontent-xxx.cdninstagram.com/v/t51.2885-15/yyy.jpg
```

### 3. 运行下载脚本

```bash
python download_images.py urls.txt --account grapeot
```

**必需参数：**
- `urls.txt` - 包含图片 URL 的文件路径
- `--account` 或 `-a` - Instagram 账户名称（用于创建目录）

**可选参数：**
- `--delay` 或 `-d` - 请求之间的延迟时间（秒，默认 1.0）
- `--verbose` 或 `-v` - 显示详细信息

### 4. 查看结果

- **下载的图片**：保存在 `downloads/<account>/` 目录
- **下载报告**：保存在 `report.json` 文件

## 示例

```bash
# 基本用法
python download_images.py urls.txt --account grapeot

# 增加延迟（避免请求过快）
python download_images.py urls.txt --account grapeot --delay 2.0

# 显示详细信息
python download_images.py urls.txt --account grapeot --verbose

# 完整示例
python download_images.py urls.txt --account grapeot --delay 1.5 --verbose
```

## 输出结构

```
downloads/
└── grapeot/
    ├── 0001.jpg
    ├── 0002.jpg
    ├── image_filename.jpg
    └── ...

report.json  # 下载统计报告
```

## 功能特性

- ✅ 自动去重 URL
- ✅ 稳定文件名（0001.jpg, 0002.jpg 等）
- ✅ 自动检测文件扩展名
- ✅ 重试机制（最多 3 次）
- ✅ 速率限制（随机延迟）
- ✅ 跳过已下载文件
- ✅ 生成下载报告

