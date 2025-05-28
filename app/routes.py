from flask import Flask,request,jsonify
import os
from werkzeug.utils import secure_filename
import cv2
from sklearn.cluster import KMeans

app=Flask(__name__)

@app.route("/extract-colors",methods=['POST'])
def extract_colors():
    if 'image' not in request.files:
        return jsonify({'error':'No image uploads'}),400
    
    image=request.files['image']
    filename=secure_filename(image.filename)
    filepath=os.path.join("uploads",filename)
    os.makedirs('uploads',exist_ok=True)
    image.save(filepath)

    img=cv2.imread(filepath)
    cv2.imshow("Image",img)
    if cv2.waitKey():
        cv2.destroyAllWindows()
    img=cv2.cvtColor(img,cv2.COLOR_BGR2RGB)
    image = cv2.resize(img, (200, 200))
    img=img.reshape(-1,3)

    k=5
    kmeans=KMeans(n_clusters=k,n_init='auto')
    kmeans.fit(img)
    colors=kmeans.cluster_centers_.astype(int).tolist()

    os.remove(filepath)
    return jsonify({"dominant_colors":colors})
