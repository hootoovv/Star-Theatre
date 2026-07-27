#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
qwmp4_scraper.py — qwmp4.com 全站剧目爬虫（增量版）
=====================================================

功能：
1. 爬取 5 个频道（电影/电视剧/综艺/动漫/短剧）所有分页中的剧目卡片
2. 增量爬取：始终从第1页开始，连续5页无新增卡片则提前结束
3. 增量下载：比对 cards.json 与本地文件，仅下载缺失的 HTML 和封面图片
4. 未完结剧目刷新：阶段一与二之间，识别"近期可能更新"的未完结剧
   （episode_status 形如"更新至第13集"且 update_time 在窗口内），
   将旧 HTML 归档到同级 history/ 子目录后重新下载，并在阶段三用最新
   页面内容重建磁力/网盘/在线链接（删旧加新）。
5. 从本地 HTML 提取结构化信息
6. 增量更新：新增剧目插入 DB，已有剧目更新元数据和资源链接；
   电影频道的伪 ongoing（如 更新至HD）入库时自动规范化去掉前缀。
7. 支持键盘中断后优雅退出，支持断点续传下载
8. 服务器限流（520 等）处理：检测到任一限流响应即判定站点进入限流模式
   （通常持续约 6 小时），立即中止本次运行的所有同站网络请求，
   但仍继续执行仅依赖本地文件的第三阶段解析

用法：
    python qwmp4_scraper.py                    # 增量运行（爬取+下载+解析+入库）
    python qwmp4_scraper.py --skip-crawl      # 跳过爬取和下载，仅解析本地 HTML 并入库
    python qwmp4_scraper.py --crawl-only      # 仅爬取和下载，不解析入库
    python qwmp4_scraper.py --test            # 测试模式：每频道只爬 2 页
    python qwmp4_scraper.py --full            # 全量模式：忽略已有卡片，重新爬取所有页面

依赖：
    pip install requests beautifulsoup4 lxml
