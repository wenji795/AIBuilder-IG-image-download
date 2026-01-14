#!/usr/bin/env python3
"""
Instagram 图片下载脚本
从 urls.txt 文件中读取 URL，并将图片保存到 downloads/<account>/ 目录。
特点：指数退避重试、随机节流、dry-run、最大下载限制、文件名去重与清理、CSV 清单。
"""

import argparse
import csv
import json
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import requests


def get_file_extension_from_url(url: str) -> Optional[str]:
    """从 URL 中提取文件扩展名"""
    match = re.search(r'\.(jpg|jpeg|png|webp|gif)(\?|$)', url, re.IGNORECASE)
    if match:
        ext = match.group(1).lower()
        if ext == 'jpeg':
            ext = 'jpg'
        return ext
    return None


def get_file_extension_from_content_type(content_type: str) -> str:
    """从 Content-Type 头中提取文件扩展名"""
    content_type = content_type.lower()
    if 'jpeg' in content_type or 'jpg' in content_type:
        return 'jpg'
    if 'png' in content_type:
        return 'png'
    if 'webp' in content_type:
        return 'webp'
    if 'gif' in content_type:
        return 'gif'
    return 'jpg'


def get_filename_from_url(url: str) -> Optional[str]:
    """从 URL 中提取文件名"""
    url_path = url.split('?')[0]
    filename = os.path.basename(url_path)
    if filename and '.' in filename:
        filename = re.sub(r'[^a-zA-Z0-9._-]', '_', filename)
        return filename
    return None


def generate_stable_filename(index: int, extension: str) -> str:
    """生成稳定的文件名，如 0001.jpg"""
    return f"{index:04d}.{extension}"


def sanitize_filename(filename: str, default_ext: str = "jpg") -> str:
    """清理文件名，避免非法字符"""
    name, ext = os.path.splitext(filename)
    name = re.sub(r'[^a-zA-Z0-9._-]', '_', name).strip("._")
    ext = ext or f".{default_ext}"
    if not name:
        name = "image"
    return f"{name}{ext}"


def ensure_unique_filename(filename: str, used: Set[str]) -> str:
    """确保文件名唯一，必要时追加 -1, -2 等"""
    if filename not in used:
        used.add(filename)
        return filename
    stem, ext = os.path.splitext(filename)
    counter = 1
    candidate = f"{stem}-{counter}{ext}"
    while candidate in used:
        counter += 1
        candidate = f"{stem}-{counter}{ext}"
    used.add(candidate)
    return candidate


def create_session() -> requests.Session:
    """创建 requests session（重试逻辑在下载函数中手动处理）"""
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'Referer': 'https://www.instagram.com/',
    })
    return session


def download_image(
    session: requests.Session,
    url: str,
    output_path: Path,
    index: int,
    max_retries: int,
    backoff_base: float,
    backoff_jitter: float,
    verbose: bool = False
) -> Tuple[bool, Optional[str], int]:
    """
    下载单个图片，带指数退避

    Returns:
        (成功标志, 错误消息, 字节数)
    """
    if output_path.exists():
        size = output_path.stat().st_size
        if verbose:
            print(f"⏭️  跳过已存在的文件: {output_path.name}")
        return True, None, size

    last_error = None
    for attempt in range(max_retries):
        try:
            if verbose:
                print(f"⬇️  下载中 [{index} 尝试 {attempt + 1}/{max_retries}]: {url[:80]}...")

            response = session.get(url, timeout=30, stream=True)
            response.raise_for_status()

            extension = get_file_extension_from_url(url)
            if not extension:
                content_type = response.headers.get('Content-Type', '')
                extension = get_file_extension_from_content_type(content_type)

            if not output_path.suffix:
                output_path = output_path.with_suffix(f'.{extension}')

            content = response.content
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'wb') as f:
                f.write(content)

            size = len(content)
            if verbose:
                print(f"✅ 完成 [{index}]: {output_path.name} ({size/1024:.1f} KB)")
            return True, None, size

        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response is not None else 'unknown'
            error_msg = f"HTTP {status}"
            if status == 403:
                error_msg += " (访问被拒绝)"
            elif status == 429:
                error_msg += " (请求过多)"
            last_error = error_msg
            recoverable = status in {429, 500, 502, 503, 504}

        except requests.exceptions.RequestException as e:
            last_error = f"请求错误: {str(e)}"
            recoverable = True

        except Exception as e:
            last_error = f"未知错误: {str(e)}"
            recoverable = False

        if attempt < max_retries - 1 and recoverable:
            backoff = backoff_base * (2 ** attempt) + random.uniform(0, backoff_jitter)
            if verbose:
                print(f"↻ 重试等待 {backoff:.2f} 秒: {last_error}")
            time.sleep(backoff)
        else:
            break

    if verbose:
        print(f"❌ 错误 [{index}]: {last_error or '未知错误'}")
    return False, last_error or "未知错误", 0


