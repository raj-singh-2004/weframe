import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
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

app = Flask(__name__)
UPLOAD_FOLDER = "app/static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def extract_dominant_color_from_url(url):
    try:
        if not url.startswith("http://") and not url.startswith("https://"):
            base_url = "http://localhost:5000"
            url = base_url + url
        response = requests.get(url)
        img = Image.open(BytesIO(response.content)).convert("RGB")
        temp_file = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        img.save(temp_file.name)
        return extract_dominant_colors(temp_file.name, k=1)[0]
    except Exception as e:
        print(f"Error extracting from {url}: {e}")
        return [120, 120, 120]

import colorsys
import numpy as np

def estimate_lighting_temperature(rgb):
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
    def is_black(rgb): return all(v < 50 for v in rgb)
    def is_white(rgb): return all(v > 205 for v in rgb)
    if is_black(frame_rgb) and is_black(wall_rgb):
        return -0.2
    if is_white(frame_rgb) and is_white(wall_rgb):
        return -0.2
    
    similarity = cosine_similarity(frame_rgb, wall_rgb)
    if similarity > 0.95:
        return -0.15
    elif similarity > 0.85:
        return -0.08
    return 0.0

def compute_combo(frame, frame_rgb, aesthetic_score, mat_hex, artwork_path, budget_score, aesthetic_weight, budget_weight):
    mat_rgb = tuple(int(mat_hex.lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
    mat_score = calculate_advanced_contrast_score(artwork_path, mat_rgb)["final_score"]
    cross_score = calculate_contrast_between_colors(mat_rgb, frame_rgb)
    avg_aesthetic = (aesthetic_score + mat_score + cross_score) / 3
    final_score = (avg_aesthetic * aesthetic_weight) + (budget_score * budget_weight)
    return (frame, mat_hex, round(final_score, 3))

@app.route("/upload-artwork", methods=["POST"])
def upload_artwork_file():
    image = request.files["artwork"]
    filename = secure_filename(image.filename)
    path = os.path.join(UPLOAD_FOLDER, filename)
    image.save(path)
    return jsonify({"filename": filename})

# @app.route("/recommend", methods=["POST"])
# def recommend_frames():
#     artwork_filename = request.form["artwork_filename"]
#     artwork_path = os.path.join(UPLOAD_FOLDER, artwork_filename)

#     frame_list = json.loads(request.form["frame_list"])
#     mat_list = json.loads(request.form["mat_list"])

#     # Budget level logic
#     budget_level = request.form.get("budget_level", "mid")
#     weight_map = {
#         "high": (0.9, 0.1),  # aesthetic priority
#         "mid":  (0.5, 0.5),
#         "low":  (0.2, 0.8)   # budget priority
#     }
#     aesthetic_weight, budget_weight = weight_map.get(budget_level, (0.5, 0.5))

#     prices = [frame.get("price", 0) for frame in frame_list]
#     max_price = max(prices) if prices else 1

#     frames_only = []
#     frames_with_mat = []
#     frame_scores = []
#     all_mat_scores = []

#     start = time.time()

#     with ProcessPoolExecutor() as executor:
#         mat_futures = []

#         for frame in frame_list:
#             corner_url = frame.get("frame_corner_url", "")
#             frame_rgb = extract_dominant_color_from_url(corner_url)

#             price = frame.get("price", 0)
#             aesthetic_score = calculate_advanced_contrast_score(artwork_path, frame_rgb)["final_score"]
#             budget_score = 1 - (price / max_price if max_price else 0)

#             final_score = (aesthetic_score * aesthetic_weight) + (budget_score * budget_weight)
#             frame_scores.append((frame, final_score, price))

#             for mat in mat_list:
#                 mat_hex = mat["hex"]
#                 mat_futures.append(executor.submit(
#                     compute_combo,
#                     frame, frame_rgb, aesthetic_score, mat_hex, artwork_path,
#                     budget_score, aesthetic_weight, budget_weight
#                 ))

#         for future in mat_futures:
#             all_mat_scores.append(future.result())

#     top_frames = sorted(frame_scores, key=lambda x: x[1], reverse=True)[:100]

#     seen = set()
#     diverse_mats = []
#     remaining_mats = []

#     for frame, mat_color, score in sorted(all_mat_scores, key=lambda x: x[2], reverse=True):
#         if mat_color not in seen:
#             diverse_mats.append((frame, mat_color, score))
#             seen.add(mat_color)
#         else:
#             remaining_mats.append((frame, mat_color, score))

#         if len(diverse_mats) == 50:
#             break

#     for item in remaining_mats:
#         if len(diverse_mats) + len(frames_with_mat) >= 100:
#             break
#         diverse_mats.append(item)

#     for frame, score, price in top_frames:
#         frames_only.append({
#             "frame_code": frame["frame_code"],
#             "frame_name": frame["frame_name"],
#             "frame_image_url": frame["frame_image_url"],
#             "face_width_inch": frame.get("face_width_inch", 1.0),
#             "mat_color": None,
#             "score": round(score, 3),
#             "price": round(price, 2),
#             "artwork_url": f"/static/uploads/{artwork_filename}"
#         })

#     for frame, mat_color, score in diverse_mats:
#         mat_entry = next((m for m in mat_list if m["hex"] == mat_color), None)
#         price = frame.get("price", 0)
#         frames_with_mat.append({
#             "frame_code": frame["frame_code"],
#             "frame_name": frame["frame_name"],
#             "frame_image_url": frame["frame_image_url"],
#             "face_width_inch": frame.get("face_width_inch", 1.0),
#             "mat_color": mat_color,
#             "mat_name": mat_entry.get("name", "Unknown") if mat_entry else "Unknown",
#             "mat_preview_url": mat_entry.get("preview_url", None) if mat_entry else None,
#             "score": round(score, 3),
#             "price": round(price, 2),
#             "artwork_url": f"/static/uploads/{artwork_filename}"
#         })

#     print(f"Recommendation computed in {round(time.time() - start, 2)}s")

#     return jsonify({
#         "frames_only": frames_only,
#         "frames_with_mat": frames_with_mat
#     })

@app.route("/recommend", methods=["POST"])
def recommend_frames():
    artwork_filename = request.form["artwork_filename"]
    artwork_path = os.path.join(UPLOAD_FOLDER, artwork_filename)

    frame_list = json.loads(request.form["frame_list"])
    mat_list = json.loads(request.form["mat_list"])

    # Budget level logic
    budget_level = request.form.get("budget_level", "mid")
    weight_map = {
        "high": (0.9, 0.1),
        "mid":  (0.5, 0.5),
        "low":  (0.2, 0.8)
    }
    aesthetic_weight, budget_weight = weight_map.get(budget_level, (0.5, 0.5))

    # Handle wall image if provided
    wall_rgb = [120, 120, 120]  # default neutral color
    if "wall_image" in request.files:
        wall_image = request.files["wall_image"]
        wall_filename = secure_filename(wall_image.filename)
        wall_path = os.path.join(UPLOAD_FOLDER, wall_filename)
        wall_image.save(wall_path)
        try:

            wall_rgb = extract_dominant_colors(wall_path, k=1)[0]
        except Exception as e:
            print(f"Error extracting dominant color from wall image: {e}")
            wall_rgb = [120, 120, 120]
        lighting_type = estimate_lighting_temperature(wall_rgb)
        print(f"Estimated lighting type: {lighting_type}")

    prices = [frame.get("price", 0) for frame in frame_list]
    max_price = max(prices) if prices else 1

    frames_only = []
    frames_with_mat = []
    frame_scores = []
    all_mat_scores = []

    start = time.time()

    with ThreadPoolExecutor() as executor:
        mat_futures = []

        for frame in frame_list:
            corner_url = frame.get("frame_corner_url", "")
            frame_rgb = extract_dominant_color_from_url(corner_url)

            price = frame.get("price", 0)
            aesthetic_score = calculate_advanced_contrast_score(artwork_path, frame_rgb)["final_score"]
            wall_penalty = penalize_if_wall_conflict(frame_rgb, wall_rgb)
            aesthetic_score += wall_penalty

            budget_score = 1 - (price / max_price if max_price else 0)
            final_score = (aesthetic_score * aesthetic_weight) + (budget_score * budget_weight)

            frame_scores.append((frame, final_score, price))

            for mat in mat_list:
                mat_hex = mat["hex"]
                mat_futures.append(executor.submit(
                    compute_combo,
                    frame, frame_rgb, aesthetic_score, mat_hex, artwork_path,
                    budget_score, aesthetic_weight, budget_weight
                ))

        for future in mat_futures:
            all_mat_scores.append(future.result())

    top_frames = sorted(frame_scores, key=lambda x: x[1], reverse=True)[:100]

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

    for item in remaining_mats:
        if len(diverse_mats) + len(frames_with_mat) >= 100:
            break
        diverse_mats.append(item)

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

    return jsonify({
        "frames_only": frames_only,
        "frames_with_mat": frames_with_mat
    })
