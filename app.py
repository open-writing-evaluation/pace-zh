"""Web viewer for PACE (pace-zh).

A teacher pastes a learner sentence and one or more corrections (their own, a classmate's, a
chatbot's) and sets the learner's level. For each correction the viewer shows the changes in the
sentence and explains each change in the terms of the Chinese Proficiency Grading Standards
(GF 0025-2021): which grammar point it concerns, at which level that point is taught, and the level
of every new word. Changes above the learner's level are flagged. A second tab profiles whole M2
files written by the toolkit (the measures of the paper's case study).

Run from the root of the pace-zh package (or with it installed):
    pip install gradio
    python app.py            # then open the printed local address
On a Hugging Face Space, put this file next to the package as app.py.
"""
import collections
import html
import os
import re
import sys

import gradio as gr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("PACE_ZH", HERE))

import pace_zh  # noqa: E402
from pace_zh.zh import classifier  # noqa: E402
from pace_zh.zh.parsers import StanzaParser  # noqa: E402

TAGGER = os.environ.get("PACE_TAGGER", "gsdsimp_electra-large")
# A ZeroGPU Space on Hugging Face lends a GPU only to functions marked with spaces.GPU. The viewer
# runs on the CPU there, so the tagger is kept off the GPU and the marked function is never called.
ZEROGPU = os.environ.get("SPACES_ZERO_GPU", "").lower() in ("1", "t", "true")
if ZEROGPU:
    import spaces

    @spaces.GPU
    def _gpu_not_used():
        return None
