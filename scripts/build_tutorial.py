#!/usr/bin/env python3
"""Build script for 《中小学生 AI 成长全图解教程》（v2 六阶螺旋 30 图精编版）.

Uses only the Python standard library (plus optional Pillow for PNG resolution check).
Outputs:
  1. 中小学生AI全链路成长教程.md  (combined single-file Markdown book)
  2. index.html                   (offline interactive HTML with grade filter, copy buttons, live quiz scorer & A4 print)
Validates:
  - All 20 Chinese diagram SVGs (assets/diagrams/d01..d20.svg) parse as valid XML
  - All 7 scene illustration SVGs (assets/images/03..09.svg) parse as valid XML
  - All 3 AI-generated PNG illustrations (assets/images/00..02.png) exist and are >= 512px
  - All 30 local image/SVG links across the 8 chapters resolve with 0 broken links
"""

from __future__ import annotations

import html
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from typing import List, Tuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHAPTERS_DIR = ROOT / "chapters"
IMAGES_DIR = ROOT / "assets" / "images"
DIAGRAMS_DIR = ROOT / "assets" / "diagrams"
COMBINED_MD = ROOT / "中小学生AI全链路成长教程.md"
OUTPUT_HTML = ROOT / "index.html"

CALLOUT_STYLES = {
    "小学探索角": ("callout-primary", "🌱 小学探索角", "primary"),
    "初中进阶站": ("callout-junior", "🧭 初中进阶站", "junior"),
    "高中深潜区": ("callout-senior", "🚀 高中深潜区", "senior"),
    "动手小实验": ("callout-lab", "🧪 动手小实验", "all"),
    "安全警示": ("callout-safety", "🛡️ 安全警示", "all"),
    "避坑指南": ("callout-warn", "⚠️ 避坑指南", "all"),
    "思考小问号": ("callout-think", "💡 思考小问号", "all"),
    "家长与老师导读": ("callout-parent", "👪 家长与老师导读", "all"),
}

CHAPTER_META = [
    ("00-导读与安全启航.md", "导读", "导读与起飞安检"),
    ("01-第一阶-发现与初体验.md", "①发现", "第一阶：发现与初体验"),
    ("02-第二阶-把想法变成好提问.md", "②提问", "第二阶：把想法变成好提问"),
    ("03-第三阶-拆开黑盒子看懂原理.md", "③懂理", "第三阶：拆开黑盒子看懂原理"),
    ("04-第四阶-辨伪防骗与守界合规.md", "④辨伪", "第四阶：辨伪防骗与守界合规"),
    ("05-第五阶-全学科赋能与效率工具箱.md", "⑤赋能", "第五阶：全学科赋能与效率工具箱"),
    ("06-第六阶-动手造AI与创意项目.md", "⑥造物", "第六阶：动手造 AI 与创意项目"),
    ("07-附录-速查卡片词典与家校包.md", "附录", "附录：速查卡、词典与家校包"),
]

SCORE_CELL_PAT = re.compile(r"^\[ \]\s*5\s*/\s*\[ \]\s*2\s*/\s*\[ \]\s*0$")


def count_effective_chars(text: str) -> int:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin_nums = len(re.findall(r"[A-Za-z0-9]+", text))
    return cjk + latin_nums


def slugify(heading: str, used: dict[str, int]) -> str:
    clean = re.sub(r"[`*_~]", "", heading).strip()
    clean = re.sub(r"[^\w\u4e00-\u9fff\-]+", "-", clean).strip("-")
    if not clean:
        clean = "section"
    n = used.get(clean, 0)
    used[clean] = n + 1
    return f"{clean}-{n}" if n else clean


def convert_inline(text: str) -> str:
    code_tokens: List[str] = []

    def save_code(m: re.Match[str]) -> str:
        idx = len(code_tokens)
        code_tokens.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    text = re.sub(r"`([^`\n]+)`", save_code, text)
    text = html.escape(text, quote=False)

    def repl_link(m: re.Match[str]) -> str:
        label, url = m.group(1), m.group(2)
        if url.startswith("http://") or url.startswith("https://"):
            return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{label}</a>'
        return f'<a href="{url}">{label}</a>'

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)

    for idx, token in enumerate(code_tokens):
        text = text.replace(f"\x00CODE{idx}\x00", token)
    return text


