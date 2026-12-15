
from __future__ import annotations

import sys
import io
import csv
import json
import base64
from pathlib import Path

import streamlit as st
import pandas as pd

# ---------------------------------------------------------
# PROJECT PATHS AND BACKEND IMPORTS
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.core.config import get_settings
from app.services.model_registry import ModelRegistry
from app.services.inference_service import InferenceService
from app.services.gradcam_service import compute_gradcam, GradCAMError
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


# ---------------------------------------------------------
# PAGE CONFIGURATION
# ---------------------------------------------------------

st.set_page_config(
    page_title="ConcreteAI | Crack Detection",
    page_icon="🏗️",
    layout="wide",
)

st.markdown(
    """
    <style>
    .main-title {
        font-size: 2.5rem;
        font-weight: 800;
        color: #2563eb;
        margin-bottom: 0;
    }
    .subtitle {
        color: #64748b;
        font-size: 1.05rem;
        margin-top: 0;
    }
    .section-heading {
        font-size: 1.35rem;
        font-weight: 700;
        margin-top: 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown('<p class="main-title">🏗️ ConcreteAI</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="subtitle">AI-Powered Concrete Crack Detection and Analysis Platform</p>',
    unsafe_allow_html=True,
)

st.info(
    "ConcreteAI performs image-level crack classification using two trained "
    "deep-learning models. Grad-CAM provides visual explanations, not crack "
    "segmentation or measurements."
)


# ---------------------------------------------------------
# LOAD MODELS AND INITIALIZE STORAGE
# ---------------------------------------------------------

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
    with st.spinner("Preparing AI models..."):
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
    st.error("Neither model is available. Check the deployment logs.")
    st.stop()


# ---------------------------------------------------------
# MODEL STATUS
# ---------------------------------------------------------

st.markdown("### Model Availability")

status_cols = st.columns(2)

for col, model_id in zip(status_cols, MODEL_NAMES):
    with col:
        if statuses.get(model_id) == "loaded":
            st.success(f"🟢 {MODEL_NAMES[model_id]} — Ready")
        else:
            st.error(f"🔴 {MODEL_NAMES[model_id]} — Unavailable")
            entry = registry.models.get(model_id)
            if entry and entry.load_error:
                st.caption(entry.load_error)


# ---------------------------------------------------------
# LOAD PROJECT EVALUATION METRICS
# ---------------------------------------------------------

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


# ---------------------------------------------------------
# MAIN NAVIGATION
# ---------------------------------------------------------

tab_analysis, tab_performance, tab_history, tab_about = st.tabs(
    [
        "🔍 Image Analysis",
        "📊 Model Performance",
        "📁 Analysis History",
        "ℹ️ About",
    ]
)


# =========================================================
# TAB 1 — IMAGE ANALYSIS
# =========================================================

with tab_analysis:

    st.markdown("## Analyze a Concrete Image")

    model_options = {
        "Custom CNN": "custom_cnn",
        "MobileNetV2": "mobilenetv2",
    }

    if len(available_models) == 2:
        model_options["Compare Both Models"] = "both"

    selected_label = st.selectbox(
        "Select prediction model",
        list(model_options.keys()),
    )

    selected_model = model_options[selected_label]

    uploaded_file = st.file_uploader(
        "Upload a concrete surface image",
        type=["jpg", "jpeg", "png"],
        help="Upload a clear JPG, JPEG or PNG concrete surface image.",
    )

    if uploaded_file is not None:

        image_bytes = uploaded_file.getvalue()

        st.markdown("### Uploaded Image")

        st.image(
            image_bytes,
            caption=uploaded_file.name,
            use_container_width=True,
        )

        if st.button(
            "🚀 Analyze Image",
            type="primary",
            use_container_width=True,
        ):

            try:
                with st.spinner("Running AI prediction..."):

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

                    # Save uploaded image for history and PDF reporting.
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

                    # original_size is (width, height).
                    image_width, image_height = original_size

                    # Save analysis and all model results.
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

                st.success("Analysis completed and saved to history.")

            except Exception as exc:
                st.error("Image analysis failed.")
                st.exception(exc)


    # -----------------------------------------------------
    # DISPLAY SAVED PREDICTION RESULTS
    # -----------------------------------------------------

    if "ca_results" in st.session_state:

        results = st.session_state["ca_results"]

        st.divider()
        st.markdown("## Prediction Results")

        st.caption(
            f"Analysis ID: {st.session_state['ca_analysis_id']}"
        )

        result_columns = st.columns(len(results))

        for col, result in zip(result_columns, results):

            with col:

                st.markdown(f"### {result['model_name']}")

                if result["predicted_class"] == "Crack":
                    st.error("CRACK DETECTED")
                else:
                    st.success("NO CRACK DETECTED")

                st.metric(
                    "Crack Probability",
                    f"{result['p_crack'] * 100:.2f}%",
                )

                st.metric(
                    "No Crack Probability",
                    f"{result['p_no_crack'] * 100:.2f}%",
                )

                st.metric(
                    "Confidence",
                    f"{result['confidence'] * 100:.2f}%",
                )

                st.metric(
                    "Inference Time",
                    f"{result['inference_time_ms']:.2f} ms",
                )


        # -------------------------------------------------
        # PREDICTION COMPARISON GRAPH
        # -------------------------------------------------

        st.markdown("### Prediction Probability Comparison")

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
        )


        # -------------------------------------------------
        # GRAD-CAM EXPLAINABILITY
        # -------------------------------------------------

        st.divider()
        st.markdown("## Grad-CAM Visual Explainability")

        st.write(
            "Grad-CAM highlights image regions that influenced the model's "
            "prediction. It does not draw exact crack boundaries."
        )

        if st.button(
            "Generate Grad-CAM Explanations",
            use_container_width=True,
        ):

            generated = {}

            for result in results:

                model_id = result["model_id"]
                entry = registry.get(model_id)

                try:
                    with st.spinner(
                        f"Generating Grad-CAM for {result['model_name']}..."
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

                except (GradCAMError, Exception) as exc:
                    st.warning(
                        f"Grad-CAM unavailable for {result['model_name']}: {exc}"
                    )

            st.session_state["ca_gradcam"] = generated

            if generated:
                st.success("Grad-CAM explanations generated and saved.")
            else:
                st.warning(
                    "No Grad-CAM explanation could be generated for this image."
                )


        # Display any generated Grad-CAM results.
        gradcam_data = st.session_state.get("ca_gradcam", {})

        for result in results:

            model_id = result["model_id"]

            if model_id not in gradcam_data:
                continue

            cam = gradcam_data[model_id]

            st.markdown(f"### {result['model_name']} Explainability")

            st.caption(
                f"Target layer: {cam['target_layer']} | "
                f"Processing time: {cam['time']:.2f} ms"
            )

            c1, c2, c3 = st.columns(3)

            with c1:
                st.image(
                    st.session_state["ca_image"],
                    caption="Original Image",
                    use_container_width=True,
                )

            with c2:
                st.image(
                    cam["heatmap"],
                    caption="Grad-CAM Heatmap",
                    use_container_width=True,
                )

            with c3:
                st.image(
                    cam["overlay"],
                    caption="Grad-CAM Overlay",
                    use_container_width=True,
                )


        # -------------------------------------------------
        # PDF REPORT DOWNLOAD
        # -------------------------------------------------

        st.divider()
        st.markdown("## Download Analysis Report")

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
                    "📄 Download Complete PDF Report",
                    data=pdf_bytes,
                    file_name=(
                        f"ConcreteAI_Report_"
                        f"{st.session_state['ca_analysis_id'][:8]}.pdf"
                    ),
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )

                st.caption(
                    "The report includes prediction results, model metrics, "
                    "and Grad-CAM images when they have been generated."
                )

        except Exception as exc:
            st.error("PDF report generation failed.")
            st.exception(exc)


# =========================================================
# TAB 2 — MODEL PERFORMANCE DASHBOARD
# =========================================================

with tab_performance:

    st.markdown("## Model Performance Dashboard")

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

        if "Model" in metrics_df.columns:

            st.markdown("### Evaluation Metrics")

            display_df = metrics_df.copy()

            for metric in available_metrics:
                display_df[metric] = display_df[metric].apply(
                    lambda value: (
                        f"{float(value) * 100:.3f}%"
                        if pd.notna(value)
                        else "N/A"
                    )
                )

            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True,
            )

            st.markdown("### Metric Comparison Graph")

            selected_metric = st.selectbox(
                "Choose evaluation metric",
                available_metrics,
            )

            chart_df = metrics_df[["Model", selected_metric]].copy()

            chart_df[selected_metric] = pd.to_numeric(
                chart_df[selected_metric],
                errors="coerce",
            ) * 100

            chart_df = chart_df.set_index("Model")

            st.bar_chart(chart_df)

            st.caption(
                "Values are shown as percentages. These are stored project "
                "evaluation results, not measurements from the uploaded image."
            )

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

            # Download evaluation metrics.
            metrics_csv = metrics_df.to_csv(index=False)

            st.download_button(
                "⬇️ Download Model Evaluation Metrics (CSV)",
                data=metrics_csv,
                file_name="concreteai_model_evaluation_metrics.csv",
                mime="text/csv",
            )


# =========================================================
# TAB 3 — ANALYSIS HISTORY
# =========================================================

with tab_history:

    st.markdown("## Previous Analysis Records")

    st.write(
        "Review previously analyzed images and download their reports."
    )

    try:

        history = list_analyses(
            settings,
            page=1,
            page_size=50,
        )

        records = history.get("items", [])

        if not records:

            st.info("No analysis records are available yet.")

        else:

            st.metric("Total Saved Analyses", history["total"])

            history_rows = []

            for record in records:

                history_rows.append(
                    {
                        "Analysis ID": record["id"][:10],
                        "Date (UTC)": record["created_at"],
                        "Filename": record["filename"],
                        "Model": record["selected_model"],
                        "Prediction": record["summary_predicted_class"],
                        "Confidence": (
                            f"{record['summary_confidence'] * 100:.2f}%"
                            if record["summary_confidence"] is not None
                            else "N/A"
                        ),
                    }
                )

            st.dataframe(
                pd.DataFrame(history_rows),
                use_container_width=True,
                hide_index=True,
            )

            selected_history_id = st.selectbox(
                "Select an analysis record",
                options=[record["id"] for record in records],
                format_func=lambda value: next(
                    (
                        f"{r['filename']} — {r['created_at']} "
                        f"({r['summary_predicted_class']})"
                        for r in records
                        if r["id"] == value
                    ),
                    value,
                ),
            )

            selected_record = get_analysis(
                settings,
                selected_history_id,
            )

            if selected_record:

                st.markdown("### Selected Record")

                st.write(
                    f"**Filename:** {selected_record['filename']}"
                )

                st.write(
                    f"**Prediction:** "
                    f"{selected_record['summary_predicted_class']}"
                )

                st.write(
                    f"**Analysis date:** {selected_record['created_at']}"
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
                            width=400,
                        )

                except Exception:
                    st.warning("The original image file is unavailable.")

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
                    st.warning(f"Could not generate this PDF: {exc}")

                if st.button(
                    "🗑️ Delete Selected Analysis",
                    key=f"delete_{selected_history_id}",
                ):

                    delete_analysis(
                        settings,
                        selected_history_id,
                    )

                    st.success("Analysis record deleted.")
                    st.rerun()

    except Exception as exc:
        st.error("Could not load analysis history.")
        st.exception(exc)

    st.caption(
        "Community Cloud uses local application storage. History and uploaded "
        "files may be lost when the application restarts or its storage is reset."
    )


# =========================================================
# TAB 4 — ABOUT
# =========================================================

with tab_about:

    st.markdown("## About ConcreteAI")

    st.write(
        """
        ConcreteAI is an AI-assisted concrete crack classification
        research prototype. It uses two trained deep-learning models:

        **1. Custom CNN**

        A convolutional neural network developed and trained for
        concrete crack classification.

        **2. MobileNetV2**

        A transfer-learning model adapted for concrete crack classification.

        Both models accept RGB images resized to 224 × 224 pixels.
        The classification threshold is 0.5.
        """
    )

    st.markdown("### Project Dataset")

    st.write(
        """
        - Total images: 40,000
        - Crack images: 20,000
        - No-crack images: 20,000
        - Input image format: RGB
        - Model input dimensions: 224 × 224
        """
    )

    st.markdown("### Important Limitations")

    st.warning(
        """
        ConcreteAI provides image-level classification, not structural
        engineering certification.

        Grad-CAM is an approximate visual explanation, not a pixel-level
        segmentation mask. It cannot measure crack width, length or severity.

        Model evaluation used an image-level stratified 70/15/15 split.
        Source-image grouping was not verified, so potential source-image
        overlap may affect the reported performance.

        Predictions can be incorrect. Always review the original image
        and consult a qualified civil or structural engineering professional.
        """
    )

    st.caption(
        "ConcreteAI | AI-assisted concrete crack classification research project"
    )