SYL = os.path.join(os.path.dirname(classifier.__file__), "syllabus")
POINTS = {}
for line in open(os.path.join(SYL, "points.tsv"), encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if p[0] != "id":
        POINTS[p[0]] = {"level": p[1], "section": p[2], "title": p[3], "text": p[4] if len(p) > 4 else ""}

LEVELS = ["1", "2", "3", "4", "5", "6", "7-9", "beyond"]
RANK = {x: k for k, x in enumerate(LEVELS)}
LEVEL_NAME = {**{x: f"Level {x}" for x in LEVELS[:7]}, "beyond": "beyond the list"}
COLOUR = {"1": "#e3f1dd", "2": "#cfe8c5", "3": "#fbefc8", "4": "#f8dfa6", "5": "#f6c9a6",
          "6": "#f2b0b0", "7-9": "#e9b3d1", "beyond": "#d9c6ee"}

FAMILY = {
    "STR": ("Structural particle", "结构助词"), "ASP": ("Aspect particle", "动态助词"),
    "SFP": ("Sentence-final particle", "语气助词"), "DEG": ("Degree adverb or comparison", "程度副词·比较"),
    "SCOPE": ("Scope adverb", "范围副词"), "TEMP": ("Time adverb", "时间副词"),
    "FREQ": ("Frequency adverb", "频率副词"), "MANNER": ("Manner adverb", "方式副词"),
    "ATT": ("Attitude adverb", "语气副词"), "NEG": ("Negation", "否定副词"),
    "MOD": ("Modal verb or adverb", "能愿动词"), "LINK": ("Linking word", "关联词语"),
    "PREP": ("Preposition", "介词"), "LOC": ("Localizer", "方位名词"), "CLF": ("Measure word", "量词"),
    "PRON": ("Pronoun", "代词"), "NUM": ("Number", "数词"),
    "CONST": ("Special construction", "特殊句式"), "COP": ("是 / 有 sentence", "是字句·有字句"),
    "COMP:result": ("Result complement", "结果补语"), "COMP:direction": ("Direction complement", "趋向补语"),
    "COMP:potential": ("Potential complement", "可能补语"), "COMP:degree": ("Degree complement", "程度补语"),
    "COMP:state": ("State complement", "状态补语"), "COMP:quantity": ("Quantity complement", "数量补语"),
    "REDUP": ("Reduplication", "重叠"), "COMP": ("Complement", "补语"),
}
ORTH = {"phon": "a character that sounds alike", "shape": "a character that looks alike",
        "complex": "a character that sounds or looks alike", "order": "characters in the wrong order",
        "variant": "a traditional or variant form", "punc": "punctuation"}

_annotator = None


def annotator():
    global _annotator
    if _annotator is None:
        _annotator = pace_zh.load("zh", nlp=StanzaParser({"pos": TAGGER}, **({"use_gpu": False} if ZEROGPU else {})))
        classifier.LAYERS = 4
    return _annotator


def fields(comment):
    return dict(p.partition("=")[::2] for p in comment.split(";")) if comment and comment != "-NONE-" else {}


def levels(v):
    """'7-9+2' -> ['7-9', '2']"""
    return [x for x in re.split("[,+]", v or "") if x in RANK]


def top(v):
    lv = levels(v)
    return max(lv, key=RANK.get) if lv else None


def above(level, learner):
    return learner and level and RANK[level] > RANK[learner]


def badge(level, learner=None):
    if not level:
        return ""
    warn = " ⚠" if above(level, learner) else ""
    style = f"background:{COLOUR[level]};color:#222;border-radius:9px;padding:0 7px;font-size:85%;white-space:nowrap"
    if warn:
        style += ";outline:2px solid #b3261e"
    return f'<span style="{style}">{LEVEL_NAME[level]}{warn}</span>'


def annotate(learner, corrections):
    a = annotator()
    orig = a.parse(learner.strip())
    parsed = [None if orig.text.replace(" ", "") == c.replace(" ", "") else a.parse(c) for _, c in corrections]
    orig, again = a.prepare(orig, [c for c in parsed if c is not None])
    again = iter(again)
    parsed = [None if c is None else next(again) for c in parsed]
    words = [t.text for t in orig.iter_words()]
    out = []
    for (name, text), cor in zip(corrections, parsed):
        edits = [] if cor is None else a.annotate(orig, cor)
        out.append((name, text, words, [dict(s=e.o_start, e=e.o_end, type=e.type, new=e.c_str.replace(" ", ""),
                                             f=fields(e.comment), m2=e.to_m2(0)) for e in edits]))
    return out


def group(words, edits):
    """One item per change: a move's two halves become one item."""
    items, moves = [], {}
    for ed in sorted(edits, key=lambda d: (d["s"], d["e"])):
        ed["old"] = "".join(words[ed["s"]:ed["e"]])
        wo = ed["f"].get("WO")
        if wo:
            m = moves.setdefault(wo, {"move": True, "halves": []})
            m["halves"].append(ed)
            if len(m["halves"]) == 1:
                items.append(m)
        else:
            items.append(ed)
    for k, it in enumerate(items, 1):
        it["n"] = k
        if it.get("move"):
            ins = [h for h in it["halves"] if "FROM" in h["f"]]
            it["f"] = (ins or it["halves"])[0]["f"]
            it["word"] = (ins or it["halves"])[0]["new"] or it["halves"][0]["old"]
    return items


def point_html(pid, learner):
    p = POINTS.get(pid, {})
    lv = p.get("level")
    # the entry in the standard: its level and section, then its text
    tip = " · ".join(x for x in (LEVEL_NAME.get(lv, ""), p.get("section", "")) if x)
    tip = html.escape(tip + ("\n" + p["text"] if p.get("text") else ""), quote=True)
    return (f'<span class="pace-pt" data-tip="{tip}">{pid} {html.escape(p.get("title", ""))}</span> '
            f'{badge(lv, learner)}')


def grammar_html(f, learner):
    code = f.get("CODE", "")
    pts = [p for p in f.get("GPOINT", "").split(",") if p]
    if code == "?":
        opts = [FAMILY.get(o, (o, ""))[0].lower() for o in f.get("OPTIONS", "").split(",")]
        head = "Depends on the meaning: " + " or ".join(opts)
    elif code and code != "none":
        en, zh = FAMILY.get(code, (code, ""))
        head = f"{en} {zh}"
    else:
        return ""
    body = "".join(f"<div style='margin-left:1em'>Grammar point {point_html(p, None)}</div>" for p in pts)
    gl = f.get("GLEVEL")
    if gl in RANK and above(gl, learner):
        body += (f"<div class='pace-warn'>⚠ Taught from {LEVEL_NAME[gl]}, above the learner's level"
                 "</div>")
    return f"<div><b>{html.escape(head)}</b></div>{body}"


def words_html(f, old, new, learner):
    a, b = top(f.get("VLEVEL_ORIG")), top(f.get("VLEVEL_COR"))
    if new and b:
        s = f"New word <b>{html.escape(new)}</b> {badge(b, learner)}"
        if old and a:
            how = "harder" if RANK[b] > RANK[a] else "easier" if RANK[b] < RANK[a] else "same level"
            s += f" &nbsp;(replaces {html.escape(old)} {badge(a)}: {how})"
        return f"<div>{s}</div>"
    if old and a and not new:
        return f"<div>Removed word {html.escape(old)} {badge(a)}</div>"
    return ""


def change_title(it):
    if it.get("move"):
        return f"Moved <b>{html.escape(it['word'])}</b>"
    old, new = html.escape(it["old"]), html.escape(it["new"])
    if old and new:
        return f"<s>{old}</s> → <b>{new}</b>"
    return f"Added <b>{new}</b>" if new else f"Removed <s>{old}</s>"


def item_card(it, learner):
    f, t = it["f"], ("" if it.get("move") else it["type"])
    title = change_title(it)
    if ":ORTH:" in t:
        sub = t.split(":")[-1]
        if sub == "punc":
            what = "<div>Punctuation</div>"
        else:
            cl = [x for x in f.get("CLEVEL", "").split(",") if x in RANK]
            chars = f" &nbsp;Character level: {' '.join(badge(x, learner) for x in cl)}" if cl else ""
            what = f"<div>Character error: the learner wrote {ORTH.get(sub, sub)}.{chars}</div>"
    else:
        g = grammar_html(f, learner)
        w = words_html(f, "" if it.get("move") else it["old"], "" if it.get("move") else it["new"], learner)
        what = g + w if (g or w) else "<div>Word choice</div>"
        if not g and w:
            what = "<div>Word choice (no grammar point)</div>" + w
    return (f"<div style='border:1px solid #ddd;border-radius:8px;padding:8px 10px;margin:6px 0'>"
            f"<div style='font-size:110%'><span class='pace-dim'>{it['n']}.</span> {title}</div>"
            f"<div style='font-size:92%;margin-top:3px;line-height:1.7'>{what}</div></div>")


def sentence_html(words, items):
    marks = {}
    for it in items:
        for ed in (it["halves"] if it.get("move") else [it]):
            marks.setdefault(ed["s"], []).append((ed, it["n"]))
    out, pos = [], 0
    n_words = len(words)
    k = 0
    while k <= n_words:
        for ed, n in sorted(marks.get(k, []), key=lambda x: x[0]["e"] - x[0]["s"]):
            if ed["e"] < pos:
                continue
            if ed["old"]:
                out.append(f"<del class='pace-del'>{html.escape(ed['old'])}</del>")
            if ed["new"]:
                out.append(f"<ins class='pace-ins' style='text-decoration:none;font-weight:bold;"
                           f"border-bottom:2px solid currentColor'>{html.escape(ed['new'])}</ins>")
            out.append(f"<sup class='pace-dim'>{n}</sup>")
            pos = max(pos, ed["e"])
        if k < n_words and k >= pos:
            out.append(html.escape(words[k]))
        k += 1
    return "".join(out)


def summary(items, learner):
    gls = [it["f"].get("GLEVEL") for it in items if it["f"].get("GLEVEL") in RANK]
    g = sorted(set(gls), key=RANK.get)
    hi_words = []
    for it in items:
        if it.get("move") or ":ORTH:" in it["type"]:
            continue
        b = top(it["f"].get("VLEVEL_COR"))
        if it["new"] and above(b, learner):
            hi_words.append((it["new"], b))
    return {"changes": len(items), "glevels": g, "hi_words": hi_words,
            "g_above": sum(1 for x in gls if above(x, learner))}


def render(learner, level, *boxes):
    level = None if level in (None, "", "not set") else level
    cors = [(n.strip() or f"Correction {k + 1}", c.strip()) for k, (n, c) in
            enumerate(zip(boxes[0::2], boxes[1::2])) if c and c.strip()]
    if not learner.strip() or not cors:
        return "<p>Enter a learner sentence and at least one correction.</p>", ""
    results = annotate(learner, cors)
    cards, rows, m2 = [], [], []
    for name, text, words, edits in results:
        items = group(words, edits)
        s = summary(items, level)
        m2.append(f"# {name}\n" + ("\n".join(e["m2"] for e in edits) or "(no change)"))
        glv = (", ".join(LEVEL_NAME[x] for x in s["glevels"])) or "none"
        hw = ", ".join(f"{html.escape(w)} ({LEVEL_NAME[b]})" for w, b in s["hi_words"]) or "none"
        rows.append(f"<tr><td><b>{html.escape(name)}</b></td><td>{s['changes']}</td><td>{glv}</td>"
                    + (f"<td>{s['g_above']}</td><td>{hw}</td>" if level else "") + "</tr>")
        punc = [it for it in items if not it.get("move") and it["type"].endswith(":ORTH:punc")]
        body = "".join(item_card(it, level) for it in items if it not in punc)
        if punc:
            body += ("<div class='pace-dim' style='font-size:92%;margin:6px 2px'>Punctuation: "
                     + "; ".join(f"{it['n']}. {change_title(it)}" for it in punc) + "</div>")
        body = body or "<p>No change: the sentence is left as it is.</p>"
        cards.append(f"<div style='flex:1;min-width:320px;max-width:640px'>"
                     f"<h3 style='margin:4px 0'>{html.escape(name)}</h3>"
                     f"<div style='font-size:150%;line-height:2;margin:4px 0 8px'>{sentence_html(words, items)}</div>"
                     f"{body}</div>")
    legend = " ".join(badge(x) for x in LEVELS)
    head = ("<tr><th>Correction</th><th>Changes</th><th>Grammar taught from</th>"
            + ("<th>Grammar changes above the learner's level</th><th>New words above the learner's level</th>"
               if level else "") + "</tr>")
    table = ("<table style='border-collapse:collapse;margin:6px 0 12px' cellpadding=5>"
             f"{head}{''.join(rows)}</table>") if len(results) > 1 or level else ""
    note = (f"<p style='font-size:90%'>Learner's level: <b>{LEVEL_NAME[level]}</b>. "
            "⚠ marks grammar, words and characters that the standard teaches later. A change with several "
            "grammar points is taught from the earliest of them.</p>"
            if level else "<p style='font-size:90%'>Set the learner's level to flag what lies above it.</p>")
    html_out = (f"{note}{table}<div style='display:flex;gap:24px;flex-wrap:wrap'>{''.join(cards)}</div>"
                f"<p class='pace-dim' style='font-size:85%;margin-top:10px'>Levels of GF 0025-2021: {legend}. "
                "Hover over a grammar point to see its entry in the standard.</p>")
    return html_out, "\n\n".join(m2)


def profile(path):
    """Measures of the paper's case study for each correction index of an M2 file."""
    if not path:
        return "<p>Upload an M2 file written by the toolkit.</p>"
    c = collections.defaultdict(collections.Counter)
    fam = collections.defaultdict(collections.Counter)
    for block in open(path, encoding="utf-8").read().strip().split("\n\n"):
        seen = set()
        for l in block.split("\n")[1:]:
            p = l[2:].split("|||")
            i = p[-1].strip()
            if i not in seen:
                seen.add(i)
                c[i]["sentences"] += 1
            if p[1] == "noop":
                c[i]["unchanged"] += 1
                continue
            f = fields(p[4])
            if "TO" not in f:
                c[i]["edits"] += 1
            if ":ORTH:" in p[1] or "FROM" in f:
                continue
            c[i]["gv"] += 1
            code = f.get("CODE")
            if code and code != "none":
                c[i]["coded"] += 1
            if code and code not in ("none", "?"):
                fam[i][code.split(":")[0]] += 1
                if f.get("GLEVEL"):
                    c[i]["glev"] += 1
                    c[i]["g3"] += f["GLEVEL"] not in ("1", "2")
            a, b = f.get("VLEVEL_ORIG", ""), f.get("VLEVEL_COR", "")
            if "WO" not in f and p[1].startswith("R:") and a in RANK and b in RANK:
                c[i]["rep"] += 1
                c[i]["higher"] += RANK[b] > RANK[a]
            for x in levels(b) if "WO" not in f else []:
                c[i]["new"] += 1
                c[i]["adv"] += x == "7-9"
    pct = lambda a, b: f"{100 * a / b:.1f}" if b else "–"
    rows = []
    for i in sorted(c, key=int):
        x = c[i]
        topf = ", ".join(f"{FAMILY.get(k, (k,))[0]} {pct(v, sum(fam[i].values()))}%" for k, v in fam[i].most_common(5))
        rows.append(f"<tr><td>{int(i) + 1}</td><td>{x['sentences']}</td><td>{x['edits'] / x['sentences']:.2f}</td>"
                    f"<td>{pct(x['unchanged'], x['sentences'])}</td><td>{pct(x['coded'], x['gv'])}</td>"
                    f"<td>{pct(x['higher'], x['rep'])}</td><td>{pct(x['adv'], x['new'])}</td>"
                    f"<td>{pct(x['g3'], x['glev'])}</td><td>{topf}</td></tr>")
    return ("<table style='border-collapse:collapse' cellpadding=5><tr><th>Corrector</th>"
            "<th>Sentences</th><th>Changes per sentence</th><th>% unchanged</th><th>% with a grammar family</th>"
            "<th>% replacements with a harder word</th><th>% new words at level 7–9</th>"
            "<th>% grammar points at level 3+</th><th>Most frequent grammar families</th></tr>"
            + "".join(rows) + "</table>")


# YACLC validation sentence 26037: the two most frequent minimal corrections (with the number of annotators who
# gave each). Sentences 20915 and 9308: the most frequent minimal correction, and GPT-6.1 Sol's. Sentence 26797:
# one annotator's minimal correction, and GPT-6.1 Sol's.
EXAMPLES = [
    ["日常生活中老人会对美好的传统和智慧教孩子们。", "3", "5 of 9 annotators", "日常生活中老人会把美好的传统和智慧教给孩子们。",
     "2 of 9 annotators", "日常生活中老人会将美好的传统和智慧教给孩子们。", "", ""],
    ["首先我有点儿害羞，但是逐渐产生有趣。", "3", "3 of 9 annotators", "开始我有点儿害羞，但是逐渐产生了兴趣。",
     "GPT-6.1 Sol", "起初我有点儿害羞，但是逐渐产生了兴趣。", "", ""],
    ["我平时不太喜欢说我自己可是我至少要自介绍一下。", "3", "4 of 10 annotators",
     "我平时不太喜欢说我自己，可是我至少要自我介绍一下。",
     "GPT-6.1 Sol", "我平时不太喜欢谈论我自己，可是我至少要自我介绍一下。", "", ""],
    ["忙不忙，都找到时间做运动！", "3", "1 of 9 annotators", "无论忙不忙，都会找到时间做运动！",
     "GPT-6.1 Sol", "不管忙不忙，都要找时间做运动！", "", ""],
]
LEVEL_CHOICES = ["not set"] + LEVELS[:7]

# Fixed light backgrounds get a fixed dark text colour, and the marks have a lighter variant, so the page
# also reads in Gradio's dark mode. The entry of a grammar point appears when the pointer is over it.
# The colours are marked !important because Gradio's own rule for text in HTML output otherwise wins
# when the page is rendered on the server, as it is on Hugging Face Spaces.
CSS = ("table th{background:#f3f3f3;color:#222!important;text-align:left} table td,table th{border-bottom:1px solid #e3e3e3} "
       ".pace-del,.pace-warn{color:#b3261e!important} .pace-ins{color:#1b6e2a!important} "
       ".pace-dim{color:color-mix(in srgb,currentColor 70%,transparent)!important} "
       ".dark .pace-del{color:#ff8a80!important} .dark .pace-warn{color:#ff8a80!important} "
       ".dark .pace-ins{color:#7bd88f!important} "
       ".pace-pt{position:relative;border-bottom:1px dotted currentColor;cursor:help} "
       ".pace-pt:hover::after{content:attr(data-tip);position:absolute;left:0;top:1.7em;z-index:50;"
       "white-space:pre-line;width:max-content;max-width:340px;background:#222;color:#fff;padding:6px 9px;"
       "border:1px solid #888;border-radius:6px;font-size:95%;line-height:1.5;font-weight:normal}")

with gr.Blocks(title="PACE: Proficiency-Aware Correction Explorer") as demo:
    gr.Markdown("## PACE: Proficiency-Aware Correction Explorer\n"
                "Paste a learner's sentence (or a short paragraph) and one or more corrections, for example yours and a chatbot's. "
                "Each change is explained with the grammar point it concerns and the levels of the "
                "Chinese Proficiency Grading Standards (GF 0025-2021).")
    with gr.Tab("Check corrections"):
        with gr.Row(equal_height=False):
            with gr.Column(scale=2, min_width=380):
                with gr.Row():
                    learner = gr.Textbox(label="Learner's sentence", value=EXAMPLES[0][0], scale=3)
                    level = gr.Dropdown(LEVEL_CHOICES, value=EXAMPLES[0][1], label="Learner's level", scale=1,
                                        min_width=110)
                boxes = []
                for k in range(3):
                    with gr.Row():
                        boxes.append(gr.Textbox(label="Name", value=EXAMPLES[0][2 + 2 * k],
                                                placeholder=f"Correction {k + 1}", scale=1, min_width=110))
                        boxes.append(gr.Textbox(label=f"Correction {k + 1}", value=EXAMPLES[0][3 + 2 * k], scale=3))
                go = gr.Button("Check the corrections", variant="primary")
                gr.Examples(EXAMPLES, [learner, level] + boxes, label="Examples from YACLC",
                            example_labels=[e[0] for e in EXAMPLES])
            with gr.Column(scale=3, min_width=480):
                view = gr.HTML()
                with gr.Accordion("For researchers: M2 annotation", open=False):
                    m2 = gr.Textbox(label="M2 (all four layers)", lines=8)
        go.click(render, [learner, level] + boxes, [view, m2])
        level.change(render, [learner, level] + boxes, [view, m2])
        demo.load(render, [learner, level] + boxes, [view, m2])
    with gr.Tab("Profile a corpus"):
        gr.Markdown("Upload an M2 file written by the toolkit, with one correction per corrector "
                    "(for example a teacher and several chatbots). The table compares the correctors.")
        f = gr.File(label="M2 file", type="filepath")
        prof = gr.HTML()
        f.change(profile, f, prof)

if __name__ == "__main__":
    # With no HOST set, the app listens on 127.0.0.1 locally and on all interfaces in a Hugging Face Space.
    demo.launch(server_name=os.environ.get("HOST") or ("0.0.0.0" if os.environ.get("SPACE_ID") else None), css=CSS)
