
from __future__ import annotations

import sys
import io
import csv
import json
import base64
from pathlib import Path

import streamlit as st
import pandas as pd


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="ConcreteAI | AI Infrastructure Intelligence",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# =========================================================
# PROJECT PATHS AND BACKEND IMPORTS
# =========================================================

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.core.config import get_settings
from app.services.model_registry import ModelRegistry
from app.services.inference_service import InferenceService

from app.services.gradcam_service import (
    compute_gradcam,
    GradCAMError,
)

from app.services.history_service import (
    init_db,
    create_analysis,
    attach_gradcam,
    list_analyses,
    get_analysis,
    delete_analysis,
)

from app.services.storage_service import (
    ensure_storage_dirs,
    safe_filename,
    save_bytes,
    relative_to_storage,
    resolve_storage_path,
)

from app.services.report_service import build_analysis_report_pdf

from app.utils.image_utils import read_and_preprocess_image_with_original


# =========================================================
# HTML RENDERING HELPER
# =========================================================

def render_html(content: str):
    """Render authored HTML using Streamlit's native HTML renderer."""
    st.html(content)


# =========================================================
# PREMIUM DARK THEME
# =========================================================

render_html(
    """
    <style>

    :root {
        --bg: #080D19;
        --surface: #101B2D;
        --surface2: #142238;
        --border: #263B55;
        --blue: #2563EB;
        --cyan: #38BDF8;
        --text: #F8FAFC;
        --muted: #94A3B8;
        --green: #22C55E;
        --red: #F87171;
    }

    html, body, [data-testid="stAppViewContainer"] {
        background: #080D19 !important;
        color: #F8FAFC !important;
    }

    [data-testid="stHeader"] {
        background: rgba(8,13,25,0.85) !important;
    }

    [data-testid="stAppViewContainer"] > .main {
        background:
            radial-gradient(
                ellipse at 10% 0%,
                rgba(37,99,235,0.14),
                transparent 35%
            ),
            radial-gradient(
                ellipse at 90% 20%,
                rgba(56,189,248,0.08),
                transparent 35%
            ),
            #080D19 !important;
    }

    .block-container {
        max-width: 1500px;
        padding-top: 2rem;
        padding-bottom: 4rem;
    }

    h1, h2, h3, h4, p, label {
        color: #F8FAFC;
    }

    [data-testid="stCaptionContainer"] {
        color: #94A3B8 !important;
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(
            180deg,
            #0D1728,
            #080D19
        ) !important;
        border-right: 1px solid #263B55;
    }

    [data-testid="stSidebar"] p {
        color: #CBD5E1;
    }

    /* HERO */

    .hero {
        position: relative;
        overflow: hidden;
        padding: 42px;
        border-radius: 24px;
        border: 1px solid rgba(56,189,248,0.28);
        background:
            radial-gradient(
                circle at 85% 20%,
                rgba(37,99,235,0.36),
                transparent 35%
            ),
            linear-gradient(
                125deg,
                #101D32,
                #0D1729 55%,
                #101E35
            );
        box-shadow:
            0 15px 50px rgba(0,0,0,0.3),
            inset 0 1px 0 rgba(255,255,255,0.04);
        margin-bottom: 25px;
        animation: heroEntrance 0.8s ease-out;
    }

    .hero::before {
        content: "";
        position: absolute;
        width: 280px;
        height: 280px;
        border-radius: 50%;
        border: 1px solid rgba(56,189,248,0.13);
        right: -70px;
        top: -120px;
        box-shadow:
            0 0 0 30px rgba(56,189,248,0.025),
            0 0 0 60px rgba(56,189,248,0.02);
        pointer-events: none;
    }

    .hero-eyebrow {
        color: #7DD3FC;
        font-size: 0.78rem;
        font-weight: 800;
        letter-spacing: 3px;
        margin-bottom: 14px;
    }

    .hero-title {
        color: #F8FAFC;
        font-size: clamp(2.3rem,5vw,4rem);
        font-weight: 900;
        letter-spacing: -2px;
        line-height: 1.1;
        margin: 0;
    }

    .hero-title span {
        background: linear-gradient(
            90deg,
            #38BDF8,
            #60A5FA,
            #818CF8
        );
        -webkit-background-clip: text;
        background-clip: text;
        color: transparent;
    }

    .hero-description {
        max-width: 750px;
        color: #A9B9CC;
        font-size: 1.02rem;
        line-height: 1.8;
        margin-top: 18px;
    }

    .hero-pills {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        margin-top: 25px;
    }

    .hero-pill {
        padding: 8px 13px;
        border-radius: 30px;
        border: 1px solid rgba(56,189,248,0.25);
        background: rgba(56,189,248,0.08);
        color: #BAE6FD;
        font-size: 0.73rem;
        font-weight: 700;
    }

    /* SECTION HEADINGS */

    .section-title {
        color: #F8FAFC;
        font-size: 1.6rem;
        font-weight: 850;
        letter-spacing: -0.5px;
        margin: 20px 0 5px 0;
    }

    .section-description {
        color: #94A3B8;
        font-size: 0.9rem;
        margin-bottom: 20px;
    }

    /* METRIC CARDS */

    [data-testid="stMetric"] {
        background: linear-gradient(
            145deg,
            #142238,
            #101B2D
        ) !important;
        border: 1px solid #263E59;
        border-radius: 16px;
        padding: 19px 20px;
        box-shadow: 0 7px 20px rgba(0,0,0,0.15);
        transition: all 0.28s ease;
    }

    [data-testid="stMetric"]:hover {
        transform: translateY(-6px);
        border-color: #38BDF8;
        box-shadow:
            0 12px 28px rgba(0,0,0,0.3),
            0 0 18px rgba(56,189,248,0.13);
    }

    [data-testid="stMetricLabel"] {
        color: #94A3B8 !important;
        font-weight: 600;
    }

    [data-testid="stMetricValue"] {
        color: #F8FAFC !important;
        font-weight: 850;
    }

    /* BUTTONS */

    .stButton > button,
    .stDownloadButton > button {
        border-radius: 11px !important;
        min-height: 43px;
        font-weight: 750 !important;
        border: 1px solid rgba(56,189,248,0.3) !important;
        background: linear-gradient(
            110deg,
            #1D4ED8,
            #087FB5
        ) !important;
        color: #FFFFFF !important;
        transition: all 0.25s ease !important;
        box-shadow: 0 4px 15px rgba(37,99,235,0.15);
    }

    .stButton > button:hover,
    .stDownloadButton > button:hover {
        transform: translateY(-3px) scale(1.01);
        border-color: #7DD3FC !important;
        box-shadow:
            0 8px 24px rgba(37,99,235,0.3),
            0 0 16px rgba(56,189,248,0.2);
    }

    .stButton > button:active,
    .stDownloadButton > button:active {
        transform: scale(0.98);
    }

    /* INPUTS */

    [data-testid="stFileUploader"] {
        background: #101B2D;
        border: 1px dashed #28749A;
        border-radius: 16px;
        padding: 14px;
        transition: all 0.3s ease;
    }

    [data-testid="stFileUploader"]:hover {
        border-color: #38BDF8;
        background: #13243A;
        box-shadow: 0 0 22px rgba(56,189,248,0.09);
    }

    [data-testid="stFileUploaderDropzone"] {
        background: transparent !important;
        border: none !important;
    }

    [data-testid="stSelectbox"] > div > div {
        background: #142238 !important;
        border-color: #344B67 !important;
        border-radius: 10px !important;
    }

    [data-baseweb="select"] * {
        color: #F1F5F9 !important;
    }

    /* TABS */

    [data-testid="stTabs"] [role="tablist"] {
        background: #101B2D;
        padding: 7px;
        border: 1px solid #263B55;
        border-radius: 14px;
        gap: 7px;
    }

    [data-testid="stTabs"] button[role="tab"] {
        border-radius: 9px;
        color: #94A3B8;
        font-weight: 700;
        transition: all 0.25s ease;
    }

    [data-testid="stTabs"] button[role="tab"]:hover {
        background: #1A2C45;
        color: #7DD3FC;
    }

    [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
        background: linear-gradient(
            110deg,
            #1D4ED8,
            #087FB5
        );
        color: white !important;
    }

    [data-testid="stTabs"] button[role="tab"][aria-selected="true"] p {
        color: white !important;
    }

    /* DATAFRAMES */

    [data-testid="stDataFrame"],
    [data-testid="stTable"] {
        border: 1px solid #263B55;
        border-radius: 12px;
        overflow: hidden;
    }

    /* CHARTS */

    [data-testid="stVegaLiteChart"],
    [data-testid="stArrowVegaLiteChart"] {
        background: #101B2D;
        border: 1px solid #263B55;
        border-radius: 15px;
        padding: 12px;
    }

    /* ALERTS */

    [data-testid="stAlert"] {
        border-radius: 12px;
        border: 1px solid #344B67;
    }

    /* EXPANDERS */

    [data-testid="stExpander"] {
        background: #101B2D;
        border: 1px solid #263B55;
        border-radius: 12px;
    }

    /* IMAGES */

    [data-testid="stImage"] img {
        border-radius: 12px;
        transition: all 0.35s ease;
    }

    [data-testid="stImage"] img:hover {
        transform: scale(1.015);
        box-shadow: 0 10px 30px rgba(0,0,0,0.35);
    }

    /* STATUS */

    .status-online {
        display: inline-flex;
        align-items: center;
        gap: 9px;
        padding: 9px 14px;
        border: 1px solid rgba(34,197,94,0.3);
        border-radius: 30px;
        background: rgba(34,197,94,0.08);
        color: #86EFAC;
        font-size: 0.78rem;
        font-weight: 800;
        letter-spacing: 1px;
    }

    .status-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #22C55E;
        box-shadow: 0 0 12px #22C55E;
        animation: pulse 1.8s infinite;
    }

    /* CUSTOM RESULT CARDS */

    .result-card {
        padding: 22px;
        border-radius: 17px;
        background: linear-gradient(
            145deg,
            #142238,
            #0E192A
        );
        border: 1px solid #2A405B;
        transition: all 0.3s ease;
        margin-bottom: 12px;
    }

    .result-card:hover {
        transform: translateY(-5px);
        border-color: #38BDF8;
        box-shadow: 0 10px 30px rgba(37,99,235,0.15);
    }

    .result-label {
        font-size: 0.76rem;
        color: #94A3B8;
        letter-spacing: 1.5px;
        font-weight: 800;
    }

    .result-value {
        font-size: 1.8rem;
        font-weight: 900;
        color: #F8FAFC;
        margin-top: 8px;
    }

    .result-positive {
        color: #FCA5A5;
    }

    .result-negative {
        color: #86EFAC;
    }

    /* ANIMATIONS */

    @keyframes heroEntrance {
        from {
            opacity: 0;
            transform: translateY(16px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }

    @keyframes pulse {
        0%, 100% {
            opacity: 1;
            box-shadow: 0 0 10px #22C55E;
        }
        50% {
            opacity: 0.45;
            box-shadow: 0 0 3px #22C55E;
        }
    }

    /* SCROLLBAR */

    ::-webkit-scrollbar {
        width: 8px;
        height: 8px;
    }

    ::-webkit-scrollbar-track {
        background: #080D19;
    }

    ::-webkit-scrollbar-thumb {
        background: #263F5B;
        border-radius: 10px;
    }

    ::-webkit-scrollbar-thumb:hover {
        background: #38BDF8;
    }

    /* MOBILE */

    @media (max-width: 768px) {
        .hero {
            padding: 25px 20px;
        }

        .hero-title {
            letter-spacing: -1px;
        }

        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        *,
        *::before,
        *::after {
            animation-duration: 0.01ms !important;
            transition-duration: 0.01ms !important;
        }
    }

    </style>
    """
)