"""

import argparse
import json
import os
import re
import shutil
import signal
import sqlite3
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from bs4 import BeautifulSoup, Comment
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter

# ============================================================
# 全局配置
# ============================================================
BASE_URL = "https://www.qwmp4.com"
DOWNLOAD_DIR = Path(__file__).parent
HTML_DIR = DOWNLOAD_DIR / "html"
COVER_DIR = DOWNLOAD_DIR / "cover"
DB_PATH = DOWNLOAD_DIR / "qwmp4.db"
PROGRESS_FILE = DOWNLOAD_DIR / "crawl_progress.json"

# 频道映射：频道ID → 中文名
CHANNELS = {
    "1": "电影",
    "2": "电视剧",
    "3": "综艺",
    "4": "动漫",
    "30": "短剧",
}

# 线程数
MAX_WORKERS_DOWNLOAD = 8
MAX_WORKERS_PARSE = 4

# 请求配置
REQUEST_TIMEOUT = 30
REQUEST_DELAY = 0.3  # 每次频道翻页请求间隔（秒）
RETRY_TIMES = 3
# 视为限流的状态码。
# 经观察：该站点一旦进入限流模式，后续约 6 小时内任何请求都会返回这些状态码，
# 因此检测到任一此类响应即判定为限流，立即中止本次运行的所有同站网络访问。
RATE_LIMIT_STATUSES = {520, 521, 522, 523, 524}

# 批量提交大小（Phase 3 数据库写入）
BATCH_SIZE = 200

# 未完结剧目刷新配置（Phase 1.5）
# update_time 距今天 <= N 天的未完结剧视为"近期可能更新"，需刷新。
# "几天前"指相对现在的近期更新——最后一集近期播出，剧目很可能仍在连载。
REFRESH_WINDOW_DAYS = 7
# 同一剧目两次刷新的最小间隔（天），防止每次运行都重复刷新同一未完结剧。
REFRESH_COOLDOWN_DAYS = 7

# 全局退出标志（键盘中断时置 True）
shutdown_flag = threading.Event()

# 全局限流标志：任一请求收到 520 等限流响应后立即置位，
# 本次运行不再对站点发起任何网络请求（限流通常持续约 6 小时，重试无意义），
# 但仍会继续执行仅依赖本地文件的第三阶段解析。
rate_limit_flag = threading.Event()
_rate_limit_lock = threading.Lock()

# 线程锁
print_lock = threading.Lock()

# 预编译正则表达式
RE_MOVIE_ID = re.compile(r"/mv/(\d+)\.html")
RE_COVER_EXT = re.compile(r"\.(jpg|jpeg|png|webp|gif|bmp)", re.IGNORECASE)
RE_YEAR = re.compile(r"(\d{4})")
RE_RATING_NUM = re.compile(r"[\d.]+")
RE_RATING_PERCENT = re.compile(r"(\d+)%")
RE_RELEASE = re.compile(r"(\d{4}(?:-\d{2}-\d{2})?)\s*(?:\(([^)]+)\))?")
RE_EP_NUMBER = re.compile(r"(\d+)")

# 别名分隔符正则
RE_ALIAS_COMMA = re.compile(r"[，,]")
RE_ALIAS_ENGLISH = re.compile(r"[a-zA-Z]")

# 集数提取正则列表（预编译）
EP_PATTERNS = [
    re.compile(r"\[(?:全|完)(\d+)集\]", re.IGNORECASE),
    re.compile(r"\[第?(\d+)[集话]\]", re.IGNORECASE),
    re.compile(r"第(\d+)[集话]"),
    re.compile(r"【(\d+)集全】"),
    re.compile(r"【第?(\d+)[集话]】"),
    re.compile(r"【全(\d+)集】"),
    re.compile(r"EP?(\d+)", re.IGNORECASE),
    re.compile(r"S\d+E(\d+)", re.IGNORECASE),
    re.compile(r"\[(\d+)-(\d+)\]"),
    re.compile(r"\[(\d{1,3})\]"),
]

# 合法封面扩展名集合
COVER_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}

# 尝试使用 lxml 解析器（更快）
try:
    import lxml  # noqa: F401

    BS_PARSER = "lxml"
except ImportError:
    BS_PARSER = "html.parser"


def safe_print(*args, **kwargs):
    with print_lock:
        print(*args, **kwargs, flush=True)


# ============================================================
# 信号处理
# ============================================================
_interrupt_count = 0


def signal_handler(sig, frame):
    global _interrupt_count
    _interrupt_count += 1
    if _interrupt_count == 1:
        safe_print(
            "\n[!] 收到中断信号 (Ctrl+C)，正在优雅退出...\n"
            "    再按一次 Ctrl+C 强制退出（未保存进度可能丢失）"
        )
        shutdown_flag.set()
    elif _interrupt_count >= 2:
        safe_print("\n[!!] 强制退出！")
        sys.exit(1)


signal.signal(signal.SIGINT, signal_handler)


# ============================================================
# HTTP 会话（带连接池和自动重试）
# ============================================================
_thread_local = threading.local()


def get_session():
    """每个线程独立的 requests.Session，配置连接池和自动重试"""
    if not hasattr(_thread_local, "session"):
        session = requests.Session()
        session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Referer": BASE_URL + "/",
            }
        )
        # 配置连接池：每个主机最多 10 个连接，总连接池 20
        adapter = HTTPAdapter(
            pool_connections=10,
            pool_maxsize=10,
            max_retries=Retry(
                total=RETRY_TIMES,
                backoff_factor=0.5,
                status_forcelist=[429, 500, 502, 503, 504],
            ),
        )
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        _thread_local.session = session
    return _thread_local.session


def _trip_rate_limit(status):
    """
    收到限流响应（520 等）时调用：置全局限流标志。
    仅在首次触发时打印提示（避免多线程下重复刷屏）。
    """
    with _rate_limit_lock:
        already = rate_limit_flag.is_set()
        rate_limit_flag.set()
    if not already:
        safe_print(
            f"[!] 检测到服务器限流 (HTTP {status})。"
            f"该站点限流通常持续约 6 小时，本次运行将跳过后续所有网络请求，"
            f"仅继续处理已下载的本地内容"
        )


def fetch_with_retry(url, retry=RETRY_TIMES):
    """
    带重试的 HTTP GET（第二阶段下载使用）。
    - 404：资源地址不正确（永久性缺失），不重试、不处置，直接返回 None
    - 520/521/522/523/524：服务器限流，立即置全局限流标志并返回 None。
      （限流持续约 6 小时，重试无意义，本次运行不再访问站点）
    """
    if rate_limit_flag.is_set():
        return None
    session = get_session()
    for attempt in range(retry):
        if shutdown_flag.is_set() or rate_limit_flag.is_set():
            return None
        try:
            resp = session.get(url, timeout=REQUEST_TIMEOUT)
            status = resp.status_code

            # 404：资源地址不正确，永久性失败，无需重试和处置
            if status == 404:
                return None

            # 限流状态码：立即中止本次运行的所有同站访问
            if status in RATE_LIMIT_STATUSES:
                _trip_rate_limit(status)
                return None

            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            if attempt < retry - 1:
                time.sleep(0.5 * (attempt + 1))
            else:
                safe_print(f"[!] 请求失败 {url}: {e}")
                return None
    return None


def fetch_with_rate_limit_retry(url):
    """
    第一阶段翻页请求使用。
    - 限流状态码（520 等）：服务器限流持续约 6 小时，重试无意义，
      立即置全局限流标志并返回哨兵 "RATE_LIMIT"。
    - 401：不重试，直接返回响应供上层处理。
    - 其他网络错误：重试 RETRY_TIMES 次后放弃，返回 None。
    """
    if rate_limit_flag.is_set():
        return "RATE_LIMIT"
    session = get_session()
    retry_count = 0

    while retry_count < RETRY_TIMES and not shutdown_flag.is_set():
        try:
            resp = session.get(url, timeout=REQUEST_TIMEOUT)

            # 限流状态码：立即中止本次运行的所有同站访问
            if resp.status_code in RATE_LIMIT_STATUSES:
                _trip_rate_limit(resp.status_code)
                return "RATE_LIMIT"

            # 401：不重试，直接返回响应以便上层处理
            if resp.status_code == 401:
                safe_print(f"[!] 认证错误 (401)，不进行重试: {url}")
                return resp

            resp.raise_for_status()
            return resp

        except requests.RequestException as e:
            retry_count += 1
            if retry_count < RETRY_TIMES:
                time.sleep(0.5 * retry_count)
            else:
                safe_print(f"[!] 请求异常 {url}: {e}")
                return None

    return None


# ============================================================
# 进度管理 — 原子写入
# ============================================================
progress_lock = threading.Lock()
CARDS_FILE = DOWNLOAD_DIR / "cards.json"


def _atomic_write_json(filepath, data):
    """原子写入 JSON 文件：先写临时文件，再 rename，避免中断时写坏"""
    tmp_fd, tmp_path = tempfile.mkstemp(dir=str(filepath.parent), suffix=".tmp")
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp_path, str(filepath))
    except Exception:
        # 清理临时文件
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def load_progress():
    """加载爬取进度（增量模式下仅保留 Phase 3 解析进度）"""
    if PROGRESS_FILE.exists():
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {
        "parsed_html": {},  # channel_id -> [movie_id, ...]
    }


def save_progress(progress):
    """原子保存爬取进度"""
    with progress_lock:
        _atomic_write_json(PROGRESS_FILE, progress)


def load_cards():
    """加载已持久化的卡片数据"""
    if CARDS_FILE.exists():
        try:
            with open(CARDS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {}


def save_cards(cards_data):
    """原子持久化卡片数据"""
    with progress_lock:
        _atomic_write_json(CARDS_FILE, cards_data)


# ============================================================
# 第一阶段：增量爬取频道页面，收集剧目卡片链接
# ============================================================
def scrape_channel_page(channel_id, page_num):
    """
    爬取频道某一页，返回该页所有卡片的 [(movie_id, detail_url, cover_url), ...]
    如果该页无内容（已超过最大页），返回空列表。
    请求失败返回 None。
    """
    if page_num == 1:
        url = f"{BASE_URL}/vt/{channel_id}.html"
    else:
        url = f"{BASE_URL}/vt/{channel_id}-{page_num}.html"

    # 使用带限流重试的请求函数
    resp = fetch_with_rate_limit_retry(url)

    # 限流哨兵：本次运行不再访问站点
    if resp == "RATE_LIMIT":
        return "RATE_LIMIT"

    # 如果返回None，可能是网络错误（已重试后失败）
    if not resp:
        return None

    # 如果是401错误，返回特殊标记
    if resp.status_code == 401:
        return "RATE_LIMIT_EXCEEDED"

    resp.encoding = "utf-8"
    soup = BeautifulSoup(resp.text, BS_PARSER)
    cards = []
    seen_ids = set()

    for li in soup.select("ul.content-list > li"):
        # 详情页链接
        a_tag = li.select_one(".li-img a[href*='/mv/']")
        if not a_tag:
            a_tag = li.select_one(".li-bottom h3 a[href*='/mv/']")
        if not a_tag:
            continue
        href = a_tag.get("href", "")
        match = RE_MOVIE_ID.search(href)
        if not match:
            continue
        movie_id = match.group(1)
        if movie_id in seen_ids:
            continue
        seen_ids.add(movie_id)
        detail_url = BASE_URL + href if href.startswith("/") else href

        # 封面图片
        img_tag = li.select_one(".li-img img")
        cover_url = ""
        if img_tag:
            cover_url = img_tag.get("src", "") or img_tag.get("data-src", "")
        if cover_url.startswith("//"):
            cover_url = "https:" + cover_url

        cards.append((movie_id, detail_url, cover_url))

    return cards


# 增量爬取：连续多少页无新增卡片时提前结束该频道
INCREMENTAL_DUPLICATE_PAGE_LIMIT = 3


def collect_all_cards(channel_id, cards_data, test_mode=False, full_mode=False):
    """
    增量爬取频道所有分页。
    策略：
        - 始终从第1页开始爬取
        - 对照 cards.json 中已有卡片判断是否新增
        - 如果连续 INCREMENTAL_DUPLICATE_PAGE_LIMIT 页全部卡片均已存在，提前结束
        - full_mode 下忽略已有卡片，从头全量爬取

    返回：本次新增的卡片列表（用于日志统计）
    """
    # 加载已有卡片
    existing_cards = [tuple(c) for c in cards_data.get(channel_id, [])]
    existing_ids = {c[0] for c in existing_cards}

    max_pages = 2 if test_mode else 999999
    page_num = 1
    consecutive_dup_pages = 0  # 连续全部卡片已存在的页数
    rate_limit_hit = False  # 是否遇到限流重试失败

    # 构建结果集
    all_cards = list(existing_cards)
    new_cards = []  # 本次新增的卡片

    safe_print(
        f"    [频道{channel_id}] 从第1页开始爬取，"
        f"已有 {len(existing_cards)} 张卡片"
        + (" [全量模式]" if full_mode else " [增量模式]")
    )

    while page_num <= max_pages and not shutdown_flag.is_set() and not rate_limit_flag.is_set():
        safe_print(f"    [频道{channel_id}] 正在爬取第 {page_num} 页...")

        cards = scrape_channel_page(channel_id, page_num)

        # 限流：立即结束本频道爬取（后续频道也由上层判断跳过）
        if cards == "RATE_LIMIT":
            safe_print(
                f"    [频道{channel_id}] 第 {page_num} 页触发服务器限流，"
                "提前结束爬取"
            )
            rate_limit_hit = True
            break

        # 处理限流重试失败的情况（兼容旧的 401 哨兵）
        if cards == "RATE_LIMIT_EXCEEDED":
            safe_print(
                f"    [频道{channel_id}] 第 {page_num} 页因限流重试失败，"
                "跳过当前频道的爬取"
            )
            rate_limit_hit = True
            break

        if cards is None:
            safe_print(f"    [频道{channel_id}] 第 {page_num} 页请求失败，跳过")
            page_num += 1
            # 保存当前进度（即使请求失败也保存已有数据）
            cards_data[channel_id] = [list(c) for c in all_cards]
            save_cards(cards_data)
            continue

        if len(cards) == 0:
            safe_print(f"    [频道{channel_id}] 第 {page_num} 页无内容，已到末尾")
            break

        # 去重（防止翻页重叠），统计新增
        page_new_count = 0
        for card in cards:
            if card[0] not in existing_ids:
                all_cards.append(card)
                existing_ids.add(card[0])
                new_cards.append(card)
                page_new_count += 1

        # 连续全部已存在计数（仅增量模式下生效）
        if not full_mode:
            if page_new_count == 0:
                consecutive_dup_pages += 1
            else:
                consecutive_dup_pages = 0
        else:
            consecutive_dup_pages = 0  # 全量模式下不提前结束

        safe_print(
            f"    [频道{channel_id}] 第 {page_num} 页："
            f"本页新增 {page_new_count}/{len(cards)}，"
            f"累计 {len(all_cards)}，本次新增 {len(new_cards)}"
            + (
                f" [连续{consecutive_dup_pages}页全部已存在]"
                if consecutive_dup_pages > 0
                else ""
            )
        )

        # 增量模式下，连续多页全部已存在则提前结束
        if not full_mode and consecutive_dup_pages >= INCREMENTAL_DUPLICATE_PAGE_LIMIT:
            safe_print(
                f"    [频道{channel_id}] 连续 {INCREMENTAL_DUPLICATE_PAGE_LIMIT} 页"
                f"全部卡片已存在，提前结束爬取"
            )
            break

        # 每页保存一次卡片数据，确保中断后已有数据不丢失
        cards_data[channel_id] = [list(c) for c in all_cards]
        save_cards(cards_data)

        page_num += 1
        time.sleep(REQUEST_DELAY)

    # 输出最终统计
    if rate_limit_hit:
        safe_print(
            f"    [频道{channel_id}] 爬取中断（因服务器限流），"
            f"已收集 {len(all_cards)} 张卡片，本次新增 {len(new_cards)} 张"
        )
    else:
        safe_print(
            f"    [频道{channel_id}] 收集完毕，共 {len(all_cards)} 张卡片，"
            f"本次新增 {len(new_cards)} 张"
        )

    return new_cards


# ============================================================
# 第二阶段：多线程下载 HTML 和封面图片（改进版：基于 cards.json 断点续传）
# ============================================================
def _scan_existing_files(directory, extensions=None):
    """
    预扫描目录中已有文件的 stem 集合。
    返回 set of str (文件名不含扩展名)。
    """
    existing = set()
    if not directory.exists():
        return existing
    for f in directory.iterdir():
        if f.is_file():
            if extensions is None or f.suffix.lower() in extensions:
                existing.add(f.stem)
    return existing


def download_html_file(movie_id, detail_url, save_dir):
    """下载剧目详情页 HTML，成功返回 True"""
    filepath = save_dir / f"{movie_id}.html"
    if filepath.exists():
        return True

    resp = fetch_with_retry(detail_url)
    if not resp:
        return False

    try:
        resp.encoding = "utf-8"
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(resp.text)
        return True
    except IOError as e:
        safe_print(f"[!] 保存 HTML 失败 {movie_id}: {e}")
        return False


def download_cover_image(movie_id, cover_url, save_dir, existing_covers):
    """
    下载封面图片，成功返回 True。
    existing_covers: 预扫描的已有封面文件 stem 集合。
    """
    if not cover_url:
        return True

    # 先用内存集合判断（O(1)），避免 glob 遍历
    if movie_id in existing_covers:
        return True

    ext_match = RE_COVER_EXT.search(cover_url)
    ext = ext_match.group(1).lower() if ext_match else "jpg"
    filepath = save_dir / f"{movie_id}.{ext}"

    # 再次检查文件是否存在（防止内存集合未更新）
    if filepath.exists():
        existing_covers.add(movie_id)
        return True

    resp = fetch_with_retry(cover_url)
    if not resp:
        return False

    try:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "wb") as f:
            f.write(resp.content)
        existing_covers.add(movie_id)  # 更新内存集合
        return True
    except IOError as e:
        safe_print(f"[!] 保存封面失败 {movie_id}: {e}")
        return False


def sync_channel_files(channel_id, channel_name, cards_list):
    """
    检查指定频道的卡片，下载缺失的 HTML 和封面图片。
    参数:
        cards_list: 从 cards.json 加载的该频道所有卡片列表
                   [(movie_id, detail_url, cover_url), ...]
    """
    html_dir = HTML_DIR / channel_name
    cover_dir = COVER_DIR / channel_name

    # 1. 预扫描已有文件（一次 I/O，后续 O(1) 查找）
    existing_html = _scan_existing_files(html_dir, {".html"})
    existing_covers = _scan_existing_files(cover_dir, COVER_EXTS)

    # 2. 筛选出需要下载的任务
    tasks = []
    for movie_id, detail_url, cover_url in cards_list:
        if movie_id not in existing_html:
            tasks.append(("html", movie_id, detail_url, html_dir))
        if cover_url and movie_id not in existing_covers:
            tasks.append(("cover", movie_id, cover_url, cover_dir))

    if not tasks:
        safe_print(f"    [{channel_name}] 所有文件已存在，跳过下载")
        return

    safe_print(
        f"    [{channel_name}] 待下载 {len(tasks)} 个文件 "
        f"(HTML: {sum(1 for t in tasks if t[0]=='html')}, "
        f"封面: {sum(1 for t in tasks if t[0]=='cover')})"
    )

    completed_html = 0
    completed_cover = 0
    failed = 0

    try:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS_DOWNLOAD) as executor:
            futures = {}
            for task in tasks:
                if shutdown_flag.is_set() or rate_limit_flag.is_set():
                    break
                task_type, movie_id, url, save_dir = task
                if task_type == "html":
                    future = executor.submit(
                        download_html_file, movie_id, url, save_dir
                    )
                else:
                    future = executor.submit(
                        download_cover_image, movie_id, url, save_dir, existing_covers,
                    )
                futures[future] = task

            for future in as_completed(futures):
                if shutdown_flag.is_set() or rate_limit_flag.is_set():
                    executor.shutdown(wait=False, cancel_futures=True)
                    break
                task = futures[future]
                task_type = task[0]
                try:
                    result = future.result()
                    if result:
                        if task_type == "html":
                            completed_html += 1
                        else:
                            completed_cover += 1
                    else:
                        failed += 1
                except Exception as e:
                    safe_print(f"[!] 下载异常 {task[1]}: {e}")
                    failed += 1

                # 定期输出进度（每 50 个文件）
                total = completed_html + completed_cover
                if total > 0 and total % 50 == 0:
                    safe_print(
                        f"    [{channel_name}] 进度："
                        f"{total}/{len(tasks)} "
                        f"(HTML: {completed_html}, 封面: {completed_cover})"
                    )

    except KeyboardInterrupt:
        shutdown_flag.set()
        safe_print(f"    [{channel_name}] 键盘中断，正在退出...")

    skipped = len(tasks) - (completed_html + completed_cover + failed)
    summary = (
        f"    [{channel_name}] 下载完成：HTML {completed_html}, "
        f"封面 {completed_cover}, 失败 {failed}"
    )
    if rate_limit_flag.is_set() and skipped > 0:
        summary += f", 因限流跳过 {skipped}"
    safe_print(summary)


def phase2_check_and_download():
    """
    第二阶段：读取 cards.json，比对本地文件，下载缺失的 HTML 和封面。
    此逻辑独立于第一阶段的运行状态，支持中断后的断点续传。
    """
    safe_print("\n" + "=" * 60)
    safe_print("第二阶段：检查 cards.json 并下载缺失文件")
    safe_print("=" * 60)

    cards_data = load_cards()
    total_cards = sum(len(v) for v in cards_data.values())
    if total_cards == 0:
        safe_print("    无卡片数据，跳过下载")
        return

    safe_print(f"    共 {total_cards} 张卡片记录，开始检查本地文件...")

    for channel_id, channel_name in CHANNELS.items():
        if shutdown_flag.is_set() or rate_limit_flag.is_set():
            break
        channel_cards = [tuple(c) for c in cards_data.get(channel_id, [])]
        if not channel_cards:
            safe_print(f"    [{channel_name}] 无卡片记录，跳过")
            continue
        sync_channel_files(channel_id, channel_name, channel_cards)

    safe_print("\n第二阶段完成")


# ============================================================
# 第三阶段：解析本地 HTML 文件，提取结构化信息
# ============================================================
def parse_alias_text(raw_text):
    """解析别名文本，适配多种分隔符"""
    text = raw_text.strip()
    if not text:
        return []

    # 优先按 " / " 分割（最常见）
    if " / " in text:
        parts = [p.strip() for p in text.split(" / ")]
    elif "/" in text:  # 斜杠前后无空格的情况
        parts = [p.strip() for p in text.split("/")]
    elif "|" in text:
        parts = [p.strip() for p in text.split("|")]
    elif "&" in text and not RE_ALIAS_ENGLISH.search(text):
        # & 分隔（仅限非英文，避免误拆英文人名如 "Tom & Jerry"）
        parts = [p.strip() for p in text.split("&")]
    elif "，" in text or "," in text:
        parts = [p.strip() for p in RE_ALIAS_COMMA.split(text)]
    else:
        # 无法识别分隔符，整段作为一个别名
        parts = [text]

    return [p for p in parts if p]


def extract_rating_and_link(rating_div):
    """从评分 div 中提取各评分源的信息"""
    result = {
        "douban_score": None,
        "douban_link": None,
        "imdb_score": None,
        "imdb_link": None,
        "mal_score": None,
        "mal_link": None,
        "rottentomatoes_score": None,
        "rottentomatoes_link": None,
    }
    if not rating_div:
        return result

    for a_tag in rating_div.find_all("a"):
        href = a_tag.get("href", "")
        span = a_tag.find("span")
        if not span:
            continue
        text = span.get_text(strip=True)

        if "douban.com" in href:
            result["douban_link"] = href
            if "N/A" not in text:
                m = RE_RATING_NUM.search(text)
                result["douban_score"] = float(m.group()) if m else None
        elif "imdb.com" in href:
            result["imdb_link"] = href
            if "N/A" not in text:
                m = RE_RATING_NUM.search(text)
                result["imdb_score"] = float(m.group()) if m else None
        elif "myanimelist.net" in href:
            result["mal_link"] = href
            if "N/A" not in text:
                m = RE_RATING_NUM.search(text)
                result["mal_score"] = float(m.group()) if m else None
        elif "rottentomatoes.com" in href:
            result["rottentomatoes_link"] = href
            if "N/A" not in text:
                m = RE_RATING_PERCENT.search(text)
                result["rottentomatoes_score"] = int(m.group(1)) if m else None

    return result


def extract_meta_info(soup):
    """从 .main-ui-meta 提取所有元信息"""
    info = {
        "title": None,
        "year": None,
        "episode_status": None,
        "update_time": None,
        "directors": [],
        "screenwriters": [],
        "actors": [],
        "genres": [],
        "region": None,
        "language": None,
        "release_date": None,
        "release_location": None,
        "duration": None,
        "aliases": [],
        "douban_score": None,
        "douban_link": None,
        "imdb_score": None,
        "imdb_link": None,
        "mal_score": None,
        "mal_link": None,
        "rottentomatoes_score": None,
        "rottentomatoes_link": None,
        "synopsis": None,
        "cover_ext": None,
    }
    meta_div = soup.select_one(".main-ui-meta")
    if not meta_div:
        return info

    # 剧名
    h1 = meta_div.find("h1")
    if h1:
        # 深拷贝 h1 以避免修改 soup
        h1_copy = BeautifulSoup(str(h1), BS_PARSER)
        year_span = h1_copy.find("span", class_="year")
        if year_span:
            year_text = year_span.get_text(strip=True)
            year_match = RE_YEAR.search(year_text)
            if year_match:
                info["year"] = int(year_match.group(1))
            year_span.decompose()
        info["title"] = h1_copy.get_text(strip=True)

    # 集数状态和更新时间
    otherbox = meta_div.find("div", class_="otherbox")
    if otherbox:
        ems = otherbox.find_all("em")
        if len(ems) >= 1:
            info["episode_status"] = ems[0].get_text(strip=True)
        if len(ems) >= 2:
            info["update_time"] = ems[1].get_text(strip=True)

    # 遍历各字段 div
    for div in meta_div.find_all("div", recursive=False):
        if "otherbox" in div.get("class", []):
            continue

        label_span = div.find("span", recursive=False)
        if not label_span:
            continue
        label_text = label_span.get_text(strip=True).rstrip("：")
        if not label_text:
            continue

        # 获取 label 后的剩余文本（不修改 soup）
        full_text = div.get_text(strip=True)
        label_with_colon = label_span.get_text(strip=True)
        remaining_text = full_text[len(label_with_colon) :].strip()

        # 获取所有 <a> 标签
        links = div.find_all("a")

        if label_text == "导演":
            info["directors"] = [
                a.get_text(strip=True) for a in links if a.get_text(strip=True)
            ]
        elif label_text == "编剧":
            info["screenwriters"] = [
                a.get_text(strip=True) for a in links if a.get_text(strip=True)
            ]
        elif label_text == "主演":
            info["actors"] = [
                a.get_text(strip=True) for a in links if a.get_text(strip=True)
            ]
        elif label_text == "类型":
            info["genres"] = [
                a.get_text(strip=True) for a in links if a.get_text(strip=True)
            ]
        elif label_text == "地区":
            if links:
                info["region"] = links[0].get_text(strip=True)
            elif remaining_text:
                info["region"] = remaining_text
        elif label_text == "语言":
            if links:
                lang_text = links[0].get_text(strip=True)
                info["language"] = lang_text if lang_text else None
            elif remaining_text:
                info["language"] = remaining_text if remaining_text else None
        elif label_text == "上映":
            # 格式：YYYY-MM-DD(Location) 或 YYYY-MM-DD 或 YYYY
            release_match = RE_RELEASE.match(remaining_text)
            if release_match:
                info["release_date"] = release_match.group(1) or None
                info["release_location"] = release_match.group(2) or None
        elif label_text == "片长":
            info["duration"] = remaining_text or None
        elif label_text == "又名":
            info["aliases"] = parse_alias_text(remaining_text)
        elif label_text == "评分":
            ratings = extract_rating_and_link(div)
            info.update(ratings)

    # 剧集介绍
    introduce_div = soup.select_one(".movie-introduce")
    if introduce_div:
        # 优先取完整介绍（sqjj_a）
        full_p = introduce_div.find("p", class_="sqjj_a")
        if full_p:
            full_p_copy = BeautifulSoup(str(full_p), BS_PARSER)
            span = full_p_copy.find("span", class_="sq_jj")
            if span:
                span.decompose()
            info["synopsis"] = full_p_copy.get_text(strip=True)
        else:
            short_p = introduce_div.find("p", class_="zkjj_a")
            if short_p:
                short_p_copy = BeautifulSoup(str(short_p), BS_PARSER)
                span = short_p_copy.find("span", class_="zk_jj")
                if span:
                    span.decompose()
                info["synopsis"] = short_p_copy.get_text(strip=True)

    # 封面图片扩展名
    cover_img = soup.select_one(".main-left-1 .img img")
    if cover_img:
        src = cover_img.get("src", "")
        ext_match = RE_COVER_EXT.search(src)
        if ext_match:
            info["cover_ext"] = ext_match.group(1).lower()

    return info


def extract_online_play(soup):
    """提取在线播放地址。返回 [(platform_name, episode_index, url), ...]"""
    results = []
    sbox = soup.select_one("div#url div.sBox")
    if not sbox:
        return results

    # 获取播放源标签名
    tabs = sbox.select("ul.py-tabs li")
    tab_names = []
    for tab in tabs:
        # 标签名是 tab 的直接文本节点（内部 div 是集数）
        tab_copy = BeautifulSoup(str(tab), BS_PARSER)
        num_div = tab_copy.find("div")
        if num_div:
            num_div.decompose()
        tab_names.append(tab_copy.get_text(strip=True))

    # 获取各播放源的剧集列表
    play_lists = sbox.select("div.bd ul.player")
    for idx, ul in enumerate(play_lists):
        platform = tab_names[idx] if idx < len(tab_names) else f"源{idx+1}"
        for li in ul.find_all("li"):
            a = li.find("a")
            if not a:
                continue
            href = a.get("href", "")
            if href.startswith("/"):
                href = BASE_URL + href
            ep_text = a.get_text(strip=True)
            # 提取集数索引
            ep_match = RE_EP_NUMBER.search(ep_text)
            ep_index = int(ep_match.group(1)) if ep_match else None
            results.append((platform, ep_index, href))

    return results


def extract_magnet_links(soup):
    """提取迅雷（磁力）下载链接。返回 [(resolution, episode_index, url, display_name), ...]"""
    results = []
    url_div = soup.select_one("div#url")
    if not url_div:
        return results

    down_links = url_div.select("div.down-link")
    for dl in down_links:
        # 判断是否为迅雷下载区域
        first_link = dl.select_one("a.folder")
        if not first_link:
            continue
        href = first_link.get("href", "")
        if not href.startswith("magnet:"):
            continue  # 这是网盘区域，跳过

        # 获取分辨率标签
        tabs = dl.select("ul.tab-title li.title")
        tab_names = []
        for tab in tabs:
            tab_copy = BeautifulSoup(str(tab), BS_PARSER)
            badge = tab_copy.find("span", class_="badge")
            if badge:
                badge.decompose()
            tab_names.append(tab_copy.get_text(strip=True))

        # 获取各分辨率的下载列表
        content_lists = dl.select("div.down-list ul.content")
        for idx, ul in enumerate(content_lists):
            resolution = (
                tab_names[idx] if idx < len(tab_names) else f"分辨率{idx+1}"
            )
            for li in ul.find_all("li", class_="down-list2"):
                a = li.select_one("a.folder")
                if not a:
                    continue
                magnet_url = a.get("href", "")
                if not magnet_url.startswith("magnet:"):
                    continue
                # 从标题中提取集数信息
                display_name = a.get("title", "") or a.get_text(strip=True)
                ep_index = _extract_episode_index(display_name)
                results.append((resolution, ep_index, magnet_url, display_name))
        # 只处理第一个磁力区域
        break

    return results


def extract_cloud_drive_links(soup):
    """提取网盘下载链接。返回 [(platform_name, episode_index, url, display_name), ...]"""
    results = []
    url_div = soup.select_one("div#url")
    if not url_div:
        return results

    down_links = url_div.select("div.down-link")
    for dl in down_links:
        first_link = dl.select_one("a.folder")
        if not first_link:
            continue
        href = first_link.get("href", "")
        if href.startswith("magnet:"):
            continue  # 跳过迅雷区域

        # 获取网盘标签
        tabs = dl.select("ul.tab-title li.title")
        tab_names = []
        for tab in tabs:
            tab_copy = BeautifulSoup(str(tab), BS_PARSER)
            badge = tab_copy.find("span", class_="badge")
            if badge:
                badge.decompose()
            tab_names.append(tab_copy.get_text(strip=True))

        content_lists = dl.select("div.down-list ul.content")
        for idx, ul in enumerate(content_lists):
            platform = (
                tab_names[idx] if idx < len(tab_names) else f"网盘{idx+1}"
            )
            for li in ul.find_all("li", class_="down-list2"):
                a = li.select_one("a.folder")
                if not a:
                    continue
                cloud_url = a.get("href", "")
                if not cloud_url or cloud_url.startswith("magnet:"):
                    continue
                display_name = a.get("title", "") or a.get_text(strip=True)
                ep_index = _extract_episode_index(display_name)
                results.append((platform, ep_index, cloud_url, display_name))

    return results


def _extract_episode_index(title):
    """从磁力链接或网盘链接标题中提取集数索引"""
    if not title:
        return None
    for pat in EP_PATTERNS:
        m = pat.search(title)
        if m:
            # 范围模式如 [01-24]，表示合集
            if len(m.groups()) > 1 and m.group(2):
                return None  # 合集标记为空
            return int(m.group(1))
    return None


def parse_html_file(html_path, channel_name, movie_id):
    """解析单个 HTML 文件，返回完整的结构化信息 dict"""
    try:
        with open(html_path, "r", encoding="utf-8") as f:
            html_content = f.read()
    except (IOError, UnicodeDecodeError) as e:
        safe_print(f"[!] 读取文件失败 {html_path}: {e}")
        return None

    # 移除 HTML 注释（避免解析到注释中的重复内容）
    soup = BeautifulSoup(html_content, BS_PARSER)
    for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
        comment.extract()

    meta_info = extract_meta_info(soup)
    online_play = extract_online_play(soup)
    magnet_links = extract_magnet_links(soup)
    cloud_drive = extract_cloud_drive_links(soup)

    # 如果 HTML 中没有封面扩展名信息，尝试从本地文件推断
    if not meta_info.get("cover_ext"):
        cover_dir = COVER_DIR / channel_name
        for ext in ["jpg", "jpeg", "png", "webp", "gif", "bmp"]:
            if (cover_dir / f"{movie_id}.{ext}").exists():
                meta_info["cover_ext"] = ext
                break
        else:
            meta_info["cover_ext"] = "jpg"  # 默认

    return {
        "channel_name": channel_name,
        "movie_id": movie_id,
        "meta": meta_info,
        "online_play": online_play,
        "magnet_links": magnet_links,
        "cloud_drive": cloud_drive,
    }


def parse_episode_count(episode_status):
    """
    从集数状态文本提取集数。
    "36集全" → 36, "更新至第29集" → 29, "全集" → None, "HD" → None
    """
    if not episode_status:
        return None
    match = RE_EP_NUMBER.search(episode_status)
    return int(match.group(1)) if match else None


# ============================================================
# 集数状态判定与规范化（刷新逻辑 + 电影伪 ongoing 修复共用）
# ============================================================
# OVA/OAD/EP 等特典/番外标记（忽略大小写）
RE_SPECIAL_EP = re.compile(r"OVA|OAD|EP", re.IGNORECASE)

# episode_status 中的"更新"前缀
_UPDATE_PREFIXES = ("更新至", "更新第")


def _strip_update_prefix(episode_status):
    """去掉 `更新至`/`更新第` 前缀；无前缀返回原值。"""
    for prefix in _UPDATE_PREFIXES:
        if episode_status.startswith(prefix):
            return episode_status[len(prefix):]
    return episode_status


def _has_episode_info(after_text):
    """
    判断"更新至"之后的文本是否携带真正的剧集进度信息。
    True = 含集数/期数/数字(集数或日期)/OVA/OAD/EP 标记。
    """
    if "集" in after_text or "期" in after_text:
        return True
    if any(c.isdigit() for c in after_text):
        return True
    if RE_SPECIAL_EP.search(after_text):
        return True
    return False


def is_likely_ongoing(episode_status):
    """
    判断剧目是否"未完结、可能仍有更新"（用于刷新候选筛选）。
    True  = 真 ongoing：有 更新至/更新第 + 后缀携带剧集信息 + 未标 完结。
    False = 已完结 / 非连载标记 / 画质语言伪阳性。

    样例：
        更新至第13集       → True   （真连载）
        更新至05集         → True
        更新至20260504     → True   （综艺按日期更新）
        更新至OVA02        → True
        更新至05集完结     → False  （已完结）
        更新至HD           → False  （画质伪阳性）
        HD / 超清 / 全24集 → False  （非连载标记）
    """
    if not episode_status:
        return False
    if "更新至" not in episode_status and "更新第" not in episode_status:
        return False
    if "完结" in episode_status:
        return False
    return _has_episode_info(
        episode_status.split("更新至", 1)[-1]
        if "更新至" in episode_status
        else episode_status.split("更新第", 1)[-1]
    )


def is_movie_status_false_positive(episode_status):
    """
    判断电影 episode_status 是否为"伪 ongoing"误报：
    `更新至/更新第` 前缀之后没有任何剧集进度信息（只剩画质/语言等噪声）。
    例如 更新至HD / 更新至中 / 更新至粤语 / 更新至下。

    注意：`更新至07集完结` 不算误报——后缀含"集+完结"，是有意义的完结状态，
    去掉前缀会丢失语义，应原样保留。
    """
    if not episode_status:
        return False
    if not episode_status.startswith(_UPDATE_PREFIXES):
        return False
    return not _has_episode_info(_strip_update_prefix(episode_status))


def normalize_episode_status(channel_type, episode_status):
    """
    入库前的 episode_status 规范化。
    电影频道存在源站噪声（更新至HD 等），去掉无意义的"更新至"前缀，
    避免伪 ongoing 污染刷新逻辑。其他频道原样返回。
    """
    if channel_type == "电影" and is_movie_status_false_positive(episode_status):
        return _strip_update_prefix(episode_status)
    return episode_status


# ============================================================
# 第四阶段：SQLite 数据库操作（支持增量更新）
# ============================================================
DB_SCHEMA = """
-- 剧目表
CREATE TABLE IF NOT EXISTS drama (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_type TEXT NOT NULL,
    title TEXT NOT NULL,
    year INTEGER,
    episode_count INTEGER,
    episode_status TEXT,
    update_time TEXT,
    release_date TEXT,
    release_location TEXT,
    duration TEXT,
    douban_score REAL,
    douban_link TEXT,
    imdb_score REAL,
    imdb_link TEXT,
    mal_score REAL,
    mal_link TEXT,
    rottentomatoes_score INTEGER,
    rottentomatoes_link TEXT,
    synopsis TEXT,
    cover_filename TEXT,
    origin_id TEXT NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_refreshed_at TIMESTAMP
);

