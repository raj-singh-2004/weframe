from flask import Flask,request,jsonify,render_template
from app.utils.color_extractor import (extract_dominant_colors,
                                       get_complementary_color,
                                       get_analogous_colors,
                                       get_triadic_colors,
                                       create_color_swatch,
                                       get_color_distance,
                                       )
from app.utils.contrast_scoring import calculate_advanced_contrast_score
from app.utils.frame_overlay import overlay_artwork_on_frame
from app.utils.contrast_scoring import calculate_contrast_between_colors
import os
import random
from werkzeug.utils import secure_filename
import json
from PIL import Image

app=Flask(__name__)


UPLOAD_FOLDER="app/static/uploads"
os.makedirs(UPLOAD_FOLDER,exist_ok=True)

@app.route("/",methods=["GET","POST"])
def index():
    with open("app/static/data/frame_metadata.json","r") as f:
        metadata=json.load(f)['frames']

        mat_colors = [
        {"name": "Warm white", "hex": "#FDF9E5"},
        {"name": "Buff", "hex": "#FEF9D4"},
        {"name": "Cream", "hex": "#FEEABD"},
        {"name": "Spring Green", "hex": "#D5DAC0"},
        {"name": "Blue Jay", "hex": "#C0D0DA"},
        {"name": "Royal Blue", "hex": "#455EA1"},
        {"name": "Soft Gray", "hex": "#A1A1A1"},
        {"name": "Dark Grey", "hex": "#858585"},
        {"name": "Light Silver", "hex": "#F7F7F7"},
        {"name": "Light Gold", "hex": "#FFD478"},
        {"name": "Ice Pink", "hex": "#FFDFD8"},
        {"name": "Red", "hex": "#CD4343"},
        {"name": "Yellow", "hex": "#F7C760"},
        {"name": "Green", "hex": "#227429"},
        {"name": "Orange", "hex": "#EF5A00"},
        {"name": "Purple", "hex": "#7E4795"},
        {"name": "White", "hex": "#FFFFFF"},
        {"name": "Black", "hex": "#000000"},
    ]
    return render_template("index.html",frames=metadata,mats=mat_colors)

@app.route("/process",methods=["POST"])
def process_artwork():
    image=request.files['artwork']
    selected_code=request.form['frame_code']
    mat_color=request.form.get("mat_color",None)
    mat_thickness=int(request.form.get('mat_thickness',50))

    with open("app/static/data/frame_metadata.json","r") as f:
        frames=json.load(f)['frames']
    
    frame=next((f for f in frames if f["code"]==selected_code),None)
    if not frame:
        return jsonify({"error":"Frame code not found"}),404

    frame_path="app"+frame["frame_path"]
    face_width=frame["face_width_inch"]

    filename = secure_filename(image.filename)
    image_path = os.path.join(UPLOAD_FOLDER, filename)
    image.save(image_path)

    result = overlay_artwork_on_frame(
        artwork_path=image_path,
        frame_path=frame_path,
        mat_color=None if mat_color == "None" else mat_color,
        mat_thickness=mat_thickness,
        face_width=face_width
    )

    result_path=os.path.join(UPLOAD_FOLDER,"result.png")
    result.save(result_path)

    # mockups=[
    #     ('bedroom_01_blank.jpeg',"output/preview_bedroom.png"),
    #     ('cafe_01_blank.png',"output/preview_cafe.png"),
    #     ('livingroom_1_blank.png',"output/preview_livingroom.png"),
    #     ('studyroom_01_blank.png',"output/preview_studyroom.png"),
    # ]

    with open("app/static/data/mockups.json") as f:
        mockups=json.load(f)["mockups"]

    art_img=Image.open(result_path).convert("RGBA")
    preview_urls={}

    for mockup_file,config  in mockups.items():
        bg_path=f"app/static/mockups_720/{mockup_file}"
        bg_img=Image.open(bg_path).convert("RGBA")

        target_w = config["x2"] - config["x1"]
        scale = target_w / art_img.width
        target_h = int(art_img.height * scale)
        art_resized = art_img.resize((target_w, target_h), Image.LANCZOS)

        # x=(bg_img.width-art_resized.width)//2
        # y=(bg_img.height-art_resized.height)//2

        bg_img.paste(art_resized,(config["x1"], config["y1"]),mask=art_resized)

        output_path = f"app/static/uploads/{config['output']}"
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        bg_img.save(output_path)

        key = config['output'].split('/')[-1].split('.')[0]
        preview_urls[key] = f"/static/uploads/{config['output']}"
    preview_urls["framed_artwork"] = "/static/uploads/result.png"
    return jsonify({"previews": preview_urls,"filename":filename})

