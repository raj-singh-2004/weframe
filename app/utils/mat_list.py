import json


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

mat_list_metadata=[]

for val in mat_colors:
    mat_list={
        "hex":val.get("hex"),
        "name":val.get("name"),
        "preview_url":f"https://example.com/mats/{val.get("name")}.png",
    }
    mat_list_metadata.append(mat_list)

with open("../static/data/mat_list.json","w") as f:
    json.dump({"mat_list":mat_list_metadata},f,indent=4)


print(f"Metadata generated for {len(mat_list_metadata)}")