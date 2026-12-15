
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Project paths
ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.core.config import get_settings
from app.services.model_registry import ModelRegistry
from app.services.inference_service import InferenceService
from app.utils.image_utils import read_and_preprocess_image_with_original


st.set_page_config(
    page_title="ConcreteAI | Crack Detection",
    page_icon="🏗️",
    layout="wide",
)

st.title("🏗️ ConcreteAI")
st.subheader("AI-Powered Concrete Crack Detection")
st.write(
    "Upload a concrete surface image to detect cracks using "
    "your trained Custom CNN and MobileNetV2 models."
)

st.info(
    "This application provides image-level crack classification. "
    "Grad-CAM visual explanations are not segmentation masks."
)


@st.cache_resource(show_spinner="Loading ConcreteAI models...")
def load_models():
    settings = get_settings()
    registry = ModelRegistry(settings)
    registry.load_all()
    inference = InferenceService(registry, settings)
    return settings, registry, inference


try:
    with st.spinner("Preparing AI models. This may take a few minutes..."):
        settings, registry, inference = load_models()

except Exception as exc:
    st.error("The AI models could not be initialized.")
    st.exception(exc)
    st.stop()


# Model status
statuses = registry.status_summary()

st.markdown("### Model availability")

status_columns = st.columns(2)

model_names = {
    "custom_cnn": "Custom CNN",
    "mobilenetv2": "MobileNetV2",
}

for column, model_id in zip(status_columns, model_names):
    with column:
        if statuses.get(model_id) == "loaded":
            st.success(f"{model_names[model_id]}: Ready")
        else:
            st.error(f"{model_names[model_id]}: Unavailable")
            entry = registry.models.get(model_id)
            if entry and entry.load_error:
                st.caption(entry.load_error)


available_models = [
    model_id
    for model_id in ("custom_cnn", "mobilenetv2")
    if statuses.get(model_id) == "loaded"
]

if not available_models:
    st.error("Neither model is available. Check the deployment logs.")
    st.stop()


st.divider()

st.markdown("### Analyze a concrete image")

model_options = {
    "Custom CNN": "custom_cnn",
    "MobileNetV2": "mobilenetv2",
}

if len(available_models) == 2:
    model_options["Compare both models"] = "both"

selected_label = st.selectbox(
    "Choose the model",
    list(model_options.keys()),
)

selected_model = model_options[selected_label]

uploaded_file = st.file_uploader(
    "Upload a concrete surface image",
    type=["jpg", "jpeg", "png"],
    help="Supported formats: JPG, JPEG and PNG.",
)

if uploaded_file is not None:
    image_bytes = uploaded_file.getvalue()

    st.markdown("#### Uploaded image")
    st.image(
        image_bytes,
        caption=uploaded_file.name,
        use_container_width=True,
    )

    if st.button("Analyze Image", type="primary", use_container_width=True):
        try:
            with st.spinner("Analyzing concrete image..."):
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

            st.session_state["concreteai_results"] = results
            st.session_state["concreteai_filename"] = uploaded_file.name
            st.session_state["concreteai_image"] = original_rgb

        except Exception as exc:
            st.error("Image analysis failed.")
            st.exception(exc)


# Display prediction results
if "concreteai_results" in st.session_state:
    results = st.session_state["concreteai_results"]

    st.divider()
    st.markdown("## Analysis Results")

    for result in results:
        st.markdown(f"### {result['model_name']}")

        if result["predicted_class"] == "Crack":
            st.error("Prediction: CRACK DETECTED")
        else:
            st.success("Prediction: NO CRACK DETECTED")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Crack Probability",
            f"{result['p_crack'] * 100:.2f}%",
        )

        col2.metric(
            "No Crack Probability",
            f"{result['p_no_crack'] * 100:.2f}%",
        )

        col3.metric(
            "Confidence",
            f"{result['confidence'] * 100:.2f}%",
        )

        st.caption(
            f"Inference time: {result['inference_time_ms']:.2f} ms"
        )

        st.divider()


st.markdown("### About ConcreteAI")

st.write(
    """
    ConcreteAI uses two trained deep-learning models:

    - **Custom CNN:** A convolutional neural network developed for this project.
    - **MobileNetV2:** A transfer-learning model adapted for concrete crack classification.

    Both models accept RGB images resized to 224 × 224 pixels.
    The classification threshold is 0.5.
    """
)

st.caption(
    "Research prototype — predictions should be reviewed by a qualified "
    "civil or structural engineering professional."
)