@app.route("/extract-colors",methods=['POST'])
def extract_colors():
    if 'image' not in request.files:
        return jsonify({'error':'No image uploads'}),400
    
    image=request.files['image']
    filename=secure_filename(image.filename)
    filepath=os.path.join("uploads",filename)
    os.makedirs('uploads',exist_ok=True)
    image.save(filepath)

    dominant_colors=extract_dominant_colors(filepath)
    complementary=[get_complementary_color(c) for c in dominant_colors]
    analogous=[get_analogous_colors(c) for c in dominant_colors]
    triadic=[get_triadic_colors(c) for c in dominant_colors]
    swatch_base64=create_color_swatch(dominant_colors)
    

    os.remove(filepath)

    return jsonify({"dominant_colors":dominant_colors,
                    "complementary_colors":complementary,
                    "analogous_color":analogous,
                    "triadic_colors":triadic,
                    "swatch_base64":swatch_base64
                    })


@app.route("/score-contrast", methods=["POST"])
def score_contrast():
    if 'image' not in request.files or 'frame_color' not in request.form:
        return jsonify({"error": "Missing image or frame_color"}), 400

    image = request.files['image']
    frame_color = request.form['frame_color']  
    
    try:
        frame_rgb = list(map(int, frame_color.split(",")))
    except:
        return jsonify({"error": "Invalid frame_color format. Use 'R,G,B'."}), 400

    filename = secure_filename(image.filename)
    filepath = os.path.join("uploads", filename)
    os.makedirs("uploads", exist_ok=True)
    image.save(filepath)

    try:
        result = calculate_advanced_contrast_score(filepath, frame_rgb)
        compatibility = "Compatible" if result["final_score"] >= 0.4 else "Not Compatible"
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        os.remove(filepath)

    return jsonify({
        "final_score": result["final_score"],
        "compatibility": compatibility,
        "lightness_weight": result["lightness_weight"],
        "hue_weight": result["hue_weight"],
        "saturation_weight": result["saturation_weight"],
        "art_theory_adjustments": result["art_theory_adjustments"],
        "dominant_colors_used": result["dominant_colors_used"]
    })
@app.route("/upload_artwork_only", methods=["POST"])
def upload_artwork_only():
    image = request.files["artwork"]
    filename = secure_filename(image.filename)
    img_path = os.path.join(UPLOAD_FOLDER, filename)
    image.save(img_path)
    return jsonify({"filename": filename})

# @app.route("/recommend", methods=["POST"])
# def recommend_frames():
#     mat_colors = [
#         "#FDF9E5", "#FEF9D4", "#FEEABD", "#D5DAC0", "#C0D0DA", "#455EA1",
#         "#A1A1A1", "#858585", "#F7F7F7", "#FFD478", "#FFDFD8", "#CD4343",
#         "#F7C760", "#227429", "#EF5A00", "#7E4795", "#FFFFFF", "#000000"
#     ]

#     artwork_filename = request.form["artwork_filename"]
#     artwork_path = os.path.join(UPLOAD_FOLDER, artwork_filename)

#     with open("app/static/data/frame_metadata.json", "r") as f:
#         all_frames = json.load(f)["frames"]

#     frames_only = []
#     frames_with_mat = []
#     frame_scores = []
#     best_mat_combos = []

#     for frame in all_frames:
#         frame_rgb = frame.get("dominant_color", [120, 120, 120])
#         face_width = float(frame.get("face_width_inch", 1.0))
#         frame_path = "app" + frame["frame_path"]

#         frame_score = calculate_advanced_contrast_score(artwork_path, frame_rgb)["final_score"]
#         frame_scores.append((frame, frame_score))

#         best_mat = None
#         best_score = 0

#         for hex_color in mat_colors:
#             mat_rgb = tuple(int(hex_color.lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
#             mat_score = calculate_advanced_contrast_score(artwork_path, mat_rgb)["final_score"]
#             cross_score = calculate_contrast_between_colors(mat_rgb, frame_rgb)
#             combined_score = round((frame_score + mat_score + cross_score) / 3, 3)

#             if combined_score > best_score:
#                 best_score = combined_score
#                 best_mat = hex_color

#         best_mat_combos.append((frame, best_mat, best_score))

#     # Top 15 frame-only suggestions
#     top_frames = sorted(frame_scores, key=lambda x: x[1], reverse=True)[:15]

#     # Top 15 frame+mat (with diverse mat colors)
#     from collections import defaultdict

#     seen_mats = set()
#     unique_mat_recs = []
#     for frame, mat_color, score in best_mat_combos:
#         if mat_color not in seen_mats:
#             seen_mats.add(mat_color)
#             unique_mat_recs.append((frame, mat_color, score))
#         if len(unique_mat_recs) >= 15:
#             break


