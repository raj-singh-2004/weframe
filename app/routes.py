import os
# Limit CPU thread usage to avoid performance bottlenecks or memory overuse
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

'''
    -------------------------------
    FRAME RECOMMENDATION BACKEND
    -------------------------------
    This script serves a Flask API for uploading artwork and recommending
    optimal frames and mats based on color contrast, wall matching, and budget.
'''

import json
import time
import requests
import tempfile
from io import BytesIO
from PIL import Image
from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
from concurrent.futures import ThreadPoolExecutor
from app.utils.contrast_scoring import (
    calculate_advanced_contrast_score,
    calculate_contrast_between_colors
)
from app.utils.color_extractor import extract_dominant_colors,cosine_similarity
import colorsys
import numpy as np


# Configure Flask app and ensure upload folder is present
app = Flask(__name__)
UPLOAD_FOLDER = "app/static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True) # Ensure upload dir exists

def extract_dominant_color_from_url(url):
    """
    Downloads an image from a given URL and extracts its dominant RGB color
    using KMeans clustering (from color_extractor.py).
    Returns:
        list: Dominant RGB color [R, G, B] or fallback neutral gray [120, 120, 120] on failure.
    """

    try:
        if not url.startswith("http://") and not url.startswith("https://"):
            # Handle relative paths by prepending base server URL
            base_url = "http://localhost:5000"
            url = base_url + url
        response = requests.get(url)

        # Load image into PIL and convert to RGB
        img = Image.open(BytesIO(response.content)).convert("RGB")

        # Save to a temporary file for color extraction
        temp_file = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        img.save(temp_file.name)

        # Extract the dominant color using KMeans (k=1 for single main color)
        return extract_dominant_colors(temp_file.name, k=1)[0]
    except Exception as e:
        # On failure, return a neutral gray fallback color
        print(f"Error extracting from {url}: {e}")
        return [120, 120, 120]


def estimate_lighting_temperature(rgb):
    """
    Estimate ambient lighting tone (warm, cool, neutral)
    based on the hue value of wall image's dominant color.
    """
    # Convert RGB to HSV
    r, g, b = [x / 255.0 for x in rgb]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    hue_deg = h * 360

    if hue_deg < 50:
        return "warm"
    elif hue_deg < 180:
        return "neutral"
    else:
        return "cool"


def penalize_if_wall_conflict(frame_rgb, wall_rgb):
    """
    Penalizes frame score if its color clashes with wall (e.g., black on black, white on white)
    or is too similar using cosine similarity.
    Returns:
        float: Negative penalty to reduce frame's visual score.
    """
    # Helper function to detect "black" color based on threshold
    def is_black(rgb): return all(v < 50 for v in rgb)
    
    # Helper function to detect "white" color based on threshold
    def is_white(rgb): return all(v > 205 for v in rgb)

    # Simple thresholds to classify extreme black/white
    if is_black(frame_rgb) and is_black(wall_rgb):
        return -0.2
    if is_white(frame_rgb) and is_white(wall_rgb):
        return -0.2
    
    # Compute cosine similarity between wall and frame colors
    similarity = cosine_similarity(frame_rgb, wall_rgb)

    # Apply small penalty if colors are very similar (low visual contrast)
    if similarity > 0.95:
        return -0.15
    elif similarity > 0.85:
        return -0.08
    # No penalty if contrast is good
    return 0.0