# =========================================================
# HERO HEADER
# =========================================================

hero_html = """
<div class="hero">
    <div class="hero-eyebrow">
        INTELLIGENT INFRASTRUCTURE ANALYSIS
    </div>

    <h1 class="hero-title">
        Concrete<span>AI</span>
    </h1>

    <h2 style="
        color:#E2E8F0;
        font-size:1.4rem;
        font-weight:650;
        margin-top:10px;
    ">
        See beyond the surface.
        <span style="color:#38BDF8;">
            Detect with intelligence.
        </span>
    </h2>

    <p class="hero-description">
        An AI-powered concrete crack classification platform
        combining deep learning, computer vision and explainable AI.
        Upload a concrete image, analyze it with trained neural
        networks and explore intelligent inspection insights.
    </p>

    <div class="hero-pills">
        <span class="hero-pill">✦ CUSTOM CNN</span>
        <span class="hero-pill">✦ MOBILENETV2</span>
        <span class="hero-pill">✦ GRAD-CAM</span>
        <span class="hero-pill">✦ AI-POWERED ANALYSIS</span>
    </div>
</div>
"""

render_html(hero_html)


# =========================================================
# PROJECT STATISTICS
# =========================================================

s1, s2, s3, s4 = st.columns(4)

with s1:
    st.metric("Dataset Images", "40,000")