def read_urls(url_file: str) -> List[str]:
    """从文件中读取 URL，去重并返回列表"""
    urls = []
    seen = set()

    if not os.path.exists(url_file):
        raise FileNotFoundError(f"URL 文件不存在: {url_file}")

    with open(url_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            url = line.strip()
            if not url or url.startswith('#'):
                continue
            if url not in seen:
                seen.add(url)
                urls.append(url)
            else:
                print(f"⚠️  跳过重复 URL (第 {line_num} 行): {url[:60]}...")
    return urls


def determine_filename(url: str, index: int, output_dir: Path) -> Path:
    """确定输出文件名"""
    filename = get_filename_from_url(url)
    if filename:
        filename = sanitize_filename(filename)
        return output_dir / filename

    extension = get_file_extension_from_url(url) or 'jpg'
    filename = sanitize_filename(generate_stable_filename(index, extension))
    return output_dir / filename


def save_report(
    report_path: Path,
    account: str,
    total: int,
    downloaded: int,
    skipped: int,
    failed: int,
    failed_urls: List[Dict[str, str]]
):
    """保存下载报告到 JSON 文件"""
    report = {
        'account': account,
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
        'summary': {
            'total': total,
            'downloaded': downloaded,
            'skipped': skipped,
            'failed': failed
        },
        'failed_urls': failed_urls
    }

    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"📊 报告已保存: {report_path}")