def compute_combo(frame, frame_rgb, aesthetic_score, mat_hex, artwork_path, budget_score, aesthetic_weight, budget_weight):
    """
    Computes the final aesthetic + budget score for a frame+mat combination.
    Includes:
    - Mat-artwork contrast
    - Mat-frame harmony
    - Weighted score (aesthetic + budget)
    """

    # Convert hex color of mat (e.g., "#ffffff") to RGB tuple
    mat_rgb = tuple(int(mat_hex.lstrip("#")[i:i+2], 16) for i in (0, 2, 4)) # Convert mat hex color to RGB

    # Score: how well the mat color contrasts with the artwork
    mat_score = calculate_advanced_contrast_score(artwork_path, mat_rgb)["final_score"] # How well mat matches artwork

    # Score: how well the mat harmonizes with the frame color
    cross_score = calculate_contrast_between_colors(mat_rgb, frame_rgb) # Mat vs Frame harmony

    # Average the 3 aesthetic components
    avg_aesthetic = (aesthetic_score + mat_score + cross_score) / 3

    # Final combined score using aesthetic and budget weights
    final_score = (avg_aesthetic * aesthetic_weight) + (budget_score * budget_weight)
    
    return (frame, mat_hex, round(final_score, 3))


from flask import Flask, request, jsonify, send_file
from pathlib import Path
import os
from app.utils.working4 import ArtFrameRecommendationSystem

system = ArtFrameRecommendationSystem()

# @app.route("/overlay_on_wall", methods=["POST"])
# def overlay_on_wall():
#     """
#     API endpoint to overlay art on wall.
#     Expects multipart/form-data with:
#       - wall (file)
#       - art (file)
#       - frame (optional file path or filename)
#     """
    

#     try:
#         wall = request.files["wall"]
#         art = request.files["art"]
#         # frame_path = request.form.get("frame", "default_frame.jpg")

#         # Save uploads
#         wall_path = Path("uploads") / wall.filename
#         art_path = Path("uploads") / art.filename
#         os.makedirs("uploads", exist_ok=True)
#         wall.save(wall_path)
#         art.save(art_path)

#         # Run pipeline
#         output_path = system.run_pipeline(str(wall_path), str(art_path))


#         # Option A: return JSON with URL
#         return jsonify({
#             "status": "success",
#             "output_url": f"/static/{Path(output_path).name}"
#         })
    
    
    
    
    

        # Option B: send file directly
        # return send_file(output_path, mimetype="image/jpeg")

    # except Exception as e:
    #     return jsonify({"status": "error", "message": str(e)}), 500


# @app.route("/overlay_on_wall", methods=["POST"])
# def overlay_on_wall():
#     try:
#         wall = request.files["wall"]
#         art = request.files["art"]

#         # Save uploads (optional for this test)
#         wall_path = Path("uploads") / wall.filename
#         art_path = Path("uploads") / art.filename
#         os.makedirs("uploads", exist_ok=True)
#         wall.save(wall_path)
#         art.save(art_path)

#         # Instead of running pipeline, just print debug info
#         print("✅ Received wall:", wall.filename)
#         print("✅ Received art:", art.filename)

#         return jsonify({
#             "status": "success",
#             "wall_file": wall.filename,
#             "art_file": art.filename
#         })

#     except Exception as e:
#         return jsonify({"status": "error", "message": str(e)}), 500



@app.route("/upload-artwork", methods=["POST"])
def upload_artwork_file():
    """
    Uploads artwork image to server and returns filename.
    Used as input for the recommendation step.
    """
    image = request.files["artwork"]
    filename = secure_filename(image.filename)
    path = os.path.join(UPLOAD_FOLDER, filename)
    image.save(path)
    return jsonify({"filename": filename})




