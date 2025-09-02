import cv2
from sklearn.cluster import KMeans
import numpy as np
import colorsys
from PIL import Image,ImageDraw
import base64
from io import BytesIO
from numpy import dot
from numpy.linalg import norm

def create_color_swatch(colors,block_size=100):
    """
    Generates a horizontal color swatch image for a list of RGB colors.
    Returns the image as a base64-encoded PNG.

    Args:
        colors (list): List of RGB tuples/lists.
        block_size (int): Width/height of each color block in the swatch.

    Returns:
        str: Base64-encoded string representing the swatch image.
    """
     
    width=block_size*len(colors)
    height=block_size

    swatch=Image.new('RGB',(width,height))
    draw=ImageDraw.Draw(swatch)

    for i,color in enumerate(colors):
        x0=i*block_size
        x1=(i+1)*block_size
        draw.rectangle([x0,0,x1,height],fill=tuple(color))
    
    buffer=BytesIO()
    swatch.save(buffer,format="PNG")
    base64_img=base64.b64encode(buffer.getvalue()).decode('utf-8')
    return base64_img

def extract_dominant_colors(image_path, k=1):
    """
    Uses KMeans clustering to extract k dominant colors from an image.

    Args:
        image_path (str): Path to input image.
        k (int): Number of dominant colors to extract.

    Returns:
        List[List[int]]: List of RGB colors as integers.
    """

    img = cv2.imread(image_path)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    
    img = cv2.resize(img, (200, 200))
    img = img.reshape((-1, 3))

    kmeans = KMeans(n_clusters=k, n_init='auto')
    kmeans.fit(img)
    return kmeans.cluster_centers_.astype(int).tolist()

def rgb_to_hsv(rgb):
    """
    Converts RGB color to HSV.

    Args:
        rgb (list): RGB values [0-255]

    Returns:
        tuple: HSV values (H in 0-1, S in 0-1, V in 0-1)
    """
    r,g,b= [x/255.0 for x in rgb]
    return colorsys.rgb_to_hsv(r,g,b)

def hsv_to_rgb(hsv):
    """
    Converts HSV back to RGB (0–255).

    Args:
        hsv (tuple): HSV values (H in 0-1, S in 0-1, V in 0-1)

    Returns:
        list: RGB list in [0-255] format
    """
    r,g,b=colorsys.hsv_to_rgb(*hsv)
    return [int(r*255),int(g*255),int(b*255)]

def get_complementary_color(rgb):
    """
    Returns the complementary color of the given RGB value.

    Args:
        rgb (list): RGB list

    Returns:
        list: Complementary RGB color
    """
    h,s,v=rgb_to_hsv(rgb)
    h=(h+0.5)%1.0
    return hsv_to_rgb((h,s,v))

def get_analogous_colors(rgb):
    """
    Returns two analogous colors by shifting hue ±30°.

    Args:
        rgb (list): RGB list

    Returns:
        list: Two analogous RGB colors
    """
    h,s,v=rgb_to_hsv(rgb)
    shift=1/12
    return [
        hsv_to_rgb(((h+shift)%1.0,s,v)),
        hsv_to_rgb(((h+shift)%1.0,s,v))
    ]

def get_triadic_colors(rgb):
    """
    Returns two triadic colors by rotating hue ±120°.

    Args:
        rgb (list): RGB list

    Returns:
        list: Two triadic RGB colors
    """
    h,s,v=rgb_to_hsv(rgb)
    return [
         hsv_to_rgb(((h + 1 / 3) % 1.0, s, v)),
        hsv_to_rgb(((h + 2 / 3) % 1.0, s, v)),
    ]

def get_color_distance(c1,c2):
    """
    Returns Euclidean distance between two RGB colors.

    Args:
        c1 (list): RGB color 1
        c2 (list): RGB color 2

    Returns:
        float: Euclidean distance
    """
    return sum((a-b)**2 for a,b in zip(c1,c2)) ** 0.5

def is_analogous(c1,c2):
    """
    Checks if two colors are analogous on the color wheel.

    Args:
        c1, c2 (list): RGB colors

    Returns:
        bool: True if analogous, False otherwise
    """
    h1,_,_=rgb_to_hsv(c1)
    h2,_,_=rgb_to_hsv(c2)
    return abs(h1-h2) < 0.08 or abs(h1-h2)>0.92

def is_complementary(c1,c2):
    """
    Checks if two colors are complementary (opposite on color wheel).

    Args:
        c1, c2 (list): RGB colors

    Returns:
        bool: True if complementary, False otherwise
    """
    h1,_,_=rgb_to_hsv(c1)
    h2,_,_=rgb_to_hsv(c2)
    return abs((h1-h2+1)%1-0.5)<0.18

def is_triadic(c1,c2):
    """
    Checks if two colors are part of a triadic scheme.

    Args:
        c1, c2 (list): RGB colors

    Returns:
        bool: True if triadic, False otherwise
    """
    h1,_,_=rgb_to_hsv(c1)
    h2,_,_=rgb_to_hsv(c2)
    return abs((h1-h2+1)%1-1/3) <0.08 or abs((h1-h2+1)%1-2/3)<0.08

def cosine_similarity(c1, c2):
    """
    Computes cosine similarity between two RGB vectors.

    Args:
        c1, c2 (list): RGB colors

    Returns:
        float: Similarity between 0 and 1
    """
    return dot(c1, c2) / (norm(c1) * norm(c2) + 1e-6)