with s2:
    st.metric("AI Models", "02")

with s3:
    st.metric("Custom CNN Accuracy", "99.82%")

with s4:
    st.metric("MobileNetV2 Accuracy", "99.83%")


# =========================================================
# LOAD MODELS AND INITIALIZE STORAGE
# =========================================================

@st.cache_resource(show_spinner="Loading ConcreteAI models...")
def load_models():

    settings = get_settings()

    ensure_storage_dirs(settings)
    init_db(settings)

    registry = ModelRegistry(settings)
    registry.load_all()

    inference = InferenceService(registry, settings)

    return settings, registry, inference


try:

    with st.spinner("Preparing AI infrastructure..."):
        settings, registry, inference = load_models()

except Exception as exc:

    st.error("The AI models could not be initialized.")
    st.exception(exc)
    st.stop()


MODEL_NAMES = {
    "custom_cnn": "Custom CNN",
    "mobilenetv2": "MobileNetV2",
}

statuses = registry.status_summary()

available_models = [
    model_id
    for model_id in MODEL_NAMES
    if statuses.get(model_id) == "loaded"
]

if not available_models:
    st.error("Neither AI model is available.")
    st.stop()


# =========================================================
# SYSTEM STATUS
# =========================================================

render_html(
    """
    <div style="
        display:flex;
        justify-content:space-between;
        align-items:center;
        flex-wrap:wrap;
        gap:12px;
        margin:24px 0 12px 0;
    ">
        <div>
            <div style="
                color:#F8FAFC;
                font-size:1.05rem;
                font-weight:800;
            ">
                SYSTEM STATUS
            </div>
            <div style="
                color:#94A3B8;
                font-size:0.82rem;
            ">
                AI infrastructure and model availability
            </div>
        </div>

        <div class="status-online">
            <span class="status-dot"></span>
            CONCRETEAI ONLINE
        </div>
    </div>
    """
)

