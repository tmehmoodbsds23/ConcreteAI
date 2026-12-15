# ConcreteAI Backend (Phase 1)

FastAPI backend for the ConcreteAI concrete crack detection project. The backend loads the two existing pre-trained Keras models from the project root and exposes health, model metadata, evaluation metrics, and prediction endpoints.

## Architecture

```text
backend/
  requirements.txt
  .env.example
  README.md
  app/
    main.py                  # FastAPI app creation, CORS, lifespan, error handlers
    core/
      config.py              # Environment-driven settings (paths, threshold, limits, CORS)
      logging.py             # Structured logging configuration
    api/
      routes/
        health.py            # GET /api/health
        models.py            # GET /api/models
        metrics.py           # GET /api/metrics
        predict.py           # POST /api/predict
    services/
      model_registry.py      # One-time model loading, warm-up, availability/status
      inference_service.py   # Shared prediction logic (single/both models)
    schemas/
      prediction.py          # Pydantic request/response schemas
    utils/
      image_utils.py         # Image validation and preprocessing
  tests/
    test_health.py
    test_models.py
    test_prediction.py
```

### Key design notes

- **Model loading:** Both `.keras` models are loaded once during FastAPI startup using standalone **Keras 3.15.1** (`keras.models.load_model(..., compile=False)`). They are never reloaded per request.
- **Warm-up:** A small dummy inference is executed after loading to confirm each model is executable.
- **Preprocessing:** Uploaded images are validated (JPG/JPEG/PNG), safely converted to RGB (including grayscale/RGBA/CMYK handling), resized to **224×224** with bilinear resampling, converted to `float32`, and kept in the **0–255** pixel range. The batch dimension is added. **No `/255` normalization and no external MobileNetV2 preprocessing** is applied because both models already contain internal `Rescaling` layers.
- **Inference:** CPU-bound inference runs off the async event loop via `asyncio.to_thread(...)`.
- **Safety:** Upload size is limited, validation errors return clear 4xx responses, and internal exceptions are logged without leaking stack traces to clients.
- **Model artifacts:** The original model files in the project root are read-only inputs and are never modified.

## Environment setup (PowerShell)

Run from the project root (`C:\ConcreteAI project`):

```powershell
# 1) Activate the existing project virtual environment
.\.venv\Scripts\Activate.ps1

# 2) Install backend dependencies
pip install -r .\backend\requirements.txt

# 3) (Optional) create a local env file
Copy-Item .\backend\.env.example .\backend\.env
```

> The backend expects the existing models at the project root:
> - `custom_cnn.keras`
> - `mobilenetv2.keras`

## Run the server

From the `backend` directory:

```powershell
cd .\backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Or from the project root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir .\backend --host 127.0.0.1 --port 8000 --reload
```

Server URLs:
- API base: `http://127.0.0.1:8000/api`
- Swagger docs: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## API endpoints

### `GET /api/health`
Returns application status, backend version, and per-model load status.

Example response:
```json
{
  "status": "ok",
  "app_name": "ConcreteAI Backend",
  "version": "1.0.0",
  "models_loaded": true,
  "model_status": {
    "custom_cnn": "loaded",
    "mobilenetv2": "loaded"
  }
}
```

### `GET /api/models`
Returns configured model IDs, names, availability, input dimensions, output info, and classification threshold.

### `GET /api/metrics`
Reads and returns evaluation metrics from the project-root `model_comparison.csv` (actual stored values; no recalculation).

### `POST /api/predict`
Multipart form-data endpoint.

Fields:
- `file` (required): image upload (`.jpg`, `.jpeg`, `.png`)
- `model` (optional): `custom_cnn`, `mobilenetv2`, or `both` (default: `both`)

Example (PowerShell + curl.exe):
```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/predict" `
  -F "file=@C:\path\to\concrete.jpg" `
  -F "model=both"
```

Example response (shape):
```json
{
  "filename": "concrete.jpg",
  "image_dimensions": { "width": 4032, "height": 3024 },
  "selected_model": "both",
  "results": [
    {
      "model_id": "custom_cnn",
      "model_name": "Custom CNN",
      "predicted_class": "Crack",
      "p_crack": 0.9981,
      "p_no_crack": 0.0019,
      "confidence": 0.9981,
      "inference_time_ms": 23.4
    }
  ]
}
```

Prediction rule:
- `P(Crack) >= 0.5` => `Crack`
- `P(Crack) < 0.5` => `No Crack`
- Confidence is `P(Crack)` for Crack, or `1 - P(Crack)` for No Crack.

## Testing

Run tests from the `backend` directory (so `app` is importable):

```powershell
cd .\backend
..\.venv\Scripts\python.exe -m pytest -v
```

The tests include:
- Health endpoint
- Model availability endpoint
- Metrics endpoint
- Invalid file upload
- Unsupported image format
- Corrupted image
- Prediction response structure
- Both-model prediction

Integration tests use the actual `.keras` models from the project root. If a model is missing or cannot be loaded, integration tests are reported as blocked/skipped with a clear reason (they do not fake predictions).

## Configuration

