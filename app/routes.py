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

@app.route("/recommend",methods=["POST"])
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

    frames_only, frames_with_mat = [], []
    random.shuffle(all_frames)

    for frame in all_frames:
        code = frame["code"]
        frame_rgb = frame.get("dominant_color", [120, 120, 120])
        face_width = frame.get("face_width_inch", 1.0)
        if isinstance(face_width, str):
            try:
                face_width = float(face_width)
            except:
                face_width = 1.0

        frame_path = "app" + frame["frame_path"]
        score = calculate_advanced_contrast_score(artwork_path, frame_rgb)["final_score"]

        # Frame only overlay
        img = overlay_artwork_on_frame(artwork_path, frame_path, face_width=face_width)
        path = os.path.join(UPLOAD_FOLDER, f"rec_{code}_frame.png")
        img.save(path)
        frames_only.append({
            "frame_code": frame["code"],
            "result_path": "/" + path.replace("app/", ""),
            "mat_color": None,
            "score": round(score, 3)
        })

        # Frame + Mat combinations
        for hex_color in mat_colors:
            mat_rgb = tuple(int(hex_color.lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
            mat_score = calculate_advanced_contrast_score(artwork_path, mat_rgb)["final_score"]
            cross_score = calculate_contrast_between_colors(mat_rgb, frame_rgb)
            combined = round((score + mat_score + cross_score) / 3, 3)

            img = overlay_artwork_on_frame(artwork_path, frame_path, face_width=face_width, mat_color=hex_color)
            mat_path = os.path.join(UPLOAD_FOLDER, f"rec_mat_{frame['code']}_{random.randint(1000,9999)}.png")
            img.save(mat_path)
            frames_with_mat.append({
                "frame_code": frame["code"],
                "result_path": "/" + mat_path.replace("app/", ""),
                "mat_color": hex_color,
                "score": combined
            })

    frames_only.sort(key=lambda x: x["score"], reverse=True)
    frames_with_mat.sort(key=lambda x: x["score"], reverse=True)

    random.shuffle(frames_only)
    random.shuffle(frames_with_mat)

    return jsonify({
        "frames_only": frames_only[:15],
        "frames_with_mat": frames_with_mat[:15]
    })
    # mat_colors = [
    # "#FDF9E5", "#FEF9D4", "#FEEABD", "#D5DAC0", "#C0D0DA", "#455EA1",
    # "#A1A1A1", "#858585", "#F7F7F7", "#FFD478", "#FFDFD8", "#CD4343",
    # "#F7C760", "#227429", "#EF5A00", "#7E4795", "#FFFFFF", "#000000"
    # ]
    # artwork_filename= request.form["artwork_filename"]
    # mat_toggle=request.form.get("with_mat","false")=="true"
    # artwork_path = os.path.join(UPLOAD_FOLDER, artwork_filename)

    # with open("app/static/data/frame_metadata.json", "r") as f:
    #     all_frames = json.load(f)["frames"]

    # results = {"frames_only": [], "frames_with_mat": []}
    # random.shuffle(all_frames)
    # for frame in all_frames:
    #     print(frame)
    #     frame_rgb = frame.get("dominant_color", [120, 120, 120])  # fallback
    #     base_score = calculate_advanced_contrast_score(artwork_path, frame_rgb)["final_score"]
    #     face_width = frame.get("face_width_inch")
    #     if face_width is None:
    #         print(f"[WARNING] Missing face_width_inch for frame {frame.get('code')}, defaulting to 1.0")
    #         face_width = 1.0
    #     frame_path = "app" + frame["frame_path"]
    #     # best_mat = None
    #     # best_combined_score = base_score
    #     output_img = overlay_artwork_on_frame(artwork_path, frame_path,face_width)
    #     frame_only_path = os.path.join(UPLOAD_FOLDER, f"rec_only_{frame['code']}_{random.randint(1000,9999)}.png")
    #     output_img.save(frame_only_path)
    #     results["frames_only"].append({
    #         "frame_code": frame["code"],
    #         "result_path": "/" + frame_only_path.replace("app/", ""),
    #         "mat_color": None,
    #         "score": round(base_score, 3)
    #     })
    #     # result = {
    #     #     "frame_code": frame["code"],
    #     #     "frame_path": frame["frame_path"],
    #     #     "score": base_score,
    #     # }
    #     if mat_toggle:
    #         # mat_scores = []
    #         for hex_color in mat_colors:
    #             mat_rgb = tuple(int(hex_color.lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
    #             # score_with_mat = calculate_advanced_contrast_score(artwork_path, mat_rgb)["final_score"]
    #             art_vs_mat = calculate_advanced_contrast_score(artwork_path, mat_rgb)["final_score"]
    #             # avg_score = round((base_score + score_with_mat) / 2, 2)
    #             mat_vs_frame = calculate_contrast_between_colors(mat_rgb, frame_rgb)
    #             avg_score = round((base_score + art_vs_mat + mat_vs_frame) / 3, 3)
    #             output_img = overlay_artwork_on_frame(artwork_path, frame_path,face_width, hex_color,50)
    #             mat_path = os.path.join(UPLOAD_FOLDER, f"rec_mat_{frame['code']}_{random.randint(1000,9999)}.png")
    #             output_img.save(mat_path)
    #             results["frames_with_mat"].append({
    #                 "frame_code": frame["code"],
    #                 "result_path": "/" + mat_path.replace("app/", ""),
    #                 "mat_color": hex_color,
    #                 "score": avg_score
    #             })


    #             # mat_scores.append((hex_color, avg_score))
    #         # best_mat, best_combined_score = max(mat_scores, key=lambda x: x[1])
    #         # mat_scores.sort(key=lambda x: x["combined_score"], reverse=True)
    #         # result["mat_recommendations"] = mat_scores[:3]
    #     # output_img = overlay_artwork_on_frame(
    #     #     artwork_path=artwork_path,
    #     #     frame_path=frame_path,
    #     #     mat_color=best_mat if mat_toggle else None,
    #     #     mat_thickness=50,
    #     #     face_width=face_width
    #     # )
    # results["frames_only"].sort(key=lambda x: x["score"], reverse=True)
    # results["frames_with_mat"].sort(key=lambda x: x["score"], reverse=True)
    #     # output_path = os.path.join(UPLOAD_FOLDER, f"rec_{frame['code']}_{random.randint(1000,9999)}.png")
    #     # output_img.save(output_path)

    #     # results.append({
    #     #     "frame_code": frame["code"],
    #     #     "frame_image": "/" + output_path.replace("app/", ""),
    #     #     "mat_color": best_mat,
    #     #     "score": round(best_combined_score, 2),
           
    #     # })

    # # top_recommendations=sorted(results,key=lambda x:x["score"],reverse=True)[:5]
    # return jsonify({
    #     "frames_only": results["frames_only"][:15],
    #     "frames_with_mat": results["frames_with_mat"][:15]
    # })
    # # return jsonify({"recommendations": top_recommendations})
       
@app.route("/upload-artwork", methods=["POST"])
def upload_artwork_file():
    image = request.files['artwork']
    filename = secure_filename(image.filename)
    path = os.path.join(UPLOAD_FOLDER, filename)
    image.save(path)
    return jsonify({"filename": filename})
