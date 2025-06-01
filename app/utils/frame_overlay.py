from PIL import Image
import json
import os

INCH_TO_PX = 50

def overlay_artwork_on_frame(artwork_path,frame_path,face_width=1.0,frame_code='',mat_color=None,mat_thickness=50):
    frame=Image.open(frame_path).convert("RGBA")
    artwork=Image.open(artwork_path).convert("RGBA")
    if frame.size!=(400,400):
        frame=frame.resize((400,400))
    print(frame.size)
    frame_w,frame_h=frame.size
    
    safe_margin=int(face_width*INCH_TO_PX)
    safe_x0, safe_y0 = safe_margin, safe_margin
    safe_x1, safe_y1 = frame_w - safe_margin, frame_h - safe_margin
    safe_width = safe_x1 - safe_x0
    safe_height = safe_y1 - safe_y0
    if safe_width <= 0 or safe_height <= 0:
        raise ValueError("Safe area is too small. Check face_width_inch or image size.")
    artwork_resized = artwork.resize(
        (safe_width - 2 * mat_thickness, safe_height - 2 * mat_thickness)
    )
    output_folder=f'../static/frame_400'
    os.makedirs(output_folder,exist_ok=True)
    
    if mat_color:
        mat = Image.new("RGBA", (safe_width, safe_height), mat_color)
        mat.paste(artwork_resized, (mat_thickness, mat_thickness))
        combined=mat
        output_path=os.path.join(output_folder,f'frame_mat_{frame_code}.png')  
    else: 
        combined=artwork.resize((safe_width,safe_height))
        output_path=os.path.join(output_folder,f'frame_{frame_code}.png')  

    frame.paste(combined,(safe_x0,safe_y0),combined)
    # frame.show()
    
    # frame.save(output_path)
    # print(f"Frame saved to {output_path}")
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