Settings are loaded from environment variables (or `backend/.env`). See `.env.example`.

Important settings:
- `CUSTOM_CNN_PATH` / `MOBILENETV2_PATH` (optional overrides)
- `CLASSIFICATION_THRESHOLD` (default `0.5`)
- `MAX_UPLOAD_MB` (default `10`)
- `CORS_ORIGINS` (comma-separated)

## Phase 2 - Grad-CAM explainability (`POST /api/gradcam`)

Phase 2 adds a genuine Grad-CAM (Gradient-weighted Class Activation Mapping) explanation endpoint for both trained models. The backend computes gradients of the **Crack sigmoid output** (`P(Crack)`) with respect to the selected convolutional feature maps, so the heatmap reflects evidence used by the actual deployed model.

### How Grad-CAM works here

1. The uploaded image is validated and preprocessed using the same contract as `/api/predict` (RGB, 224x224, float32, pixel range `[0,255]`; no external normalization).
2. A gradient model is built for the selected architecture that exposes both:
   - the target convolutional feature maps, and
   - the final sigmoid prediction.
3. A forward pass runs through the real model (`training=False`).
4. TensorFlow `GradientTape` computes gradients of `P(Crack)` with respect to the target feature maps.
5. Gradients are global-average-pooled per channel to obtain channel weights.
6. The weighted feature-map sum is computed, ReLU is applied, and the CAM is normalized safely to `[0,1]`.
7. The heatmap is resized to the **original image dimensions** (bilinear resampling) and overlaid on the original RGB image.
8. Heatmap and overlay are returned as PNG images encoded as base64 strings.

The prediction and Grad-CAM are computed from the same model and the same preprocessed image.

### Model-specific target layers

| Model | Target layer | Location | Why |
|---|---|---|---|
| Custom CNN (`custom_cnn`) | `conv2d_7` | Top-level model (last conv layer, 28x28x256) | Last spatial convolution before pooling/classifier; preserves localization while being closest to the decision. |
| MobileNetV2 (`mobilenetv2`) | `out_relu` | Inside nested `mobilenetv2_1.00_224` backbone (7x7x1280) | Final ReLU-activated convolutional feature map of the MobileNetV2 backbone. |

For MobileNetV2, the nested backbone requires Keras 3-compatible graph handling. The service builds a gradient model by reusing the existing loaded layer objects (including the nested backbone submodel) and reconstructing the outer classifier graph; this preserves trained weights and keeps gradients connected to the final sigmoid output. If the target layer cannot be resolved or gradients are disconnected/invalid, the endpoint returns a clear error instead of a fake heatmap.

### Endpoint

`POST /api/gradcam` (multipart/form-data)

Fields:
- `file` (required): image upload (`.jpg`, `.jpeg`, `.png`)
- `model` (required): `custom_cnn` or `mobilenetv2`
- `alpha` (optional): overlay blend factor in `[0, 1]` (default: `0.4`)

Example (PowerShell + curl.exe):

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/gradcam" `
  -F "file=@C:\path\to\concrete.jpg" `
  -F "model=custom_cnn" `
  -F "alpha=0.4"
```

Example response (shape):

```json
{
  "filename": "concrete.jpg",
  "model_id": "custom_cnn",
  "model_name": "Custom CNN",
  "predicted_class": "Crack",
  "p_crack": 0.9981,
  "p_no_crack": 0.0019,
  "target_layer": "conv2d_7",
  "heatmap_png_base64": "<base64 PNG>",
  "overlay_png_base64": "<base64 PNG>",
  "processing_time_ms": 42.7
}
```

### Response fields

- `filename`: uploaded filename.
- `model_id` / `model_name`: selected model.
- `predicted_class`: `Crack` or `No Crack` (threshold 0.5).
- `p_crack` / `p_no_crack`: sigmoid probabilities.
- `target_layer`: convolutional layer used for Grad-CAM.
- `heatmap_png_base64`: PNG heatmap (jet colorized) encoded as base64.
- `overlay_png_base64`: PNG overlay (original image blended with heatmap) encoded as base64.
- `processing_time_ms`: Grad-CAM processing time.

### Known limitations

- Grad-CAM highlights regions that influence the model's Crack score; it is an explanation aid, not a pixel-perfect crack segmentation mask.
- The heatmap depends on the selected target layer and model architecture.
- For near-uniform/ambiguous inputs, gradients may be weak; the API returns a clear error when it cannot produce a meaningful explanation (for example zero/invalid gradients or disconnected graph).
- Overlay uses a fixed jet-style colormap and configurable alpha; it is intended for inspection, not quantitative measurement.
- The endpoint explains one selected model per request (use two requests to compare models).

### Grad-CAM tests

Run from `backend`:

```powershell
cd .\backend
..\.venv\Scripts\python.exe -m pytest -v
```

The Grad-CAM tests cover:
- valid real-model Grad-CAM generation for Custom CNN and MobileNetV2
- response structure and valid PNG outputs
- alpha validation
- invalid/corrupted uploads
- unsupported model
- missing target-layer handling
- zero-gradient handling
- error isolation (one model failure does not break the other)