@app.route("/recommend", methods=["POST"])
def recommend_frames():
    """
    Core logic for frame + mat recommendation:
    1. Loads artwork and (optional) wall image
    2. Calculates dominant colors
    3. Computes scores for all frame and mat combinations
    4. Applies budget weights and wall penalties
    5. Returns top N recommendations
    """

    #  Load uploaded artwork path 
    artwork_filename = request.form["artwork_filename"]
    artwork_path = os.path.join(UPLOAD_FOLDER, artwork_filename)

    #  Load frame and mat list from JSON payload 
    frame_list = json.loads(request.form["frame_list"])
    mat_list = json.loads(request.form["mat_list"])

    #  Handle budget level and assign scoring weights 
    budget_level = request.form.get("budget_level", "mid")
    weight_map = {
        "high": (0.9, 0.1),   # prioritize looks
        "mid":  (0.5, 0.5),   # balance
        "low":  (0.2, 0.8)    # prioritize affordability
    }
    aesthetic_weight, budget_weight = weight_map.get(budget_level, (0.5, 0.5))

    # Wall color handling (optional wall image upload) 
    wall_rgb = [120, 120, 120]  # default neutral color
    if "wall_image" in request.files:
        wall_image = request.files["wall_image"]
        wall_filename = secure_filename(wall_image.filename)
        wall_path = os.path.join(UPLOAD_FOLDER, wall_filename)
        wall_image.save(wall_path)

        # Extract dominant wall color and estimate lighting tone
        try:
            wall_rgb = extract_dominant_colors(wall_path, k=1)[0]
        except Exception as e:
            print(f"Error extracting dominant color from wall image: {e}")
            wall_rgb = [120, 120, 120]
        lighting_type = estimate_lighting_temperature(wall_rgb)
        print(f"Estimated lighting type: {lighting_type}")

    # Budget normalization (max price for scaling)
    prices = [frame.get("price", 0) for frame in frame_list]
    max_price = max(prices) if prices else 1

    # Prepare storage for outputs 
    frames_only = []      # top frames without mat
    frames_with_mat = []  # top frames with mat
    frame_scores = []     # raw frame scores
    all_mat_scores = []   # mat-frame-artwork combos

    start = time.time()

    with ThreadPoolExecutor() as executor:
        mat_futures = []

        # Loop through each frame and compute base scores
        for frame in frame_list:
            corner_url = frame.get("frame_corner_url", "")
            frame_rgb = extract_dominant_color_from_url(corner_url)

            # Calculate aesthetic score based on artwork + frame
            price = frame.get("price", 0)
            aesthetic_score = calculate_advanced_contrast_score(artwork_path, frame_rgb)["final_score"]

            # Penalize if frame clashes with wall (e.g., white-on-white)
            wall_penalty = penalize_if_wall_conflict(frame_rgb, wall_rgb)
            aesthetic_score += wall_penalty

            # Normalize budget score (lower price = higher score)
            budget_score = 1 - (price / max_price if max_price else 0)

            # Weighted final score
            final_score = (aesthetic_score * aesthetic_weight) + (budget_score * budget_weight)
            frame_scores.append((frame, final_score, price))

            # Schedule parallel jobs for each frame-mat combination
            for mat in mat_list:
                mat_hex = mat["hex"]
                mat_futures.append(executor.submit(
                    compute_combo,
                    frame, frame_rgb, aesthetic_score, mat_hex, artwork_path,
                    budget_score, aesthetic_weight, budget_weight
                ))
        # Collect mat-frame-artwork scores
        for future in mat_futures:
            all_mat_scores.append(future.result())
    #  Top 15 frames without mat 
    top_frames = sorted(frame_scores, key=lambda x: x[1], reverse=True)[:15]

    # Select 50 diverse mat colors first
    seen = set()
    diverse_mats = []
    remaining_mats = []
    
    for frame, mat_color, score in sorted(all_mat_scores, key=lambda x: x[2], reverse=True):
        if mat_color not in seen:
            diverse_mats.append((frame, mat_color, score))
            seen.add(mat_color)
        else:
            remaining_mats.append((frame, mat_color, score))

        if len(diverse_mats) == 50:
            break
    
    # Fill up to 100 mat combos total if needed 
    for item in remaining_mats:
        if len(diverse_mats) + len(frames_with_mat) >= 100:
            break
        diverse_mats.append(item)

    #  Format frame-only results for response 
    for frame, score, price in top_frames:
        frames_only.append({
            "frame_code": frame["frame_code"],
            "frame_name": frame["frame_name"],
            "frame_image_url": frame["frame_image_url"],
            "face_width_inch": frame.get("face_width_inch", 1.0),
            "mat_color": None,
            "score": round(score, 3),
            "price": round(price, 2),
            "artwork_url": f"/static/uploads/{artwork_filename}"
        })

    #  Format frames-with-mat results 
    for frame, mat_color, score in diverse_mats:
        mat_entry = next((m for m in mat_list if m["hex"] == mat_color), None)
        price = frame.get("price", 0)
        frames_with_mat.append({
            "frame_code": frame["frame_code"],
            "frame_name": frame["frame_name"],
            "frame_image_url": frame["frame_image_url"],
            "face_width_inch": frame.get("face_width_inch", 1.0),
            "mat_color": mat_color,
            "mat_name": mat_entry.get("name", "Unknown") if mat_entry else "Unknown",
            "mat_preview_url": mat_entry.get("preview_url", None) if mat_entry else None,
            "score": round(score, 3),
            "price": round(price, 2),
            "artwork_url": f"/static/uploads/{artwork_filename}"
        })

    print(f"Recommendation computed in {round(time.time() - start, 2)}s")

     # Return response to frontend
    return jsonify({
        "frames_only": frames_only,
        "frames_with_mat": frames_with_mat
    })