#     # Generate final images
#     for frame, score in top_frames:
#         frame_path = "app" + frame["frame_path"]
#         img = overlay_artwork_on_frame(
#             artwork_path=artwork_path,
#             frame_path=frame_path,
#             face_width=frame.get("face_width_inch", 1.0)
#         )
#         result_path = os.path.join(UPLOAD_FOLDER, f"rec_{frame['code']}_frame.png")
#         img.save(result_path)
#         frames_only.append({
#             "frame_code": frame["code"],
#             "result_path": "/" + result_path.replace("app/", ""),
#             "mat_color": None,
#             "score": round(score, 3)
#         })

#     for frame, mat_color, score in unique_mat_recs:
#         frame_path = "app" + frame["frame_path"]
#         img = overlay_artwork_on_frame(
#             artwork_path=artwork_path,
#             frame_path=frame_path,
#             face_width=frame.get("face_width_inch", 1.0),
#             mat_color=mat_color,
#             mat_thickness=50
#         )
#         mat_path = os.path.join(UPLOAD_FOLDER, f"rec_mat_{frame['code']}_{random.randint(1000,9999)}.png")
#         img.save(mat_path)
#         frames_with_mat.append({
#             "frame_code": frame["code"],
#             "result_path": "/" + mat_path.replace("app/", ""),
#             "mat_color": mat_color,
#             "score": round(score, 3)
#         })

#     random.shuffle(frames_only)
#     random.shuffle(frames_with_mat)

#     return jsonify({
#         "frames_only": frames_only[:15],
#         "frames_with_mat": frames_with_mat[:15]
#     })
 ### 2   
# @app.route("/recommend", methods=["POST"])
# def recommend_frames():
#     mat_colors = [
#         "#FDF9E5", "#FEF9D4", "#FEEABD", "#D5DAC0", "#C0D0DA", "#455EA1",
#         "#A1A1A1", "#858585", "#F7F7F7", "#FFD478", "#FFDFD8", "#CD4343",
#         "#F7C760", "#227429", "#EF5A00", "#7E4795", "#FFFFFF", "#000000"
#     ]

#     artwork_filename = request.form["artwork_filename"]
#     artwork_path = os.path.join(UPLOAD_FOLDER, artwork_filename)

#     with open("app/static/data/frame_metadata.json", "r") as f:
#         all_frames = json.load(f)["frames"]

#     frames_only = []
#     frames_with_mat = []
#     frame_scores = []
#     best_mat_combos = []

#     for frame in all_frames:
#         frame_rgb = frame.get("dominant_color", [120, 120, 120])
#         face_width = float(frame.get("face_width_inch", 1.0))
#         frame_path = "app" + frame["frame_path"]

#         frame_score = calculate_advanced_contrast_score(artwork_path, frame_rgb)["final_score"]
#         frame_scores.append((frame, frame_score))

#         best_mat = None
#         best_score = 0

#         for hex_color in mat_colors:
#             mat_rgb = tuple(int(hex_color.lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
#             mat_score = calculate_advanced_contrast_score(artwork_path, mat_rgb)["final_score"]
#             cross_score = calculate_contrast_between_colors(mat_rgb, frame_rgb)
#             combined_score = round((frame_score + mat_score + cross_score) / 3, 3)

#             if combined_score > best_score:
#                 best_score = combined_score
#                 best_mat = hex_color

#         best_mat_combos.append((frame, best_mat, best_score))

#     # Top 15 frame-only suggestions
#     top_frames = sorted(frame_scores, key=lambda x: x[1], reverse=True)[:15]

#     # Top 15 frame+mat combos (no mat color uniqueness restriction)
#     top_mats = sorted(best_mat_combos, key=lambda x: x[2], reverse=True)[:15]

#     # Generate final images
#     for frame, score in top_frames:
#         frame_path = "app" + frame["frame_path"]
#         img = overlay_artwork_on_frame(
#             artwork_path=artwork_path,
#             frame_path=frame_path,
#             face_width=frame.get("face_width_inch", 1.0)
#         )
#         result_path = os.path.join(UPLOAD_FOLDER, f"rec_{frame['code']}_frame.png")
#         img.save(result_path)
#         frames_only.append({
#             "frame_code": frame["code"],
#             "result_path": "/" + result_path.replace("app/", ""),
#             "mat_color": None,
#             "score": round(score, 3)
#         })

#     for frame, mat_color, score in top_mats:
#         frame_path = "app" + frame["frame_path"]
#         img = overlay_artwork_on_frame(
#             artwork_path=artwork_path,
#             frame_path=frame_path,
#             face_width=frame.get("face_width_inch", 1.0),
#             mat_color=mat_color,
#             mat_thickness=50
#         )
#         mat_path = os.path.join(UPLOAD_FOLDER, f"rec_mat_{frame['code']}_{random.randint(1000,9999)}.png")
#         img.save(mat_path)
#         frames_with_mat.append({
#             "frame_code": frame["code"],
#             "result_path": "/" + mat_path.replace("app/", ""),
#             "mat_color": mat_color,
#             "score": round(score, 3)
#         })

