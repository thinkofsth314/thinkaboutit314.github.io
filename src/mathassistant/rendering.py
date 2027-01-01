"""Pure presentation helpers: HTML fragments and a matplotlib comparison chart.

Keeping rendering free of Gradio makes it unit-testable and easy to restyle.
All dynamic text is escaped even though current sources are internal checkpoints.
"""

from __future__ import annotations

import base64
import io
from html import escape

from .inference import MODEL_SPECS as EXPERIMENTS, ModelService, PredictionBundle
from .preprocessing import PreprocessResult

MODEL_COLORS = {"mlp": "#2563eb", "cnn": "#0d9488", "cnn_aug": "#ea7b2d", "ink": "#7846be"}


def _pct(p: float) -> str:
    return f"{p * 100:.1f}%"


def _confidence_label(p: float) -> tuple[str, str]:
    if p >= 0.85:
        return "高置信", "high"
    if p >= 0.55:
        return "中等置信", "medium"
    return "低置信 · 建议复核", "low"


def render_empty_result() -> str:
    return """
    <div class="ms-empty ms-result-empty">
      <div class="ms-empty-orbit"><span>∫</span><span>7</span><span>π</span><span>×</span></div>
      <div class="ms-eyebrow">READY WHEN YOU ARE</div>
      <h3>写下第一个符号，看看模型怎么想</h3>
      <p>在左侧画板上写一个数字或运算符，然后点击「识别画板符号」。<br>
      结果区会显示主模型的前三个候选和其他模型的判断。</p>
    </div>
    """


def render_empty_compare() -> str:
    return """
    <div class="ms-empty ms-compare-empty">
      <div class="ms-eyebrow">MODEL CONSORTIUM</div>
      <h3>模型识别详情</h3>
      <p>可以比较全连接网络与卷积网络对同一笔迹的判断。<br>
      识别后这里会显示在线模型的答案、置信度与耗时。</p>
    </div>
    """


def render_error(title: str, message: str, hint: str = "") -> str:
    return f"""
    <div class="ms-error" role="alert">
      <div class="ms-error-icon">!</div>
      <div>
        <div class="ms-error-title">{escape(title)}</div>
        <div class="ms-error-msg">{escape(message)}</div>
        {f'<div class="ms-error-hint">{escape(hint)}</div>' if hint else ''}
      </div>
    </div>
    """


def render_result_html(bundle: PredictionBundle, top_k_visible: int = 3, note: str = "") -> str:
    primary = bundle.primary
    conf = primary.confidence
    label, level = _confidence_label(conf)
    top_rows = []
    max_rows = max(1, top_k_visible)
    for item in bundle.top3[:max_rows]:
        p = float(item["confidence"])
        width = max(0.0, min(100.0, p * 100.0))
        top_rows.append(
            f"""
            <div class="ms-rank-row {'is-first' if item['rank'] == 1 else ''}">
              <div class="ms-rank-no">0{item['rank']}</div>
              <div class="ms-rank-glyph">{escape(item['glyph'])}</div>
              <div class="ms-rank-info">
                <div class="ms-rank-names"><strong>{escape(item['zh'])}</strong>
                <span>{escape(item['en'])}</span></div>
                <div class="ms-progress"><span style="width:{width:.2f}%"></span></div>
              </div>
              <div class="ms-rank-pct">{_pct(p)}</div>
            </div>
            """
        )
    note_html = f'<div class="ms-note">{escape(note)}</div>' if note else ""
    return f"""
    <div class="ms-result">
      <div class="ms-result-head">
        <div>
          <div class="ms-eyebrow">PRIMARY READING · 主模型判读</div>
          <div class="ms-primary-name"><span class="ms-dot" style="background:{MODEL_COLORS.get(primary.experiment, '#2563eb')}"></span>{escape(primary.title)}
            <span class="ms-muted">/ {escape(primary.tagline)}</span></div>
        </div>
        <div class="ms-case" title="本次推理的本地案例编号">CASE {escape(bundle.case_id)}</div>
      </div>
      <div class="ms-hero-result">
        <div class="ms-glyph-tile" aria-label="预测符号 {escape(primary.glyph)}"><span>{escape(primary.glyph)}</span><i>TOP-1</i></div>
        <div class="ms-verdict">
          <div class="ms-kicker">模型认为你写的是</div>
          <div class="ms-answer">{escape(primary.zh)} <span class="ms-answer-glyph">{escape(primary.glyph)}</span></div>
          <div class="ms-meta-line"><span class="ms-pill ms-pill-{level}">{label}</span>
            <span class="ms-latency">本次前向耗时 <b>{primary.latency_ms:.2f}</b> ms</span></div>
          <div class="ms-confidence-label"><span>该答案的置信度（概率）</span><strong>{_pct(conf)}</strong></div>
          <div class="ms-confidence-track"><span style="width:{max(0.0,min(100.0,conf*100.0)):.2f}%"></span></div>
        </div>
      </div>
      <div class="ms-top3">
        <div class="ms-subhead"><span>TOP-3 候选</span><small>同一模型输出的概率分布，按置信度从高到低排列</small></div>
        {''.join(top_rows)}
      </div>
      {note_html}
      <div class="ms-footnote">置信度是模型经 Softmax 给出的概率估计，不是“正确率保证”；概率未经额外校准。</div>
    </div>
    """


