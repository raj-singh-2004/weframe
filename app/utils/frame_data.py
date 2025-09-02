from PIL import Image
import os

output_folder="../static/mockups_720/"
os.makedirs(output_folder,exist_ok=True)
dir="../static/mockups/"
for img in os.listdir(dir):
    image=Image.open(dir+img)
    image=image.resize((720,720))
    image.save(os.path.join(output_folder,img))