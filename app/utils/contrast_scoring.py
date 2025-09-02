from colorsys import rgb_to_hls
from app.utils.color_extractor import (extract_dominant_colors,
                                       is_analogous,
                                       is_complementary,
                                       is_triadic,
                                       cosine_similarity)
import numpy as np


def calculate_advanced_contrast_score(image_path,frame_rgb):
    """
    Calculates a weighted contrast score between an artwork and a frame color.
    - Uses HLS space to evaluate differences in lightness, hue, and saturation.
    - Applies boosts/penalties based on color theory (complementary adds, analogous subtracts, etc.)
    - Returns final score along with debug info (weights and dominant colors used).
    """
    dominant_colors=extract_dominant_colors(image_path) # Get artwork's dominant colors
    frame_hls=rgb_to_hls(*[x/255 for x in frame_rgb])  # Convert frame color to HLS
    total_contrast=0
    art_theory_boost=0

    for color in dominant_colors:
        color_hls=rgb_to_hls(*[x/255 for x in color]) # Convert color to HLS
        # Perceptual differences in HLS channels
        lightness_diff=abs(color_hls[1]-frame_hls[1])
        hue_diff = min(abs(color_hls[0] - frame_hls[0]), 1 - abs(color_hls[0] - frame_hls[0]))  # hue is circular
        saturation_diff = abs(color_hls[2] - frame_hls[2])

        # Weighted contrast formula
        contrast_score = 0.4 * lightness_diff + 0.4 * hue_diff + 0.2 * saturation_diff
        
        # Apply color theory-based bonus/penalty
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


def calculate_contrast_between_colors(rgb1, rgb2):
    """
    Calculates contrast between two RGB colors using cosine similarity.
    - High similarity → low contrast
    - Low similarity → high contrast
    Returns a score between 0 and 1 (higher = more contrast)
    """
    try:
        similarity = cosine_similarity(rgb1, rgb2)
        return 1 - similarity  # higher is more contrast
    except:
        return 0.0  # fallback for invalid inputs
