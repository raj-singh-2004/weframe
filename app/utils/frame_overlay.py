from PIL import Image

def overlay_artwork_on_frame(artwork_path,frame_path,mat_color=None,mat_thickness=50):
    frame=Image.open(frame_path).convert("RGBA")
   
    artwork=Image.open(artwork_path).convert("RGBA")

    frame_w,frame_h=frame.size
    
    safe_margin=218
    safe_x0, safe_y0 = safe_margin, safe_margin
    safe_x1, safe_y1 = frame_w - safe_margin, frame_h - safe_margin
    safe_width = safe_x1 - safe_x0
    safe_height = safe_y1 - safe_y0
    artwork_resized = artwork.resize(
        (safe_width - 2 * mat_thickness, safe_height - 2 * mat_thickness)
    )

    if mat_color:
        mat = Image.new("RGBA", (safe_width, safe_height), mat_color)
        mat.paste(artwork_resized, (mat_thickness, mat_thickness))
       
        mat.paste(artwork_resized,(mat_thickness,mat_thickness))
       
        combined=mat
    else:
        combined=artwork.resize((safe_width,safe_height))

    
    frame.paste(combined,(safe_x0,safe_y0),combined)
    frame.show()
    return frame

if __name__=="__main__":
    overlay_artwork_on_frame("C:\\projects\\AI WebFraming\\HSGIT\\WeFraming-AI\\sample_images\\sample1.jpg","C:\\projects\\AI WebFraming\\HSGIT\\WeFraming-AI\\app\\static\\frames\\10948 _wide contemporary silver _.png")