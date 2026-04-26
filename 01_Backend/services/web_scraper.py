"""
网页爬取模块
从URL爬取网页文章，提取正文并保存为Markdown格式
"""

import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from typing import Optional

from config import Config


# 模拟浏览器 User-Agent
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36"

# 不同网站的爬取策略
WEBSITE_STRATEGIES = {
    "juejin.cn": {
        "name": "掘金",
        "anti_bot": True,
        "need_headers": True,
        "need_referer": False,
    },
    "zhihu.com": {
        "name": "知乎",
        "anti_bot": True,
        "need_headers": True,
        "need_referer": True,
        "referer": "https://www.zhihu.com/",
    },
    "zhuanlan.zhihu.com": {
        "name": "知乎专栏",
        "anti_bot": True,
        "need_headers": True,
        "need_referer": True,
        "referer": "https://zhuanlan.zhihu.com/",
    },
    "csdn.net": {
        "name": "CSDN",
        "anti_bot": False,
    },
    "blog.csdn.net": {
        "name": "CSDN博客",
        "anti_bot": False,
    },
    "mp.weixin.qq.com": {
        "name": "微信公众号",
        "anti_bot": True,
        "need_headers": True,
        "need_referer": False,
        "note": "微信文章需要特殊处理，可能无法直接爬取",
    },
}