status_cols = st.columns(2)

for col, model_id in zip(status_cols, MODEL_NAMES):

    with col:

        if statuses.get(model_id) == "loaded":
            st.success(f"{MODEL_NAMES[model_id]} — Ready")

        else:
            st.error(f"{MODEL_NAMES[model_id]} — Unavailable")

            entry = registry.models.get(model_id)

            if entry and entry.load_error:
                st.caption(entry.load_error)


st.info(
    "ConcreteAI performs image-level crack classification. "
    "Grad-CAM provides visual explanations, not exact crack segmentation "
    "or structural safety certification."
)


# =========================================================
# LOAD EVALUATION METRICS
# =========================================================

def load_metrics():

    metadata_path = ROOT / "metadata.json"
    csv_path = ROOT / "model_comparison.csv"

    if metadata_path.exists():

        try:
            with metadata_path.open("r", encoding="utf-8") as file:
                metadata = json.load(file)

            rows = metadata.get("test_metrics", [])

            if rows:
                return pd.DataFrame(rows)

        except Exception:
            pass

    if csv_path.exists():

        try:
            return pd.read_csv(csv_path)

        except Exception:
            pass

    return pd.DataFrame()


metrics_df = load_metrics()


# Normalize common metric column names without changing source files.
if not metrics_df.empty:

    column_aliases = {
        "model": "Model",
        "accuracy": "Accuracy",
        "precision": "Precision",
        "recall": "Recall",
        "f1": "F1-score",
        "f1_score": "F1-score",
        "f1-score": "F1-score",
        "roc_auc": "ROC-AUC",
        "roc-auc": "ROC-AUC",
    }

    rename_columns = {}

    for column in metrics_df.columns:
        normalized = str(column).strip().lower().replace(" ", "_")

        if normalized in column_aliases:
            rename_columns[column] = column_aliases[normalized]

    metrics_df = metrics_df.rename(columns=rename_columns)


# =========================================================
# NAVIGATION
# =========================================================

tab_analysis, tab_performance, tab_history, tab_about = st.tabs(
    [
        "🔍  Image Analysis",
        "📊  Performance",
        "📁  History",
        "ℹ️  About",
    ]
)


# =========================================================
# TAB 1 — IMAGE ANALYSIS
# =========================================================