def render_table(lines: List[str], rubric_counter: List[int]) -> str:
    def split_row(line: str) -> List[str]:
        s = line.strip()
        if s.startswith("|"):
            s = s[1:]
        if s.endswith("|"):
            s = s[:-1]
        return [c.strip() for c in s.split("|")]

    header = split_row(lines[0])
    body_lines = lines[2:] if len(lines) >= 2 else []
    is_rubric = any("自评（5 / 2 / 0）" in h for h in header)

    out: List[str] = []
    if is_rubric:
        out.append('<div class="rubric-banner" id="rubric-bar">'
                   '<span>📊 <strong>互动自测计分条</strong>：点击下方每题分值实时计算总分 →</span>'
                   '<span class="rubric-score">当前总分：<strong id="rubric-total">0</strong> / 120　'
                   '已答：<strong id="rubric-answered">0</strong> / 24　'
                   '段位：<strong id="rubric-rank">待测评</strong></span>'
                   '<button type="button" class="reset-btn" onclick="resetRubric()">重置</button>'
                   '</div>')
    out.append('<div class="table-wrap"><table' + (' class="rubric-table"' if is_rubric else '') + '><thead><tr>')
    for cell in header:
        out.append(f"<th>{convert_inline(cell)}</th>")
    out.append("</tr></thead><tbody>")

    for bl in body_lines:
        if not bl.strip():
            continue
        cells = split_row(bl)
        out.append("<tr>")
        for i in range(len(header)):
            val = cells[i] if i < len(cells) else ""
            if is_rubric and SCORE_CELL_PAT.match(val):
                rubric_counter[0] += 1
                q_id = f"q{rubric_counter[0]}"
                out.append(
                    f'<td class="score-cell">'
                    f'<div class="score-radios">'
                    f'<label><input type="radio" name="{q_id}" value="5" onchange="calcRubric()"><span>5 已做到</span></label>'
                    f'<label><input type="radio" name="{q_id}" value="2" onchange="calcRubric()"><span>2 练习中</span></label>'
                    f'<label><input type="radio" name="{q_id}" value="0" onchange="calcRubric()"><span>0 未开始</span></label>'
                    f'</div>'
                    f'<span class="print-score-box">☐ 5 / ☐ 2 / ☐ 0</span>'
                    f'</td>'
                )
            else:
                out.append(f"<td>{convert_inline(val)}</td>")
        out.append("</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


def render_blockquote(lines: List[str], rubric_counter: List[int]) -> str:
    stripped = [re.sub(r"^>\s?", "", ln) for ln in lines]
    first = stripped[0].strip() if stripped else ""
    m = re.match(r"^\*\*\[([^\]]+)\]\*\*\s*(.*)$", first)
    if m and m.group(1) in CALLOUT_STYLES:
        tag = m.group(1)
        cls, title, grade = CALLOUT_STYLES[tag]
        rest_lines: List[str] = []
        if m.group(2).strip():
            rest_lines.append(m.group(2).strip())
        rest_lines.extend(stripped[1:])
        inner = markdown_to_html_body("\n".join(rest_lines), None, {}, rubric_counter)
        return (
            f'<aside class="callout {cls}" data-grade="{grade}">'
            f'<div class="callout-title">{title}</div>'
            f'<div class="callout-body">{inner}</div>'
            f'</aside>'
        )
    inner = markdown_to_html_body("\n".join(stripped), None, {}, rubric_counter)
    return f"<blockquote>{inner}</blockquote>"


def render_list(lines: List[str], ordered: bool) -> str:
    tag = "ol" if ordered else "ul"
    items: List[Tuple[str, List[str]]] = []
    pat = re.compile(r"^(\s*)(?:\d+\.\s+|[-*]\s+)(.*)$")

    for ln in lines:
        m = pat.match(ln)
        if m:
            indent = len(m.group(1).expandtabs(4))
            content = m.group(2)
            if indent == 0 or not items:
                items.append((content, []))
            else:
                items[-1][1].append(ln[min(len(ln), 2):] if indent >= 2 else ln.lstrip())
        elif items:
            items[-1][1].append(ln.strip())

    out = [f"<{tag}>"]
    for content, subs in items:
        cb = re.match(r"^\[( |x|X)\]\s+(.*)$", content)
        if cb:
            checked = " checked" if cb.group(1).lower() == "x" else ""
            item_html = f'<label class="checkbox-item"><input type="checkbox"{checked}> <span>{convert_inline(cb.group(2))}</span></label>'
            cls_attr = ' class="task-item"'
        else:
            item_html = convert_inline(content)
            cls_attr = ""

        sub_html = ""
        if subs:
            norm = [re.sub(r"^\s{1,4}", "", s) for s in subs if s.strip()]
            if norm and re.match(r"^([-*]|\d+\.)\s+", norm[0]):
                sub_ord = bool(re.match(r"^\d+\.\s+", norm[0]))
                sub_html = render_list(norm, sub_ord)
            else:
                sub_html = " " + " ".join(convert_inline(s) for s in norm)
        out.append(f"<li{cls_attr}>{item_html}{sub_html}</li>")
    out.append(f"</{tag}>")
    return "".join(out)


def markdown_to_html_body(
    md_text: str,
    collect_toc: List[Tuple[int, str, str]] | None,
    slug_counts: dict[str, int],
    rubric_counter: List[int],
) -> str:
    code_blocks: List[str] = []

    def save_fence(m: re.Match[str]) -> str:
        lang = (m.group(1) or "text").strip().lower()
        body = m.group(2).rstrip("\n")
        badge = "提示词模板" if lang == "text" else lang.upper()
        btn_label = "复制提示词" if lang == "text" else "复制代码"
        rendered = (
            f'<div class="code-card" data-lang="{html.escape(lang)}">'
            f'<div class="code-bar"><span class="code-badge">{html.escape(badge)}</span>'
            f'<button type="button" class="copy-btn" onclick="copyCode(this)">{btn_label}</button></div>'
            f'<pre><code class="lang-{html.escape(lang)}">{html.escape(body)}</code></pre>'
            f"</div>"
        )
        idx = len(code_blocks)
        code_blocks.append(rendered)
        return f"\n\n\x00FENCE{idx}\x00\n\n"

    text = re.sub(r"```([A-Za-z0-9_+-]*)\n(.*?)```", save_fence, md_text.replace("\r\n", "\n"), flags=re.DOTALL)
    lines = text.split("\n")
    out: List[str] = []
    i = 0
    n = len(lines)

    while i < n:
        ln = lines[i]
        stripped = ln.strip()
        if not stripped:
            i += 1
            continue

        fm = re.match(r"^\x00FENCE(\d+)\x00$", stripped)
        if fm:
            out.append(code_blocks[int(fm.group(1))])
            i += 1
            continue

        if stripped.startswith("<details"):
            buf = [ln]
            i += 1
            while i < n and "</details>" not in lines[i]:
                buf.append(lines[i])
                i += 1
            if i < n:
                buf.append(lines[i])
                i += 1
            block = "\n".join(buf)
            sm = re.search(r"<summary>(.*?)</summary>", block, flags=re.DOTALL)
            summary_html = sm.group(1).strip() if sm else "点击展开"
            inner_md = re.sub(r"^.*?<summary>.*?</summary>", "", block, count=1, flags=re.DOTALL)
            inner_md = re.sub(r"</details>\s*$", "", inner_md, flags=re.DOTALL).strip()
            inner_html = markdown_to_html_body(inner_md, None, slug_counts, rubric_counter)
            out.append(f'<details class="quiz-answer"><summary>{summary_html}</summary><div class="quiz-answer-body">{inner_html}</div></details>')
            continue

        if re.match(r"^[-*_]{3,}$", stripped):
            out.append("<hr>")
            i += 1
            continue

        hm = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if hm:
            level = len(hm.group(1))
            title_raw = hm.group(2).strip()
            anchor = slugify(title_raw, slug_counts)
            if collect_toc is not None and level in (1, 2):
                collect_toc.append((level, re.sub(r"[`*_]", "", title_raw), anchor))
            out.append(f'<h{level} id="{anchor}">{convert_inline(title_raw)}</h{level}>')
            i += 1
            continue

        im = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if im:
            alt, src = html.escape(im.group(1)), html.escape(im.group(2))
            is_diagram = "assets/diagrams/" in src
            fig_cls = "figure-card figure-svg" if is_diagram else "figure-card figure-img"
            out.append(f'<figure class="{fig_cls}"><img src="{src}" alt="{alt}" loading="eager"></figure>')
            i += 1
            continue

        if stripped.startswith(">"):
            bq_lines: List[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(lines[i])
                i += 1
            out.append(render_blockquote(bq_lines, rubric_counter))
            continue

        if "|" in stripped and i + 1 < n and re.match(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?$", lines[i + 1].strip()):
            tb_lines: List[str] = []
            while i < n and lines[i].strip() and "|" in lines[i]:
                tb_lines.append(lines[i])
                i += 1
            out.append(render_table(tb_lines, rubric_counter))
            continue

        if re.match(r"^[-*]\s+", stripped) or re.match(r"^\d+\.\s+", stripped):
            ordered = bool(re.match(r"^\d+\.\s+", stripped))
            lst_lines: List[str] = []
            while i < n:
                cur = lines[i]
                cs = cur.strip()
                if not cs:
                    if i + 1 < n and (
                        re.match(r"^\s{2,}([-*]|\d+\.)\s+", lines[i + 1])
                        or (ordered and re.match(r"^\d+\.\s+", lines[i + 1].strip()))
                        or (not ordered and re.match(r"^[-*]\s+", lines[i + 1].strip()))
                    ):
                        i += 1
                        continue
                    break
                if re.match(r"^(\s*)(?:[-*]|\d+\.)\s+", cur) or cur.startswith("  ") or cur.startswith("\t"):
                    lst_lines.append(cur)
                    i += 1
                elif lst_lines and not re.match(r"^(#{1,4}\s|>|```|!\[|\|)", cs):
                    lst_lines.append("  " + cs)
                    i += 1
                else:
                    break
            out.append(render_list(lst_lines, ordered))
            continue

        p_lines: List[str] = []
        while i < n:
            cur = lines[i]
            cs = cur.strip()
            if (
                not cs
                or cs.startswith("#")
                or cs.startswith(">")
                or cs.startswith("<details")
                or re.match(r"^\x00FENCE(\d+)\x00$", cs)
                or re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", cs)
                or re.match(r"^[-*_]{3,}$", cs)
                or re.match(r"^([-*]|\d+\.)\s+", cs)
                or ("|" in cs and i + 1 < n and re.match(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?$", lines[i + 1].strip()))
            ):
                break
            p_lines.append(cs)
            i += 1
        para_html = "<br>\n".join(convert_inline(p) for p in p_lines)
        out.append(f"<p>{para_html}</p>")

    return "\n".join(out)


def build_html_document(sections_html: str, toc_items: List[Tuple[int, str, str]], total_chars: int) -> str:
    toc_links: List[str] = []
    for level, title, anchor in toc_items:
        cls = "toc-h1" if level == 1 else "toc-h2"
        toc_links.append(f'<a class="toc-link {cls}" href="#{anchor}">{html.escape(title)}</a>')
    toc_html = "\n".join(toc_links)

    stage_anchors = [a for lvl, _, a in toc_items if lvl == 1]
    quick_btns = []
    for idx, (_, label, _) in enumerate(CHAPTER_META):
        if idx < len(stage_anchors):
            quick_btns.append(f'<a class="stage-pill" href="#{stage_anchors[idx]}">{label}</a>')
    quick_html = "".join(quick_btns)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>中小学生 AI 成长全图解教程（v2 六阶螺旋 30 图精编版）</title>
  <style>
    :root {{
      --bg: #FFFDF7;
      --surface: #FFFFFF;
      --ink: #0F172A;
      --muted: #475569;
      --border: #E2E8F0;
      --blue: #2563EB;
      --teal: #14B8A6;
      --orange: #F97316;
      --yellow: #EAB308;
      --sidebar-w: 296px;
      --font-sans: 'Noto Sans SC', 'Source Han Sans SC', 'Alibaba PuHuiTi', 'PingFang SC', 'Hiragino Sans GB', sans-serif;
      --font-mono: 'JetBrains Mono', 'Cascadia Code', Consolas, 'Courier New', monospace;
    }}
    * {{ box-sizing: border-box; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      margin: 0; background: var(--bg); color: var(--ink);
      font-family: var(--font-sans); line-height: 1.82; font-size: 15.5px;
    }}
    #progress-bar {{
      position: fixed; top: 0; left: 0; height: 4px; width: 0%;
      background: linear-gradient(90deg, var(--teal), var(--blue), #7C3AED, var(--orange), var(--yellow));
      z-index: 1000; transition: width 0.08s linear;
    }}
    .topbar {{
      position: sticky; top: 0; z-index: 900;
      background: rgba(255, 253, 247, 0.95); backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
      display: flex; align-items: center; justify-content: space-between;
      padding: 8px 18px; gap: 10px; flex-wrap: wrap;
    }}
    .topbar-left {{ display: flex; align-items: center; gap: 8px; }}
    .menu-btn {{
      border: 1px solid var(--border); background: var(--surface);
      border-radius: 8px; padding: 5px 10px; cursor: pointer;
      font-family: var(--font-sans); font-size: 12.8px; font-weight: 600; color: var(--ink);
    }}
    .brand {{ font-weight: 700; font-size: 14px; color: var(--ink); white-space: nowrap; }}
    .stage-nav {{ display: flex; flex-wrap: wrap; gap: 5px; }}
    .stage-pill {{
      text-decoration: none; font-size: 12px; font-weight: 600;
      padding: 3px 9px; border-radius: 999px;
      background: #EFF6FF; color: #1D4ED8; border: 1px solid #BFDBFE;
      transition: all 0.15s ease;
    }}
    .stage-pill:hover {{ background: #2563EB; color: #FFFFFF; }}
    .topbar-right {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .grade-filter {{
      display: inline-flex; align-items: center; gap: 3px;
      background: #F1F5F9; padding: 3px; border-radius: 9px; border: 1px solid #CBD5E1;
    }}
    .grade-btn {{
      border: none; background: transparent; color: #334155;
      font-family: var(--font-sans); font-size: 12px; font-weight: 600;
      padding: 3px 8px; border-radius: 6px; cursor: pointer;
    }}
    .grade-btn.active {{ background: #0F172A; color: #FFFFFF; }}
    .print-btn {{
      border: none; background: var(--blue); color: #FFFFFF;
      border-radius: 8px; padding: 6px 12px; font-family: var(--font-sans);
      font-size: 12.5px; font-weight: 600; cursor: pointer; white-space: nowrap;
    }}
    .print-btn:hover {{ background: #1D4ED8; }}
    .layout {{ display: flex; max-width: 1460px; margin: 0 auto; }}
    .sidebar {{
      width: var(--sidebar-w); flex-shrink: 0;
      position: sticky; top: 55px; height: calc(100vh - 55px);
      overflow-y: auto; border-right: 1px solid var(--border);
      background: #FBF9F2; padding: 16px 12px 36px;
      transition: width 0.2s ease, padding 0.2s ease;
    }}
    .sidebar.collapsed {{ width: 0; padding: 0; overflow: hidden; border-right: none; }}
    .toc-title {{ font-size: 12px; font-weight: 700; color: var(--muted); letter-spacing: 0.06em; margin: 0 0 8px 8px; }}
    .toc-link {{
      display: block; text-decoration: none; color: #334155;
      border-radius: 7px; padding: 4px 8px; margin-bottom: 2px; line-height: 1.45;
    }}
    .toc-h1 {{ font-size: 12.8px; font-weight: 700; margin-top: 9px; color: var(--ink); }}
    .toc-h2 {{ font-size: 12px; padding-left: 16px; color: #475569; }}
    .toc-link:hover {{ background: #EFF6FF; color: var(--blue); }}
    .toc-link.active {{ background: #DBEAFE; color: #1D4ED8; font-weight: 700; }}
    .stats-box {{
      margin: 16px 6px 0; padding: 10px 12px; border-radius: 10px;
      background: #FFFFFF; border: 1px solid var(--border);
      font-size: 12px; color: var(--muted); line-height: 1.65;
    }}
    .content {{
      flex: 1; min-width: 0; max-width: 960px;
      margin: 0 auto; padding: 28px 40px 72px;
    }}
    .chapter-section {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 18px; padding: 34px 40px; margin-bottom: 32px;
      box-shadow: 0 4px 18px rgba(15, 23, 42, 0.04);
    }}
    h1 {{
      font-size: 27px; line-height: 1.35; margin: 0 0 18px;
      padding-bottom: 13px; border-bottom: 3px solid var(--blue); color: #0F172A;
      scroll-margin-top: 82px;
    }}
    h2 {{
      font-size: 20.5px; line-height: 1.4; margin: 32px 0 13px;
      padding-left: 12px; border-left: 4px solid var(--teal); color: #0F172A;
      scroll-margin-top: 82px;
    }}
    h3 {{ font-size: 16.8px; margin: 22px 0 9px; color: #1E3A8A; }}
    h4 {{ font-size: 15.2px; margin: 16px 0 7px; color: #C2410C; }}
    p {{ margin: 10px 0; }}
    hr {{ border: none; border-top: 1px dashed #CBD5E1; margin: 26px 0; }}
    a {{ color: var(--blue); text-decoration: underline; text-underline-offset: 3px; }}
    .figure-card {{
      margin: 20px auto; padding: 10px;
      background: #FFFDF7; border: 1px solid #E2E8F0; border-radius: 14px;
      text-align: center; break-inside: avoid; page-break-inside: avoid;
    }}
    .figure-card img {{ max-width: 100%; height: auto; display: block; margin: 0 auto; border-radius: 9px; }}
    .figure-svg {{ padding: 4px; background: transparent; border: none; }}
    blockquote {{
      margin: 13px 0; padding: 11px 16px;
      border-left: 4px solid #94A3B8; background: #F8FAFC;
      border-radius: 0 10px 10px 0; color: #334155; font-size: 14.3px;
      break-inside: avoid; page-break-inside: avoid;
    }}
    blockquote p:first-child {{ margin-top: 0; }}
    blockquote p:last-child {{ margin-bottom: 0; }}
    .callout {{
      margin: 17px 0; border-radius: 12px; overflow: hidden;
      border: 1.5px solid var(--border);
      transition: opacity 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease;
      break-inside: avoid; page-break-inside: avoid;
    }}
    .callout.grade-dim {{ opacity: 0.34; }}
    .callout.grade-focus {{ box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.28); transform: translateY(-1px); }}
    .callout-title {{ padding: 7px 15px; font-weight: 700; font-size: 13.8px; }}
    .callout-body {{ padding: 11px 15px; background: #FFFFFF; font-size: 14.3px; }}
    .callout-body p:first-child {{ margin-top: 0; }}
    .callout-body p:last-child {{ margin-bottom: 0; }}
    .callout-primary {{ border-color: #5EEAD4; }}
    .callout-primary .callout-title {{ background: #CCFBF1; color: #0F766E; }}
    .callout-junior {{ border-color: #93C5FD; }}
    .callout-junior .callout-title {{ background: #DBEAFE; color: #1D4ED8; }}
    .callout-senior {{ border-color: #C4B5FD; }}
    .callout-senior .callout-title {{ background: #EDE9FE; color: #6D28D9; }}
    .callout-lab {{ border-color: #FDBA74; }}
    .callout-lab .callout-title {{ background: #FFEDD5; color: #C2410C; }}
    .callout-safety {{ border-color: #FCA5A5; }}
    .callout-safety .callout-title {{ background: #FEE2E2; color: #B91C1C; }}
    .callout-warn {{ border-color: #FDE047; }}
    .callout-warn .callout-title {{ background: #FEF9C3; color: #854D0E; }}
    .callout-think {{ border-color: #7DD3FC; }}
    .callout-think .callout-title {{ background: #E0F2FE; color: #0369A1; }}
    .callout-parent {{ border-color: #A7F3D0; }}
    .callout-parent .callout-title {{ background: #D1FAE5; color: #065F46; }}
    .table-wrap {{ overflow-x: auto; margin: 15px 0; break-inside: avoid; page-break-inside: avoid; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; line-height: 1.55; }}
    th {{
      background: #0F172A; color: #FFFFFF; font-weight: 700;
      text-align: left; padding: 8px 10px; border: 1px solid #1E293B;
    }}
    td {{ padding: 7px 10px; border: 1px solid #CBD5E1; vertical-align: top; }}
    tbody tr:nth-child(even) {{ background: #F8FAFC; }}
    /* Interactive Rubric */
    .rubric-banner {{
      position: sticky; top: 58px; z-index: 40;
      display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;
      padding: 10px 14px; border-radius: 12px; margin: 12px 0;
      background: #0F172A; color: #F8FAFC; font-size: 13px;
      box-shadow: 0 4px 12px rgba(15, 23, 42, 0.16);
    }}
    .rubric-score strong {{ color: #FDE047; font-size: 14.5px; }}
    .reset-btn {{
      border: 1px solid #475569; background: #1E293B; color: #F8FAFC;
      border-radius: 6px; padding: 3px 10px; font-family: var(--font-sans);
      font-size: 12px; cursor: pointer;
    }}
    .score-radios {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .score-radios label {{
      display: inline-flex; align-items: center; gap: 3px; cursor: pointer;
      padding: 2px 7px; border-radius: 6px; border: 1px solid #CBD5E1; background: #FFFFFF; font-size: 12px;
    }}
    .score-radios input:checked + span {{ font-weight: 700; color: #1D4ED8; }}
    .print-score-box {{ display: none; white-space: nowrap; font-size: 12px; }}
    /* Lists */
    ul, ol {{ padding-left: 24px; margin: 9px 0; }}
    li {{ margin: 4px 0; }}
    li.task-item {{ list-style: none; margin-left: -20px; }}
    .checkbox-item {{ display: inline-flex; align-items: flex-start; gap: 7px; cursor: pointer; }}
    .checkbox-item input {{ margin-top: 6px; }}
    /* Code cards */
    code {{
      font-family: var(--font-mono); font-size: 0.9em;
      background: #F1F5F9; color: #0F172A; padding: 1px 5px; border-radius: 5px;
    }}
    .code-card {{
      margin: 15px 0; border-radius: 12px; overflow: hidden;
      border: 1.5px solid #BFDBFE; background: #F8FAFC;
      break-inside: avoid; page-break-inside: avoid;
    }}
    .code-card[data-lang="python"] {{ border-color: #CBD5E1; background: #0F172A; }}
    .code-bar {{
      display: flex; align-items: center; justify-content: space-between;
      padding: 6px 13px; background: #EFF6FF; border-bottom: 1px solid #BFDBFE;
    }}
    .code-card[data-lang="python"] .code-bar {{ background: #1E293B; border-bottom-color: #334155; }}
    .code-badge {{ font-size: 11.4px; font-weight: 700; color: #1D4ED8; letter-spacing: 0.04em; }}
    .code-card[data-lang="python"] .code-badge {{ color: #93C5FD; }}
    .copy-btn {{
      border: 1px solid #93C5FD; background: #FFFFFF; color: #1D4ED8;
      border-radius: 6px; padding: 3px 10px; font-family: var(--font-sans);
      font-size: 11.8px; font-weight: 600; cursor: pointer;
    }}
    .copy-btn:hover {{ background: #2563EB; color: #FFFFFF; }}
    .copy-btn.copied {{ background: #16A34A; border-color: #16A34A; color: #FFFFFF; }}
    pre {{ margin: 0; padding: 13px 15px; overflow-x: auto; font-size: 13.2px; line-height: 1.62; }}
    pre code {{ background: transparent; padding: 0; font-family: var(--font-mono); white-space: pre-wrap; word-break: break-word; }}
    .code-card[data-lang="python"] pre code {{ color: #E2E8F0; white-space: pre; }}
    .quiz-answer {{
      margin: 13px 0; border: 1.5px solid #93C5FD; border-radius: 10px;
      background: #EFF6FF; padding: 8px 14px;
      break-inside: avoid; page-break-inside: avoid;
    }}
    .quiz-answer summary {{ cursor: pointer; font-weight: 700; color: #1D4ED8; }}
    .quiz-answer-body {{ margin-top: 8px; padding-top: 8px; border-top: 1px solid #BFDBFE; }}
    .page-footer {{
      text-align: center; font-size: 12.2px; color: var(--muted);
      padding: 16px 20px 36px; line-height: 1.7;
    }}
    @media (max-width: 1080px) {{
      .stage-nav {{ display: none; }}
    }}
    @media (max-width: 900px) {{
      .sidebar {{ position: fixed; left: 0; top: 54px; z-index: 850; box-shadow: 4px 0 18px rgba(0,0,0,0.08); }}
      .content {{ padding: 16px 12px 48px; }}
      .chapter-section {{ padding: 20px 16px; }}
    }}
    @media print {{
      @page {{ size: A4; margin: 13mm 11mm; }}
      body {{ background: #FFFFFF; font-size: 10pt; line-height: 1.56; }}
      #progress-bar, .topbar, .sidebar, .copy-btn, .rubric-banner, .score-radios {{ display: none !important; }}
      .print-score-box {{ display: inline !important; }}
      .callout.grade-dim {{ opacity: 1 !important; }}
      .callout.grade-focus {{ box-shadow: none !important; transform: none !important; }}
      .layout {{ display: block; }}
      .content {{ max-width: 100%; padding: 0; margin: 0; }}
      .chapter-section {{
        border: none; box-shadow: none; padding: 0; margin: 0;
        page-break-after: always; break-after: page;
      }}
      .chapter-section:last-child {{ page-break-after: auto; break-after: auto; }}
      h1 {{ font-size: 17pt; margin-top: 0; }}
      h2 {{ font-size: 13pt; break-after: avoid; }}
      h3, h4 {{ break-after: avoid; }}
      .figure-card, .callout, .code-card, .table-wrap, blockquote, .quiz-answer {{
        break-inside: avoid; page-break-inside: avoid;
      }}
      .figure-card img {{ max-height: 112mm; width: auto; }}
      .code-card[data-lang="python"] {{ background: #F1F5F9; border-color: #94A3B8; }}
      .code-card[data-lang="python"] .code-bar {{ background: #E2E8F0; }}
      .code-card[data-lang="python"] .code-badge {{ color: #0F172A; }}
      .code-card[data-lang="python"] pre code {{ color: #0F172A; }}
    }}
  </style>
</head>
<body>
  <div id="progress-bar"></div>
  <header class="topbar">
    <div class="topbar-left">
      <button type="button" class="menu-btn" onclick="toggleSidebar()">☰ 目录</button>
      <span class="brand">中小学生 AI 成长全图解教程 v2</span>
    </div>
    <nav class="stage-nav">{quick_html}</nav>
    <div class="topbar-right">
      <div class="grade-filter" title="聚焦查看对应学段专属挑战">
        <button type="button" class="grade-btn active" data-filter="all" onclick="setGradeFilter('all')">全部</button>
        <button type="button" class="grade-btn" data-filter="primary" onclick="setGradeFilter('primary')">小学</button>
        <button type="button" class="grade-btn" data-filter="junior" onclick="setGradeFilter('junior')">初中</button>
        <button type="button" class="grade-btn" data-filter="senior" onclick="setGradeFilter('senior')">高中</button>
      </div>
      <button type="button" class="print-btn" onclick="window.print()">🖨️ 打印 / PDF</button>
    </div>
  </header>

  <div class="layout">
    <aside class="sidebar" id="sidebar">
      <div class="toc-title">六阶螺旋大纲目录</div>
      {toc_html}
      <div class="stats-box">
        <strong>v2 精编统计</strong><br>
        8 篇文档 · <strong>30 幅高清图文</strong><br>
        （10 幅场景插画 + 20 张中文图示）<br>
        全书有效字词：约 {total_chars:,} 字
      </div>
    </aside>

    <main class="content">
      {sections_html}
      <footer class="page-footer">
        《中小学生 AI 成长全图解教程（v2 六阶螺旋 30 图精编版）》<br>
        合规说明：<code>assets/images/00–02</code>（3 张）由生成式 AI 工具辅助生成（参考 GB 45438-2025）；<code>03–09</code>（7 幅场景插画）与 <code>d01–d20</code>（20 张中文知识图示）为原创矢量作品；正文与代码经人工统筹编排。<br>
        字体说明：优先采用思源黑体（Noto Sans SC）/ 阿里巴巴普惠体等免费可商用开源字体栈。
      </footer>
    </main>
  </div>

  <script>
    function toggleSidebar() {{
      document.getElementById('sidebar').classList.toggle('collapsed');
    }}

    function setGradeFilter(grade) {{
      document.querySelectorAll('.grade-btn').forEach(b => b.classList.toggle('active', b.dataset.filter === grade));
      const scoped = document.querySelectorAll('.callout[data-grade="primary"], .callout[data-grade="junior"], .callout[data-grade="senior"]');
      scoped.forEach(el => {{
        el.classList.remove('grade-dim', 'grade-focus');
        if (grade !== 'all') {{
          if (el.dataset.grade === grade) el.classList.add('grade-focus');
          else el.classList.add('grade-dim');
        }}
      }});
    }}

    function copyCode(btn) {{
      const code = btn.closest('.code-card').querySelector('pre code').innerText;
      const done = () => {{
        const orig = btn.textContent;
        btn.textContent = '✓ 已复制';
        btn.classList.add('copied');
        setTimeout(() => {{ btn.textContent = orig; btn.classList.remove('copied'); }}, 1600);
      }};
      if (navigator.clipboard && window.isSecureContext) {{
        navigator.clipboard.writeText(code).then(done).catch(() => fallbackCopy(code, done));
      }} else fallbackCopy(code, done);
    }}

    function fallbackCopy(text, cb) {{
      const ta = document.createElement('textarea');
      ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try {{ document.execCommand('copy'); cb(); }} finally {{ document.body.removeChild(ta); }}
    }}

    function calcRubric() {{
      let total = 0, answered = 0;
      for (let i = 1; i <= 24; i++) {{
        const sel = document.querySelector(`input[name="q${{i}}"]:checked`);
        if (sel) {{ total += Number(sel.value); answered++; }}
      }}
      const tEl = document.getElementById('rubric-total');
      const aEl = document.getElementById('rubric-answered');
      const rEl = document.getElementById('rubric-rank');
      if (tEl) tEl.textContent = total;
      if (aEl) aEl.textContent = answered;
      if (rEl) {{
        if (answered === 0) rEl.textContent = '待测评';
        else if (total >= 100) rEl.textContent = '🌟 星际 AI 小领航员';
        else if (total >= 76) rEl.textContent = '🧭 稳健 AI 探索指挥官';
        else if (total >= 48) rEl.textContent = '🔍 好奇 AI 见习侦探';
        else rEl.textContent = '🚀 AI 探索号新乘客';
      }}
    }}

    function resetRubric() {{
      document.querySelectorAll('.score-radios input:checked').forEach(i => i.checked = false);
      calcRubric();
    }}

    const bar = document.getElementById('progress-bar');
    const tocLinks = Array.from(document.querySelectorAll('.toc-link'));
    const headings = tocLinks.map(a => document.getElementById(a.getAttribute('href').slice(1))).filter(Boolean);
    function onScroll() {{
      const doc = document.documentElement;
      const max = doc.scrollHeight - doc.clientHeight;
      bar.style.width = max > 0 ? Math.min(100, (window.scrollY / max) * 100) + '%' : '0%';
      let activeId = headings.length ? headings[0].id : '';
      const offset = window.scrollY + 130;
      for (const h of headings) {{ if (h.offsetTop <= offset) activeId = h.id; }}
      for (const a of tocLinks) {{ a.classList.toggle('active', a.getAttribute('href') === '#' + activeId); }}
    }}
    window.addEventListener('scroll', onScroll, {{ passive: true }});
    window.addEventListener('beforeprint', () => {{
      document.querySelectorAll('details.quiz-answer').forEach(d => d.open = true);
    }});
    onScroll();
  </script>
</body>
</html>
"""


def validate_assets(chapter_texts: List[Tuple[str, str]]) -> List[str]:
    errors: List[str] = []

    diagrams = sorted(DIAGRAMS_DIR.glob("*.svg"))
    print(f"\n[校验] 中文秒懂信息图 SVG 数量: {len(diagrams)}")
    if len(diagrams) != 20:
        errors.append(f"期望 20 张信息图 SVG，实际找到 {len(diagrams)} 张")
    for s in diagrams:
        try:
            ET.parse(s)
        except ET.ParseError as exc:
            errors.append(f"信息图 SVG XML 解析失败 {s.name}: {exc}")

    scene_svgs = sorted(IMAGES_DIR.glob("*.svg"))
    print(f"[校验] 场景插画 SVG 数量: {len(scene_svgs)}")
    if len(scene_svgs) != 7:
        errors.append(f"期望 7 张场景插画 SVG，实际找到 {len(scene_svgs)} 张")
    for s in scene_svgs:
        try:
            ET.parse(s)
        except ET.ParseError as exc:
            errors.append(f"场景插画 SVG XML 解析失败 {s.name}: {exc}")

    pngs = sorted(IMAGES_DIR.glob("*.png"))
    print(f"[校验] PNG 场景插画数量: {len(pngs)}")
    if len(pngs) != 3:
        errors.append(f"期望 3 张 PNG，实际找到 {len(pngs)} 张")
    try:
        from PIL import Image
        for p in pngs:
            with Image.open(p) as im:
                w, h = im.size
                print(f"  OK PNG: {p.name} ({w}x{h})")
                if w < 512 or h < 512:
                    errors.append(f"PNG 分辨率过低 {p.name}: {w}x{h}")
    except ImportError:
        print("  (未安装 Pillow，跳过像素检查)")

    link_count = 0
    seen_targets = set()
    for fname, txt in chapter_texts:
        for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", txt):
            rel = m.group(1)
            if rel.startswith(("http://", "https://")):
                continue
            target = (CHAPTERS_DIR / rel).resolve()
            link_count += 1
            seen_targets.add(target)
            if not target.exists():
                errors.append(f"断链 [{fname}]: {rel} -> {target}")
    broken = sum(1 for e in errors if e.startswith("断链"))
    print(f"[校验] 章节本地图片/SVG 引用总数: {link_count} 处（覆盖独立资源 {len(seen_targets)} 幅），断链数: {broken}")
    if len(seen_targets) != 30:
        errors.append(f"期望正文引用覆盖全部 30 幅资产，实际仅覆盖 {len(seen_targets)} 幅")
    return errors


def main() -> int:
    chapter_texts: List[Tuple[str, str]] = []
    combined_parts: List[str] = [
        "# 中小学生 AI 成长全图解教程（v2 六阶螺旋 30 图精编版）\n",
        "> 本文档由 `scripts/build_tutorial.py` 自动汇总全部 8 篇分章节源文件生成。\n",
        "## 全书六阶目录\n",
    ]
    for fname, _, title in CHAPTER_META:
        combined_parts.append(f"- {title}（`chapters/{fname}`）")
    combined_parts.append("\n---\n")

    print("[统计] 各篇章有效字词数（汉字 + 英文/数字词）:")
    total_chars = 0
    sections_html: List[str] = []
    toc_items: List[Tuple[int, str, str]] = []
    slug_counts: dict[str, int] = {}
    rubric_counter = [0]

    for fname, _, _ in CHAPTER_META:
        path = CHAPTERS_DIR / fname
        if not path.exists():
            print(f"  [错误] 缺失章节文件: {path}", file=sys.stderr)
            return 1
        raw = path.read_text(encoding="utf-8")
        chapter_texts.append((fname, raw))
        chars = count_effective_chars(raw)
        total_chars += chars
        print(f"  - {fname}: {chars:,} 字")

        rewritten = raw.replace("../assets/", "assets/")
        combined_parts.append(rewritten)
        combined_parts.append("\n---\n")

        sec_body = markdown_to_html_body(rewritten, toc_items, slug_counts, rubric_counter)
        sections_html.append(f'<section class="chapter-section">{sec_body}</section>')

    print(f"  => 全书总计: {total_chars:,} 有效字词 | 互动自评题数: {rubric_counter[0]}")

    COMBINED_MD.write_text("\n".join(combined_parts), encoding="utf-8")
    print(f"\n[生成] 合订本: {COMBINED_MD.name} ({COMBINED_MD.stat().st_size:,} bytes)")

    html_doc = build_html_document("\n".join(sections_html), toc_items, total_chars)
    OUTPUT_HTML.write_text(html_doc, encoding="utf-8")
    print(f"[生成] 互动网页版: {OUTPUT_HTML.name} ({OUTPUT_HTML.stat().st_size:,} bytes)")

    errors = validate_assets(chapter_texts)
    if errors:
        print("\n[警告/错误]:")
        for err in errors:
            print("  -", err)
        return 2
    print("\n[完成] 30/30 图文资产与 0 断链全部校验通过！")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
