"""
网页内容获取服务 - 多源备用方案
包含：Jina AI Reader、备用服务、直接请求
"""

import requests
import time
from typing import Optional


def fetch_webpage(url: str, max_retries: int = 2) -> str:
    """
    获取网页内容 - 带重试和多源备用
    
    尝试顺序：
    1. Jina AI Reader (60s超时，重试2次)
    2. 备用服务: r.jina.ai/http:// (短超时)
    3. 直接请求 (针对部分允许的网站)
    
    Args:
        url: 目标网页URL
        max_retries: 每个服务的最大重试次数
        
    Returns:
        网页内容文本，失败则返回错误信息
    """
    
    # 清理URL
    clean_url = url.strip()
    if clean_url.startswith('http://') or clean_url.startswith('https://'):
        url_without_scheme = clean_url.replace('https://', '').replace('http://', '')
    else:
        url_without_scheme = clean_url
        clean_url = f"https://{clean_url}"
    
    print(f"[WebFetcher] 开始获取: {clean_url[:60]}...")
    
    # 尝试方案1: Jina AI Reader (主要方案)
    result = _try_jina_reader(clean_url, url_without_scheme, max_retries)
    if not result.startswith("[错误]"):
        return result
    print(f"[WebFetcher] Jina AI Reader 失败: {result[:100]}")
    
    # 尝试方案2: 备用 - 直接使用 https 方案
    result = _try_jina_https(clean_url, max_retries)
    if not result.startswith("[错误]"):
        return result
    print(f"[WebFetcher] Jina HTTPS 方案失败: {result[:100]}")
    
    # 尝试方案3: 直接请求 (对部分网站有效)
    result = _try_direct_request(clean_url, max_retries)
    if not result.startswith("[错误]"):
        return result
    print(f"[WebFetcher] 直接请求失败: {result[:100]}")
    
    # 所有方案都失败
    return f"[错误] 无法获取网页内容，已尝试所有方案。最后错误: {result}"


def _try_jina_reader(original_url: str, url_without_scheme: str, max_retries: int) -> str:
    """尝试使用 Jina AI Reader 获取内容"""
    
    # Jina AI Reader 支持多种格式
    jina_urls = [
        f"https://r.jina.ai/http://{url_without_scheme}",
        f"https://r.jina.ai/http://{url_without_scheme}?format=text",
        f"https://r.jina.ai/https://{url_without_scheme}",
    ]
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    
    last_error = ""
    
    for jina_url in jina_urls:
        for attempt in range(max_retries):
            try:
                print(f"[WebFetcher] Jina尝试 ({attempt+1}/{max_retries}): {jina_url[:60]}...")
                
                response = requests.get(
                    jina_url,
                    headers=headers,
                    timeout=45,  # 45秒超时
                    allow_redirects=True
                )
                
                if response.status_code == 200:
                    content = response.text.strip()
                    
                    # 检查是否是错误页面
                    error_markers = [
                        "Sorry, we couldn't extract the content",
                        "Failed to fetch",
                        "Sorry",
                        "Rate limit exceeded",
                        "Timeout"
                    ]
                    
                    if any(marker in content for marker in error_markers):
                        last_error = f"Jina返回错误页面: {content[:100]}"
                        time.sleep(1)  # 等待1秒后重试
                        continue
                    
                    # 检查内容长度
                    if len(content) < 50:
                        last_error = "Jina返回内容太短"
                        time.sleep(1)
                        continue
                    
                    print(f"[WebFetcher] Jina成功: {len(content)} 字符")
                    return content
                    
                else:
                    last_error = f"HTTP {response.status_code}"
                    if response.status_code == 429:  # Rate limit
                        time.sleep(2)
                    
            except requests.exceptions.Timeout:
                last_error = "请求超时"
                print(f"[WebFetcher] Jina超时，等待重试...")
                time.sleep(2)
                
            except requests.exceptions.RequestException as e:
                last_error = f"网络错误: {str(e)}"
                time.sleep(1)
                
            except Exception as e:
                last_error = f"未知错误: {str(e)}"
    
    return f"[错误] {last_error}"


def _try_jina_https(url: str, max_retries: int) -> str:
    """备用: 使用不同的Jina格式"""
    
    # 尝试直接对 https 的请求
    jina_url = f"https://r.jina.ai/http://{url.replace('https://', '').replace('http://', '')}"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    }
    
    try:
        print(f"[WebFetcher] Jina备用方案...")
        response = requests.get(jina_url, headers=headers, timeout=30, allow_redirects=True)
        
        if response.status_code == 200:
            content = response.text.strip()
            if len(content) > 100 and "Sorry" not in content:
                print(f"[WebFetcher] Jina备用方案成功: {len(content)} 字符")
                return content
                
    except Exception as e:
        pass
    
    return "[错误] Jina备用方案失败"


def _try_direct_request(url: str, max_retries: int) -> str:
    """最后尝试: 直接请求目标网站"""
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.0 Edg/120.0.0.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
        "Accept-Encoding": "gzip, deflate, br",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
    }
    
    # 知乎特殊处理
    if "zhihu.com" in url:
        headers["Referer"] = "https://www.zhihu.com/"
        headers["sec-ch-ua"] = '"Not_A Brand";v="8", "Chromium";v="120", "Microsoft Edge";v="120"'
        headers["sec-ch-ua-mobile"] = "?0"
        headers["sec-ch-ua-platform"] = '"Windows"'
    
    for attempt in range(max_retries):
        try:
            print(f"[WebFetcher] 直接请求尝试 ({attempt+1}/{max_retries})...")
            
            response = requests.get(
                url, 
                headers=headers, 
                timeout=20,
                allow_redirects=True
            )
            
            if response.status_code == 200:
                content = response.text
                if len(content) > 500:
                    print(f"[WebFetcher] 直接请求成功: {len(content)} 字符")
                    return content
            else:
                print(f"[WebFetcher] 直接请求HTTP {response.status_code}")
                
        except Exception as e:
            print(f"[WebFetcher] 直接请求错误: {e}")
            time.sleep(1)
    
    return "[错误] 直接请求失败"