with tab_analysis:

    render_html(
        '<div class="section-title">AI Image Analysis</div>'
    )

    render_html(
        '<div class="section-description">'
        'Upload a concrete surface image and let our AI models inspect it.'
        '</div>'
    )

    model_options = {
        "Custom CNN": "custom_cnn",
        "MobileNetV2": "mobilenetv2",
    }

    if len(available_models) == 2:
        model_options["Compare Both Models"] = "both"

    selected_label = st.selectbox(
        "Choose AI prediction model",
        list(model_options.keys()),
    )

    selected_model = model_options[selected_label]

    uploaded_file = st.file_uploader(
        "Upload concrete surface image",
        type=["jpg", "jpeg", "png"],
        help="Upload a clear concrete photograph.",
    )

    if uploaded_file is not None:

        image_bytes = uploaded_file.getvalue()

        st.markdown("### Uploaded Surface")

        st.image(
            image_bytes,
            caption=uploaded_file.name,
            width="stretch",
        )

        if st.button(
            "🚀  START AI ANALYSIS",
            type="primary",
            width="stretch",
        ):

            try:

                with st.spinner("AI models are examining your image..."):

                    image_batch, original_size, original_rgb = (
                        read_and_preprocess_image_with_original(
                            file_bytes=image_bytes,
                            filename=uploaded_file.name,
                            content_type=uploaded_file.type or "image/jpeg",
                            target_size=(
                                settings.input_height,
                                settings.input_width,
                            ),
                        )
                    )

                    results = inference.predict_selected(
                        selection=selected_model,
                        image_batch=image_batch,
                    )

                    if not results:
                        raise RuntimeError(
                            "The prediction service returned no results."
                        )

                    stored_filename = safe_filename(uploaded_file.name)

                    stored_image = save_bytes(
                        directory=settings.uploads_dir,
                        filename=stored_filename,
                        data=image_bytes,
                    )

                    stored_image_relative = relative_to_storage(
                        stored_image,
                        settings,
                    )

                    image_width, image_height = original_size

                    record = create_analysis(
                        settings,
                        filename=uploaded_file.name,
                        stored_image_path=stored_image_relative,
                        image_width=image_width,
                        image_height=image_height,
                        selected_model=selected_model,
                        results=results,
                    )

                st.session_state["ca_results"] = results
                st.session_state["ca_image"] = original_rgb
                st.session_state["ca_batch"] = image_batch
                st.session_state["ca_image_bytes"] = image_bytes
                st.session_state["ca_filename"] = uploaded_file.name
                st.session_state["ca_analysis_id"] = record["id"]
                st.session_state["ca_selected_model"] = selected_model
                st.session_state["ca_gradcam"] = {}

                st.success("Analysis completed successfully!")

            except Exception as exc:

                st.error("Image analysis failed.")
                st.exception(exc)


    # -----------------------------------------------------
    # PREDICTION RESULTS
    # -----------------------------------------------------

    if st.session_state.get("ca_results"):

        results = st.session_state["ca_results"]

        st.divider()

        render_html(
            '<div class="section-title">Prediction Results</div>'
        )

        st.caption(
            f"Analysis ID: {st.session_state['ca_analysis_id']}"
        )

        result_columns = st.columns(len(results))

        for col, result in zip(result_columns, results):

            with col:

                st.markdown(f"### {result['model_name']}")

                if result["predicted_class"] == "Crack":

                    render_html(
                        """
                        <div class="result-card">
                            <div class="result-label">
                                CLASSIFICATION RESULT
                            </div>
                            <div class="result-value result-positive">
                                ⚠ CRACK DETECTED
                            </div>
                        </div>
                        """
                    )

                else:

                    render_html(
                        """
                        <div class="result-card">
                            <div class="result-label">
                                CLASSIFICATION RESULT
                            </div>
                            <div class="result-value result-negative">
                                ✓ NO CRACK
                            </div>
                        </div>
                        """
                    )

                st.metric(
                    "Crack Probability",
                    f"{result['p_crack'] * 100:.2f}%",
                )

                st.metric(
                    "No Crack Probability",
                    f"{result['p_no_crack'] * 100:.2f}%",
                )

                st.metric(
                    "Prediction Confidence",
                    f"{result['confidence'] * 100:.2f}%",
                )

                st.metric(
                    "Inference Time",
                    f"{result['inference_time_ms']:.2f} ms",
                )


        # -------------------------------------------------
        # PROBABILITY CHART
        # -------------------------------------------------

        st.divider()

        st.markdown("### Model Prediction Comparison")

        probability_df = pd.DataFrame(
            [
                {
                    "Model": result["model_name"],
                    "Crack": result["p_crack"] * 100,
                    "No Crack": result["p_no_crack"] * 100,
                }
                for result in results
            ]
        ).set_index("Model")

        st.bar_chart(probability_df)

        # -------------------------------------------------
        # CSV DOWNLOAD
        # -------------------------------------------------

        csv_buffer = io.StringIO()

        csv_writer = csv.DictWriter(
            csv_buffer,
            fieldnames=[
                "model_id",
                "model_name",
                "predicted_class",
                "p_crack",
                "p_no_crack",
                "confidence",
                "inference_time_ms",
            ],
        )

        csv_writer.writeheader()
        csv_writer.writerows(results)

        st.download_button(
            "⬇️ Download Prediction Results (CSV)",
            data=csv_buffer.getvalue(),
            file_name="concreteai_prediction_results.csv",
            mime="text/csv",
            width="stretch",
        )


        # -------------------------------------------------
        # GRAD-CAM
        # -------------------------------------------------

        st.divider()

        render_html(
            '<div class="section-title">Grad-CAM Explainability</div>'
        )

        render_html(
            '<div class="section-description">'
            'Understand which image regions influenced the AI prediction.'
            '</div>'
        )

        st.warning(
            "Grad-CAM is a visual explanation, not an exact crack boundary "
            "or segmentation mask."
        )

        if st.button(
            "✨ GENERATE GRAD-CAM EXPLANATIONS",
            width="stretch",
        ):

            generated = {}

            for result in results:

                model_id = result["model_id"]
                entry = registry.get(model_id)

                try:

                    with st.spinner(
                        f"Generating explanation for {result['model_name']}..."
                    ):

                        gradcam_result = compute_gradcam(
                            entry=entry,
                            image_batch=st.session_state["ca_batch"],
                            original_rgb=st.session_state["ca_image"],
                        )

                        heatmap_bytes = base64.b64decode(
                            gradcam_result.heatmap_png_base64
                        )

                        overlay_bytes = base64.b64decode(
                            gradcam_result.overlay_png_base64
                        )

                        heat_filename = safe_filename(
                            f"{model_id}_heatmap.png",
                            default_ext=".png",
                        )

                        overlay_filename = safe_filename(
                            f"{model_id}_overlay.png",
                            default_ext=".png",
                        )

                        heat_path = save_bytes(
                            directory=settings.gradcam_dir,
                            filename=heat_filename,
                            data=heatmap_bytes,
                        )

                        overlay_path = save_bytes(
                            directory=settings.gradcam_dir,
                            filename=overlay_filename,
                            data=overlay_bytes,
                        )

                        heat_relative = relative_to_storage(
                            heat_path,
                            settings,
                        )

                        overlay_relative = relative_to_storage(
                            overlay_path,
                            settings,
                        )

                        attach_gradcam(
                            settings,
                            analysis_id=st.session_state["ca_analysis_id"],
                            model_id=gradcam_result.model_id,
                            model_name=gradcam_result.model_name,
                            target_layer=gradcam_result.target_layer,
                            predicted_class=gradcam_result.predicted_class,
                            p_crack=gradcam_result.p_crack,
                            p_no_crack=gradcam_result.p_no_crack,
                            processing_time_ms=gradcam_result.gradcam_time_ms,
                            heatmap_path=heat_relative,
                            overlay_path=overlay_relative,
                        )

                        generated[model_id] = {
                            "heatmap": heatmap_bytes,
                            "overlay": overlay_bytes,
                            "target_layer": gradcam_result.target_layer,
                            "time": gradcam_result.gradcam_time_ms,
                        }

                except Exception as exc:

                    st.warning(
                        f"Grad-CAM unavailable for "
                        f"{result['model_name']}: {exc}"
                    )

            st.session_state["ca_gradcam"] = generated

            if generated:
                st.success("Grad-CAM explanations generated successfully.")
            else:
                st.warning(
                    "No Grad-CAM explanation could be generated."
                )


        # -------------------------------------------------
        # DISPLAY GRAD-CAM RESULTS
        # -------------------------------------------------

        gradcam_data = st.session_state.get("ca_gradcam", {})

        for result in results:

            model_id = result["model_id"]

            if model_id not in gradcam_data:
                continue

            cam = gradcam_data[model_id]

            st.markdown(
                f"### {result['model_name']} Visual Explanation"
            )

            st.caption(
                f"Target layer: {cam['target_layer']} | "
                f"Processing time: {cam['time']:.2f} ms"
            )

            c1, c2, c3 = st.columns(3)

            with c1:
                st.image(
                    st.session_state["ca_image"],
                    caption="Original Image",
                    width="stretch",
                )

            with c2:
                st.image(
                    cam["heatmap"],
                    caption="Grad-CAM Heatmap",
                    width="stretch",
                )

            with c3:
                st.image(
                    cam["overlay"],
                    caption="Grad-CAM Overlay",
                    width="stretch",
                )


        # -------------------------------------------------
        # PDF REPORT
        # -------------------------------------------------

        st.divider()

        render_html(
            '<div class="section-title">Download Your Report</div>'
        )

        try:

            current_record = get_analysis(
                settings,
                st.session_state["ca_analysis_id"],
            )

            if current_record:

                pdf_bytes = build_analysis_report_pdf(
                    settings=settings,
                    record=current_record,
                )

                st.download_button(
                    "📄 DOWNLOAD COMPLETE PDF REPORT",
                    data=pdf_bytes,
                    file_name=(
                        f"ConcreteAI_Report_"
                        f"{st.session_state['ca_analysis_id'][:8]}.pdf"
                    ),
                    mime="application/pdf",
                    type="primary",
                    width="stretch",
                )

                st.caption(
                    "Includes prediction results, evaluation information "
                    "and Grad-CAM images when available."
                )

            else:
                st.warning(
                    "The analysis record could not be found for the PDF."
                )

        except Exception as exc:

            st.error("PDF report generation failed.")
            st.exception(exc)


