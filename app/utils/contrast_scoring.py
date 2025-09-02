from colorsys import rgb_to_hls
from app.utils.color_extractor import (extract_dominant_colors,
                                       is_analogous,
                                       is_complementary,
                                       is_triadic,
                                       cosine_similarity)
import numpy as np


def calculate_advanced_contrast_score(image_path,frame_rgb):
    dominant_colors=extract_dominant_colors(image_path)
    frame_hls=rgb_to_hls(*[x/255 for x in frame_rgb])
    total_contrast=0
    art_theory_boost=0

    for color in dominant_colors:
        color_hls=rgb_to_hls(*[x/255 for x in color])

        lightness_diff=abs(color_hls[1]-frame_hls[1])
        hue_diff = min(abs(color_hls[0] - frame_hls[0]), 1 - abs(color_hls[0] - frame_hls[0]))  # hue is circular
        saturation_diff = abs(color_hls[2] - frame_hls[2])

        contrast_score = 0.4 * lightness_diff + 0.4 * hue_diff + 0.2 * saturation_diff
        if is_complementary(color, frame_rgb):
            contrast_score += 0.5
        elif is_triadic(color, frame_rgb):
            contrast_score += 0.3
        elif is_analogous(color, frame_rgb):
            contrast_score -= 0.2
        total_contrast += contrast_score
    final_score=total_contrast/len(dominant_colors)
    return {
        "final_score": round(final_score, 2),
        "lightness_weight": 0.4,
        "hue_weight": 0.4,
        "saturation_weight": 0.2,
        "art_theory_adjustments": {
            "complementary": "adds +0.5",
            "triadic": "adds +0.3",
            "analogous": "subtracts -0.2"
        },
        "dominant_colors_used": dominant_colors
    }


# def calculate_contrast_score(image_path,frame_rgb):
#     dominant_colors=extract_dominant_colors(image_path)
#     frame_hls= rgb_to_hls(*[x/255 for x in frame_rgb])
#     total_score=0
#     for color in dominant_colors:
#         img_hls=rgb_to_hls(*[x/255 for x in color])

#         diff_l=abs(img_hls[1] -frame_hls[1])
#         diff_h=abs(img_hls[0]-frame_hls[0])
#         diff_s=abs(img_hls[2]-frame_hls[2])

#         total_score+=0.5*diff_l+0.3*diff_h+0.2*diff_s

#     avg_score=total_score/len(dominant_colors)
#     return round(avg_score,3)


# def score_frame_compatibility(artwork_path,frame_rgb):
#     dominant_colors=extract_dominant_colors(artwork_path)
#     score=0
#     for color in dominant_colors:
#         if is_analogous(color,frame_rgb):
#             score+=0.7
#         elif is_complementary(color,frame_rgb):
#             score+=1.0
#         elif is_triadic(color,frame_rgb):
#             score+=0.9

#     return round(score/len(dominant_colors),2)




def calculate_contrast_between_colors(rgb1, rgb2):
    
    try:
        similarity = cosine_similarity(rgb1, rgb2)
        return 1 - similarity  # higher is more contrast
    except:
        return 0.0  # fallback for invalid inputs
