"""Gradio Blocks front end for MathScribe."""

from __future__ import annotations

import json
import os
from html import escape
from pathlib import Path
from typing import Any

from PIL import Image

from .expression import decode
from .inference import MODEL_SPECS as EXPERIMENTS, ModelService
from .pad import pad_image
from .preprocessing import BlankImageError, UnsupportedImageError
from .rendering import (
    comparison_chart_bytes,
    render_analysis_html,
    render_empty_analysis,
    render_empty_result,
    render_error,
    render_result_html,
)
from .taxonomy import get_classes, default_ui_profile, model_directory

ASSETS = Path(__file__).resolve().parent / "assets"
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _short(n: int | None) -> str:
    if n is None:
        return "—"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    return f"{n / 1_000:.0f}K"


def _header_html(service: ModelService) -> str:
    n_classes = len(service.classes)
    profile_label = {"public15": "公开数据 15 类", "core16": "核心 16 类", "full25": "完整 25 类", "hand23": "手写原始数据 23 类", "math90": "数学扩展 90 类", "math165": "数学扩展 165 类", "math170": "数学扩展 170 类"}.get(service.profile, service.profile)
    leds = []
    for exp, spec in service.specs.items():
        online = exp in service.loaded
        info = service.info(exp)
        param_text = f"{_short(info['parameters'])} params" if info else "checkpoint missing"
        state = f"ONLINE · {param_text}" if online else "OFFLINE"
        leds.append(
            f'<div class="ms-led"><span><i class="{"" if online else "off"}"></i>{spec["title"]}</span>'
            f'<small>{state}</small></div>'
        )
    return f"""
    <section class="ms-hero">
      <div class="ms-hero-copy">
        <div class="ms-brand-row">
          <div class="ms-brandmark">∑</div>
          <div class="ms-brand-word">数迹 <small>MathScribe</small></div>
          <div class="ms-brand-pill">人工智能导论 · 自主选题</div>
        </div>
        <h1>把数学写下来，<br><em>让模型读懂它。</em></h1>
        <p>在画板上手写一行数学表达式，校对上下标并复制 LaTeX。也可以切换到单符号页，对比各模型的识别结果。</p>
      </div>
      <aside class="ms-hero-side">
        <div class="ms-side-label">LIVE INFERENCE · 本机实时推理</div>
        <div class="ms-hero-stats">
          <div class="ms-stat"><b>{n_classes}</b><span>{profile_label}</span></div>
          <div class="ms-stat"><b>{len(service.available)}<small style="font-size:13px;color:#8da9da;font-weight:500;"> / {len(service.specs)}</small></b><span>模型在线</span></div>
          <div class="ms-stat"><b>28<small style="font-size:12px;color:#8da9da;font-weight:500;">²</small></b><span>统一输入像素</span></div>
        </div>
        <div class="ms-model-leds">{''.join(leds)}</div>
      </aside>
    </section>
    """


def _footer_html(service: ModelService) -> str:
    return """
    <div class="ms-footer">
      <div><b>项目边界</b><span class="ms-footer-dot"></span>表达式支持单行手写和一层上下标。暂不支持复杂分式、多行排版和公式求解。</div>
      <div class="ms-offline"><i></i>纯本地 CPU 推理 <span class="ms-footer-dot"></span> 图片不会上传到云端</div>
    </div>
    """


def _input_header() -> str:
    return """
    <div class="ms-panel-head">
      <div class="ms-section-title"><span class="ms-section-no">01</span>写下你的符号</div>
      <span class="ms-section-sub">INPUT · 画板或上传</span>
    </div>
    """


def _output_header() -> str:
    return """
    <div class="ms-panel-head">
      <div class="ms-section-title"><span class="ms-section-no">02</span>模型判读台</div>
      <span class="ms-section-sub">OUTPUT · Top-3 + 横向对照</span>
    </div>
    """


def _expression_panel(service: ModelService):
    import gradio as gr

    def read_formula(payload):
        try:
            return decode(service, payload)
        except ValueError as exc:
            return {"error": str(exc)}

    if not service.available:
        gr.Markdown("未加载模型，请检查权重目录。")
        return
    choices = [(name, EXPERIMENTS[name]["title"]) for name in service.available]
    if {"cnn", "cnn_aug"}.issubset(service.available):
        choices.insert(0, ("ensemble", "双 CNN 平均"))
    if "ink" in service.available:
        choices.insert(0, ("ink_final", "InkCNN · 整式优化"))
    config = {"models": choices, "symbols": [vars(s) for s in service.classes]}
    js = (ASSETS / "expression.js").read_text(encoding="utf-8")
    gr.HTML(
        html_template=(ASSETS / "expression.html").read_text(encoding="utf-8"),
        js_on_load=js.replace("__MATH_CONFIG__", json.dumps(config, ensure_ascii=False)),
        server_functions=[read_formula], apply_default_css=False, elem_id="expression-workspace",
    )