# =========================================================
# TAB 2 — PERFORMANCE DASHBOARD
# =========================================================

with tab_performance:

    render_html(
        '<div class="section-title">Model Performance Dashboard</div>'
    )

    render_html(
        '<div class="section-description">'
        'Evaluate and compare the performance of both trained AI models.'
        '</div>'
    )

    if metrics_df.empty:

        st.warning(
            "Evaluation metrics could not be loaded. "
            "Check metadata.json or model_comparison.csv."
        )

    else:

        required_metrics = [
            "Accuracy",
            "Precision",
            "Recall",
            "F1-score",
            "ROC-AUC",
        ]

        available_metrics = [
            metric
            for metric in required_metrics
            if metric in metrics_df.columns
        ]

        if "Model" not in metrics_df.columns:

            st.warning(
                "The evaluation file does not contain a Model column. "
                "Please check its column names."
            )

        elif not available_metrics:

            st.warning(
                "No recognized evaluation metric columns were found."
            )

            st.dataframe(
                metrics_df,
                width="stretch",
                hide_index=True,
            )

        else:

            # METRIC CARDS

            for _, row in metrics_df.iterrows():

                st.markdown(f"### {row['Model']}")

                cols = st.columns(min(5, len(available_metrics)))

                for col, metric in zip(cols, available_metrics):

                    with col:

                        value = pd.to_numeric(
                            pd.Series([row[metric]]),
                            errors="coerce",
                        ).iloc[0]

                        if pd.notna(value):

                            st.metric(
                                metric,
                                f"{value * 100:.2f}%",
                            )

                        else:

                            st.metric(metric, "N/A")

            st.divider()

            # EVALUATION TABLE

            st.markdown("### Complete Evaluation Results")

            display_df = metrics_df.copy()

            for metric in available_metrics:

                numeric_values = pd.to_numeric(
                    display_df[metric],
                    errors="coerce",
                )

                display_df[metric] = numeric_values.apply(
                    lambda value: (
                        f"{value * 100:.3f}%"
                        if pd.notna(value)
                        else "N/A"
                    )
                )

            st.dataframe(
                display_df,
                width="stretch",
                hide_index=True,
            )

            # SELECTED METRIC GRAPH

            st.markdown("### Individual Metric Comparison")

            selected_metric = st.selectbox(
                "Select evaluation metric",
                available_metrics,
                key="performance_metric",
            )

            chart_df = metrics_df[
                ["Model", selected_metric]
            ].copy()

            chart_df[selected_metric] = pd.to_numeric(
                chart_df[selected_metric],
                errors="coerce",
            ) * 100

            chart_df = chart_df.dropna(
                subset=[selected_metric]
            ).set_index("Model")

            if not chart_df.empty:
                st.bar_chart(chart_df)
            else:
                st.info("No numeric values are available for this metric.")

            # ALL METRICS GRAPH

            st.markdown("### All Metrics Comparison")

            all_chart_df = metrics_df[
                ["Model"] + available_metrics
            ].copy()

            for metric in available_metrics:

                all_chart_df[metric] = pd.to_numeric(
                    all_chart_df[metric],
                    errors="coerce",
                ) * 100

            all_chart_df = all_chart_df.set_index("Model")

            st.bar_chart(all_chart_df)

            st.caption(
                "Metrics are based on the reserved project test dataset. "
                "They are not measurements of the currently uploaded image."
            )

            # CSV EXPORT

            st.download_button(
                "⬇️ Download Evaluation Metrics (CSV)",
                data=metrics_df.to_csv(index=False),
                file_name="concreteai_model_evaluation_metrics.csv",
                mime="text/csv",
            )