def main():
    parser = argparse.ArgumentParser(
        description='从 urls.txt 下载 Instagram 图片（无自动化抓取，仅按列表下载）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python download_images.py urls.txt --account grapeot
  python download_images.py urls.txt --account grapeot --delay 1.5 --delay-max 2.5
  python download_images.py urls.txt --account grapeot --max 50 --dry-run --verbose
        """
    )

    parser.add_argument('url_file', help='包含图片 URL 的文件路径（每行一个 URL）')
    parser.add_argument('--account', '-a', required=True, help='账户名称（用于创建目录 downloads/<account>/）')
    parser.add_argument('--delay', '-d', type=float, default=1.0, help='请求间最小延迟秒数，默认 1.0')
    parser.add_argument('--delay-max', type=float, default=1.5, help='请求间最大延迟秒数，默认 1.5')
    parser.add_argument('--max', type=int, default=None, help='最多下载的图片数量（默认不限制）')
    parser.add_argument('--dry-run', action='store_true', help='仅预览文件名和 URL，不实际下载')
    parser.add_argument('--retries', type=int, default=3, help='每个 URL 最大尝试次数（含首次，默认 3）')
    parser.add_argument('--backoff-base', type=float, default=1.0, help='指数退避基础秒数，默认 1.0')
    parser.add_argument('--backoff-jitter', type=float, default=0.5, help='退避抖动上限秒数，默认 0.5')
    parser.add_argument('--verbose', '-v', action='store_true', help='显示详细日志')

    args = parser.parse_args()

    try:
        urls = read_urls(args.url_file)
    except FileNotFoundError as e:
        print(f"❌ 错误: {e}")
        sys.exit(1)

    if not urls:
        print("❌ 错误: 未找到有效的 URL")
        sys.exit(1)

    if args.max is not None and args.max > 0:
        urls = urls[:args.max]

    if args.delay_max < args.delay:
        print("❌ 错误: --delay-max 不能小于 --delay")
        sys.exit(1)

    output_dir = Path('downloads') / args.account
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = Path('report.json')
    manifest_path = output_dir / 'manifest.csv'

    print("=" * 60)
    print(f"📁 输出目录: {output_dir.absolute()}")
    print(f"⏱️  延迟设置: {args.delay}-{args.delay_max} 秒（随机，顺序执行，最大并发=1）")
    print(f"📄 URL 文件: {args.url_file}")
    print(f"📊 找到 {len(urls)} 个唯一 URL")
    if args.max:
        print(f"🔢 最大下载数限制: {args.max}")
    if args.dry_run:
        print("🧪 Dry-run 模式：不实际下载文件")
    print("=" * 60)

    session = create_session()

    downloaded = 0
    skipped = 0
    failed = 0
    dry_run_count = 0
    failed_urls = []
    manifest_rows = []

    used_filenames: Set[str] = set()
    for existing in output_dir.iterdir():
        if existing.is_file():
            used_filenames.add(existing.name)

    for index, url in enumerate(urls, 1):
        output_path = determine_filename(url, index, output_dir)
        output_filename = ensure_unique_filename(output_path.name, used_filenames)
        output_path = output_dir / output_filename

        if output_path.exists():
            skipped += 1
            size_bytes = output_path.stat().st_size
            if args.verbose:
                print(f"⏭️  跳过已存在的文件 [{index}/{len(urls)}]: {output_path.name}")
            status = "skipped_existing"
        elif args.dry_run:
            dry_run_count += 1
            size_bytes = 0
            status = "dry_run"
            if args.verbose:
                print(f"🧪 Dry-run 跳过下载 [{index}/{len(urls)}]: {output_path.name}")
        else:
            success, error_msg, size_bytes = download_image(
                session,
                url,
                output_path,
                index,
                args.retries,
                args.backoff_base,
                args.backoff_jitter,
                args.verbose
            )
            if success:
                downloaded += 1
                status = "downloaded"
            else:
                failed += 1
                status = "failed"
                failed_urls.append({'url': url, 'error': error_msg or '未知错误'})

        manifest_rows.append([output_path.name, url, status, size_bytes])

        if not args.verbose:
            progress = (downloaded + skipped + failed + dry_run_count) / len(urls) * 100
            print(
                f"[{index}/{len(urls)}] 进度: {progress:.1f}% | "
                f"✅ {downloaded} | ⏭️  {skipped} | 🧪 {dry_run_count} | ❌ {failed}",
                end='\r'
            )

        if index < len(urls) and not args.dry_run:
            delay = random.uniform(args.delay, args.delay_max)
            time.sleep(delay)

    print("\n" + "=" * 60)
    print("📊 下载完成！")
    print(f"✅ 成功下载: {downloaded}")
    print(f"⏭️  跳过（已存在）: {skipped}")
    if args.dry_run:
        print(f"🧪 Dry-run 跳过: {dry_run_count}")
    print(f"❌ 失败: {failed}")
    print(f"📁 文件保存在: {output_dir.absolute()}")
    print("=" * 60)

    with open(manifest_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['filename', 'url', 'status', 'bytes'])
        writer.writerows(manifest_rows)
    print(f"📝 Manifest 已保存: {manifest_path}")

    save_report(
        report_path,
        args.account,
        len(urls),
        downloaded,
        skipped,
        failed,
        failed_urls
    )

    if failed > 0:
        print("\n⚠️  注意: 如果出现大量失败，请检查：")
        print("   1. URL 是否有效")
        print("   2. 是否触发了访问限制（增加延迟或稍后再试）")
        print("   3. 网络连接是否正常")
        print(f"   4. 查看详细报告: {report_path} 与 {manifest_path}")


if __name__ == '__main__':
    main()
#!/usr/bin/env python3
"""
Instagram 图片下载脚本
从 urls.txt 文件中读取 URL 并下载图片到 downloads/<account>/ 目录
"""

import argparse
import json
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter
try:
    from urllib3.util.retry import Retry
except ImportError:
    from requests.packages.urllib3.util.retry import Retry


def get_file_extension_from_url(url: str) -> Optional[str]:
    """从 URL 中提取文件扩展名"""
    # 尝试从 URL 路径中提取
    match = re.search(r'\.(jpg|jpeg|png|webp|gif)(\?|$)', url, re.IGNORECASE)
    if match:
        ext = match.group(1).lower()
        # 标准化扩展名
        if ext == 'jpeg':
            ext = 'jpg'
        return ext
    return None


def get_file_extension_from_content_type(content_type: str) -> str:
    """从 Content-Type 头中提取文件扩展名"""
    content_type = content_type.lower()
    if 'jpeg' in content_type or 'jpg' in content_type:
        return 'jpg'
    elif 'png' in content_type:
        return 'png'
    elif 'webp' in content_type:
        return 'webp'
    elif 'gif' in content_type:
        return 'gif'
    else:
        return 'jpg'  # 默认


def get_filename_from_url(url: str) -> Optional[str]:
    """从 URL 中提取文件名"""
    # 移除查询参数
    url_path = url.split('?')[0]
    filename = os.path.basename(url_path)
    
    # 检查是否有有效的文件名和扩展名
    if filename and '.' in filename:
        # 清理文件名，只保留安全字符
        filename = re.sub(r'[^a-zA-Z0-9._-]', '_', filename)
        return filename
    
    return None


def generate_stable_filename(index: int, extension: str) -> str:
    """生成稳定的文件名，如 0001.jpg, 0002.jpg"""
    return f"{index:04d}.{extension}"


def create_session() -> requests.Session:
    """创建带重试机制的 requests session"""
    session = requests.Session()
    
    # 配置重试策略
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )
    
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    
    # 设置请求头，模拟浏览器
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'Referer': 'https://www.instagram.com/',
    })
    
    return session


def download_image(
    session: requests.Session,
    url: str,
    output_path: Path,
    index: int,
    verbose: bool = False
) -> Tuple[bool, Optional[str]]:
    """
    下载单个图片
    
    Args:
        session: requests session
        url: 图片 URL
        output_path: 输出文件路径
        index: 文件索引（用于生成文件名）
        verbose: 是否显示详细信息
    
    Returns:
        (成功标志, 错误消息)
    """
    # 如果文件已存在，跳过
    if output_path.exists():
        if verbose:
            print(f"⏭️  跳过已存在的文件: {output_path.name}")
        return True, None
    
    try:
        if verbose:
            print(f"⬇️  下载中 [{index}]: {url[:60]}...")
        
        # 发送请求
        response = session.get(url, timeout=30, stream=True)
        response.raise_for_status()
        
        # 检查状态码
        if response.status_code != 200:
            error_msg = f"HTTP {response.status_code}"
            if verbose:
                print(f"❌ 错误: {error_msg}")
            return False, error_msg
        
        # 确定文件扩展名
        extension = get_file_extension_from_url(url)
        if not extension:
            content_type = response.headers.get('Content-Type', '')
            extension = get_file_extension_from_content_type(content_type)
        
        # 如果输出路径没有扩展名，添加扩展名
        if not output_path.suffix:
            output_path = output_path.with_suffix(f'.{extension}')
        
        # 下载内容
        content = response.content
        
        # 保存文件
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'wb') as f:
            f.write(content)
        
        file_size = len(content) / 1024  # KB
        if verbose:
            print(f"✅ 完成 [{index}]: {output_path.name} ({file_size:.1f} KB)")
        
        return True, None
    
    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP {e.response.status_code}"
        if e.response.status_code == 403:
            error_msg += " (访问被拒绝)"
        elif e.response.status_code == 429:
            error_msg += " (请求过多)"
        if verbose:
            print(f"❌ 错误 [{index}]: {error_msg}")
        return False, error_msg
    
    except requests.exceptions.RequestException as e:
        error_msg = f"请求错误: {str(e)}"
        if verbose:
            print(f"❌ 错误 [{index}]: {error_msg}")
        return False, error_msg
    
    except Exception as e:
        error_msg = f"未知错误: {str(e)}"
        if verbose:
            print(f"❌ 错误 [{index}]: {error_msg}")
        return False, error_msg


def read_urls(url_file: str) -> List[str]:
    """从文件中读取 URL，去重并返回列表"""
    urls = []
    seen = set()
    
    if not os.path.exists(url_file):
        raise FileNotFoundError(f"URL 文件不存在: {url_file}")
    
    with open(url_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            url = line.strip()
            # 忽略空行和注释
            if not url or url.startswith('#'):
                continue
            
            # 去重
            if url not in seen:
                seen.add(url)
                urls.append(url)
            else:
                print(f"⚠️  跳过重复 URL (第 {line_num} 行): {url[:60]}...")
    
    return urls


def determine_filename(url: str, index: int, output_dir: Path) -> Path:
    """
    确定输出文件名
    
    优先级：
    1. URL 中包含的文件名
    2. 生成的稳定文件名（0001.jpg 等）
    """
    # 尝试从 URL 提取文件名
    filename = get_filename_from_url(url)
    if filename:
        return output_dir / filename
    
    # 从 URL 提取扩展名
    extension = get_file_extension_from_url(url)
    if not extension:
        extension = 'jpg'  # 默认扩展名
    
    # 生成稳定文件名
    filename = generate_stable_filename(index, extension)
    return output_dir / filename


def save_report(
    report_path: Path,
    account: str,
    total: int,
    downloaded: int,
    skipped: int,
    failed: int,
    failed_urls: List[Dict[str, str]]
):
    """保存下载报告到 JSON 文件"""
    report = {
        'account': account,
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
        'summary': {
            'total': total,
            'downloaded': downloaded,
            'skipped': skipped,
            'failed': failed
        },
        'failed_urls': failed_urls
    }
    
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print(f"📊 报告已保存: {report_path}")


def main():
    parser = argparse.ArgumentParser(
        description='从 urls.txt 下载 Instagram 图片',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python download_images.py urls.txt --account grapeot
  python download_images.py urls.txt --account grapeot --delay 1.5
  python download_images.py urls.txt --account grapeot --verbose
        """
    )
    
    parser.add_argument(
        'url_file',
        help='包含图片 URL 的文件路径（每行一个 URL）'
    )
    
    parser.add_argument(
        '--account', '-a',
        required=True,
        help='Instagram 账户名称（用于创建目录）'
    )
    
    parser.add_argument(
        '--delay', '-d',
        type=float,
        default=1.0,
        help='请求之间的最小延迟时间（秒，默认: 1.0，实际延迟会随机增加 0-0.5 秒）'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='显示详细信息'
    )
    
    args = parser.parse_args()
    
    # 读取 URL
    try:
        urls = read_urls(args.url_file)
    except FileNotFoundError as e:
        print(f"❌ 错误: {e}")
        sys.exit(1)
    
    if not urls:
        print("❌ 错误: 未找到有效的 URL")
        sys.exit(1)
    
    # 创建输出目录
    output_dir = Path('downloads') / args.account
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 报告文件路径
    report_path = Path('report.json')
    
    print("=" * 60)
    print(f"📁 输出目录: {output_dir.absolute()}")
    print(f"⏱️  延迟设置: {args.delay}-{args.delay + 0.5} 秒（随机）")
    print(f"📄 URL 文件: {args.url_file}")
    print(f"📊 找到 {len(urls)} 个唯一 URL")
    print("=" * 60)
    
    # 创建 session
    session = create_session()
    
    # 统计信息
    downloaded = 0
    skipped = 0
    failed = 0
    failed_urls = []
    
    # 下载图片
    for index, url in enumerate(urls, 1):
        # 确定输出文件名
        output_path = determine_filename(url, index, output_dir)
        
        # 检查是否已存在
        if output_path.exists():
            skipped += 1
            if args.verbose:
                print(f"⏭️  跳过已存在的文件 [{index}/{len(urls)}]: {output_path.name}")
        else:
            # 下载
            success, error_msg = download_image(session, url, output_path, index, args.verbose)
            
            if success:
                downloaded += 1
            else:
                failed += 1
                failed_urls.append({
                    'url': url,
                    'error': error_msg or '未知错误'
                })
        
        # 显示进度（非详细模式）
        if not args.verbose:
            progress = (downloaded + skipped + failed) / len(urls) * 100
            print(f"[{index}/{len(urls)}] 进度: {progress:.1f}% | "
                  f"✅ {downloaded} | ⏭️  {skipped} | ❌ {failed}", end='\r')
        
        # 随机延迟（避免请求过快）
        if index < len(urls):  # 最后一个不需要延迟
            delay = args.delay + random.uniform(0, 0.5)
            time.sleep(delay)
    
    # 打印最终统计
    print("\n" + "=" * 60)
    print("📊 下载完成！")
    print(f"✅ 成功下载: {downloaded}")
    print(f"⏭️  跳过（已存在）: {skipped}")
    print(f"❌ 失败: {failed}")
    print(f"📁 文件保存在: {output_dir.absolute()}")
    print("=" * 60)
    
    # 保存报告
    save_report(
        report_path,
        args.account,
        len(urls),
        downloaded,
        skipped,
        failed,
        failed_urls
    )
    
    # 警告信息
    if failed > 0:
        print("\n⚠️  注意: 如果出现大量失败，请检查：")
        print("   1. URL 是否有效")
        print("   2. 是否触发了访问限制（增加延迟）")
        print("   3. 网络连接是否正常")
        print(f"   4. 查看详细报告: {report_path}")


if __name__ == '__main__':
    main()
