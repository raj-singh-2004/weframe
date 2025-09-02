import json

with open("response.json",'r') as f :
    data=json.load(f)

print(len(data['frames_with_mat']))