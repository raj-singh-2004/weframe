from flask import Flask,request,jsonify
from app.utils.color_extractor import (extract_dominant_colors,
                                       get_complementary_color,
                                       get_analogous_colors,
                                       get_triadic_colors,
                                       create_color_swatch
                                       )
from app.utils.contrast_scoring import calculate_advanced_contrast_score
import os
from werkzeug.utils import secure_filename

app=Flask(__name__)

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
