#!/usr/bin/env python3
"""
从 HAR 文件中提取 Instagram 图片 URL
从 Chrome DevTools Network HAR 文件中提取所有唯一的图片 CDN URL
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List, Set, Tuple


def is_image_url(url: str, content_type: str) -> bool:
    """
    判断 URL 是否是图片资源
    
    Args:
        url: 请求 URL
        content_type: Content-Type 响应头
    
    Returns:
        是否是图片资源
    """
    url_lower = url.lower()
    content_type_lower = content_type.lower()
    
    # 明确排除非图片资源
    excluded_patterns = [
        r'\.(js|css|svg|mp4|json|woff|woff2|ttf|eot|xml|html|htm)(\?|$)',
        r'/api/',
        r'/graphql',
        r'/static/',
    ]
    
    for pattern in excluded_patterns:
        if re.search(pattern, url_lower):
            return False
    
    # 检查 Content-Type
    if 'image' in content_type_lower:
        # 确保不是 SVG（已排除，但双重检查）
        if 'svg' in content_type_lower:
            return False
        return True
    
    # 检查 URL 扩展名（图片格式）
    image_extensions = ['.jpg', '.jpeg', '.png', '.webp', '.gif']
    for ext in image_extensions:
        if ext in url_lower and re.search(rf'\.{ext[1:]}(\?|$)', url_lower):
            return True
    
    # 检查是否是 Instagram CDN 图片 URL
    instagram_cdn_patterns = [
        r'cdninstagram\.com.*\.(jpg|jpeg|png|webp)',
        r'fbcdn\.net.*\.(jpg|jpeg|png|webp)',
        r'instagram\.com.*/media/.*\.(jpg|jpeg|png|webp)',
        r'scontent.*\.(jpg|jpeg|png|webp)',
    ]
    
    for pattern in instagram_cdn_patterns:
        if re.search(pattern, url_lower):
            return True
    
    return False


def should_exclude_image(url: str) -> bool:
    """
    判断是否应该排除某个图片 URL（如缩略图、头像等）
    
    Args:
        url: 图片 URL
    
    Returns:
        是否应该排除
    """
    url_lower = url.lower()
    
    # 排除小尺寸缩略图（通常包含尺寸参数）
    if re.search(r'[0-9]{2,3}x[0-9]{2,3}', url_lower):
        return True
    
    # 排除头像和图标
    exclude_keywords = [
        'profile_pic',
        'avatar',
        'favicon',
        'icon',
        'logo',
        'thumbnail',
        'thumb',
    ]
    
    for keyword in exclude_keywords:
        if keyword in url_lower:
            return True
    
    return False


def extract_image_urls(har_file_path: str) -> Tuple[int, int, List[str]]:
    """
    从 HAR 文件中提取图片 URL
    
    Args:
        har_file_path: HAR 文件路径
    
    Returns:
        (总请求数, 图片候选数, 唯一图片 URL 列表)
    """
    try:
        with open(har_file_path, 'r', encoding='utf-8') as f:
            har_data = json.load(f)
    except FileNotFoundError:
        print(f"❌ 错误: 文件不存在: {har_file_path}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"❌ 错误: HAR 文件格式无效: {e}", file=sys.stderr)
        sys.exit(1)
    
    # 获取所有请求条目
    entries = har_data.get('log', {}).get('entries', [])
    total_requests = len(entries)
    
    image_candidates = []
    seen_urls: Set[str] = set()
    unique_images = []
    
    # 遍历所有请求
    for entry in entries:
        request = entry.get('request', {})
        response = entry.get('response', {})
        
        url = request.get('url', '').strip()
        if not url:
            continue
        
        status = response.get('status', 0)
        content_type = response.get('contentType', '')
        
        # 只处理成功的请求
        if status != 200:
            continue
        
        # 检查是否是图片
        if is_image_url(url, content_type):
            image_candidates.append(url)
            
            # 检查是否应该排除（缩略图、头像等）
            if should_exclude_image(url):
                continue
            
            # 去重并添加到唯一列表
            if url not in seen_urls:
                seen_urls.add(url)
                unique_images.append(url)
    
    return total_requests, len(image_candidates), unique_images


def main():
    parser = argparse.ArgumentParser(
        description='从 HAR 文件中提取 Instagram 图片 URL',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python extract_urls_from_har.py instagram.har
  python extract_urls_from_har.py instagram.har --output custom_urls.txt
        """
    )
    
    parser.add_argument(
        'har_file',
        nargs='?',
        default='instagram.har',
        help='HAR 文件路径（默认: instagram.har）'
    )
    
    parser.add_argument(
        '--output', '-o',
        default='urls.txt',
        help='输出文件路径（默认: urls.txt）'
    )
    
    args = parser.parse_args()
    
    # 检查 HAR 文件是否存在
    if not Path(args.har_file).exists():
        print(f"❌ 错误: HAR 文件不存在: {args.har_file}", file=sys.stderr)
        sys.exit(1)
    
    print(f"📄 读取 HAR 文件: {args.har_file}")
    print("🔍 正在提取图片 URL...")
    
    # 提取图片 URL
    total_requests, image_candidates_count, unique_images = extract_image_urls(args.har_file)
    
    # 打印统计信息
    print("\n" + "=" * 60)
    print("📊 统计信息:")
    print(f"   总请求数:        {total_requests}")
    print(f"   图片候选数:      {image_candidates_count}")
    print(f"   唯一图片数:      {len(unique_images)}")
    print("=" * 60)
    
    # 保存到文件
    if unique_images:
        output_path = Path(args.output)
        with open(output_path, 'w', encoding='utf-8') as f:
            for url in unique_images:
                f.write(url + '\n')
        
        print(f"\n✅ 已保存 {len(unique_images)} 个唯一图片 URL 到: {output_path}")
        print(f"📝 文件路径: {output_path.absolute()}")
    else:
        print("\n⚠️  警告: 未找到任何图片 URL")
        print("   请检查:")
        print("   1. HAR 文件是否正确导出")
        print("   2. 是否在滚动页面时捕获了图片请求")
        print("   3. 图片请求是否成功（状态码 200）")
        sys.exit(1)


if __name__ == '__main__':
    main()
