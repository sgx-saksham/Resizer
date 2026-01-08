# File Compressor Suite

A multi-page Streamlit application with ULTRA STRICT file compression tools.

## Features

### 🖼️ Image Compressor
- **Target Range**: 55-95 KB (STRICT)
- Converts any image format (JPG, PNG, WEBP, HEIC, etc.) to JPG
- 5-phase iterative algorithm guarantees exact size range
- Upscales tiny images, downscales large images
- Batch processing with ZIP download

### 📄 PDF Compressor  
- **Target Range**: 125-175 KB (STRICT)
- Compresses any PDF to exact size range
- 3-phase iterative algorithm with DPI and quality adjustment
- Maintains document readability
- Batch processing with ZIP download

## Installation

```bash
pip install -r requirements.txt
```

## Usage

Run the main app:
```bash
streamlit run app.py
```

Navigate between tools using the sidebar:
- 🖼️ Image Compressor (55-95 KB)
- 📄 PDF Compressor (125-175 KB)

## Files

- `app.py` - Main navigation page
- `image_compressor.py` - Image compression module (55-95 KB)
- `pdf_compressor.py` - PDF compression module (125-175 KB)
- `requirements.txt` - Python dependencies

## Strict Guarantees

Both tools use multi-phase iterative algorithms:
- Coarse adjustment phase
- Binary search optimization
- Micro-tuning with 1-2% increments
- Exhaustive parameter scanning
- Up to 100+ iterations per file

**NO files outside target ranges will be accepted!**

## Deployment

Deploy to Streamlit Cloud:
1. Push to GitHub
2. Connect to Streamlit Cloud
3. Deploy from `app.py`

Your files will be accessible from any device!