#     random.shuffle(frames_only)
#     random.shuffle(frames_with_mat)

#     return jsonify({
#         "frames_only": frames_only[:15],
#         "frames_with_mat": frames_with_mat[:15]
#     })
@app.route("/recommend", methods=["POST"])
def recommend_frames():
    mat_colors = [
        "#FDF9E5", "#FEF9D4", "#FEEABD", "#D5DAC0", "#C0D0DA", "#455EA1",
        "#A1A1A1", "#858585", "#F7F7F7", "#FFD478", "#FFDFD8", "#CD4343",
        "#F7C760", "#227429", "#EF5A00", "#7E4795", "#FFFFFF", "#000000"
    ]

    artwork_filename = request.form["artwork_filename"]
    artwork_path = os.path.join(UPLOAD_FOLDER, artwork_filename)

    with open("app/static/data/frame_metadata.json", "r") as f:
        all_frames = json.load(f)["frames"]

    frames_only = []
    frames_with_mat = []
    frame_scores = []
    all_mat_scores = []

    for frame in all_frames:
        frame_rgb = frame.get("dominant_color", [120, 120, 120])
        face_width = float(frame.get("face_width_inch", 1.0))
        frame_path = "app" + frame["frame_path"]

        # Frame-only score
        frame_score = calculate_advanced_contrast_score(artwork_path, frame_rgb)["final_score"]
        frame_scores.append((frame, frame_score))

        # Score each mat with this frame
        for hex_color in mat_colors:
            mat_rgb = tuple(int(hex_color.lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
            mat_score = calculate_advanced_contrast_score(artwork_path, mat_rgb)["final_score"]
            cross_score = calculate_contrast_between_colors(mat_rgb, frame_rgb)
            combined = round((frame_score + mat_score + cross_score) / 3, 3)
            all_mat_scores.append((frame, hex_color, combined))

    # Select top 15 frame-only results
    top_frames = sorted(frame_scores, key=lambda x: x[1], reverse=True)[:15]

    # Select top 15 frame+mat combinations with unique mat colors first
    from collections import defaultdict

    seen_mat_colors = set()
    diverse_mats = []
    all_mat_scores_sorted = sorted(all_mat_scores, key=lambda x: x[2], reverse=True)

    for frame, mat_color, score in all_mat_scores_sorted:
        if mat_color not in seen_mat_colors:
            diverse_mats.append((frame, mat_color, score))
            seen_mat_colors.add(mat_color)
        if len(diverse_mats) == 15:
            break

    # If we still don't have 15, allow repeats
    if len(diverse_mats) < 15:
        remaining = 15 - len(diverse_mats)
        already_used = {(f["code"], c) for f, c, _ in diverse_mats}
        for frame, mat_color, score in all_mat_scores_sorted:
            key = (frame["code"], mat_color)
            if key not in already_used:
                diverse_mats.append((frame, mat_color, score))
                if len(diverse_mats) == 15:
                    break

    # Generate frame-only results
    for frame, score in top_frames:
        frame_path = "app" + frame["frame_path"]
        img = overlay_artwork_on_frame(
            artwork_path=artwork_path,
            frame_path=frame_path,
            face_width=frame.get("face_width_inch", 1.0)
        )
        result_path = os.path.join(UPLOAD_FOLDER, f"rec_{frame['code']}_frame.png")
        img.save(result_path)
        frames_only.append({
            "frame_code": frame["code"],
            "result_path": "/" + result_path.replace("app/", ""),
            "mat_color": None,
            "score": round(score, 3)
        })

    # Generate frame+mat results
    for frame, mat_color, score in diverse_mats:
        frame_path = "app" + frame["frame_path"]
        img = overlay_artwork_on_frame(
            artwork_path=artwork_path,
            frame_path=frame_path,
            face_width=frame.get("face_width_inch", 1.0),
            mat_color=mat_color,
            mat_thickness=50
        )
        mat_path = os.path.join(UPLOAD_FOLDER, f"rec_mat_{frame['code']}_{random.randint(1000,9999)}.png")
        img.save(mat_path)
        frames_with_mat.append({
            "frame_code": frame["code"],
            "result_path": "/" + mat_path.replace("app/", ""),
            "mat_color": mat_color,
            "score": round(score, 3)
        })

    random.shuffle(frames_only)
    random.shuffle(frames_with_mat)

    return jsonify({
        "frames_only": frames_only,
        "frames_with_mat": frames_with_mat
    })

@app.route("/upload-artwork", methods=["POST"])
def upload_artwork_file():
    image = request.files['artwork']
    filename = secure_filename(image.filename)
    path = os.path.join(UPLOAD_FOLDER, filename)
    image.save(path)
    return jsonify({"filename": filename})