# =========================================================
# TAB 3 — ANALYSIS HISTORY
# =========================================================

with tab_history:

    render_html(
        '<div class="section-title">Analysis History</div>'
    )

    render_html(
        '<div class="section-description">'
        'Review previous predictions, saved images and downloadable reports.'
        '</div>'
    )

    try:

        history = list_analyses(
            settings,
            page=1,
            page_size=50,
        )

        records = history.get("items", [])

        if not records:

            st.info(
                "No analysis records are available yet. "
                "Analyze your first concrete image to get started."
            )

        else:

            st.metric(
                "Total Saved Analyses",
                history.get("total", len(records)),
            )

            history_rows = []

            for record in records:

                confidence = record.get("summary_confidence")

                history_rows.append(
                    {
                        "Analysis ID": record["id"][:10],
                        "Date (UTC)": record["created_at"],
                        "Filename": record["filename"],
                        "Model": record["selected_model"],
                        "Prediction": record["summary_predicted_class"],
                        "Confidence": (
                            f"{confidence * 100:.2f}%"
                            if confidence is not None
                            else "N/A"
                        ),
                    }
                )

            st.dataframe(
                pd.DataFrame(history_rows),
                width="stretch",
                hide_index=True,
            )

            st.divider()

            st.markdown("### Explore Previous Analysis")

            record_lookup = {
                record["id"]: record
                for record in records
            }

            selected_history_id = st.selectbox(
                "Select an analysis record",
                options=list(record_lookup.keys()),
                format_func=lambda value: (
                    f"{record_lookup[value]['filename']} — "
                    f"{record_lookup[value]['created_at']} "
                    f"({record_lookup[value]['summary_predicted_class']})"
                ),
            )

            selected_record = get_analysis(
                settings,
                selected_history_id,
            )

            if selected_record:

                st.markdown(
                    f"#### {selected_record['filename']}"
                )

                h1, h2, h3 = st.columns(3)

                with h1:

                    st.metric(
                        "Prediction",
                        selected_record["summary_predicted_class"],
                    )

                with h2:

                    confidence = selected_record.get(
                        "summary_confidence"
                    )

                    st.metric(
                        "Confidence",
                        f"{confidence * 100:.2f}%"
                        if confidence is not None
                        else "N/A",
                    )

                with h3:

                    st.metric(
                        "Selected Model",
                        selected_record["selected_model"],
                    )

                st.caption(
                    f"Analysis date: {selected_record['created_at']}"
                )

                try:

                    saved_image = resolve_storage_path(
                        selected_record["stored_image_path"],
                        settings,
                    )

                    if saved_image.exists():

                        st.image(
                            str(saved_image),
                            caption="Saved original image",
                            width=450,
                        )

                    else:

                        st.warning(
                            "The original image file is unavailable."
                        )

                except Exception:

                    st.warning(
                        "The original image file is unavailable."
                    )

                # HISTORY PDF

                try:

                    history_pdf = build_analysis_report_pdf(
                        settings=settings,
                        record=selected_record,
                    )

                    st.download_button(
                        "📄 Download This Analysis Report",
                        data=history_pdf,
                        file_name=(
                            f"ConcreteAI_Report_"
                            f"{selected_history_id[:8]}.pdf"
                        ),
                        mime="application/pdf",
                        key=f"history_pdf_{selected_history_id}",
                    )

                except Exception as exc:

                    st.warning(
                        f"Could not generate this PDF: {exc}"
                    )

                # DELETE

                st.divider()

                with st.expander("Delete this analysis record"):

                    st.warning(
                        "Deleting this record also attempts to delete "
                        "its associated stored files."
                    )

                    confirm_delete = st.checkbox(
                        "I confirm that I want to delete this record.",
                        key=f"confirm_delete_{selected_history_id}",
                    )

                    if st.button(
                        "🗑️ Delete Selected Analysis",
                        key=f"delete_{selected_history_id}",
                        disabled=not confirm_delete,
                    ):

                        try:

                            delete_analysis(
                                settings,
                                selected_history_id,
                            )

                            st.success("Analysis record deleted.")

                            st.rerun()

                        except Exception as exc:

                            st.error("Could not delete this analysis.")
                            st.exception(exc)

            else:

                st.warning(
                    "The selected analysis record could not be found."
                )

    except Exception as exc:

        st.error("Could not load analysis history.")
        st.exception(exc)

    st.caption(
        "Community Cloud uses local application storage. History and "
        "uploaded files may be lost when the application restarts "
        "or its storage is reset."
    )


