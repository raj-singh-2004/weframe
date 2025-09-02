from PIL import Image,ImageOps,ImageFilter
import json
import os

# Conversion factor for converting inches to pixels (used for face width)
INCH_TO_PX = 50

def overlay_artwork_on_frame(artwork_path,frame_path,face_width=1.0,frame_code='',mat_color=None,mat_thickness=50,float_on_mat=False,lifted=False):
    """
    Places the artwork inside a frame image, with optional mat color and visual effects.

    Parameters:
    - artwork_path: Path to the user-uploaded artwork
    - frame_path: Path to the frame PNG (400x400 or resized)
    - face_width: The frame's visible thickness (in inches, converted to pixels)
    - frame_code: Code to save the generated image
    - mat_color: Optional mat RGB tuple (e.g., (255,255,255))
    - mat_thickness: Thickness of mat area in pixels
    - float_on_mat: Whether the artwork should "float" within the mat
    - lifted: Whether to simulate a shadow to make the art look lifted

    Returns:
    - A PIL Image object with the final composite
    """

    # Load frame and artwork images
    frame=Image.open(frame_path).convert("RGBA")
    artwork=Image.open(artwork_path).convert("RGBA")

    # Ensure frame is 400x400 pixels
    if frame.size!=(400,400):
        frame=frame.resize((400,400))
    print(frame.size)
    frame_w,frame_h=frame.size
    
    # Calculate safe area inside the frame (subtracting face width)
    safe_margin=int(face_width*INCH_TO_PX)
    safe_x0, safe_y0 = safe_margin, safe_margin
    safe_x1, safe_y1 = frame_w - safe_margin, frame_h - safe_margin
    safe_width = safe_x1 - safe_x0
    safe_height = safe_y1 - safe_y0

    if safe_width <= 0 or safe_height <= 0:
        raise ValueError("Safe area is too small. Check face_width_inch or image size.")
    
    # Compute base artwork size after mat thickness and float margin
    base_artwork_size=safe_width-2*mat_thickness
    float_padding=10 if float_on_mat else 0
    artwork_size = base_artwork_size - 2 * float_padding

    # Resize artwork to fit the available area
    artwork_resized= artwork.resize((artwork_size,artwork_size))
   
    output_folder=f'../static/frame_400'
    os.makedirs(output_folder,exist_ok=True)
    artwork_to_place = artwork_resized

    # If mat color is used, create mat canvas
    if mat_color:
        mat = Image.new("RGBA", (safe_width, safe_height), mat_color)
        if float_on_mat:
            print("float_on_mat here")
            # Create transparent padding area around artwork to simulate floating
            float_border = Image.new("RGBA", (artwork_size + 2 * float_padding, artwork_size + 2 * float_padding), (0,0,0,0))
            float_border.paste(artwork_resized, (float_padding, float_padding))
            artwork_to_place = float_border
        else:
            artwork_to_place = artwork_resized
        
        if lifted:
            print("Lifted here")
             # Add blurred shadow to make the artwork look lifted
            shadow = Image.new("RGBA", artwork_to_place.size, (0, 0, 0, 120))
            shadow = shadow.filter(ImageFilter.GaussianBlur(radius=3))
            shadow_offset = (mat_thickness + 4, mat_thickness + 4)
            mat.paste(shadow, shadow_offset, shadow)

         # Paste artwork (or float) onto mat
        mat.paste(artwork_to_place, (mat_thickness, mat_thickness), artwork_to_place)
        
        combined=mat
        output_path=os.path.join(output_folder,f'frame_mat_{frame_code}.png')  
    else: 
        # No mat used — resize artwork directly to safe area
        combined=artwork_to_place.resize((safe_width,safe_height))
        output_path=os.path.join(output_folder,f'frame_{frame_code}.png')  

    # Paste the composed result into the frame’s safe area
    frame.paste(combined,(safe_x0,safe_y0),combined)
  
    return frame

if __name__=="__main__":
    with open("../static/data/frame_metadata.json",'r') as f:
        data=json.load(f)
    
    image_path="../static/sample_images/sample1.jpg"
    frames=data['frames']
    for frame_data in frames:
        print(frame_data)
        frame_path=f"../{frame_data['frame_path']}"
        face_width=frame_data.get('face_width_inch',1.0)
        frame_code=frame_data['code']
        overlay_artwork_on_frame(image_path,frame_path,face_width,frame_code)
    
    print("All frames have been saved")