import json
import pandas as pd
import os
import re
import random
from fractions import Fraction
from color_extractor import extract_dominant_colors

# List of valid frame codes that we want to include in the metadata
code_name=["10905","10908","10598","10593","84054","83464","140632","80298","140647","80301","80299",
    "80302","140642","140644","140650","140636","140634","84055","83649","83888","84141","9937","10676",
    "9842","83384","81020","81019","83383","403235","403237","83450","78912","79739","84006","317602","80787",
    "80757","20004","20001","80920","80922","80918","80919","9875","10004","10001"
]
print(len(set(code_name)))

# Load Excel file with all frame details
data=pd.read_excel('../static/data/weframing moulding list.xlsx')

# Clean 'number' column by stripping non-digits to get clean frame codes
data['clean_code']=data['number'].astype(str).str.replace(r'[^\d]',"",regex=True)

# Converts inches in string format (e.g. '1 3/4"') to decimal float (e.g. 1.75)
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
    
# Apply width cleaning and convert to decimal inches
data['face_width_clean'] = data['width'].astype(str).apply(inch_to_decimal)

# Filter only frames in our predefined list
filtered=data[data['clean_code'].isin(code_name)]

# Result list to hold metadata dicts
meta_data_list = []
# Track which frame codes were found and added
found_codes = set()
added_codes = set()

# Iterate through filtered rows and extract frame metadata
for _,row in filtered.iterrows():
    code= row['clean_code']
    # Skip cancelled or duplicate frames
    if row['name'].lower()=="cancelled":
        continue
    if code in added_codes:
        continue

    added_codes.add(code)
    found_codes.add(code)

     # Frame image paths (relative to frontend/static folder)
    frame_path=f"/static/images/{code}/square.png"
    frame_corner_img=f"/static/images/{code}/corner.png"
    price=round(random.uniform(100,500),1)
   
    # Build frame metadata dictionary
    metadata={
        'frame_code':code,
        "frame_name":row['name'],
        "frame_image_url":frame_path,
        "frame_corner_url":frame_corner_img,
        "face_width_inch":row['face_width_clean'],
        "price":price
    }
    meta_data_list.append(metadata)

# Identify any codes that were in the list but not found in Excel
missing=[code for code in code_name if code not in found_codes]
print(len(set(filtered['clean_code'])))

# Save the metadata to a JSON file used in the app
with open("../static/data/frame_list.json","w") as f:
    json.dump({"frame_list":meta_data_list},f,indent=4)

print(f"Metadata generated for {len(meta_data_list)} frames.")
if missing:
    print("Missing codes from Excel:", missing)






