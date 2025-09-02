import requests
import json

url = "http://localhost:5000/recommend"


with open("./app/static/data/frame_list.json",'r') as f:
    frame_list = json.load(f)["frame_list"]  

with open("./app/static/data/mat_list.json",'r') as f:
    mat_list = json.load(f)["mat_list"]  

'''
    The following are the format for the frame_list and mat_list 
        Dummy frame list
        frame_list = [
            {
                "frame_code": "10901",
                "frame_name": "Modern Black",
                "frame_image_url": "https://dummy.com/frames/black.png",
                "frame_corner_url": "https://dummy.com/frames/black_corner.png",
                "face_width_inch": 1.25,
                "price": 100.0
            },
            {
                "frame_code": "10902",
                "frame_name": "Classic Walnut",
                "frame_image_url": "https://dummy.com/frames/walnut.png",
                "frame_corner_url": "https://dummy.com/frames/walnut_corner.png",
                "face_width_inch": 1.5,
                "price": 130.0
            }
        ]

        Dummy mat list
        mat_list = [
            {
                "hex": "#FFFFFF",
                "name": "White",
                "preview_url": "https://dummy.com/mats/white.png"
            },
            {
                "hex": "#000000",
                "name": "Black",
                "preview_url": "https://dummy.com/mats/black.png"
            }
        ]
'''

# POST request payload
payload = {
    "artwork_filename": "test.jpg",  # Make sure 'test.jpg' exists in app/static/uploads/
    "frame_list": json.dumps(frame_list),
    "mat_list": json.dumps(mat_list),
    "budget_level": "mid"  # Choose from 'low', 'mid', or 'high'
}

response = requests.post(url, data=payload)

print("Status:", response.status_code)
# print("Response:", json.dumps(response.json(), indent=2))

with open ("response.json","w") as f:
    json.dump(response.json(),f, indent=2)