# =========================================================
# TAB 4 — ABOUT CONCRETEAI
# =========================================================

with tab_about:

    render_html(
        '<div class="section-title">About ConcreteAI</div>'
    )

    render_html(
        '<div class="section-description">'
        'Technology, research and the vision behind intelligent '
        'concrete inspection.'
        '</div>'
    )

    render_html(
        """
        <div class="result-card">

            <div class="result-label">
                OUR MISSION
            </div>

            <div style="
                font-size:1.55rem;
                font-weight:850;
                color:#F8FAFC;
                margin:12px 0;
            ">
                Bringing AI into infrastructure inspection.
            </div>

            <div style="
                color:#A9B9CC;
                line-height:1.9;
            ">
                ConcreteAI is an AI-assisted concrete crack
                classification research application. It combines
                computer vision and deep learning to help identify
                visual patterns associated with cracks in concrete
                photographs.
            </div>

        </div>
        """
    )

    st.markdown("### Our AI Models")

    about1, about2 = st.columns(2)

    with about1:

        render_html(
            """
            <div class="result-card">
                <div class="result-label">MODEL 01</div>
                <div class="result-value">Custom CNN</div>
                <p style="color:#94A3B8;line-height:1.7;">
                    A convolutional neural network developed
                    and trained for concrete crack classification.
                </p>
            </div>
            """
        )

    with about2:

        render_html(
            """
            <div class="result-card">
                <div class="result-label">MODEL 02</div>
                <div class="result-value">MobileNetV2</div>
                <p style="color:#94A3B8;line-height:1.7;">
                    An efficient deep-learning architecture
                    adapted for concrete crack classification.
                </p>
            </div>
            """
        )

    st.markdown("### Dataset Information")

    d1, d2, d3 = st.columns(3)

    with d1:
        st.metric("Total Images", "40,000")

    with d2:
        st.metric("Crack Images", "20,000")

    with d3:
        st.metric("No Crack Images", "20,000")

    st.markdown("### Technology Stack")

    tech_data = pd.DataFrame(
        [
            ["Python", "Main programming language"],
            ["TensorFlow", "Deep-learning framework"],
            ["Keras", "Neural-network development and model loading"],
            ["NumPy", "Numerical processing"],
            ["Pillow", "Image processing"],
            ["Pandas", "Data analysis and presentation"],
            ["Streamlit", "Interactive web application"],
            ["SQLite", "Local analysis-history database"],
            ["ReportLab", "PDF report generation"],
            ["Git and GitHub", "Version control and source hosting"],
        ],
        columns=["Technology", "Purpose"],
    )

    st.dataframe(
        tech_data,
        width="stretch",
        hide_index=True,
    )

    st.markdown("### Important Limitations")

    st.warning(
        """
        ConcreteAI performs image-level binary classification.

        It does not determine structural safety, crack depth, crack width,
        crack severity or the underlying cause of a crack.

        Grad-CAM is an approximate visual explanation, not a pixel-level
        segmentation mask.

        The models were evaluated using an image-level stratified
        70/15/15 split. Source-image grouping was not verified, so
        potential source-image overlap may affect reported performance.

        Real-world use requires independent validation across different
        structures, cameras, lighting conditions and environments.

        Predictions can be incorrect. Always consult a qualified
        civil or structural engineering professional for safety
        assessments.
        """
    )

    st.markdown("### Future Vision")

    st.markdown(
        """
        - AI-based crack segmentation.
        - Crack width and length estimation.
        - Mobile inspection application.
        - Persistent cloud database and storage.
        - Video-based concrete inspection.
        - Advanced inspection reports.
        - Integration with infrastructure management systems.
        """
    )


# =========================================================
# FOOTER
# =========================================================

st.divider()

render_html(
    """
    <div style="
        text-align:center;
        padding:22px 10px;
        color:#64748B;
        font-size:0.83rem;
        line-height:1.8;
    ">

        <div style="
            color:#38BDF8;
            font-size:1.05rem;
            font-weight:850;
            letter-spacing:2px;
        ">
            CONCRETEAI
        </div>

        Intelligent Infrastructure Analysis

        <br>

        Powered by Deep Learning and Computer Vision

        <br>

        <span style="color:#475569;">
            AI-assisted research prototype · Not a structural safety certification
        </span>

    </div>
    """
)