def render_compare_cards(bundle: PredictionBundle) -> str:
    cards = []
    for pred in bundle.predictions:
        is_primary = pred.experiment == bundle.primary_experiment
        color = MODEL_COLORS.get(pred.experiment, "#2563eb")
        proc = " · 主模型" if is_primary else ""
        agree = "与主模型一致" if pred.key == bundle.primary.key else "与主模型不同"
        cards.append(
            f"""
            <div class="ms-model-card {'is-primary' if is_primary else ''}" style="--accent:{color}">
              <div class="ms-model-top"><span class="ms-model-badge" style="background:{color}">{escape(EXPERIMENTS[pred.experiment]['badge'])}</span>
                <div><div class="ms-model-title">{escape(pred.title)}{proc}</div>
                <div class="ms-model-tag">{escape(pred.tagline)}</div></div></div>
              <div class="ms-model-body">
                <div class="ms-model-glyph">{escape(pred.glyph)}</div>
                <div class="ms-model-score"><strong>{_pct(pred.confidence)}</strong>
                  <span>{escape(pred.zh)}</span>
                  <small>{agree} · {pred.latency_ms:.2f} ms</small></div>
              </div>
            </div>
            """
        )
    n = len(bundle.predictions)
    if n > 1 and bundle.all_agree:
        status = f'<span class="ms-consensus ok">✓ {n} 个模型给出相同答案</span>'
    elif n > 1:
        status = f'<span class="ms-consensus warn">≠ {n} 个模型出现分歧 · 典型找茬线索</span>'
    else:
        status = '<span class="ms-consensus neutral">当前只有 1 个模型在线，无法横向对照</span>'
    missing = ""
    if bundle.unavailable:
        items = "；".join(f"{escape(EXPERIMENTS[e]['title'])}：{escape(r)}" for e, r in bundle.unavailable.items())
        missing = f'<div class="ms-missing">未参与对比 → {items}</div>'
    return f"""
    <div class="ms-compare">
      <div class="ms-subhead"><span>模型结果</span>{status}</div>
      <div class="ms-model-grid">{''.join(cards)}</div>
      {missing}
    </div>
    """


