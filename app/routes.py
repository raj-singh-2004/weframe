from flask import Flask,request,jsonify,render_template
from app.utils.color_extractor import (extract_dominant_colors,
                                       get_complementary_color,
                                       get_analogous_colors,
                                       get_triadic_colors,
                                       create_color_swatch
                                       )
from app.utils.contrast_scoring import calculate_advanced_contrast_score
from app.utils.frame_overlay import overlay_artwork_on_frame
import os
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

    mockups=[
        ('bedroom_01_blank.jpeg',"output/preview_bedroom.png"),
        ('cafe_01_blank.png',"output/preview_cafe.png"),
        ('livingroom_1_blank.png',"output/preview_livingroom.png"),
        ('studyroom_01_blank.png',"output/preview_studyroom.png"),
    ]

    art_img=Image.open(result_path).convert("RGBA")
    preview_urls={}

    for mockup_file,output_file in mockups:
        bg_path=f"app/static/mockups/{mockup_file}"
        bg_img=Image.open(bg_path).convert("RGBA")

        new_w=int(bg_img.width*0.3)
        scale=new_w/art_img.width
        new_h=int(art_img.height*scale)
        art_resized=art_img.resize((new_w,new_h),Image.LANCZOS)

        x=(bg_img.width-art_resized.width)//2
        y=(bg_img.height-art_resized.height)//2

        bg_img.paste(art_resized,(x,y),mask=art_resized)

        output_path = f"app/static/uploads/{output_file}"
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        bg_img.save(output_path)

        key = output_file.split('/')[-1].split('.')[0]
        preview_urls[key] = f"/static/uploads/{output_file}"
    preview_urls["framed_artwork"] = "/static/uploads/result.png"
    return jsonify({"previews": preview_urls})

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
