#  AI-Powered Framing Recommendation API

This Flask-based API recommends optimal frame and mat combinations for artworks based on color theory, contrast scoring, wall context, and user budget.

---

## Features

-  Upload any artwork and receive top frame + mat recommendations
-  Computes color contrast using dominant hues, lightness, saturation
-  Budget-aware scoring with support for low, mid, and high tiers
-  Wall color and lighting analysis (warm, cool, neutral)
-  Visual rules: avoids black-on-black or white-on-white clashes

---

##  How to Run with Docker

###  Build & Start the App

```bash
docker-compose up --build
```

Once up, the API will be accessible at:

```bash
http://localhost:5000
```

#### For complete API route documentation, request parameters, and sample payloads, please check the following:

 - Endpoints.docx

 - WeFraming_Logs.docx

These documents describe available endpoints like:

**/upload-artwork**

**/recommend**

*Input formats for frames, mats, wall image, and budget level*

---

## Project Structure

```
app/
  utils/
    color_extractor.py   # Extracts dominant colors from artwork images
    contrast_scoring.py  # Computes contrast & color theory scores
    meta_data.py         # Supporting metadata functions
    frame_overlay.py     # Mockup generator for frame+mat previews
  routes.py              # Defines API endpoints and core logic
  static/
    uploads/             # Stores uploaded artwork images
  templates/           # frontend templates
run.py                   # Entry point to launch Flask app
test_recommend.py        # Example script to call /recommend
dummy_frames.json        # Sample frame metadata for testing
dummy_mats.json          # Sample mat metadata for testing
response.json            # Example output from a recommendation call
docker-compose.yml       # Docker setup
Dockerfile               # App container definition
requirements.txt         # Python dependencies
Endpoints.docx           # Endpoint usage guide
WeFraming_Logs.docx      # Internal logs / design notes
```

---

## How the Flow Works

1. **Upload Artwork**

   * POST to `/upload-artwork` with an image file.
   * Saved to `static/uploads/`, returns filename.

2. **Request Recommendations**

   * POST to `/recommend` with:

     * `artwork_filename` (from step 1),
     * `frame_list` (JSON of frames),
     * `mat_list` (JSON of mats),
     * `budget_level` ("low" | "mid" | "high"),
     * optional `wall_image`.

3. **Processing Pipeline**

   * Extract dominant colors from artwork.
   * Score each frame:

     * Artwork ↔ frame contrast (color theory + aesthetics).
     * Budget weighting.
     * Penalties for wall clashes (if wall provided).
   * Score each (frame + mat) pair:

     * Artwork ↔ mat contrast.
     * Mat ↔ frame harmony.
   * Parallelized with thread pools for speed.

4. **Response**

   * Returns JSON with:

     * `frames_only`: Top 15 frames ranked.
     * `frames_with_mat`: Top diverse combinations (up to \~100).
   * Each entry contains:

     * `frame_code`, `frame_name`, `frame_image_url`, `face_width_inch`,
     * `mat_color` (if any), `mat_name`, `mat_preview_url`,
     * `score`, `price`, and `artwork_url`.

---