from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
from pathlib import Path
import os

# Import your class file (adjust module name/path if different)
from app.utils.working4 import ArtFrameRecommendationSystem


BASE = Path(__file__).resolve().parent

# Instantiate once so YOLO loads only on first use
system = ArtFrameRecommendationSystem()

# Ensure system.output_dir exists (pipeline expects this)
system.output_dir = BASE / "static" / "final_outputs"
system.output_dir.mkdir(parents=True, exist_ok=True)

# Simple allowed subdirs for images (adjust if your layout differs)
ALLOWED_SUBDIRS = {"walls", "arts", "frames"}

def safe_static_path(subdir: str, filename: str) -> str:
    """Return a safe path under ./static/<subdir>/<secure_filename> or raise ValueError."""
    if subdir not in ALLOWED_SUBDIRS:
        raise ValueError("Invalid subdir")
    name = secure_filename(filename)
    if not name:
        raise ValueError("Invalid filename")
    return str((BASE / "static" / subdir / name).resolve())

@app.route("/overlay_on_wall", methods=["POST"])
def overlay_on_wall():
    """
    POST JSON body:
    {
      "wall": "livingroom1.jpg",
      "art": "sunset_painting.jpg",
      "frame": "gold_frame.png"   <- optional
    }

    Response:
      { "status": "success", "output_path": "/full/path/to/saved/image.jpg" }
      or
      { "status": "error", "message": "..." }
    """
    data = request.get_json(silent=True, force=True)
    if not data:
        return jsonify({"status": "error", "message": "Invalid or missing JSON body"}), 400

    wall_name = data.get("wall")
    art_name = data.get("art")
    frame_name = data.get("frame")  # optional

    if not wall_name or not art_name:
        return jsonify({"status": "error", "message": "'wall' and 'art' fields are required"}), 400

    try:
        wall_path = safe_static_path("walls", wall_name)
        art_path = safe_static_path("arts", art_name)
        frame_path = safe_static_path("frames", frame_name) if frame_name else None

        # Existence checks
        if not os.path.exists(wall_path):
            return jsonify({"status": "error", "message": f"Wall image not found: {wall_name}"}), 404
        if not os.path.exists(art_path):
            return jsonify({"status": "error", "message": f"Art image not found: {art_name}"}), 404
        if frame_path and not os.path.exists(frame_path):
            # fallback to None; run_pipeline handles missing frame
            frame_path = None

        # Run your pipeline (synchronous)
        output = system.run_pipeline(wall_path, art_path, frame_path)

        if output is None:
            return jsonify({"status": "error", "message": "Processing failed, check server logs."}), 500

        # Return absolute path saved by your pipeline
        return jsonify({"status": "success", "output_path": str(output)}), 200

    except ValueError as ve:
        return jsonify({"status": "error", "message": str(ve)}), 400
    except Exception as e:
        app.logger.exception("overlay_on_wall failed")
        return jsonify({"status": "error", "message": "Internal server error"}), 500