def comparison_chart_svg(service: ModelService, bundle: PredictionBundle) -> str:
    """Dependency-free vector chart: probability of primary Top-3 under each model.

    A grouped bar chart is generated as plain SVG so the app needs no plotting
    backend and remains crisp on projector screens.
    """
    W, H = 840, 326
    left, right, top, bottom = 68, 816, 88, 258
    plot_w, plot_h = right - left, bottom - top
    candidates = [item["key"] for item in bundle.top3]
    models = bundle.predictions
    n_models = max(1, len(models))
    n_cands = max(1, len(candidates))
    slot = plot_w / n_cands
    bar_w = min(42.0, (slot * 0.64) / n_models)
    gap = 6.0 if n_models <= 3 else 3.0
    group_w = n_models * bar_w + (n_models - 1) * gap
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Grouped bar chart comparing top-3 probabilities across models">',
        '<rect width="840" height="326" rx="14" fill="#fffdf9"/>',
        '<g font-family="Segoe UI, Microsoft YaHei, sans-serif">',
        '<text x="52" y="31" font-size="16" font-weight="700" fill="#0f172a">Top-3 candidates, compared across models</text>',
        '<text x="52" y="50" font-size="10.5" fill="#64748b">How much probability each model assigns to the candidates ranked Top-3 by the primary model</text>',
    ]
    # Legend (top right).
    legend_x = 52.0
    for pred in models:
        color = MODEL_COLORS.get(pred.experiment, "#2563eb")
        parts.append(f'<rect x="{legend_x:.1f}" y="62" width="9" height="9" rx="2.5" fill="{color}"/>')
        parts.append(f'<text x="{legend_x + 14:.1f}" y="70" font-size="10.5" font-weight="600" fill="#475569">{escape(pred.title)}</text>')
        legend_x += 24 + len(pred.title) * 6.8 + 15
    # Grid and y-axis labels.
    for tick in (0, 25, 50, 75, 100):
        y = bottom - plot_h * tick / 100.0
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="{"#cbd5e1" if tick == 0 else "#e9e3d8"}" stroke-width="1"/>')
        parts.append(f'<text x="{left - 12}" y="{y + 3.5:.1f}" text-anchor="end" font-size="9.5" fill="#7c8798">{tick}%</text>')
    parts.append(f'<text x="19" y="{(top + bottom) / 2:.1f}" transform="rotate(-90 19 {(top + bottom) / 2:.1f})" text-anchor="middle" font-size="9.5" letter-spacing="0.06em" fill="#8b95a4">PROBABILITY</text>')
    # Bars.
    for c_idx, key in enumerate(candidates):
        x_center = left + slot * (c_idx + 0.5)
        group_left = x_center - group_w / 2
        for m_idx, pred in enumerate(models):
            color = MODEL_COLORS.get(pred.experiment, "#2563eb")
            val = max(0.0, min(100.0, pred.probabilities[service.key_to_index[key]] * 100.0))
            bh = plot_h * val / 100.0
            bx = group_left + m_idx * (bar_w + gap)
            by = bottom - bh
            # Grow bars from zero. Tiny non-zero values keep a visible hairline.
            draw_h = max(bh, 0.8) if val > 0 else 0.0
            if draw_h > 0:
                if draw_h >= 3:
                    parts.append(f'<path d="M{bx:.2f},{bottom:.2f} V{by + 3:.2f} Q{bx:.2f},{by:.2f} {bx + 3:.2f},{by:.2f} H{bx + bar_w - 3:.2f} Q{bx + bar_w:.2f},{by:.2f} {bx + bar_w:.2f},{by + 3:.2f} V{bottom:.2f} Z" fill="{color}"/>')
                else:
                    parts.append(f'<rect x="{bx:.2f}" y="{bottom - draw_h:.2f}" width="{bar_w:.2f}" height="{draw_h:.2f}" fill="{color}"/>')
            label_y = max(top - 6, by - 6)
            parts.append(f'<text x="{bx + bar_w / 2:.1f}" y="{label_y:.1f}" text-anchor="middle" font-size="9" font-weight="700" fill="#43516a">{val:.1f}%</text>')
        symbol = service.classes[service.key_to_index[key]]
        parts.append(f'<text x="{x_center:.1f}" y="{bottom + 25}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#17243d">{escape(symbol.glyph)} · {escape(symbol.en)}</text>')
    parts.append("</g></svg>")
    return "".join(parts)


def comparison_chart_bytes(service: ModelService, bundle: PredictionBundle) -> bytes:
    return comparison_chart_svg(service, bundle).encode("utf-8")


def render_analysis_html(
    bundle: PredictionBundle,
    chart_png: bytes,
    prep: PreprocessResult,
) -> str:
    """Model cards + embedded comparison chart + preprocessing evidence."""
    b64 = base64.b64encode(chart_png).decode("ascii")
    cards_block = render_compare_cards(bundle)
    # render_compare_cards returns outer <div class="ms-compare"> ... </div>; append siblings.
    source = "transparent" if prep.source_polarity == "transparent" else "检测为深色背景亮笔画" if prep.source_polarity == "dark_background" else "检测为浅色背景深笔画"
    b64prep = base64.b64encode(_prep_png(prep)).decode("ascii")
    bw, bh = prep.bbox_wh
    return f"""
    {cards_block}
    <div class="ms-chart-wrap">
      <div class="ms-chart-head"><span>概率对比图 · PROBABILITY VIEW</span><small>纵轴为该类别的 Softmax 概率</small></div>
      <img class="ms-chart-img" alt="主模型 Top-3 候选在各模型中的概率分组柱状对比图" src="data:image/svg+xml;base64,{b64}" style="display:block;width:100%;height:auto;">
    </div>
    <div class="ms-evidence">
      <img class="ms-evidence-img" alt="模型实际看到的 28×28 输入预览" src="data:image/png;base64,{b64prep}">
      <div class="ms-evidence-copy">
        <b>模型实际看到的是这张图</b>
        <p>提取墨迹 → 裁去空白 → 等比缩放 → 居中放入 28×28 画布。所有在线模型共享同一份输入。</p>
        <div class="ms-evidence-tags"><span>28 × 28 × 1</span><span>原始笔迹框 {bw} × {bh}px</span><span>{escape(source)}</span><span>灰度 ink map</span></div>
      </div>
    </div>
    """


def _prep_png(prep: PreprocessResult) -> bytes:
    """Nearest-neighbour ×10 preview of the canonical ink map, as PNG bytes."""
    from PIL import Image

    img = Image.fromarray(prep.preview, mode="L").resize((196, 196), Image.Resampling.NEAREST)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_empty_analysis() -> str:
    return render_empty_compare()


def html_page_title(profile_label: str) -> str:
    """Small helper for tests/branding."""
    return f"数迹 MathScribe · {escape(profile_label)}"