class WebScraper:
    """网页爬取器"""

    @staticmethod
    def scrape_url(url: str, timeout: int = 30) -> dict:
        """
        爬取URL并提取正文
        
        Args:
            url: 目标URL
            timeout: 请求超时时间（秒）
        
        Returns:
            {
                "success": bool,
                "title": str,
                "content": str,
                "raw_path": str,
                "filename": str,
                "metadata": dict
            }
        """
        try:
            import trafilatura
        except ImportError:
            return {
                "success": False,
                "error": "网页爬取需要安装trafilatura: pip install trafilatura"
            }

        print(f"[WebScraper] 开始爬取: {url}")

        try:
            # 1. 检测目标网站，选择爬取策略
            domain = urlparse(url).netloc
            strategy = None
            for site_key, site_info in WEBSITE_STRATEGIES.items():
                if site_key in domain:
                    strategy = site_info
                    break
            
            if strategy:
                print(f"[WebScraper] 检测到网站: {strategy['name']}，使用专用策略")
            
            # 2. 下载网页内容
            # 优先使用 requests + 浏览器 UA，提高成功率
            downloaded = WebScraper._fetch_with_requests(url, timeout)
            
            if not downloaded:
                # 降级方案：尝试 trafilatura 内置方法
                print(f"[WebScraper] requests请求失败，尝试trafilatura默认方法...")
                downloaded = trafilatura.fetch_url(url)
            
            if not downloaded:
                return {
                    "success": False,
                    "error": "无法下载网页内容，请检查URL是否可访问或网站是否有反爬机制"
                }

            # 3. 提取正文（使用trafilatura的extract函数）
            extracted = trafilatura.extract(
                downloaded,
                include_comments=False,
                include_tables=True,
                output_format="markdown"
            )

            if not extracted or len(extracted) < 50:
                return {
                    "success": False,
                    "error": "未能提取到有效正文，该页面可能没有文章内容或需要JavaScript渲染"
                }

            # 4. 提取标题
            title = trafilatura.extract_metadata(downloaded)
            title_text = title.title if title and title.title else "未命名文章"

            # 5. 生成文件名
            filename = WebScraper._generate_filename(url, title_text)

            # 6. 确保raw目录存在
            raw_dir = Config.RAW_DIR
            raw_dir.mkdir(parents=True, exist_ok=True)

            raw_path = raw_dir / filename

            # 7. 组装完整Markdown内容
            full_content = WebScraper._format_article(title_text, url, extracted)

            # 8. 保存到raw目录
            with open(raw_path, "w", encoding="utf-8") as f:
                f.write(full_content)

            print(f"[WebScraper] 爬取成功: {filename} ({len(extracted)} 字符)")

            return {
                "success": True,
                "title": title_text,
                "content": extracted,
                "raw_path": str(raw_path),
                "filename": filename,
                "metadata": {
                    "url": url,
                    "author": title.author if title else "",
                    "date": title.date if title else "",
                    "extracted_at": datetime.now().isoformat(),
                    "content_length": len(extracted)
                }
            }

        except Exception as e:
            print(f"[WebScraper] 爬取失败: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": f"爬取失败: {str(e)}"
            }

    @staticmethod
    def _fetch_with_requests(url: str, timeout: int = 30, retries: int = 2) -> str:
        """使用requests模拟浏览器请求获取HTML，支持重试"""
        import requests
        from urllib.parse import urlparse
        
        # 检测目标网站策略
        domain = urlparse(url).netloc
        strategy = None
        for site_key, site_info in WEBSITE_STRATEGIES.items():
            if site_key in domain:
                strategy = site_info
                break
        
        # 构建完整的浏览器请求头
        headers = {
            "User-Agent": BROWSER_UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
            "sec-ch-ua": '"Google Chrome";v="135", "Not-A.Brand";v="8", "Chromium";v="135"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
        }
        
        # 为特定网站添加 Referer
        if strategy and strategy.get("need_referer"):
            referer = strategy.get("referer", f"https://{domain}/")
            headers["Referer"] = referer
            print(f"[WebScraper] 添加Referer: {referer}")
        
        # 重试机制
        for attempt in range(retries + 1):
            try:
                # 随机延迟，模拟人类行为（第一次不延迟）
                if attempt > 0:
                    delay = 2 ** attempt  # 指数退避: 2, 4秒
                    print(f"[WebScraper] 第{attempt + 1}次尝试，等待{delay}秒...")
                    time.sleep(delay)
                else:
                    time.sleep(0.5)  # 首次请求短暂延迟
                
                # 创建session以支持keep-alive
                session = requests.Session()
                
                response = session.get(
                    url, 
                    headers=headers, 
                    timeout=timeout, 
                    allow_redirects=True,
                    verify=True  # 验证SSL证书
                )
                
                response.raise_for_status()
                
                # 设置正确的编码
                response.encoding = response.apparent_encoding
                
                print(f"[WebScraper] requests请求成功: {response.status_code}, {len(response.text)} 字节")
                
                return response.text
                
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 403:
                    print(f"[WebScraper] 第{attempt + 1}次尝试: 403 Forbidden，可能需要更强的反爬策略")
                    if attempt == retries:
                        print(f"[WebScraper] 所有重试失败，该网站可能需要特殊处理（如登录态、JS渲染等）")
                else:
                    print(f"[WebScraper] 第{attempt + 1}次尝试失败: {e}")
                    if attempt == retries:
                        raise
            except Exception as e:
                print(f"[WebScraper] 第{attempt + 1}次尝试失败: {e}")
                if attempt == retries:
                    return None
        
        return None

    @staticmethod
    def _generate_filename(url: str, title: str) -> str:
        """生成安全的文件名"""
        # 清理标题中的非法字符
        safe_title = re.sub(r'[<>:"/\\|?*]', '', title)
        safe_title = safe_title.strip()[:50]  # 限制长度

        # 从URL提取域名作为前缀
        try:
            domain = urlparse(url).netloc.replace('www.', '').split('.')[0]
        except:
            domain = "web"

        # 生成文件名
        if safe_title:
            filename = f"{domain}_{safe_title}.md"
        else:
            # 如果没有标题，使用时间戳
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{domain}_{timestamp}.md"

        return filename

    @staticmethod
    def _format_article(title: str, url: str, content: str) -> str:
        """格式化文章为Markdown格式"""
        return f"""# {title}

> 来源: {url}
> 爬取时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

{content}
"""
