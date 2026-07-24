#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
clean_movie_episode_status.py — 清洗电影频道 episode_status 的伪 ongoing 误报
==========================================================================

背景
----
电影频道的 episode_status 中存在一类由源站抓取噪声产生的“伪 ongoing”值，
例如 `更新至HD`、`更新至中`、`更新至粤语`——这里的 `更新至` 后面跟的是
画质/语言而非集数，剧目本身早已完结，不会再更新。

这些伪阳性会干扰后续“未完结剧目刷新”逻辑（误判为连载中、白白重下载），
因此需要清洗：把电影频道中 “更新至/更新第 + 无集数/期数/数字/OVA/OAD/EP”
的 episode_status 去掉 `更新至`/`更新第` 前缀，恢复为纯粹的画质/语言标记。

判定规则（与 qwmp4_scraper.py 中 is_likely_ongoing 完全一致）
-------------------------------------------------------------
对 `更新至X` / `更新第X`（且不含 `完结`）的值：
  - X 含 `集` / `期`           → 真 ongoing，保留
  - X 含数字（集数/日期/OVA02）→ 真 ongoing，保留
  - X 含 OVA/OAD/EP(忽略大小写)→ 真 ongoing，保留
  - 否则（HD/中/粤语/下/收藏版…）→ 伪阳性，去掉前缀

用法
----
    python clean_movie_episode_status.py            # dry-run：仅预览，不改库
    python clean_movie_episode_status.py --apply    # 在单事务内执行 UPDATE
    python clean_movie_episode_status.py --limit 5  # （调试）只处理前 5 行
