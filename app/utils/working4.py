import cv2
import numpy as np
from sklearn.cluster import KMeans
from ultralytics import YOLO
import sys
import os
import json
from pathlib import Path

class ArtFrameRecommendationSystem:
    def __init__(self):
        self.output_dir = Path('final_outputs')
        self.output_dir.mkdir(exist_ok=True)
        self.frame_colors = self.load_frame_colors()
        
    def load_frame_colors(self):
        """
        Loads frame colors from a JSON file.
        The JSON file 'frame_colors.json' is expected to contain a dictionary
        mapping frame image paths (relative to the script) to their dominant BGR colors.
        """
        frame_colors_path = Path('frame_colors.json')
        if not frame_colors_path.exists():
            print(f"Error: {frame_colors_path} not found! Please create this file with frame color data.")
            return {}
        try:
            with open(frame_colors_path, 'r') as f:
                data = json.load(f)
            # Normalize paths to use forward slashes for consistency
            return {str(Path(path.replace('\\', '/'))): color for path, color in data.items()}
        except json.JSONDecodeError:
            print(f"Error: Could not decode JSON from {frame_colors_path}. Please check file format.")
            return {}
        except Exception as e:
            print(f"An unexpected error occurred while loading frame colors: {e}")
            return {}

    def extract_dominant_colors(self, image, k=1):
        """
        Extracts the dominant color(s) from an image using K-means clustering in LAB color space.
        
        Args:
            image (np.array): The input image (BGR format).
            k (int): The number of dominant colors to extract. Default is 1 for the main color.
            
        Returns:
            list: A list of dominant colors in BGR tuple format.
        """
        if image is None or image.size == 0:
            print("Warning: Attempted to extract colors from an empty image.")
            return [(0, 0, 0)] # Return black as a fallback
            
        # Convert image to LAB color space for better perceptual uniformity
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        # Reshape the image to a 2D array of pixels for K-means
        data = lab.reshape((-1, 3))
        
        # Perform K-means clustering
        # n_init is explicitly set to 'auto' or an integer for KMeans in newer sklearn versions
        try:
            kmeans = KMeans(n_clusters=k, n_init=10, random_state=42)
            kmeans.fit(data)
            centers = kmeans.cluster_centers_.astype(np.uint8)
        except Exception as e:
            print(f"Error during KMeans clustering: {e}. Returning default color.")
            return [(0, 0, 0)]

        # Convert cluster centers back to BGR color space
        # centers[np.newaxis, :, :] reshapes to (1, k, 3) for cvtColor
        bgr_colors = cv2.cvtColor(centers[np.newaxis, :, :], cv2.COLOR_LAB2BGR)[0]
        
        # Convert numpy array colors to Python tuples
        return [tuple(int(c) for c in col) for col in bgr_colors]

    def get_complementary_color(self, rgb):
        """
        Calculates the complementary color by shifting the hue by 90 degrees in HSV space.
        
        Args:
            rgb (tuple): An RGB color tuple (e.g., (R, G, B)).
            
        Returns:
            tuple: The complementary color in BGR tuple format.
        """
        # Convert RGB to BGR for OpenCV compatibility
        bgr = np.array(rgb[::-1], dtype=np.uint8).reshape(1, 1, 3)
        # Convert BGR to HSV
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.int32)
        # Shift hue by 90 degrees (OpenCV hue is 0-179)
        hsv[0, 0, 0] = (hsv[0, 0, 0] + 90) % 180
        # Convert back to BGR
        return tuple(int(c) for c in cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)[0, 0])

    def color_distance(self, color1, color2):
        """
        Calculates the Euclidean distance between two BGR color tuples.
        
        Args:
            color1 (tuple): First BGR color tuple.
            color2 (tuple): Second BGR color tuple.
            
        Returns:
            float: The Euclidean distance.
        """
        return np.sqrt(sum((a - b) ** 2 for a, b in zip(color1, color2)))

    def recommend_frames(self, art_colors, wall_colors, num_recommendations=5):
        """
        Recommends frames based on color compatibility with both artwork and wall.
        It considers both the main color and its complementary color for scoring.
        
        Args:
            art_colors (list): Dominant colors of the artwork.
            wall_colors (list): Dominant colors of the wall.
            num_recommendations (int): Number of top recommendations to return.
            
        Returns:
            list: A list of recommended frame image paths, sorted by score (best first).
        """
        if not self.frame_colors:
            print("No frame colors loaded for recommendation.")
            return []
        
        # Use the first dominant color for simplicity in this recommendation logic
        art_main = art_colors[0] if art_colors else (0,0,0)
        wall_main = wall_colors[0] if wall_colors else (0,0,0)
        
        art_comp = self.get_complementary_color(art_main)
        wall_comp = self.get_complementary_color(wall_main)
        
        frame_scores = []
        for frame_path, frame_color_bgr in self.frame_colors.items():
            # Convert frame_color from RGB (as stored in JSON) to BGR for comparison
            # Assuming frame_color in JSON is [R, G, B]
            frame_color = tuple(frame_color_bgr[::-1]) 

            # Score based on distance to artwork's main/complementary color
            score_art = min(self.color_distance(art_main, frame_color), 
                            self.color_distance(art_comp, frame_color))
            
            # Score based on distance to wall's main/complementary color
            score_wall = min(self.color_distance(wall_main, frame_color), 
                             self.color_distance(wall_comp, frame_color))
            
            # Total score is the sum (lower score is better)
            total_score = score_art + score_wall
            frame_scores.append((frame_path, total_score))
        
        # Sort by score and return the top recommendations
        return [frame_path for frame_path, _ in sorted(frame_scores, key=lambda x: x[1])[:num_recommendations]]

    def find_largest_empty_rect(self, mask):
        """
        Finds the largest empty rectangle (255 pixels) in a binary mask using the histogram method.
        This is useful for identifying the largest contiguous clear area.
        
        Args:
            mask (np.array): A binary image mask (0 for occupied, 255 for empty).
            
        Returns:
            tuple: (x, y, width, height) of the largest rectangle.
        """
        h, w = mask.shape
        hist = np.zeros(w, dtype=int)
        best_rect, max_area = (0, 0, 0, 0), 0

        for y in range(h):
            # Update histogram: if pixel is 255, increment height; otherwise, reset to 0
            hist = np.where(mask[y, :] == 255, hist + 1, 0)
            
            # Use a stack to find the largest rectangle in histogram
            stack = [] # Stores (index, height)
            for i in range(w + 1): # Iterate through histogram including a virtual 0 at the end
                current_height = hist[i] if i < w else 0
                
                while stack and current_height < hist[stack[-1]]:
                    H = hist[stack.pop()] # Height of the rectangle
                    W = i if not stack else i - stack[-1] - 1 # Width of the rectangle
                    area = H * W
                    if area > max_area:
                        max_area = area
                        # Calculate top-left corner (x, y) relative to the current row
                        best_rect = (stack[-1] + 1 if stack else 0, y - H + 1, W, H)
                stack.append(i)
        return best_rect

    def save_visualization(self, image, filename, rect=None, color=(0, 255, 0)):
        """
        Saves an image to a file, optionally drawing a rectangle on it.
        
        Args:
            image (np.array): The image to save.
            filename (str): The output filename.
            rect (tuple, optional): (x, y, w, h) of the rectangle to draw. Defaults to None.
            color (tuple, optional): BGR color for the rectangle. Defaults to green.
        """
        vis = image.copy()
        if rect:
            x, y, w, h = rect
            # Ensure coordinates are within image bounds
            x1, y1 = max(0, x), max(0, y)
            x2, y2 = min(vis.shape[1], x + w), min(vis.shape[0], y + h)
            cv2.rectangle(vis, (x1, y1), (x2, y2), color, 2)
        cv2.imwrite(filename, vis)
        print(f"Saved visualization: {filename}")

    def detect_empty_region(self, image, model):
        """
        Detects the largest empty region on a wall image where an artwork can be placed.
        Uses YOLO for object detection and morphological operations to refine the empty space.
        
        Args:
            image (np.array): The wall image.
            model (YOLO): An initialized YOLO model (e.g., YOLO("yolov8s.pt")).
            
        Returns:
            tuple: (x, y, width, height) of the detected empty region.
        """
        h, w = image.shape[:2]
        
        # Run YOLO inference
        results = model(image, verbose=False) # verbose=False to suppress extensive YOLO output
        
        # Create a mask where detected objects are marked (255)
        mask = np.zeros((h, w), dtype=np.uint8)
        for r in results:
            for box in r.boxes.xyxy.cpu().numpy():
                x1, y1, x2, y2 = map(int, box)
                # Ensure coordinates are within image bounds
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)
                mask[y1:y2, x1:x2] = 255 # Mark detected object regions as occupied
        
        self.save_visualization(image, self.output_dir / '1_yolo_detected_objects.jpg', color=(0, 0, 255))
        
        # Define the wall region of interest (e.g., upper 60% of the image)
        wall_roi_mask = np.zeros_like(mask)
        wall_roi_mask[:int(h * 0.6), :] = 255 # Consider only the upper part of the wall
        
        # Find empty space: (NOT mask) AND (wall_roi_mask)
        empty_space = cv2.bitwise_and(cv2.bitwise_not(mask), wall_roi_mask)
        
        # Apply morphological closing to fill small gaps in the empty space
        kernel = np.ones((15, 15), np.uint8)
        clean_empty_space = cv2.morphologyEx(empty_space, cv2.MORPH_CLOSE, kernel)
        
        initial_rect = self.find_largest_empty_rect(clean_empty_space)
        self.save_visualization(image, self.output_dir / '2_initial_empty_region.jpg', initial_rect, (0, 255, 255))
        
        # Refine the detected rectangle using saliency map (if available and beneficial)
        refined_rect = self.refine_with_saliency(image, initial_rect)
        
        # Apply a small top crop to refine the placement area, avoiding very top of wall
        x, y, w_rect, h_rect = refined_rect
        top_crop_pixels = int(h_rect * 0.07) # Crop 7% from the top of the detected height
        final_rect = (x, y + top_crop_pixels, w_rect, h_rect - top_crop_pixels)
        
        # Ensure the final rectangle is valid (positive dimensions)
        if final_rect[2] <= 0 or final_rect[3] <= 0:
            print("Warning: Detected empty region has zero or negative dimensions after refinement. Using fallback.")
            final_rect = (w//4, h//4, w//2, h//2) # Fallback to a central region
            
        # --- NEW LOGIC: Aspect Ratio Correction for final_rect ---
        current_x, current_y, current_w, current_h = final_rect
        
        if current_w > 0 and current_h > 0:
            aspect_ratio = current_w / current_h
            
            # Define a desirable target aspect ratio (e.g., 1:1 for a square, or 4:3/3:4 for common photos)
            # Aiming for 1.0 (square) as a general good compromise for frame placement.
            target_aspect_for_wall_placement = 1.0 
            
            # Define a tolerance for aspect ratio. If outside this range, adjust.
            # For example, if aspect_ratio is < 0.5 (very tall) or > 2.0 (very wide), adjust.
            min_acceptable_aspect = 0.5
            max_acceptable_aspect = 2.0

            if not (min_acceptable_aspect <= aspect_ratio <= max_acceptable_aspect):
                print(f"Detected placement region has an extreme aspect ratio ({aspect_ratio:.2f}). Adjusting to a more square-like shape.")
                
                new_w, new_h = current_w, current_h
                
                if aspect_ratio > target_aspect_for_wall_placement: # Too wide
                    new_w = int(current_h * target_aspect_for_wall_placement)
                    # Ensure new_w doesn't exceed original current_w
                    if new_w > current_w: new_w = current_w 
                    new_h = int(new_w / target_aspect_for_wall_placement) # Recalculate new_h based on new_w
                else: # Too tall
                    new_h = int(current_w / target_aspect_for_wall_placement)
                    # Ensure new_h doesn't exceed original current_h
                    if new_h > current_h: new_h = current_h
                    new_w = int(new_h * target_aspect_for_wall_placement) # Recalculate new_w based on new_h

                # Recalculate offsets to center the new, aspect-corrected rectangle within the original final_rect
                offset_x_ar = current_x + (current_w - new_w) // 2
                offset_y_ar = current_y + (current_h - new_h) // 2
                
                # Update final_rect with the adjusted dimensions and centered position
                final_rect = (offset_x_ar, offset_y_ar, new_w, new_h)
                print(f"Adjusted placement region to: {final_rect}")
        # --- END NEW LOGIC ---
            
        self.save_visualization(image, self.output_dir / '3_final_placement_region.jpg', final_rect, (0, 255, 0))
        return final_rect
    

    
    def refine_with_saliency(self, image, rect):
        """
        Refines a given rectangle using saliency detection to find a more visually
        prominent empty area within the initial rectangle.
        
        Args:
            image (np.array): The original image.
            rect (tuple): The initial rectangle (x, y, w, h).
            
        Returns:
            tuple: The refined rectangle (x, y, w, h) or the original if refinement fails/isn't beneficial.
        """
        x, y, w, h = rect
        if w <= 0 or h <= 0:
            return rect # Cannot refine invalid rectangle

        try:
            # Extract Region of Interest (ROI) from the image
            roi = image[y : y + h, x : x + w]
            if roi.size == 0:
                return rect

            # Create a StaticSaliencyFineGrained object
            saliency = cv2.saliency.StaticSaliencyFineGrained_create()
            
            # Compute saliency map for the ROI
            success, sal_map = saliency.computeSaliency(roi)
            if not success:
                print("Saliency computation failed.")
                return rect
                
            # Convert saliency map to 8-bit unsigned integer and threshold
            sal_map_8u = (sal_map * 255).astype(np.uint8)
            # Threshold to get a binary mask of salient regions
            _, binary_saliency = cv2.threshold(sal_map_8u, 20, 255, cv2.THRESH_BINARY)
            
            # Process the saliency mask to find empty (non-salient) areas
            empty_salient_regions = cv2.bitwise_not(binary_saliency) # Invert to find non-salient (empty) areas
            
            # Morphological operations to clean up the empty salient regions
            kernel_open = np.ones((10, 10), np.uint8)
            cleaned_empty = cv2.morphologyEx(empty_salient_regions, cv2.MORPH_OPEN, kernel_open)
            
            kernel_dilate = np.ones((20, 20), np.uint8)
            refined_mask = cv2.dilate(cleaned_empty, kernel_dilate, iterations=1)
            
            # Save saliency map visualization
            cv2.imwrite(str(self.output_dir / 'saliency_map_roi.jpg'), cv2.applyColorMap(sal_map_8u, cv2.COLORMAP_JET))
            cv2.imwrite(str(self.output_dir / 'saliency_refined_mask.jpg'), refined_mask)
            
            # Find the largest empty rectangle within this refined mask
            refined_rect_local = self.find_largest_empty_rect(refined_mask)
            
            # Calculate areas to decide if refinement is beneficial
            refined_area = refined_rect_local[2] * refined_rect_local[3]
            original_area = w * h
            
            # Only apply refinement if the refined area is substantial (e.g., at least 40% of original)
            # and the refined rectangle is valid
            if refined_area >= 0.4 * original_area and refined_rect_local[2] > 0 and refined_rect_local[3] > 0:
                # Adjust the local rectangle coordinates back to the original image's coordinate system
                return (x + refined_rect_local[0], y + refined_rect_local[1], 
                        refined_rect_local[2], refined_rect_local[3])
            else:
                return rect # Return original rectangle if refinement isn't significant
                   
        except Exception as e:
            print(f"Saliency refinement failed: {e}. Returning original rectangle.")
            return rect

    def find_frame_placement_region(self, frame_img, min_size=50):
        """
        Identifies the optimal region within a frame image where artwork should be placed.
        This method focuses on finding the largest inner clear area of the frame,
        preserving the frame's natural internal aspect ratio.
        
        Args:
            frame_img (np.array): The image of the frame.
            min_size (int): Minimum acceptable width/height for the detected region.
            
        Returns:
            tuple: (x, y, width, height) of the artwork placement region within the frame.
        """
        h, w = frame_img.shape[:2]
        # print(f"Before- Height:{h}--- Width:{w}")
        # frame_img=cv2.resize(frame_img,(400,400),interpolation=cv2.INTER_AREA)
        # h,w=frame_img.shape[:2]
        # print(f"After- Height:{h}--- Width:{w}")

        # Calculate approximate center and border colors to distinguish frame from inner area
        # Center patch: 40% of image dimensions, centered
        center_patch = frame_img[int(h * 0.3):int(h * 0.7), int(w * 0.3):int(w * 0.7)]
        center_color = np.mean(center_patch.reshape(-1, 3), axis=0)
        
        # Border pixels: 10 pixels from each edge
        border_pixels = np.concatenate([
            frame_img[:10, :, :].reshape(-1, 3),      # Top border
            frame_img[-10:, :, :].reshape(-1, 3),     # Bottom border
            frame_img[:, :10, :].reshape(-1, 3),      # Left border
            frame_img[:, -10:, :].reshape(-1, 3)      # Right border
        ])
        border_color = np.mean(border_pixels, axis=0)
        
        # Create a mask where pixels similar to the center color (inner frame) are marked
        # and dissimilar to the border color (outer frame)
        center_dist = np.linalg.norm(frame_img.astype(np.float32) - center_color, axis=2)
        border_dist = np.linalg.norm(frame_img.astype(np.float32) - border_color, axis=2)
        
        # Thresholds chosen empirically; may need tuning for diverse frame images
        mask = ((center_dist < 100) & (border_dist > 2)).astype(np.uint8) * 255
        
        # Apply morphological operations to clean the mask (remove noise, fill small holes)
        kernel_open = np.ones((15, 15), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel_open)
        
        kernel_close = np.ones((15, 15), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel_close)
        
        # Find the largest rectangular region in the cleaned mask
        rect = self.find_largest_empty_rect(mask)
        x, y, win_w, win_h = rect
        
        # If the detected region is too small or invalid, return a default central region
        if win_w < min_size or win_h < min_size or win_w <= 0 or win_h <= 0:
            print(f"Warning: Detected frame inner region too small ({win_w}x{win_h}). Using default central region.")
            return (w // 4, h // 4, w // 2, h // 2)
        else:
            return (x, y, win_w, win_h)

    def generate_final_result(self, wall, art, frame_path, wall_placement_rect):
        """
        Generates the final image by placing the artwork inside the selected frame
        and then placing the framed artwork onto the wall.
        Ensures that neither the artwork nor the frame is stretched.
        
        Args:
            wall (np.array): The wall image.
            art (np.array): The artwork image.
            frame_path (str): Path to the selected frame image.
            wall_placement_rect (tuple): (x, y, w, h) on the wall where the framed art should be placed.
            
        Returns:
            np.array: The final composite image.
        """
        wall_x, wall_y, wall_w, wall_h = wall_placement_rect
        if wall_w <= 0 or wall_h <= 0:
            raise ValueError("Invalid wall placement rectangle dimensions. Cannot place frame.")
        
        frame_img = cv2.imread(str(Path(__file__).parent / frame_path))
        frame_img=cv2.resize(frame_img,(400,400),interpolation=cv2.INTER_AREA)
        h,w=frame_img[:2]
        print("FRAME IMAGE")
        print(f"Height:{h}-----Width:{w}")
        if frame_img is None:
            print(f"Warning: Could not load frame image from {frame_path}. Placing artwork directly on wall.")
            # Fallback: place art directly if frame image cannot be loaded
            art_resized = cv2.resize(art, (wall_w, wall_h), interpolation=cv2.INTER_LANCZOS4)
            wall_copy = wall.copy()
            wall_copy[wall_y : wall_y + wall_h, wall_x : wall_x + wall_w] = art_resized
            return wall_copy
        
        # 1. Place artwork into the frame, maintaining artwork's aspect ratio
        
        # Get the region within the frame where the artwork should sit
        # This region maintains the frame's natural internal aspect ratio
        frame_inner_x, frame_inner_y, frame_inner_w, frame_inner_h = self.find_frame_placement_region(frame_img) 
        
        art_height, art_width = art.shape[:2]
        
        # Calculate scaling factor for the artwork to fit proportionally within the frame's inner region
        # Use min to ensure the entire artwork fits (may result in letterboxing/pillarboxing)
        scale_factor_art = min(frame_inner_w / art_width, frame_inner_h / art_height)
        
        new_art_width = int(art_width * scale_factor_art)
        new_art_height = int(art_height * scale_factor_art)
        
        # Resize artwork
        art_resized = cv2.resize(art, (new_art_width, new_art_height), interpolation=cv2.INTER_LANCZOS4)
        
        # Create a copy of the frame to place the artwork on
        frame_with_art = frame_img.copy()
        
        # Calculate offsets to center the resized artwork within the frame's inner region
        offset_x_in_frame = frame_inner_x + (frame_inner_w - new_art_width) // 2
        offset_y_in_frame = frame_inner_y + (frame_inner_h - new_art_height) // 2
        
        # Ensure placement coordinates are valid within the frame_with_art dimensions
        # This prevents out-of-bounds errors if calculations are slightly off
        target_x1 = max(0, offset_x_in_frame)
        target_y1 = max(0, offset_y_in_frame)
        target_x2 = min(frame_with_art.shape[1], offset_x_in_frame + new_art_width)
        target_y2 = min(frame_with_art.shape[0], offset_y_in_frame + new_art_height)

        # Crop art_resized if it extends beyond frame_with_art boundaries due to rounding
        art_crop_x1 = max(0, -offset_x_in_frame)
        art_crop_y1 = max(0, -offset_y_in_frame)
        art_crop_x2 = art_crop_x1 + (target_x2 - target_x1)
        art_crop_y2 = art_crop_y1 + (target_y2 - target_y1)

        if target_x2 > target_x1 and target_y2 > target_y1:
            frame_with_art[target_y1:target_y2, target_x1:target_x2] = \
                art_resized[art_crop_y1:art_crop_y2, art_crop_x1:art_crop_x2]
        else:
            print("Warning: Artwork placement within frame resulted in invalid dimensions.")

        # 2. Scale and place the entire framed artwork onto the wall, maintaining its aspect ratio
        
        # Calculate scaling factor for the framed artwork to fit proportionally within the wall placement rectangle
        scale_factor_frame_on_wall = min(wall_w / frame_with_art.shape[1], wall_h / frame_with_art.shape[0])
        
        final_frame_width = int(frame_with_art.shape[1] * scale_factor_frame_on_wall)
        final_frame_height = int(frame_with_art.shape[0] * scale_factor_frame_on_wall)
        
        # Resize the framed artwork
        frame_on_wall = cv2.resize(frame_with_art, (final_frame_width, final_frame_height), interpolation=cv2.INTER_LANCZOS4)
        
        # Create a copy of the wall image to draw on
        final_wall_image = wall.copy()
        
        # Calculate offsets to center the scaled framed artwork within the wall placement rectangle
        offset_x_on_wall = wall_x + (wall_w - final_frame_width) // 2
        offset_y_on_wall = wall_y + (wall_h - final_frame_height) // 2
        
        # Ensure placement coordinates are valid within the wall image
        target_wall_x1 = max(0, offset_x_on_wall)
        target_wall_y1 = max(0, offset_y_on_wall)
        target_wall_x2 = min(final_wall_image.shape[1], offset_x_on_wall + final_frame_width)
        target_wall_y2 = min(final_wall_image.shape[0], offset_y_on_wall + final_frame_height)

        # Crop frame_on_wall if it extends beyond final_wall_image boundaries due to rounding
        frame_crop_x1 = max(0, -offset_x_on_wall)
        frame_crop_y1 = max(0, -offset_y_on_wall)
        frame_crop_x2 = frame_crop_x1 + (target_wall_x2 - target_wall_x1)
        frame_crop_y2 = frame_crop_y1 + (target_wall_y2 - target_wall_y1)

        if target_wall_x2 > target_wall_x1 and target_wall_y2 > target_wall_y1:
            final_wall_image[target_wall_y1:target_wall_y2, target_wall_x1:target_wall_x2] = \
                frame_on_wall[frame_crop_y1:frame_crop_y2, frame_crop_x1:frame_crop_x2]
        else:
            print("Warning: Framed artwork placement on wall resulted in invalid dimensions.")

        return final_wall_image

    def run_pipeline(self, wall_path, art_path,frame_path):
        """
        Main pipeline execution function.
        Loads images, recommends frames, detects placement region, and generates the final composite image.
        
        Args:
            wall_path (str): Path to the wall image.
            art_path (str): Path to the artwork image.
        """
        print(f"Starting AI Art Frame Recommendation Pipeline")
        print(f"Wall: {wall_path} | Art: {art_path}")
        
        # Load images
        wall = cv2.imread(wall_path)
        art = cv2.imread(art_path)
        
        
        if wall is None:
            print(f"Error: Could not load wall image from {wall_path}. Please check the path and file.")
            return
        if art is None:
            print(f"Error: Could not load artwork image from {art_path}. Please check the path and file.")
            return
        
        # Extract dominant colors from wall and artwork
        wall_colors = self.extract_dominant_colors(wall, k=1)
        art_colors = self.extract_dominant_colors(art, k=1)
        print(f"Wall colors (BGR): {wall_colors} | Art colors (BGR): {art_colors}")
        
        # Recommend frames based on color compatibility
        # recommended_frames = self.recommend_frames(art_colors, wall_colors)
        # if not recommended_frames:
        #     print("No frames recommended. Please ensure 'frame_colors.json' is correctly configured.")
        #     return None
        
        best_frame = frame_path
        # best_frame=cv2.resize(best_frame,(400,400),interpolation=cv2.INTER_AREA)
      
        
        # Detect the empty region on the wall for frame placement
        try:
            # Load YOLO model. Ensure 'yolov8s.pt' is in the same directory or accessible.
            model = YOLO("yolov8s.pt") 
            wall_placement_rect = self.detect_empty_region(wall, model)
        except Exception as e:
            print(f"YOLO detection failed: {e}. Falling back to a default central region for frame placement.")
            h, w = wall.shape[:2]
            wall_placement_rect = (w//4, h//4, w//2, h//2) # Fallback to a central region
        
        # Generate the final composite image
        try:
            result = self.generate_final_result(wall.copy(), art, best_frame, wall_placement_rect)
            
            # Add an information overlay to the bottom of the final image
            info_height = 60
            info_img = np.full((info_height, result.shape[1], 3), (255, 255, 255), dtype=np.uint8) # White background
            
            # Get the BGR color of the best frame for display
            frame_color_bgr = self.frame_colors.get(best_frame, [0, 0, 0]) 
            
            cv2.putText(info_img, f"Frame: {Path(best_frame).name}", (10, 25), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 1, cv2.LINE_AA)
            cv2.putText(info_img, f"Frame Color (BGR): {frame_color_bgr}", (10, 50), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 1, cv2.LINE_AA)
            
            final_result = np.vstack([result, info_img]) # Stack vertically
            
            # Save the final composite image
            output_path = self.output_dir / f'{Path(art_path).stem}_final.jpg'
            cv2.imwrite(str(output_path), final_result)
            print(f"Final result saved to: {output_path}")
            

            # Display the result in a resizable window
            cv2.imshow("AI Art Frame Recommendation", cv2.resize(final_result, (800, 600))) 
            print("Press any key to close the display window...")
            cv2.waitKey(0) # Wait indefinitely for a key press
            cv2.destroyAllWindows() # Close all OpenCV windows
            print(output_path) 
            return output_path
        
            
        except ValueError as ve:
            print(f"Error during final result generation: {ve}")
        except Exception as e:
            print(f"An unexpected error occurred during final result generation: {e}")
        
        print("AI Art Frame Recommendation Pipeline completed!")

if __name__ == "__main__":
    system = ArtFrameRecommendationSystem()
    # Default image paths for testing. User can provide paths as command-line arguments.
    # Example usage: python your_script_name.py wall_image.jpg art_image.jpg
    wall_image_path = sys.argv[1] if len(sys.argv) > 1 else "wallglossy1.jpg"
    art_image_path = sys.argv[2] if len(sys.argv) > 2 else "car2.jpg"
    
    system.run_pipeline(wall_image_path, art_image_path)