-- 导演表
CREATE TABLE IF NOT EXISTS director (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

-- 编剧表
CREATE TABLE IF NOT EXISTS screenwriter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

-- 演员表
CREATE TABLE IF NOT EXISTS actor (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

-- 类型表
CREATE TABLE IF NOT EXISTS genre (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

-- 地区表
CREATE TABLE IF NOT EXISTS region (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

-- 语言表
CREATE TABLE IF NOT EXISTS language (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

-- 别名表
CREATE TABLE IF NOT EXISTS alias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alias_name TEXT NOT NULL
);

-- 在线地址表
CREATE TABLE IF NOT EXISTS online_url (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    episode_index INTEGER,
    url TEXT NOT NULL UNIQUE
);

-- 磁力链接表
CREATE TABLE IF NOT EXISTS magnet_url (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resolution TEXT,
    episode_index INTEGER,
    display_name TEXT,
    url TEXT NOT NULL UNIQUE
);

-- 网盘表
CREATE TABLE IF NOT EXISTS cloud_drive (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    episode_index INTEGER,
    display_name TEXT,
    url TEXT NOT NULL UNIQUE
);

-- ====== 关系表 ======
CREATE TABLE IF NOT EXISTS drama_director (
    drama_id INTEGER NOT NULL,
    director_id INTEGER NOT NULL,
    PRIMARY KEY (drama_id, director_id),
    FOREIGN KEY (drama_id) REFERENCES drama(id),
    FOREIGN KEY (director_id) REFERENCES director(id)
);

CREATE TABLE IF NOT EXISTS drama_screenwriter (
    drama_id INTEGER NOT NULL,
    screenwriter_id INTEGER NOT NULL,
    PRIMARY KEY (drama_id, screenwriter_id),
    FOREIGN KEY (drama_id) REFERENCES drama(id),
    FOREIGN KEY (screenwriter_id) REFERENCES screenwriter(id)
);

CREATE TABLE IF NOT EXISTS drama_actor (
    drama_id INTEGER NOT NULL,
    actor_id INTEGER NOT NULL,
    PRIMARY KEY (drama_id, actor_id),
    FOREIGN KEY (drama_id) REFERENCES drama(id),
    FOREIGN KEY (actor_id) REFERENCES actor(id)
);

CREATE TABLE IF NOT EXISTS drama_genre (
    drama_id INTEGER NOT NULL,
    genre_id INTEGER NOT NULL,
    PRIMARY KEY (drama_id, genre_id),
    FOREIGN KEY (drama_id) REFERENCES drama(id),
    FOREIGN KEY (genre_id) REFERENCES genre(id)
);

CREATE TABLE IF NOT EXISTS drama_region (
    drama_id INTEGER NOT NULL,
    region_id INTEGER NOT NULL,
    PRIMARY KEY (drama_id, region_id),
    FOREIGN KEY (drama_id) REFERENCES drama(id),
    FOREIGN KEY (region_id) REFERENCES region(id)
);

CREATE TABLE IF NOT EXISTS drama_language (
    drama_id INTEGER NOT NULL,
    language_id INTEGER NOT NULL,
    PRIMARY KEY (drama_id, language_id),
    FOREIGN KEY (drama_id) REFERENCES drama(id),
    FOREIGN KEY (language_id) REFERENCES language(id)
);

CREATE TABLE IF NOT EXISTS drama_alias (
    drama_id INTEGER NOT NULL,
    alias_id INTEGER NOT NULL,
    PRIMARY KEY (drama_id, alias_id),
    FOREIGN KEY (drama_id) REFERENCES drama(id),
    FOREIGN KEY (alias_id) REFERENCES alias(id)
);

CREATE TABLE IF NOT EXISTS drama_online_url (
    drama_id INTEGER NOT NULL,
    online_url_id INTEGER NOT NULL,
    PRIMARY KEY (drama_id, online_url_id),
    FOREIGN KEY (drama_id) REFERENCES drama(id),
    FOREIGN KEY (online_url_id) REFERENCES online_url(id)
);

CREATE TABLE IF NOT EXISTS drama_magnet_url (
    drama_id INTEGER NOT NULL,
    magnet_url_id INTEGER NOT NULL,
    PRIMARY KEY (drama_id, magnet_url_id),
    FOREIGN KEY (drama_id) REFERENCES drama(id),
    FOREIGN KEY (magnet_url_id) REFERENCES magnet_url(id)
);

CREATE TABLE IF NOT EXISTS drama_cloud_drive (
    drama_id INTEGER NOT NULL,
    cloud_drive_id INTEGER NOT NULL,
    PRIMARY KEY (drama_id, cloud_drive_id),
    FOREIGN KEY (drama_id) REFERENCES drama(id),
    FOREIGN KEY (cloud_drive_id) REFERENCES cloud_drive(id)
);

-- ====== 索引 ======
CREATE INDEX IF NOT EXISTS idx_drama_channel ON drama(channel_type);
CREATE INDEX IF NOT EXISTS idx_drama_origin_id ON drama(origin_id);
CREATE INDEX IF NOT EXISTS idx_drama_year ON drama(year);
CREATE INDEX IF NOT EXISTS idx_drama_douban ON drama(douban_score);

CREATE INDEX IF NOT EXISTS idx_director_name ON director(name);
CREATE INDEX IF NOT EXISTS idx_actor_name ON actor(name);
CREATE INDEX IF NOT EXISTS idx_genre_name ON genre(name);
CREATE INDEX IF NOT EXISTS idx_alias_name ON alias(alias_name);

CREATE INDEX IF NOT EXISTS idx_online_url_platform ON online_url(platform);
CREATE INDEX IF NOT EXISTS idx_magnet_resolution ON magnet_url(resolution);
CREATE INDEX IF NOT EXISTS idx_cloud_platform ON cloud_drive(platform);
"""


class DatabaseManager:
    """
    数据库管理器：单连接复用 + 实体 ID 内存缓存 + 批量事务。
    支持增量更新：新增剧目插入，已有剧目更新元数据和资源链接。
    """

    def __init__(self, db_path):
        self.db_path = str(db_path)
        self.conn = None
        self.cursor = None
        # 实体 ID 缓存：table -> {name_value: id}
        self._cache = {
            "director": {},
            "screenwriter": {},
            "actor": {},
            "genre": {},
            "region": {},
            "language": {},
            "alias": {},  # alias_name -> id
            "online_url": {},  # url -> id
            "magnet_url": {},  # url -> id
            "cloud_drive": {},  # url -> id
        }
        # 已处理的 drama origin_id 集合（避免重复插入）
        self._drama_ids = set()

    def open(self):
        """打开数据库连接，设置 PRAGMA，预加载缓存"""
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("PRAGMA cache_size=-64000")  # 64MB 缓存
        self.conn.execute("PRAGMA temp_store=MEMORY")
        self.cursor = self.conn.cursor()
        # 预加载已有实体到缓存
        self._preload_cache()

    def _preload_cache(self):
        """预加载所有实体表的 ID 缓存"""
        # 简单名称表
        for table, col in [
            ("director", "name"),
            ("screenwriter", "name"),
            ("actor", "name"),
            ("genre", "name"),
            ("region", "name"),
            ("language", "name"),
            ("alias", "alias_name"),
        ]:
            self.cursor.execute(f"SELECT id, {col} FROM {table}")
            for row in self.cursor.fetchall():
                self._cache[table][row[1]] = row[0]

        # URL 表
        for table in ["online_url", "magnet_url", "cloud_drive"]:
            self.cursor.execute(f"SELECT id, url FROM {table}")
            for row in self.cursor.fetchall():
                self._cache[table][row[1]] = row[0]

        # 已有 drama origin_id
        self.cursor.execute("SELECT origin_id FROM drama")
        for row in self.cursor.fetchall():
            self._drama_ids.add(row[0])

        safe_print(
            f"[数据库] 缓存预加载完成: "
            + ", ".join(
                f"{t}={len(v)}" for t, v in self._cache.items() if v
            )
            + f", drama={len(self._drama_ids)}"
        )

    def close(self):
        """关闭数据库连接"""
        if self.conn:
            try:
                self.conn.commit()
            except Exception:
                pass
            self.conn.close()
            self.conn = None
            self.cursor = None

    def get_or_create(self, table, name_col, name_value):
        """
        获取或创建记录（带内存缓存）。
        缓存命中时直接返回 ID，无需查询数据库。
        """
        cache = self._cache[table]
        if name_value in cache:
            return cache[name_value]

        # 数据库查询
        self.cursor.execute(
            f"SELECT id FROM {table} WHERE {name_col} = ?", (name_value,)
        )
        row = self.cursor.fetchone()
        if row:
            cache[name_value] = row[0]
            return row[0]

        # 插入新记录
        try:
            self.cursor.execute(
                f"INSERT INTO {table} ({name_col}) VALUES (?)", (name_value,)
            )
            new_id = self.cursor.lastrowid
            cache[name_value] = new_id
            return new_id
        except sqlite3.IntegrityError:
            self.cursor.execute(
                f"SELECT id FROM {table} WHERE {name_col} = ?", (name_value,)
            )
            row = self.cursor.fetchone()
            if row:
                cache[name_value] = row[0]
                return row[0]
        return None

    def get_or_create_url_record(self, table, url, **extra_cols):
        """
        获取或创建包含 url 列的记录（带内存缓存）。
        """
        cache = self._cache[table]
        if url in cache:
            return cache[url]

        # 数据库查询
        self.cursor.execute(f"SELECT id FROM {table} WHERE url = ?", (url,))
        row = self.cursor.fetchone()
        if row:
            cache[url] = row[0]
            return row[0]

        # 插入新记录
        try:
            cols = ["url"] + list(extra_cols.keys())
            placeholders = ", ".join(["?"] * len(cols))
            values = [url] + list(extra_cols.values())
            self.cursor.execute(
                f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})",
                values,
            )
            new_id = self.cursor.lastrowid
            cache[url] = new_id
            return new_id
        except sqlite3.IntegrityError:
            self.cursor.execute(f"SELECT id FROM {table} WHERE url = ?", (url,))
            row = self.cursor.fetchone()
            if row:
                cache[url] = row[0]
                return row[0]
        return None

    def _update_drama(self, drama_id, data):
        """
        更新已有剧目的元数据（增量更新）。
        仅更新非空字段，保留原有值不被覆盖为 NULL。
        同时更新资源关联关系（新增的资源链接会被添加）。
        """
        meta = data["meta"]
        episode_count = parse_episode_count(meta.get("episode_status"))

        # 构建更新字段（仅更新有值且可能有变化的字段）
        update_fields = []
        update_values = []

        # 集数和状态（可能随连载更新变化）
        if meta.get("episode_status") is not None:
            update_fields.append("episode_status = ?")
            update_values.append(meta["episode_status"])
        if episode_count is not None:
            update_fields.append("episode_count = ?")
            update_values.append(episode_count)

        # 更新时间
        if meta.get("update_time") is not None:
            update_fields.append("update_time = ?")
            update_values.append(meta["update_time"])

        # 评分（可能随时间变化）
        if meta.get("douban_score") is not None:
            update_fields.append("douban_score = ?")
            update_values.append(meta["douban_score"])
        if meta.get("douban_link") is not None:
            update_fields.append("douban_link = ?")
            update_values.append(meta["douban_link"])
        if meta.get("imdb_score") is not None:
            update_fields.append("imdb_score = ?")
            update_values.append(meta["imdb_score"])
        if meta.get("imdb_link") is not None:
            update_fields.append("imdb_link = ?")
            update_values.append(meta["imdb_link"])
        if meta.get("mal_score") is not None:
            update_fields.append("mal_score = ?")
            update_values.append(meta["mal_score"])
        if meta.get("mal_link") is not None:
            update_fields.append("mal_link = ?")
            update_values.append(meta["mal_link"])
        if meta.get("rottentomatoes_score") is not None:
            update_fields.append("rottentomatoes_score = ?")
            update_values.append(meta["rottentomatoes_score"])
        if meta.get("rottentomatoes_link") is not None:
            update_fields.append("rottentomatoes_link = ?")
            update_values.append(meta["rottentomatoes_link"])

        # 简介
        if meta.get("synopsis") is not None:
            update_fields.append("synopsis = ?")
            update_values.append(meta["synopsis"])

        # 封面
        if meta.get("cover_ext"):
            cover_filename = f"{data['movie_id']}.{meta['cover_ext']}"
            update_fields.append("cover_filename = ?")
            update_values.append(cover_filename)

        if update_fields:
            update_values.append(drama_id)
            sql = f"UPDATE drama SET {', '.join(update_fields)} WHERE id = ?"
            try:
                self.cursor.execute(sql, update_values)
            except Exception as e:
                safe_print(f"[!] 更新剧目失败 (drama_id={drama_id}): {e}")

    def save_drama(self, data, full_replace=False):
        """
        保存单条剧目的完整数据（增量：新增插入，已有更新）。
        - 新增剧目：插入 drama 记录 + 所有关系
        - 已有剧目：更新元数据 + 补充新的关系（不删除旧关系）
        - full_replace=True（刷新场景）：已有剧目更新元数据后，先删除旧的
          在线/磁力/网盘关联，再重新添加最新内容，并记录 last_refreshed_at。
          适用于 HTML 已重新下载、需同步最新链接的未完结剧目。
        """
        meta = data["meta"]
        channel_name = data["channel_name"]
        movie_id = data["movie_id"]

        # 入库前规范化 episode_status（修复电影频道源站噪声，如 更新至HD → HD）
        norm_status = normalize_episode_status(
            channel_name, meta.get("episode_status")
        )
        meta["episode_status"] = norm_status

        is_new = movie_id not in self._drama_ids

        if is_new:
            # ===== 新增剧目：插入 =====
            cover_ext = meta.get("cover_ext") or "jpg"
            cover_filename = f"{movie_id}.{cover_ext}"
            episode_count = parse_episode_count(meta.get("episode_status"))

            try:
                self.cursor.execute(
                    """
                    INSERT OR IGNORE INTO drama (
                        channel_type, title, year, episode_count, episode_status,
                        update_time, release_date, release_location, duration,
                        douban_score, douban_link, imdb_score, imdb_link,
                        mal_score, mal_link, rottentomatoes_score, rottentomatoes_link,
                        synopsis, cover_filename, origin_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        channel_name,
                        meta.get("title"),
                        meta.get("year"),
                        episode_count,
                        meta.get("episode_status"),
                        meta.get("update_time"),
                        meta.get("release_date"),
                        meta.get("release_location"),
                        meta.get("duration"),
                        meta.get("douban_score"),
                        meta.get("douban_link"),
                        meta.get("imdb_score"),
                        meta.get("imdb_link"),
                        meta.get("mal_score"),
                        meta.get("mal_link"),
                        meta.get("rottentomatoes_score"),
                        meta.get("rottentomatoes_link"),
                        meta.get("synopsis"),
                        cover_filename,
                        movie_id,
                    ),
                )
            except sqlite3.IntegrityError:
                pass

            self.cursor.execute(
                "SELECT id FROM drama WHERE origin_id = ?", (movie_id,)
            )
            row = self.cursor.fetchone()
            if not row:
                return
            drama_id = row[0]
            self._drama_ids.add(movie_id)
        else:
            # ===== 已有剧目：更新元数据 =====
            self.cursor.execute(
                "SELECT id FROM drama WHERE origin_id = ?", (movie_id,)
            )
            row = self.cursor.fetchone()
            if not row:
                return
            drama_id = row[0]
            self._update_drama(drama_id, data)

        # ===== 刷新场景：清除旧的资源链接关联，稍后用最新内容重建 =====
        # 适用于 HTML 已重新下载的未完结剧目：源站可能增删磁力/网盘/在线链接，
        # 先删后加才能保证 DB 与最新页面一致（仅删关系表，不删共享的 URL 实体行）。
        if full_replace and not is_new:
            self.cursor.execute(
                "DELETE FROM drama_online_url WHERE drama_id = ?", (drama_id,)
            )
            self.cursor.execute(
                "DELETE FROM drama_magnet_url WHERE drama_id = ?", (drama_id,)
            )
            self.cursor.execute(
                "DELETE FROM drama_cloud_drive WHERE drama_id = ?", (drama_id,)
            )
            self.cursor.execute(
                "UPDATE drama SET last_refreshed_at = CURRENT_TIMESTAMP WHERE id = ?",
                (drama_id,),
            )

        # ===== 以下关系表操作对新增和更新均适用（INSERT OR IGNORE 保证幂等） =====

        # 导演
        for name in meta.get("directors", []):
            if not name:
                continue
            director_id = self.get_or_create("director", "name", name)
            if director_id:
                self.cursor.execute(
                    "INSERT OR IGNORE INTO drama_director (drama_id, director_id) VALUES (?, ?)",
                    (drama_id, director_id),
                )

        # 编剧
        for name in meta.get("screenwriters", []):
            if not name:
                continue
            sw_id = self.get_or_create("screenwriter", "name", name)
            if sw_id:
                self.cursor.execute(
                    "INSERT OR IGNORE INTO drama_screenwriter (drama_id, screenwriter_id) VALUES (?, ?)",
                    (drama_id, sw_id),
                )

        # 演员
        for name in meta.get("actors", []):
            if not name:
                continue
            actor_id = self.get_or_create("actor", "name", name)
            if actor_id:
                self.cursor.execute(
                    "INSERT OR IGNORE INTO drama_actor (drama_id, actor_id) VALUES (?, ?)",
                    (drama_id, actor_id),
                )

        # 类型
        for name in meta.get("genres", []):
            if not name:
                continue
            genre_id = self.get_or_create("genre", "name", name)
            if genre_id:
                self.cursor.execute(
                    "INSERT OR IGNORE INTO drama_genre (drama_id, genre_id) VALUES (?, ?)",
                    (drama_id, genre_id),
                )

        # 地区
        if meta.get("region"):
            region_id = self.get_or_create("region", "name", meta["region"])
            if region_id:
                self.cursor.execute(
                    "INSERT OR IGNORE INTO drama_region (drama_id, region_id) VALUES (?, ?)",
                    (drama_id, region_id),
                )

        # 语言
        if meta.get("language"):
            lang_id = self.get_or_create("language", "name", meta["language"])
            if lang_id:
                self.cursor.execute(
                    "INSERT OR IGNORE INTO drama_language (drama_id, language_id) VALUES (?, ?)",
                    (drama_id, lang_id),
                )

        # 别名
        for alias_name in meta.get("aliases", []):
            if not alias_name:
                continue
            alias_id = self.get_or_create("alias", "alias_name", alias_name)
            if alias_id:
                self.cursor.execute(
                    "INSERT OR IGNORE INTO drama_alias (drama_id, alias_id) VALUES (?, ?)",
                    (drama_id, alias_id),
                )

        # 在线播放地址
        for platform, ep_index, url in data.get("online_play", []):
            if not url:
                continue
            online_id = self.get_or_create_url_record(
                "online_url", url, platform=platform, episode_index=ep_index
            )
            if online_id:
                self.cursor.execute(
                    "INSERT OR IGNORE INTO drama_online_url (drama_id, online_url_id) VALUES (?, ?)",
                    (drama_id, online_id),
                )

        # 磁力链接
        for resolution, ep_index, url, display_name in data.get("magnet_links", []):
            if not url:
                continue
            magnet_id = self.get_or_create_url_record(
                "magnet_url",
                url,
                resolution=resolution,
                episode_index=ep_index,
                display_name=display_name,
            )
            if magnet_id:
                self.cursor.execute(
                    "INSERT OR IGNORE INTO drama_magnet_url (drama_id, magnet_url_id) VALUES (?, ?)",
                    (drama_id, magnet_id),
                )

        # 网盘
        for platform, ep_index, url, display_name in data.get("cloud_drive", []):
            if not url:
                continue
            cloud_id = self.get_or_create_url_record(
                "cloud_drive",
                url,
                platform=platform,
                episode_index=ep_index,
                display_name=display_name,
            )
            if cloud_id:
                self.cursor.execute(
                    "INSERT OR IGNORE INTO drama_cloud_drive (drama_id, cloud_drive_id) VALUES (?, ?)",
                    (drama_id, cloud_id),
                )

    def commit(self):
        """提交当前事务"""
        if self.conn:
            self.conn.commit()


def init_database():
    """初始化数据库，创建所有表"""
    conn = sqlite3.connect(str(DB_PATH))
    conn.executescript(DB_SCHEMA)
    # 迁移：为旧库补 last_refreshed_at 列（已存在则忽略）
    try:
        conn.execute("ALTER TABLE drama ADD COLUMN last_refreshed_at TIMESTAMP")
        safe_print("[数据库] 迁移：已添加 drama.last_refreshed_at 列")
    except sqlite3.OperationalError:
        pass  # 列已存在
    conn.commit()
    conn.close()
    safe_print(f"[数据库] 初始化完成：{DB_PATH}")


# ============================================================
# 主流程
# ============================================================
def phase1_collect_cards(test_mode=False, full_mode=False):
    """
    第一阶段：增量收集所有频道卡片链接。
    始终从第1页开始爬取，如果连续5页全部卡片均已存在于 cards.json，
    则提前结束该频道的爬取。
    """
    safe_print("=" * 60)
    safe_print("第一阶段：增量收集频道卡片链接")
    safe_print("=" * 60)

    # 加载已持久化的卡片数据
    cards_data = load_cards()

    for channel_id, channel_name in CHANNELS.items():
        if shutdown_flag.is_set():
            break
        if rate_limit_flag.is_set():
            safe_print(f"\n[频道 {channel_name}] 因服务器限流，跳过爬取")
            continue
        safe_print(f"\n[频道 {channel_name}] 开始增量收集卡片...")
        collect_all_cards(
            channel_id, cards_data, test_mode=test_mode, full_mode=full_mode
        )

    safe_print("\n第一阶段完成")


# ============================================================
# 第一阶段半：刷新未完结剧目（重新下载 + 归档旧 HTML）
# ============================================================
# 频道中文名 → 频道ID（drama.channel_type 存中文名，cards.json 用 ID）
CHANNEL_NAME_TO_ID = {name: cid for cid, name in CHANNELS.items()}


def _archive_html_to_history(html_path):
    """
    将旧 HTML 移动到同级 history/ 子目录，腾出位置供重新下载。
    html/{频道}/12345.html → html/{频道}/history/12345.html
    文件不存在则跳过（容错）。history/ 不会被 _scan_existing_files 误扫
    （iterdir + is_file + glob('*.html') 均不递归子目录）。
    """
    if not html_path.exists():
        return False
    history_dir = html_path.parent / "history"
    history_dir.mkdir(parents=True, exist_ok=True)
    dst = history_dir / html_path.name
    # 若 history 中已存在同名文件（极少见），加时间戳避免覆盖
    if dst.exists():
        dst = history_dir / f"{html_path.stem}_{int(time.time())}{html_path.suffix}"
    shutil.move(str(html_path), str(dst))
    return True


def _identify_refresh_candidates(conn):
    """
    从 DB 查询需要刷新的未完结剧目候选。
    条件：
      1. is_likely_ongoing(episode_status) 为 True（真连载、未完结）
      2. update_time 距今天 <= REFRESH_WINDOW_DAYS 天
         （"update_time 为几天前"——最后一集近期播出，很可能仍在连载更新）
      3. last_refreshed_at 为 NULL 或距今 > REFRESH_COOLDOWN_DAYS 天（冷却防死循环）
    返回：[(movie_id, channel_name), ...]
    """
    cur = conn.cursor()
    cur.execute("SELECT MAX(update_time) FROM drama")
    row = cur.fetchone()
    max_ut = row[0] if row else None
    if not max_ut:
        return [], None

    # update_time 格式为 'YYYY-MM-DD HH:MM:SS'，取前 10 位日期部分计算天数差。
    # 参照点为今天（julianday('now')），而非 MAX(update_time)：
    # "几天前"指的是相对现在的近期更新，体现剧目仍在活跃连载。
    window_sql = (
        f"julianday('now') - julianday(substr(update_time,1,10)) <= {REFRESH_WINDOW_DAYS}"
    )
    cooldown_sql = (
        f"(last_refreshed_at IS NULL OR "
        f"julianday('now') - julianday(substr(last_refreshed_at,1,10)) > {REFRESH_COOLDOWN_DAYS})"
    )
    cur.execute(
        f"""
        SELECT origin_id, channel_type, episode_status, update_time, last_refreshed_at
        FROM drama
        WHERE {window_sql}
          AND {cooldown_sql}
        """,
    )
    rows = cur.fetchall()
    candidates = []
    skipped_not_ongoing = 0
    for origin_id, channel_type, status, ut, last_refreshed in rows:
        if is_likely_ongoing(status):
            candidates.append((origin_id, channel_type))
        else:
            skipped_not_ongoing += 1
    return candidates, max_ut


def phase1_5_refresh_stale_dramas(progress):
    """
    第一阶段半：找出需要刷新的未完结剧目，归档旧 HTML，记录到 progress。
    供 phase2 重新下载、phase3 重新解析。

    候选写入 progress["refresh_candidates"] = {channel_id: [movie_id, ...]}，
    phase3 据此绕过 DB 过滤强制重解析，并 full_replace 重建资源链接。
    """
    safe_print("\n" + "=" * 60)
    safe_print("第一阶段半：刷新未完结剧目（归档旧 HTML）")
    safe_print("=" * 60)

    if not DB_PATH.exists():
        safe_print("    数据库不存在，跳过刷新")
        return

    # 确保库已迁移出 last_refreshed_at 列（旧库首次运行时需要）
    init_database()

    # 轻量只读查询候选（不通过 DatabaseManager，避免预加载大缓存）
    conn = sqlite3.connect(str(DB_PATH))
    try:
        candidates, max_ut = _identify_refresh_candidates(conn)
    finally:
        conn.close()

    if max_ut is None:
        safe_print("    数据库无 update_time 数据，跳过刷新")
        return

    safe_print(
        f"    DB 最新 update_time = {max_ut}，"
        f"窗口(距今天) {REFRESH_WINDOW_DAYS} 天，冷却 {REFRESH_COOLDOWN_DAYS} 天"
    )
    safe_print(f"    窗口内未完结候选：{len(candidates)} 条")

    if not candidates:
        safe_print("    无需刷新的剧目")
        progress["refresh_candidates"] = {}
        save_progress(progress)
        return

    # 构建 movie_id → detail_url 映射（重新下载需要 URL）
    cards_data = load_cards()
    url_map = {}  # movie_id -> detail_url
    for channel_id, card_list in cards_data.items():
        for card in card_list:
            if len(card) >= 2:
                url_map[str(card[0])] = card[1]

    # 按频道分组处理
    refresh_map = {}  # channel_id -> [movie_id, ...]
    archived = 0
    missing_html = 0
    missing_url = 0

    for movie_id, channel_name in candidates:
        channel_id = CHANNEL_NAME_TO_ID.get(channel_name)
        if not channel_id:
            continue
        detail_url = url_map.get(movie_id)
        if not detail_url:
            missing_url += 1
            continue
        html_path = HTML_DIR / channel_name / f"{movie_id}.html"
        if _archive_html_to_history(html_path):
            archived += 1
            refresh_map.setdefault(channel_id, []).append(movie_id)
        else:
            # 本地无 HTML（可能从未下载成功），直接加入刷新列表让 phase2 下载
            missing_html += 1
            refresh_map.setdefault(channel_id, []).append(movie_id)

    safe_print(
        f"    归档旧 HTML：{archived}，本地缺失(将直接下载)：{missing_html}，"
        f"无 URL 跳过：{missing_url}"
    )

    progress["refresh_candidates"] = refresh_map
    save_progress(progress)

    total_refresh = sum(len(v) for v in refresh_map.values())
    safe_print(f"    已记录 {total_refresh} 条刷新候选，phase2 将重新下载")
    safe_print("第一阶段半完成")


def phase3_parse_and_save(progress, test_mode=False):
    """
    第三阶段：解析本地 HTML 并增量保存到数据库。
    增量策略：
        - 仅解析尚未入库的 HTML 文件
        - 已有剧目更新元数据和资源链接，新剧目插入
    """
    safe_print("\n" + "=" * 60)
    safe_print("第三阶段：解析 HTML 并增量保存到数据库")
    safe_print("=" * 60)

    init_database()

    # 使用 DatabaseManager（单连接复用 + ID 缓存）
    db = DatabaseManager(DB_PATH)
    db.open()
    parsed_progress = progress.get("parsed_html", {})
    # 本轮需刷新的剧目（phase1.5 记录）：phase3 强制重解析 + full_replace 重建链接
    refresh_candidates_all = progress.get("refresh_candidates", {})
    # 跟踪已成功保存到 DB 的刷新候选，仅这些才从 refresh_candidates 中清除。
    # 未处理的（中断 / 限流导致未重下 / 批次保存失败）保留以便下次重试。
    processed_refresh = {cid: set() for cid in refresh_candidates_all}

    try:
        for channel_id, channel_name in CHANNELS.items():
            if shutdown_flag.is_set():
                break
            html_dir = HTML_DIR / channel_name
            if not html_dir.exists():
                safe_print(f"    [{channel_name}] HTML 目录不存在，跳过")
                continue

            # 确定待解析的 HTML 文件列表
            html_files = sorted(html_dir.glob("*.html"))
            if not html_files:
                safe_print(f"    [{channel_name}] 无 HTML 文件，跳过")
                continue

            # 从数据库检查已解析的
            already_parsed = set(parsed_progress.get(channel_id, []))
            db.cursor.execute(
                "SELECT origin_id FROM drama WHERE channel_type = ?",
                (channel_name,),
            )
            db_parsed = {row[0] for row in db.cursor.fetchall()}
            already_parsed.update(db_parsed)

            # 本频道需刷新的剧目：绕过 DB 过滤，强制纳入待解析
            refresh_set = set(refresh_candidates_all.get(channel_id, []))
            pending_files = [
                f
                for f in html_files
                if f.stem not in already_parsed or f.stem in refresh_set
            ]

            safe_print(
                f"\n    [{channel_name}] 共 {len(html_files)} 个 HTML，"
                f"已解析 {len(already_parsed)}，待解析 {len(pending_files)}"
            )

            if test_mode:
                pending_files = pending_files[:10]
                safe_print(f"    [测试模式] 仅解析前 10 个")

            if not pending_files:
                continue

            # 多线程解析
            batch = []
            completed_ids = []
            # 本批次中属于刷新候选且已成功保存的 movie_id（提交成功后才计入）
            batch_refresh_done = []
            total_parsed = 0
            total_inserted = 0
            total_updated = 0
            start_time = time.time()

            try:
                with ThreadPoolExecutor(max_workers=MAX_WORKERS_PARSE) as executor:
                    futures = {}
                    for html_path in pending_files:
                        if shutdown_flag.is_set():
                            break
                        movie_id = html_path.stem
                        future = executor.submit(
                            parse_html_file, html_path, channel_name, movie_id
                        )
                        futures[future] = movie_id

                    for future in as_completed(futures):
                        if shutdown_flag.is_set():
                            executor.shutdown(wait=False, cancel_futures=True)
                            break
                        movie_id = futures[future]
                        try:
                            result = future.result()
                            if result:
                                # 判断是新增还是更新
                                is_new = movie_id not in db._drama_ids
                                # 刷新候选：用 full_replace 重建资源链接
                                do_replace = movie_id in refresh_set
                                batch.append((result, do_replace))
                                completed_ids.append(movie_id)
                                if do_replace:
                                    batch_refresh_done.append(movie_id)
                                if is_new:
                                    total_inserted += 1
                                else:
                                    total_updated += 1
                        except Exception as e:
                            safe_print(f"[!] 解析失败 {movie_id}: {e}")

                        # 批量保存
                        if len(batch) >= BATCH_SIZE:
                            try:
                                for data, do_replace in batch:
                                    db.save_drama(data, full_replace=do_replace)
                                db.commit()
                                total_parsed += len(batch)
                                elapsed = time.time() - start_time
                                speed = total_parsed / elapsed if elapsed > 0 else 0
                                safe_print(
                                    f"    [{channel_name}] 已保存 {len(batch)} 条 "
                                    f"(累计 {total_parsed}, 新增 {total_inserted}, "
                                    f"更新 {total_updated}, {speed:.1f} 条/秒)"
                                )
                                # 提交成功：本批刷新候选视为已处理
                                processed_refresh.setdefault(
                                    channel_id, set()
                                ).update(batch_refresh_done)
                            except Exception as e:
                                safe_print(f"[!] 批量保存失败: {e}")
                                db.conn.rollback()
                            _update_parse_progress(
                                progress, parsed_progress, channel_id, completed_ids
                            )
                            batch = []
                            completed_ids = []
                            batch_refresh_done = []

            except KeyboardInterrupt:
                shutdown_flag.set()
                safe_print(f"    [{channel_name}] 键盘中断，正在保存...")

            # 保存剩余
            if batch:
                try:
                    for data, do_replace in batch:
                        db.save_drama(data, full_replace=do_replace)
                    db.commit()
                    total_parsed += len(batch)
                    safe_print(
                        f"    [{channel_name}] 已保存 {len(batch)} 条 "
                        f"(累计 {total_parsed}, 新增 {total_inserted}, "
                        f"更新 {total_updated})"
                    )
                    processed_refresh.setdefault(
                        channel_id, set()
                    ).update(batch_refresh_done)
                except Exception as e:
                    safe_print(f"[!] 批量保存失败: {e}")
                    db.conn.rollback()
                _update_parse_progress(
                    progress, parsed_progress, channel_id, completed_ids
                )

            if total_parsed > 0:
                elapsed = time.time() - start_time
                safe_print(
                    f"    [{channel_name}] 解析完成：{total_parsed} 条 "
                    f"(新增 {total_inserted}, 更新 {total_updated})，"
                    f"耗时 {elapsed:.1f} 秒"
                )
            else:
                safe_print(f"    [{channel_name}] 解析完成，无新数据")

            # 仅从 refresh_candidates 中移除本频道已成功保存到 DB 的候选。
            # 未处理的（中断 / 限流导致 HTML 未重下 / 批次保存失败）保留，
            # 下次运行继续重试。冷却期另由 DB 的 last_refreshed_at 保证。
            done = processed_refresh.get(channel_id, set())
            if done:
                remaining = [
                    mid
                    for mid in refresh_candidates_all.get(channel_id, [])
                    if mid not in done
                ]
                if remaining:
                    refresh_candidates_all[channel_id] = remaining
                else:
                    refresh_candidates_all.pop(channel_id, None)
                progress["refresh_candidates"] = refresh_candidates_all
                save_progress(progress)

    finally:
        db.close()


def _update_parse_progress(progress, parsed_progress, channel_id, completed_ids):
    """更新 Phase 3 的解析进度"""
    if not completed_ids:
        return
    if channel_id not in parsed_progress:
        parsed_progress[channel_id] = []
    existing = set(parsed_progress[channel_id])
    existing.update(completed_ids)
    parsed_progress[channel_id] = list(existing)
    progress["parsed_html"] = parsed_progress
    save_progress(progress)


def main():
    parser = argparse.ArgumentParser(description="qwmp4.com 全站剧目爬虫（增量版）")
    parser.add_argument(
        "--skip-crawl",
        action="store_true",
        help="跳过爬取和下载，仅解析本地 HTML 并入库",
    )
    parser.add_argument(
        "--crawl-only",
        action="store_true",
        help="仅爬取和下载，不解析入库",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="测试模式：每频道只爬 2 页，仅解析 10 个 HTML",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="全量模式：忽略已有卡片，重新爬取所有页面",
    )
    args = parser.parse_args()

    safe_print("=" * 60)
    safe_print("qwmp4.com 全站剧目爬虫（增量版）")
    safe_print(f"测试模式: {'是' if args.test else '否'}")
    safe_print(f"全量模式: {'是' if args.full else '否'}")
    safe_print(f"跳过爬取: {'是' if args.skip_crawl else '否'}")
    safe_print(f"仅爬取: {'是' if args.crawl_only else '否'}")
    safe_print("=" * 60)

    progress = load_progress()

    if not args.skip_crawl:
        # 第一阶段：增量收集卡片（更新 cards.json）
        phase1_collect_cards(test_mode=args.test, full_mode=args.full)

    if not shutdown_flag.is_set() and not rate_limit_flag.is_set():
        # 第一阶段半：刷新未完结剧目——归档旧 HTML 到 history/，
        # 记录候选到 progress。纯本地操作，不受限流影响。
        # 之后 phase2 会因 HTML 缺失自动重新下载最新版本。
        phase1_5_refresh_stale_dramas(progress)

    if not shutdown_flag.is_set() and not rate_limit_flag.is_set():
        # 第二阶段：比对 cards.json 和本地文件，下载缺失内容
        # 限流时跳过（站点持续约 6 小时返回 520，下载无意义）
        phase2_check_and_download()
    elif rate_limit_flag.is_set():
        safe_print("\n[!] 检测到服务器限流，跳过第二阶段下载")

    if not args.crawl_only and not shutdown_flag.is_set():
        # 第三阶段：增量解析和保存（仅处理本地文件，不受限流影响）
        phase3_parse_and_save(progress, test_mode=args.test)

    # 打印统计
    safe_print("\n" + "=" * 60)
    safe_print("运行统计")
    safe_print("=" * 60)
    cards_data = load_cards()
    for channel_id, channel_name in CHANNELS.items():
        channel_cards = cards_data.get(channel_id, [])
        html_dir = HTML_DIR / channel_name
        cover_dir = COVER_DIR / channel_name
        html_count = (
            len(list(html_dir.glob("*.html"))) if html_dir.exists() else 0
        )
        cover_count = (
            len(list(cover_dir.iterdir())) if cover_dir.exists() else 0
        )
        safe_print(
            f"    {channel_name}: 卡片 {len(channel_cards)}, "
            f"HTML {html_count}, 封面 {cover_count}"
        )
    if DB_PATH.exists():
        conn = sqlite3.connect(str(DB_PATH))
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM drama")
        drama_count = cursor.fetchone()[0]
        safe_print(f"    数据库: {drama_count} 条剧目记录")
        conn.close()

    if shutdown_flag.is_set():
        safe_print("\n[!] 因键盘中断而提前退出，下次运行将从断点继续")
    elif rate_limit_flag.is_set():
        safe_print(
            "\n[!] 因服务器限流而提前退出（站点通常限流约 6 小时），"
            "待恢复后再次运行即可继续"
        )
    else:
        safe_print("\n[OK] 全部完成！")


if __name__ == "__main__":
    main()