"""

import argparse
import re
import sqlite3
from collections import Counter
from pathlib import Path

DB_PATH = Path(__file__).parent / "qwmp4.db"

# OVA/OAD/EP 等特典/番外标记（忽略大小写）
_RE_SPECIAL_EP = re.compile(r"OVA|OAD|EP", re.IGNORECASE)

# episode_status 中 `更新至`/`更新第` 的前缀
_UPDATE_PREFIXES = ("更新至", "更新第")


def _strip_update_prefix(episode_status):
    """返回去掉 `更新至`/`更新第` 前缀后的剩余部分；无前缀返回原值。"""
    for prefix in _UPDATE_PREFIXES:
        if episode_status.startswith(prefix):
            return episode_status[len(prefix):]
    return episode_status


def _has_episode_info(after_text):
    """
    判断“更新至”之后的文本是否携带真正的剧集进度信息。
    True = 含集数/期数/数字(集数或日期)/OVA/OAD/EP 标记。
    """
    if "集" in after_text or "期" in after_text:
        return True
    if any(c.isdigit() for c in after_text):
        return True
    if _RE_SPECIAL_EP.search(after_text):
        return True
    return False


def is_likely_ongoing(episode_status):
    """
    判断 episode_status 是否“可能仍在连载更新”（用于刷新候选筛选）。
    True  = 真 ongoing：有 更新至/更新第 + 后缀携带剧集信息 + 未标 完结。
    False = 已完结 / 非连载标记 / 伪阳性。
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
    判断电影 episode_status 是否为“伪 ongoing”误报：
    即 `更新至/更新第` 前缀之后没有任何剧集进度信息（只剩画质/语言等噪声）。
    例如 更新至HD / 更新至中 / 更新至粤语 / 更新至下 / 更新至收藏版。

    注意：`更新至07集完结` 不算误报——后缀含“集+完结”，是有意义的完结状态，
    去掉前缀会丢失“更新到第7集已完结”的语义，应原样保留。
    """
    if not episode_status:
        return False
    if not episode_status.startswith(_UPDATE_PREFIXES):
        return False
    return not _has_episode_info(_strip_update_prefix(episode_status))


def normalize_movie_episode_status(episode_status):
    """
    将电影频道伪 ongoing 的 episode_status 去掉 `更新至`/`更新第` 前缀。
    真 ongoing（含剧集信息）原样返回，不动。
    """
    if is_movie_status_false_positive(episode_status):
        return _strip_update_prefix(episode_status)
    return episode_status


def main():
    parser = argparse.ArgumentParser(
        description="清洗电影频道 episode_status 中的伪 ongoing 误报"
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="实际执行 UPDATE（默认仅 dry-run 预览）",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="仅处理前 N 行（调试用，0=不限）",
    )
    args = parser.parse_args()

    if not DB_PATH.exists():
        print(f"[!] 数据库不存在: {DB_PATH}")
        return

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    cur = conn.cursor()

    # 取所有电影频道、以 更新至/更新第 开头的行
    cur.execute(
        """
        SELECT id, origin_id, episode_status
        FROM drama
        WHERE channel_type = '电影'
          AND (episode_status LIKE '更新至%' OR episode_status LIKE '更新第%')
        """
    )
    rows = cur.fetchall()

    # 过滤：仅保留伪阳性（is_movie_status_false_positive）才产生变化；
    # 真 ongoing 与“完结+集数”这类有意义状态原样不动。
    targets = []
    true_ongoing = 0  # 真 ongoing（保留，未来刷新逻辑关注）
    for drama_id, origin_id, status in rows:
        new_status = normalize_movie_episode_status(status)
        if new_status != status:
            targets.append((drama_id, origin_id, status, new_status))
        elif is_likely_ongoing(status):
            true_ongoing += 1

    if args.limit > 0:
        targets = targets[: args.limit]

    print("=" * 60)
    print("电影频道 episode_status 伪 ongoing 清洗")
    print("=" * 60)
    print(f"模式            : {'APPLY（写入）' if args.apply else 'DRY-RUN（仅预览）'}")
    print(f"DB              : {DB_PATH}")
    print(f"含 更新至/更新第 的电影行总数 : {len(rows)}")
    print(f"其中伪阳性（将清洗）          : {len(targets)}")
    print(f"其中真 ongoing（保留）        : {true_ongoing}")
    print(f"其中已完结但带集数（保留）    : {len(rows) - len(targets) - true_ongoing}")
    print()

    if not targets:
        print("[OK] 没有需要清洗的伪阳性行。")
        conn.close()
        return

    # 详细变更明细（前 50 条）
    print("--- 变更明细（前 50 条）---")
    print(f"{'drama_id':>8}  {'origin_id':>10}  {'旧值':<14} → {'新值'}")
    for drama_id, origin_id, old, new in targets[:50]:
        print(f"{drama_id:>8}  {origin_id:>10}  {old!r:<16} → {new!r}")
    if len(targets) > 50:
        print(f"... 另有 {len(targets) - 50} 条同类变更")
    print()

    # 按清洗后新值分组统计
    grouped = Counter(new for _, _, _, new in targets)
    print("--- 按清洗后新值分组 ---")
    for new_val, count in grouped.most_common():
        print(f"  {count:5d}  → {new_val!r}")
    print()

    if not args.apply:
        print("[DRY-RUN] 未写入数据库。确认无误后加 --apply 执行。")
        conn.close()
        return

    # ===== APPLY：单事务 UPDATE =====
    print("正在写入...")
    try:
        cur.executemany(
            "UPDATE drama SET episode_status = ? WHERE id = ?",
            [(new, drama_id) for drama_id, _, _, new in targets],
        )
        updated = cur.rowcount
        conn.commit()
        print(f"[OK] 实际更新 {updated} 行，事务已提交。")
    except Exception as e:
        conn.rollback()
        print(f"[!] 写入失败，已回滚: {e}")
    finally:
        conn.close()

        # 验证
        vconn = sqlite3.connect(str(DB_PATH))
        vcur = vconn.cursor()
        vcur.execute(
            "SELECT COUNT(*) FROM drama WHERE channel_type='电影' "
            "AND episode_status LIKE '更新至%'"
        )
        remaining = vcur.fetchone()[0]
        print(f"[验证] 电影频道 episode_status LIKE '更新至%' 剩余: {remaining} 行")
        print(
            "       （应为真 ongoing：更新至第X集/更新至数字/更新至OVA 等保留项）"
        )
        vconn.close()


if __name__ == "__main__":
    main()
