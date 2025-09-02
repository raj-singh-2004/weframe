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