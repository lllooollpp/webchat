#!/usr/bin/env python3
"""
GitHub AI 项目增长榜生成器

功能：
1. 从 GitHub Search API 拉取 AI 相关热门仓库候选集
2. 保存每日快照，供后续计算 Star 增长趋势
3. 对比最近一次历史快照，生成“增长最快”榜单
4. 输出适合微信公众号的 Markdown 榜单文章

环境变量：
- GITHUB_TOKEN: 可选。配置后可提升 GitHub API 额度。
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import requests


API_URL = "https://api.github.com/search/repositories"
DEFAULT_QUERIES = [
    "topic:artificial-intelligence fork:false archived:false mirror:false is:public",
    "topic:llm fork:false archived:false mirror:false is:public",
    "topic:ai-agents fork:false archived:false mirror:false is:public",
    "topic:generative-ai fork:false archived:false mirror:false is:public",
    "topic:machine-learning fork:false archived:false mirror:false is:public",
]
DEFAULT_OUTPUT_SLUG = "github-ai-fastest-growing"
DEFAULT_SNAPSHOT_GROUP = "github-ai-rankings"
DEFAULT_BLOCKLIST_KEYWORDS = [
    "trading",
    "quant",
    "quantitative",
    "forex",
    "stock",
    "crypto",
    "bitcoin",
    "token-sale",
    "betting",
    "casino",
    "gambling",
    "porn",
    "adult",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="生成 GitHub AI 项目增长榜 Markdown 文章")
    parser.add_argument("--date", help="榜单日期，格式 YYYY-MM-DD，默认今天")
    parser.add_argument("--top", type=int, default=10, help="输出榜单数量，默认 10")
    parser.add_argument("--per-query", type=int, default=60, help="每个查询抓取的候选仓库数，默认 60")
    parser.add_argument("--queries", nargs="*", help="自定义 GitHub Search 查询语句")
    parser.add_argument(
        "--base-dir",
        default="generated",
        help="输出根目录，默认 generated",
    )
    parser.add_argument(
        "--slug",
        default=DEFAULT_OUTPUT_SLUG,
        help="文章目录 slug，默认 github-ai-fastest-growing",
    )
    parser.add_argument(
        "--snapshot-group",
        default=DEFAULT_SNAPSHOT_GROUP,
        help="快照目录分组名，默认 github-ai-rankings",
    )
    parser.add_argument(
        "--min-stars",
        type=int,
        default=50,
        help="过滤最低 star 数，默认 50",
    )
    parser.add_argument(
        "--max-age-days",
        type=int,
        default=30,
        help="只保留创建时间在 N 天内的项目，默认 30",
    )
    parser.add_argument(
        "--min-stars-per-day",
        type=float,
        default=4.0,
        help="最小日均涨星速度（stars/天），默认 4.0",
    )
    return parser.parse_args()


def parse_iso_datetime(value: str) -> Optional[datetime]:
    if not value:
        return None
    raw = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def build_queries_with_cutoff(base_queries: Iterable[str], created_after: str) -> List[str]:
    return [f"{query} created:>={created_after}" for query in base_queries]


def get_github_token() -> str:
    """获取 GitHub token：优先环境变量，其次读取 .env。"""
    env_token = os.environ.get("GITHUB_TOKEN", "").strip()
    if env_token:
        return env_token

    candidates = [
        Path.cwd() / ".env",
        Path(__file__).parent.parent / ".env",
        Path.home() / ".env",
    ]
    for path in candidates:
        if not path.exists():
            continue
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                row = line.strip()
                if not row or row.startswith("#") or "=" not in row:
                    continue
                key, _, value = row.partition("=")
                if key.strip() == "GITHUB_TOKEN":
                    return value.strip().strip('"').strip("'")
        except OSError:
            continue

    return ""


def get_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "Accept": "application/vnd.github+json",
            "User-Agent": "wechat-publisher-github-ai-rankings",
        }
    )
    token = get_github_token()
    if token:
        session.headers["Authorization"] = f"Bearer {token}"
    return session


def fetch_candidates(
    session: requests.Session,
    queries: Iterable[str],
    per_query: int,
) -> List[dict]:
    repos: Dict[str, dict] = {}
    per_page = min(per_query, 100)

    for query in queries:
        response = session.get(
            API_URL,
            params={
                "q": query,
                "sort": "stars",
                "order": "desc",
                "per_page": per_page,
                "page": 1,
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        for item in payload.get("items", []):
            repos[item["full_name"]] = normalize_repo(item)

    return list(repos.values())


def normalize_repo(item: dict) -> dict:
    owner = item.get("owner") or {}
    return {
        "id": item.get("id"),
        "full_name": item.get("full_name", ""),
        "name": item.get("name", ""),
        "html_url": item.get("html_url", ""),
        "description": clean_text(item.get("description") or "暂无项目介绍。"),
        "stars": int(item.get("stargazers_count", 0)),
        "topics": sorted(item.get("topics") or []),
        "language": item.get("language") or "Unknown",
        "forks": int(item.get("forks_count", 0)),
        "open_issues": int(item.get("open_issues_count", 0)),
        "created_at": item.get("created_at", ""),
        "updated_at": item.get("updated_at", ""),
        "pushed_at": item.get("pushed_at", ""),
        "homepage": item.get("homepage") or "",
        "owner": owner.get("login", ""),
    }


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def filter_repos(
    repos: Iterable[dict],
    min_stars: int,
    max_age_days: int,
    min_stars_per_day: float,
    as_of: datetime,
) -> List[dict]:
    filtered = []
    for repo in repos:
        if repo["stars"] < min_stars:
            continue
        if not is_ai_repo(repo):
            continue
        if is_blocklisted_repo(repo):
            continue
        created_at = parse_iso_datetime(repo.get("created_at", ""))
        if created_at is None:
            continue
        age_days = max(1, (as_of.date() - created_at.date()).days + 1)
        if age_days > max_age_days:
            continue
        stars_per_day = repo["stars"] / float(age_days)
        if stars_per_day < min_stars_per_day:
            continue
        repo = dict(repo)
        repo["age_days"] = age_days
        repo["stars_per_day"] = round(stars_per_day, 2)
        filtered.append(repo)
    return filtered


def is_blocklisted_repo(repo: dict) -> bool:
    haystack = " ".join(
        [repo.get("full_name", ""), repo.get("description", ""), " ".join(repo.get("topics") or [])]
    ).lower()
    return any(keyword in haystack for keyword in DEFAULT_BLOCKLIST_KEYWORDS)


def is_ai_repo(repo: dict) -> bool:
    haystack = " ".join(
        [repo.get("full_name", ""), repo.get("description", ""), " ".join(repo.get("topics") or [])]
    ).lower()
    keywords = [
        "ai",
        "llm",
        "agent",
        "model",
        "prompt",
        "rag",
        "inference",
        "machine-learning",
        "deep-learning",
        "generative",
        "multimodal",
        "embedding",
        "vector",
    ]
    return any(keyword in haystack for keyword in keywords)


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_previous_snapshot(snapshot_dir: Path, current_date: str) -> Tuple[Optional[dict], Optional[Path]]:
    files = sorted(snapshot_dir.glob("*.json"))
    candidates = [path for path in files if path.stem < current_date]
    if not candidates:
        return None, None
    latest = candidates[-1]
    return json.loads(latest.read_text(encoding="utf-8")), latest


def build_delta_map(previous_snapshot: Optional[dict]) -> Dict[str, int]:
    if not previous_snapshot:
        return {}
    previous_repos = previous_snapshot.get("repos", [])
    return {repo["full_name"]: int(repo.get("stars", 0)) for repo in previous_repos}


def enrich_with_trend(repos: Iterable[dict], previous_stars: Dict[str, int]) -> List[dict]:
    enriched = []
    for repo in repos:
        before = previous_stars.get(repo["full_name"])
        trend = repo["stars"] - before if before is not None else 0
        item = dict(repo)
        item["trend_stars"] = max(trend, 0)
        item["growth_score"] = round(item["trend_stars"] + item.get("stars_per_day", 0.0) * 2.0, 2)
        enriched.append(item)
    enriched.sort(
        key=lambda repo: (repo["growth_score"], repo["trend_stars"], repo.get("stars_per_day", 0.0), repo["stars"]),
        reverse=True,
    )
    return enriched


def language_badge(language: str) -> Optional[str]:
    mapping = {
        "python": "🐍Python",
        "typescript": "🟦TypeScript",
        "javascript": "🟨JavaScript",
        "jupyter notebook": "📓Notebook",
        "rust": "🦀Rust",
        "go": "🐹Go",
        "java": "☕Java",
        "c++": "⚡C++",
        "shell": "🧰Shell",
    }
    return mapping.get(language.lower()) if language else None


def fetch_readme_text(session: requests.Session, full_name: str) -> str:
    """读取仓库 README 原文（markdown）。"""
    url = f"https://api.github.com/repos/{full_name}/readme"

    # 首选 GitHub JSON 响应，解码 content(base64)
    try:
        resp = session.get(url, headers={"Accept": "application/vnd.github+json"}, timeout=30)
        if resp.status_code == 200:
            payload = resp.json()
            content = payload.get("content", "")
            encoding = (payload.get("encoding", "") or "").lower()
            if content and encoding == "base64":
                try:
                    return base64.b64decode(content).decode("utf-8", errors="ignore")
                except Exception:
                    pass
            # 某些情况下 content 为空，退化用 body
            if payload.get("body"):
                return str(payload.get("body"))
    except requests.RequestException:
        pass
    except (ValueError, TypeError):
        pass

    # 兜底：请求 raw
    try:
        resp = session.get(url, headers={"Accept": "application/vnd.github.raw"}, timeout=30)
        if resp.status_code == 200:
            return resp.text or ""
    except requests.RequestException:
        pass

    return ""


def strip_markdown(md_text: str) -> str:
    if not md_text:
        return ""
    text = md_text
    text = re.sub(r"```[\s\S]*?```", " ", text)
    text = re.sub(r"`[^`]+`", " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^\)]*\)", " ", text)
    text = re.sub(r"\[[^\]]+\]\([^\)]*\)", " ", text)
    text = re.sub(r"<img[^>]*>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"</?(div|span|p|table|tr|td|th|tbody|thead|details|summary|h1|h2|h3|h4|h5|h6)[^>]*>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s{0,3}>\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+\.\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"\|", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def first_meaningful_sentence(text: str, max_len: int = 52) -> str:
    if not text:
        return ""
    sentence = re.split(r"(?<=[。.!?；;])\s+", clean_text(text))[0].strip()
    sentence = sentence.strip(" .,:;，。；：-–—")
    if len(sentence) <= max_len:
        return sentence
    return sentence[:max_len].rstrip("，。；：:; ") + "…"


def infer_repo_focus(repo: dict, readme_plain: str) -> str:
    text = " ".join(
        [
            repo.get("description", ""),
            readme_plain,
            " ".join(repo.get("topics") or []),
            repo.get("language", ""),
        ]
    ).lower()

    if any(word in text for word in ["memory", "longmemeval", "retrieval", "knowledge"]):
        return "AI 记忆与知识层"
    if any(word in text for word in ["prompt", "token", "claude code skill", "prompt-engineering"]):
        return "提示词与上下文优化"
    if any(word in text for word in ["multi-agent", "orchestration", "runteam", "agent-framework"]):
        return "多 Agent 编排"
    if any(word in text for word in ["apple intelligence", "on-device", "openai-compatible", "macos"]):
        return "端侧 AI 运行时"
    if any(word in text for word in ["book", "deep dive", "guide", "tutorial", "how-claude-code-works"]):
        return "Agent 学习与认知"
    if any(word in text for word in ["webui", "cli parity", "phone", "messaging apps"]):
        return "Agent 交互入口"
    if any(word in text for word in ["trading", "backtesting", "fintech", "quantitative"]):
        return "垂直场景 Agent"
    if any(word in text for word in ["awesome", "curated", "list of", "open-source ai"]):
        return "开源 AI 导航"
    if any(word in text for word in ["skill", "workflow", "methodology"]):
        return "Agent 方法论"
    return "AI 工程化"


def build_focus_summary(repo: dict, readme_plain: str) -> str:
    focus = infer_repo_focus(repo, readme_plain)
    desc = first_meaningful_sentence(repo.get("description", ""), max_len=60)
    if desc:
        return f"它更像是在做{focus}，核心卖点可以概括为：{desc}。"
    return f"它更像是在做{focus}，而不是一个只靠概念吸引眼球的短期热点。"


def build_reader_value(repo: dict, readme_plain: str, signals: List[str]) -> str:
    text = " ".join([repo.get("description", ""), readme_plain, " ".join(repo.get("topics") or [])]).lower()

    if any(word in text for word in ["memory", "retrieval", "knowledge", "rag"]):
        return "如果你在做长期对话、知识库助手或带记忆的 Agent，这类项目最值得优先看。"
    if any(word in text for word in ["prompt", "token", "claude"]):
        return "如果你平时高频使用编码 Agent，这类项目的价值在于它可能直接帮你省 token、提效率。"
    if any(word in text for word in ["multi-agent", "orchestration", "task-scheduling"]):
        return "如果你已经不满足于单 Agent，这类项目可以直接拿来评估团队协作式编排的上限和成本。"
    if any(word in text for word in ["on-device", "apple intelligence", "macos"]):
        return "如果你关注隐私、成本和本地可用性，这个方向比纯云端方案更值得跟。"
    if any(word in text for word in ["book", "guide", "deep dive", "tutorial"]):
        return "如果你想补系统认知，而不是再看一遍入门教程，这类内容会更有阅读价值。"
    if any(word in text for word in ["webui", "phone", "messaging"]):
        return "如果你在意团队协作和可访问性，这种把 Agent 拉到 Web 或移动端的方案会更容易落地。"
    if any(word in text for word in ["trading", "backtesting", "fintech"]):
        return "如果你关注 Agent 在真实行业里的落地，这种垂直场景项目比通用 Demo 更有参考意义。"
    if any(word in text for word in ["awesome", "curated", "list of"]):
        return "如果你想快速补齐开源版图，这种导航型仓库能显著降低筛选成本。"
    if signals:
        return "如果你想判断它是不是一阵风，最好的办法不是看口号，而是顺着 README 里的工程细节继续往下挖。"
    return "如果你准备把它纳入持续跟踪名单，先看清定位，再决定是否投入试用成本。"


def extract_readme_signals(readme_text: str) -> List[str]:
    text = readme_text.lower()
    signals: List[str] = []

    def has_any(words: Iterable[str]) -> bool:
        return any(word in text for word in words)

    if has_any(["agent", "multi-agent", "workflow", "orchestration"]):
        signals.append("README 明确强调了 Agent 编排或工作流能力，说明它并非单点工具，而是偏向可扩展的系统层项目")
    if has_any(["benchmark", "evaluation", "eval", "metrics"]):
        signals.append("文档对评测和指标有较多描述，这通常意味着项目不仅追求可用性，也关注可验证性和工程质量")
    if has_any(["deploy", "docker", "kubernetes", "production", "self-host"]):
        signals.append("README 涉及部署与生产化要点，代表它更接近真实落地场景，而不仅是实验性 Demo")
    if has_any(["quickstart", "getting started", "installation", "pip install", "npm install"]):
        signals.append("上手路径在文档里相对清晰，适合快速验证价值并在团队内进行小范围试点")
    if has_any(["api", "sdk", "cli", "plugin", "extension"]):
        signals.append("接口形态比较完整（API/SDK/CLI），后续二次开发和集成空间会更大")
    if has_any(["memory", "rag", "retrieval", "knowledge", "vector"]):
        signals.append("知识与记忆能力是该项目的重要主线，更适合做长期价值积累型的 AI 应用")

    return signals[:3]


def extract_key_sentences(text: str, max_items: int = 2) -> List[str]:
    if not text:
        return []
    candidates = re.split(r"(?<=[。.!?；;])\s+", text)
    cleaned = []
    for raw in candidates:
        sentence = raw.strip()
        if len(sentence) < 18:
            continue
        if len(sentence) > 150:
            sentence = sentence[:148].rstrip("，。；; ") + "。"
        cleaned.append(sentence)
        if len(cleaned) >= 8:
            break

    scored: List[Tuple[int, str]] = []
    keywords = ["agent", "workflow", "api", "sdk", "deploy", "benchmark", "evaluation", "production", "cli", "memory", "rag"]
    for sentence in cleaned:
        score = sum(1 for k in keywords if k in sentence.lower())
        scored.append((score, sentence))
    scored.sort(key=lambda x: (x[0], len(x[1])), reverse=True)
    return [item[1] for item in scored[:max_items]]


def trim_text_safely(text: str, max_len: int = 330) -> str:
    """限制文本长度，尽量在完整句子边界截断。"""
    if len(text) <= max_len:
        return text
    head = text[:max_len]
    punctuation = "。！？；.!?;"
    cut = max(head.rfind(ch) for ch in punctuation)
    if cut >= int(max_len * 0.7):
        return head[: cut + 1]
    return head.rstrip("，。；; ") + "。"


def summarize_readme(repo: dict) -> str:
    readme_plain = strip_markdown(repo.get("readme_text", ""))
    age = repo.get("age_days", 0)
    spd = repo.get("stars_per_day", 0)
    trend = repo.get("trend_stars", 0)

    signals = extract_readme_signals(readme_plain)

    focus_summary = build_focus_summary(repo, readme_plain)
    engineering_view = signals[0] if signals else "从 README 的信息密度看，它已经具备了被认真评估的工程基础"
    second_view = signals[1] if len(signals) > 1 else "至少从公开文档看，它不是一个只停留在概念层的仓库"
    reader_value = build_reader_value(repo, readme_plain, signals)

    rec = (
        f"这个项目创建仅 {age} 天，当前日均涨星约 {spd}，最近一个观察周期新增 {trend}。"
        f" {focus_summary}"
        f" 更值得注意的是，{engineering_view}。"
        f" 再往前看一步，{second_view}。"
        f" {reader_value}"
    )

    rec = rec.replace("。。", "。")
    rec = trim_text_safely(rec, max_len=330)
    if len(rec) < 210:
        rec += " 这类项目真正该看的，不只是涨得快不快，而是能不能沉淀成可复用的能力。"
    return rec


def attach_readme_summaries(session: requests.Session, repos: List[dict]) -> List[dict]:
    enriched = []
    for repo in repos:
        item = dict(repo)
        item["readme_text"] = fetch_readme_text(session, item["full_name"])
        item["recommendation"] = summarize_readme(item)
        enriched.append(item)
    return enriched


def strip_internal_fields(repo: dict) -> dict:
    """清理内部字段，避免把完整 README 写入 ranking.json。"""
    item = dict(repo)
    item.pop("readme_text", None)
    return item


def topic_badges(topics: Iterable[str]) -> List[str]:
    mapping = {
        "artificial-intelligence": "🤖AI",
        "ai": "🤖AI",
        "ai-agents": "🧠Agent",
        "agent": "🧠Agent",
        "llm": "🧠LLM",
        "rag": "🗂RAG",
        "machine-learning": "📊ML",
        "deep-learning": "🧬Deep Learning",
        "multimodal": "🎛多模态",
        "computer-vision": "👁视觉",
        "nlp": "💬NLP",
        "speech": "🎙语音",
        "audio": "🎧Audio",
        "benchmark": "📏Benchmark",
        "evaluation": "🧭Eval",
        "prompt-engineering": "🪄Prompt",
        "inference": "⚙推理",
        "deployment": "🚀部署",
        "notebook": "📓Notebook",
        "tutorial": "🧪教程",
        "cookbook": "🍳Cookbook",
    }
    result = []
    for topic in topics:
        badge = mapping.get(topic.lower())
        if badge and badge not in result:
            result.append(badge)
        if len(result) >= 3:
            break
    return result


def format_tags(repo: dict) -> str:
    tags = topic_badges(repo.get("topics") or [])
    lang = language_badge(repo.get("language") or "")
    if lang and lang not in tags:
        tags.append(lang)
    if not tags:
        tags = ["🤖AI", "📦开源"]
    return "【" + "、".join(tags[:4]) + "】"


def build_recommendation(repo: dict) -> str:
    if repo.get("recommendation"):
        return repo["recommendation"]

    text = " ".join([repo.get("description", ""), " ".join(repo.get("topics") or [])]).lower()
    trend = repo.get("trend_stars", 0)
    if trend:
        heat = f"最近一个观察周期新增 {trend} 个 Star，当前日均涨星约 {repo.get('stars_per_day', 0)}，"
    else:
        heat = f"当前创建仅 {repo.get('age_days', 0)} 天、日均涨星约 {repo.get('stars_per_day', 0)}，"

    if any(keyword in text for keyword in ["cookbook", "tutorial", "notebook", "recipe"]):
        return heat + "这类教程型仓库转化率高，适合拿来做团队内部最佳实践和 onboarding 素材。"
    if any(keyword in text for keyword in ["agent", "workflow", "orchestration"]):
        return heat + "Agent 工作流仍是最活跃的方向之一，值得持续跟踪它的工具调用、编排和评测思路。"
    if any(keyword in text for keyword in ["rag", "retrieval", "vector", "embedding", "knowledge"]):
        return heat + "如果你关注企业落地，这类检索增强与知识系统项目通常更接近真实业务价值。"
    if any(keyword in text for keyword in ["evaluation", "benchmark", "eval"]):
        return heat + "评测基础设施的热度上升，说明行业开始从“能用”转向“可验证、可审计”。"
    if any(keyword in text for keyword in ["inference", "serving", "deployment", "runtime"]):
        return heat + "基础设施项目的增长说明大家已经不满足于 Demo，开始更重视成本、性能和可运维性。"
    if any(keyword in text for keyword in ["vision", "image", "video", "audio", "speech"]):
        return heat + "多模态方向依旧有增量空间，这类项目常常是新场景和新产品形态最早出现的地方。"
    return heat + "这个项目兼具开源影响力和持续关注度，适合加入你的日常跟踪清单。"


def build_trend_observations(repos: List[dict]) -> List[str]:
    observations = []
    top_topics = Counter()
    top_languages = Counter()
    tutorial_like = 0
    infra_like = 0

    for repo in repos:
        for topic in repo.get("topics") or []:
            top_topics[topic.lower()] += 1
        language = (repo.get("language") or "Unknown").lower()
        top_languages[language] += 1
        text = " ".join([repo.get("description", ""), " ".join(repo.get("topics") or [])]).lower()
        if any(keyword in text for keyword in ["cookbook", "tutorial", "notebook", "guide"]):
            tutorial_like += 1
        if any(keyword in text for keyword in ["inference", "deployment", "runtime", "serving", "benchmark"]):
            infra_like += 1

    dominant_topics = [name for name, _ in top_topics.most_common(3)]
    dominant_languages = [name for name, _ in top_languages.most_common(2)]

    if dominant_topics:
        observations.append(
            "今天榜单里最密集的主题是 " + "、".join(dominant_topics[:3]) + "，说明 AI 关注点正在朝这些方向继续聚集。"
        )
    language_names = [language.title() for language in dominant_languages if language != "unknown"]
    if language_names:
        observations.append(
            "技术栈上，" + " 和 ".join(language_names) + " 仍然占主导，生态优势很明显。"
        )
    if tutorial_like:
        observations.append(
            f"教程和 cookbook 型仓库有 {tutorial_like} 个进入榜单，说明大家不只是追模型新闻，也在追求更快上手和更强复用。"
        )
    if infra_like:
        observations.append(
            f"工程化和基础设施相关项目有 {infra_like} 个上榜，行业关注点正在从“会生成”切到“能稳定运行”。"
        )

    while len(observations) < 3:
        observations.append("榜单变化本身就是市场信号，连续看一周，比只看某一天更能发现真正持续升温的项目。")
    return observations[:3]


def format_number(value: int) -> str:
    return f"{value:,}"


def build_article(title: str, repos: List[dict], compare_date: Optional[str]) -> str:
    total_trend = sum(repo.get("trend_stars", 0) for repo in repos)
    top_names = "、".join(repo["full_name"] for repo in repos[:3])
    compare_text = compare_date if compare_date else "最近一次可用快照"
    avg_speed = round(sum(repo.get("stars_per_day", 0.0) for repo in repos) / max(1, len(repos)), 2)
    intro = (
        f"今天这份 GitHub AI 新项目增长榜，只统计创建 30 天内的仓库。"
        f" 本期 Top {len(repos)} 项目合计新增 {format_number(total_trend)} 个 Star，对比基准为 {compare_text}，"
        f"入榜项目平均日均涨星 {avg_speed}。"
    )

    parts = [
        f"# {title}",
        "",
        f"> 过去 24 小时，{top_names or '多个人气项目'} 是这份榜单里最值得关注的名字。真正有价值的，不只是 Star 在涨，而是哪些方向正在被开发者持续押注。",
        "",
        "![GitHub AI 项目增长榜的科技感大屏，显示 Star 增长曲线、仓库卡片和蓝青色数据网格](placeholder)",
        "",
        "## 今天这份榜单怎么看",
        "",
        intro,
        "",
        "这份榜单适合做日更观察，所以我把判断逻辑尽量保持简单稳定。",
        "",
        "- 数据源来自 GitHub Search API，聚焦 AI、LLM、Agent、Generative AI、Machine Learning 等高相关主题。",
        "- 排名优先看增长评分（趋势涨星 + 日均涨星），确保新项目里“涨得快”的优先出现。",
        "- 入榜硬条件：创建时间不超过 30 天，并通过最低日均涨星阈值。",
        "- 推荐语不是复读项目简介，而是尝试回答：这个项目为什么值得你今天点开。",
        "",
        "> 趋势 Star 数是基于本地历史快照计算出来的观察指标，更适合做连续追踪，不等于 GitHub 官方 Trending 页面的实时排序。",
        "",
        "![GitHub AI 开源生态热度迁移图，从 Agent、LLM、评测到基础设施的发光节点连线](placeholder)",
        "",
        f"## 今日增长最快的 AI 项目 Top {len(repos)}",
        "",
    ]

    for index, repo in enumerate(repos, start=1):
        parts.extend(
            [
                f"### {index}. {repo['full_name']}",
                "",
                f"项目名称： {repo['full_name']}",
                f"🔗 项目地址： {repo['html_url']}",
                f"⭐ 当前 Star 数： {format_number(repo['stars'])}",
                f"📈 趋势 Star 数： {format_number(repo['trend_stars'])}",
                f"🚀 日均涨星： {repo.get('stars_per_day', 0)} / 天",
                f"🆕 创建天数： {repo.get('age_days', 0)} 天",
                f"📋 项目介绍： {repo['description']}",
                f"🏷️ 项目标签： {format_tags(repo)}",
                f"> 💡 推荐语：{build_recommendation(repo)}",
                "",
            ]
        )

    observations = build_trend_observations(repos)
    parts.extend(
        [
            "![AI 开源项目矩阵海报，展示不同技术栈和增长幅度的立体卡片墙](placeholder)",
            "",
            "## 今天值得关注的三个信号",
            "",
            f"### 1. {observations[0]}",
            "",
            "这类变化往往意味着开发者正在用 Star 投票。短期热度不一定都能穿越周期，但连续几天都上榜的方向，通常更值得进一步跟踪。",
            "",
            f"### 2. {observations[1]}",
            "",
            "如果你打算做内容选题、开源观察或项目优先级判断，这类信号比单纯看历史累计 Star 更有现实参考价值。",
            "",
            f"### 3. {observations[2]}",
            "",
            "对于公众号日更来说，这也是一个很好的切口：既有即时性，又能沉淀成连续观察的系列内容。",
            "",
            "![未来 AI 开源生态趋势图，蓝绿色霓虹光效、星图网络和排行榜面板融合的科技感插画](placeholder)",
            "",
            "## 写在最后",
            "",
            "如果你准备把这类榜单做成长期栏目，最关键的不是今天谁第一，而是连续记录之后，你能不能看见哪些项目只是热闹，哪些方向正在形成真正的势能。",
            "",
            "对公众号来说，这类内容有一个天然优势：信息密度高、传播门槛低、收藏价值强。只要你把数据来源、排序逻辑和推荐判断讲清楚，它就不仅是一份榜单，也会变成读者每天愿意回来看的固定栏目。",
            "",
            "如果你愿意，我建议下一步就把这套内容做成每日自动化：抓数、出稿、生成配图、排版、推送草稿，一条链路跑完。",
            "",
            "> 免责声明：本文仅用于开源技术信息整理与学习交流，不构成任何投资或交易建议。",
        ]
    )
    return "\n".join(parts).strip() + "\n"


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    args = parse_args()
    current_date = args.date or datetime.now().strftime("%Y-%m-%d")
    as_of = datetime.strptime(current_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    created_after = (as_of - timedelta(days=max(args.max_age_days - 1, 0))).strftime("%Y-%m-%d")
    base_queries = args.queries or DEFAULT_QUERIES
    queries = build_queries_with_cutoff(base_queries, created_after)

    base_dir = Path(args.base_dir)
    output_dir = ensure_dir(base_dir / f"{current_date}-{args.slug}")
    snapshot_dir = ensure_dir(base_dir / args.snapshot_group / "snapshots")

    session = get_session()
    repos = fetch_candidates(session, queries, args.per_query)
    repos = filter_repos(
        repos,
        min_stars=args.min_stars,
        max_age_days=args.max_age_days,
        min_stars_per_day=args.min_stars_per_day,
        as_of=as_of,
    )

    if not repos:
        raise SystemExit(
            "未抓到符合条件的新项目。可尝试降低 --min-stars 或 --min-stars-per-day，"
            "或增加 --per-query。"
        )

    snapshot_payload = {
        "date": current_date,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "queries": queries,
        "criteria": {
            "max_age_days": args.max_age_days,
            "min_stars": args.min_stars,
            "min_stars_per_day": args.min_stars_per_day,
            "created_after": created_after,
        },
        "repo_count": len(repos),
        "repos": sorted(repos, key=lambda repo: repo["stars"], reverse=True),
    }
    snapshot_path = snapshot_dir / f"{current_date}.json"
    write_json(snapshot_path, snapshot_payload)

    previous_snapshot, previous_path = load_previous_snapshot(snapshot_dir, current_date)
    previous_stars = build_delta_map(previous_snapshot)
    ranked = enrich_with_trend(repos, previous_stars)[: args.top]
    ranked = attach_readme_summaries(session, ranked)

    title = f"GitHub AI 新项目增长榜：30天内最值得关注的 {len(ranked)} 个项目"
    article_md = build_article(
        title=title,
        repos=ranked,
        compare_date=previous_snapshot.get("date") if previous_snapshot else None,
    )
    article_path = output_dir / "article.md"
    article_path.write_text(article_md, encoding="utf-8")

    digest = (
        f"只看 30 天内新项目，这份榜单优先筛出日均涨星和趋势涨星都更快的 AI 开源仓库。"
    )
    manifest = {
        "date": current_date,
        "title": title,
        "digest": digest,
        "output_dir": str(output_dir),
        "article_path": str(article_path),
        "snapshot_path": str(snapshot_path),
        "previous_snapshot_path": str(previous_path) if previous_path else None,
        "style_path": str(Path("assets") / "style_github_ai_ranking.json"),
        "repos": [strip_internal_fields(repo) for repo in ranked],
    }
    write_json(output_dir / "ranking.json", manifest)

    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace") if hasattr(sys.stdout, "reconfigure") else None
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()