def create_app(
    models_dir: Path | str | None = None,
    cases_dir: Path | str | None = None,
    profile: str | None = None,
    save_cases_default: bool = True,
):
    """Build and return the Gradio Blocks app. Importing this module starts no server."""
    import gradio as gr

    default_profile = default_ui_profile(PROJECT_ROOT)
    profile = profile or os.environ.get("MATHSCRIBE_PROFILE", default_profile)
    models_dir = Path(models_dir or os.environ.get("MATHSCRIBE_MODELS_DIR", model_directory(PROJECT_ROOT, profile)))
    cases_dir = Path(cases_dir or os.environ.get("MATHSCRIBE_CASES_DIR", PROJECT_ROOT / "artifacts" / "test_runs"))
    get_classes(profile)  # fail fast on an invalid profile
    service = ModelService(models_dir=models_dir, profile=profile,
                           include_ink=Path(models_dir).resolve()==(PROJECT_ROOT/"models_math170").resolve())
    css = (ASSETS / "style.css").read_text(encoding="utf-8")

    css += "\n" + (ASSETS / "expression.css").read_text(encoding="utf-8")
    theme = gr.themes.Base(
        primary_hue=gr.themes.colors.blue,
        neutral_hue=gr.themes.colors.slate,
        font=[gr.themes.Font("Segoe UI"), gr.themes.Font("Microsoft YaHei"), "sans-serif"],
        font_mono=[gr.themes.Font("Consolas"), gr.themes.Font("Cascadia Mono"), "monospace"],
    ).set(
        body_background_fill="#f2ede3",
        block_background_fill="#fffdf8",
        block_border_width="0px",
        block_shadow="none",
        button_primary_background_fill="#2457d6",
        button_primary_text_color="#ffffff",
    )

    def recognize(image: Any, primary: str | None, save_local: bool):
        if image is None:
            return (
                render_error("还没有输入", "请先在画板上写一个符号，或在上传页选择图片。", "支持 0–9、基本运算符；当前不在训练清单里的符号无法可靠识别。"),
                render_empty_analysis(),
            )
        if not service.has_models:
            details = "；".join(f"{EXPERIMENTS[e]['title']}：{r}" for e, r in service.unavailable.items())
            return (
                render_error("模型尚未就绪", details, "请让模型同学提供训练好的权重，或按 README 的快速开始训练三个基线。"),
                render_empty_analysis(),
            )
        if isinstance(image, dict):  # 兼容个别 Gradio 版本返回的 {background,layers,composite}
            image = image.get("composite") or image.get("background")
        if image is None or not isinstance(image, Image.Image):
            return (
                render_error("图片读取失败", "输入不是可解码的图像，请重新绘制或换一张 PNG/JPG。"),
                render_empty_analysis(),
            )
        try:
            prep, bundle = service.predict(image, primary=primary or service.available[0])
        except BlankImageError as exc:
            return (
                render_error("没有读到笔画", str(exc), "请在画板上写大一点、笔画连贯一些；上传图片尽量用浅底深字并裁到单个符号。"),
                render_empty_analysis(),
            )
        except UnsupportedImageError as exc:
            return render_error("图片格式不支持", str(exc)), render_empty_analysis()
        except ValueError as exc:
            return render_error("模型选择无效", str(exc)), render_empty_analysis()
        except Exception as exc:  # keep app alive; surface a concise diagnostic
            return (
                render_error("识别过程出错", f"{type(exc).__name__}: {exc}", "请查看启动终端里的错误信息；若刚替换过权重，检查类别顺序与输入尺寸。"),
                render_empty_analysis(),
            )
        try:
            chart_png = comparison_chart_bytes(service, bundle)
        except Exception as exc:
            return (
                render_error("图表绘制失败", f"预测已完成，但对比图生成失败：{type(exc).__name__}: {exc}"),
                render_empty_analysis(),
            )
        note = ""
        if save_local:
            try:
                saved = service.save_case(cases_dir, image, prep, bundle, chart_png=chart_png)
                note = f"测试卡已保存到本机：artifacts/test_runs/{saved.name}/（原图、模型输入图、预测 JSON、对比图 SVG）"
            except Exception as exc:
                note = f"预测成功，但测试卡保存失败：{type(exc).__name__}: {exc}"
        return render_result_html(bundle, note=note), render_analysis_html(bundle, chart_png, prep)

    model_choices = [(f"{EXPERIMENTS[e]['title']}　·　{EXPERIMENTS[e]['tagline']}", e) for e in service.available]
    default_model = next((n for n in ("ink","cnn",*service.available) if n in service.available), None)

    # Gradio 6 takes css/theme at launch time; app.py forwards these attributes.
    demo = gr.Blocks(title="数迹 MathScribe · 手写数学表达式识别")
    demo._mathscribe_css = css
    demo._mathscribe_theme = theme

    with demo:
        gr.HTML(_header_html(service))
        if profile in ("math90","math165","math170"):
            with gr.Accordion(f"可识别的 {len(service.classes)} 类手写符号与函数", open=False):
                gr.HTML('<p style="font: 24px/1.9 Cambria Math, serif; word-spacing: 8px">' +
                        " ".join(escape(s.glyph) for s in service.classes) + "</p>")
        with gr.Tabs(selected="expression" if profile in ("math90","math165","math170") else "symbol"):
            with gr.Tab("表达式识别", id="expression", render_children=True):
                _expression_panel(service)
            with gr.Tab("单符号识别", id="symbol", render_children=True):
                with gr.Row(elem_classes="ms-workspace"):
                    with gr.Column(scale=5, min_width=360, elem_classes="ms-panel ms-input-panel"):
                        gr.HTML(_input_header())
                        with gr.Tabs(elem_classes="ms-input-tabs"):
                            with gr.Tab("✍  手写画板"):
                                gr.HTML(
                                    html_template=(ASSETS/"pad.html").read_text(encoding="utf8"),
                                    js_on_load=(ASSETS/"pad.js").read_text(encoding="utf8"),
                                    apply_default_css=False,
                                    elem_id="ms-sketch",
                                )
                                sketch = gr.Textbox(visible=False, value="[]")
                                gr.HTML('<div class="ms-board-tip"><span><b>建议：</b>一个画面只写一个符号，写清楚、写大一些。</span><span>数学符号里的 <b>−</b> 请写成横线</span></div>')
                                draw_btn = gr.Button("识别画板符号  →", elem_classes="ms-action-btn", variant="primary", interactive=service.has_models)
                            with gr.Tab("⇪  上传图片"):
                                upload = gr.Image(
                                    type="pil",
                                    sources=["upload", "clipboard"],
                                    label="上传单符号图片",
                                    show_label=False,
                                    elem_id="ms-upload",
                                    height=340,
                                )
                                gr.HTML('<div class="ms-board-tip"><span><b>建议：</b>浅底深字或深底亮字均可自动判断，尽量只含一个符号。</span><span>PNG / JPG / 透明底</span></div>')
                                upload_btn = gr.Button("识别上传图片  →", elem_classes="ms-action-btn", variant="primary", interactive=service.has_models)
                        model_picker = gr.Radio(
                            choices=model_choices,
                            value=default_model,
                            label="选择主模型（决定右侧大号结果与 Top-3；所有在线模型一起推理）",
                            elem_classes="ms-picker",
                            interactive=bool(model_choices),
                        )
                        save_check = gr.Checkbox(
                            value=save_cases_default,
                            label="保存本地测试卡：每次识别另存原图、28×28 输入、JSON 和对比图，方便整理找茬记录",
                            elem_classes="ms-save",
                        )
                        clear_btn = gr.Button("清空输入和识别结果", elem_classes="ms-clear-btn", variant="secondary")

                    with gr.Column(scale=7, min_width=430, elem_classes="ms-panel ms-output-panel"):
                        gr.HTML(_output_header())
                        with gr.Column(elem_classes="ms-result-zone"):
                            result_html = gr.HTML(render_empty_result(), elem_id="ms-result-html")
                        with gr.Column(elem_classes="ms-analysis-zone"):
                            analysis_html = gr.HTML(render_empty_analysis(), elem_id="ms-analysis-html")
        gr.HTML(_footer_html(service))

        common_outputs = [result_html, analysis_html]
        def recognize_drawing(points, primary, save_local):
            try:
                return recognize(pad_image(points), primary, save_local)
            except ValueError as exc:
                return render_error("画板输入无效", str(exc)), render_empty_analysis()

        draw_btn.click(
            recognize_drawing, inputs=[sketch, model_picker, save_check], outputs=common_outputs,
            js="""(_, model, save) => [
                document.querySelector('#ms-sketch canvas')?.exportStrokes?.() || '[]', model, save
            ]""",
            api_name="recognize_drawing",
        )
        upload_btn.click(recognize, inputs=[upload, model_picker, save_check], outputs=common_outputs, api_name="recognize_upload")

        def clear_results():
            return None, render_empty_result(), render_empty_analysis()

        clear_btn.click(clear_results, inputs=None, outputs=[upload, result_html, analysis_html],
                        js="() => { document.querySelector('#ms-sketch canvas')?.resetPad?.(); return []; }",
                        api_name=False)

    # Store service for tests / programmatic access.
    demo._mathscribe_service = service  # type: ignore[attr-defined]
    demo._mathscribe_cases_dir = cases_dir  # type: ignore[attr-defined]
    return demo
