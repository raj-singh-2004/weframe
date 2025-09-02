import json
import pandas as pd
import os
import re
import random
from fractions import Fraction
from color_extractor import extract_dominant_colors


code_name=["10905","10908","10598","10593","84054","83464","140632","80298","140647","80301","80299",
    "80302","140642","140644","140650","140636","140634","84055","83649","83888","84141","9937","10676",
    "9842","83384","81020","81019","83383","403235","403237","83450","78912","79739","84006","317602","80787",
    "80757","20004","20001","80920","80922","80918","80919","9875","10004","10001"
]
print(len(set(code_name)))

data=pd.read_excel('../static/data/weframing moulding list.xlsx')
data['clean_code']=data['number'].astype(str).str.replace(r'[^\d]',"",regex=True)
def inch_to_decimal(inch_str):
    try:
        inch_str = inch_str.replace('"', '').strip()
        if ' ' in inch_str:
            whole, frac = inch_str.split()
            return float(whole) + float(Fraction(frac))
        else:
            return float(Fraction(inch_str))
    except:
        return None
data['face_width_clean'] = data['width'].astype(str).apply(inch_to_decimal)

filtered=data[data['clean_code'].isin(code_name)]

meta_data_list = []
found_codes = set()
added_codes = set()

for _,row in filtered.iterrows():
    code= row['clean_code']
    if row['name'].lower()=="cancelled":
        continue
    if code in added_codes:
        continue

    added_codes.add(code)
    found_codes.add(code)
    frame_path=f"/static/images/{code}/square.png"
    frame_corner_img=f"/static/images/{code}/corner.png"
    price=round(random.uniform(100,500),1)
    # try:
    #     dominant_color=extract_dominant_colors(frame_corner_img,1)[0]
    
    # except Exception as e:
    #     dominant_color=[0,0,0]

    metadata={
        'frame_code':code,
        "frame_name":row['name'],
        "frame_image_url":frame_path,
        "frame_corner_url":frame_corner_img,
        "face_width_inch":row['face_width_clean'],
        "price":price
        # "frame_path":frame_path,
        # "dominant_color":dominant_color,

    }
    meta_data_list.append(metadata)
missing=[code for code in code_name if code not in found_codes]
print(len(set(filtered['clean_code'])))
with open("../static/data/frame_list.json","w") as f:
    json.dump({"frame_list":meta_data_list},f,indent=4)

print(f"Metadata generated for {len(meta_data_list)} frames.")
if missing:
    print("Missing codes from Excel:", missing)






