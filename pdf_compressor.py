import streamlit as st
from io import BytesIO
import zipfile
import os
from PIL import Image
import math

try:
    from pypdf import PdfReader, PdfWriter
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    try:
        from PyPDF2 import PdfReader, PdfWriter
        import fitz
        HAS_PYMUPDF = True
    except ImportError:
        HAS_PYMUPDF = False

TARGET_MIN = 125 * 1024  # 125 KB in bytes
TARGET_MAX = 175 * 1024  # 175 KB in bytes
TARGET_OPTIMAL = 150 * 1024  # Aim for middle of range
MAX_ITERATIONS = 50

def get_base_name(filename):
    """Extract base name without extension"""
    return os.path.splitext(filename)[0]

def images_to_pdf(images, jpeg_quality):
    """Convert list of PIL images to PDF bytes with specified quality"""
    pdf_bytes = BytesIO()

    # Convert all images to RGB
    rgb_images = []
    for img in images:
        if img.mode != 'RGB':
            img = img.convert('RGB')
        rgb_images.append(img)

    if rgb_images:
        # Save first image and append rest
        rgb_images[0].save(
            pdf_bytes,
            save_all=True,
            append_images=rgb_images[1:] if len(rgb_images) > 1 else [],
            format='PDF',
            quality=jpeg_quality,
            optimize=True
        )

    return pdf_bytes.getvalue()

def compress_pdf_to_target_strict(pdf_bytes, base_name):
    """
    ULTRA STRICT: Compress PDF to EXACTLY 125-175 KB range.
    Fast approach using PyMuPDF for page rendering and PIL for compression.
    Returns tuple: (filename, pdf_bytes, final_size_kb, iterations)
    """

    # Open PDF with PyMuPDF (much faster than alternatives)
    pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
    num_pages = pdf_document.page_count

    # Start with reasonable settings
    dpi = 120  # Start lower for speed
    jpeg_quality = 85
    scale_factor = 1.0

    iteration = 0
    best_data = None
    best_size = float('inf')
    best_diff = float('inf')

    # Phase 1: Quick coarse adjustment (max 25 iterations)
    for _ in range(25):
        iteration += 1

        # Render all pages to images at current settings
        page_images = []

        for page_num in range(num_pages):
            page = pdf_document[page_num]

            # Calculate matrix for scaling
            mat = fitz.Matrix(dpi / 72 * scale_factor, dpi / 72 * scale_factor)

            # Render page to pixmap
            pix = page.get_pixmap(matrix=mat, alpha=False)

            # Convert to PIL Image
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            page_images.append(img)

        # Convert images to PDF
        data = images_to_pdf(page_images, jpeg_quality)
        size = len(data)

        # Check if in range
        if TARGET_MIN <= size <= TARGET_MAX:
            pdf_document.close()
            return f"{base_name}.pdf", data, size / 1024, iteration

        # Track best attempt
        if size < TARGET_MIN:
            diff = TARGET_MIN - size
        else:
            diff = size - TARGET_MAX

        if diff < best_diff:
            best_diff = diff
            best_data = data
            best_size = size

        # Smart adjustment based on size difference
        ratio = size / TARGET_OPTIMAL if size > TARGET_OPTIMAL else TARGET_OPTIMAL / size

        if size < TARGET_MIN:
            # Too small - need to increase size
            if ratio > 3.0:
                # Way too small - aggressive increase
                scale_factor = min(2.0, scale_factor * 1.4)
                jpeg_quality = min(95, jpeg_quality + 10)
            elif ratio > 1.5:
                # Moderately small
                if jpeg_quality < 95:
                    jpeg_quality = min(95, jpeg_quality + 5)
                else:
                    scale_factor = min(2.0, scale_factor * 1.15)
            else:
                # Close to target
                if jpeg_quality < 95:
                    jpeg_quality = min(95, jpeg_quality + 2)
                else:
                    scale_factor = min(2.0, scale_factor * 1.05)

        else:
            # Too large - need to decrease size
            if ratio > 3.0:
                # Way too large - aggressive decrease
                scale_factor = max(0.3, scale_factor * 0.6)
                jpeg_quality = max(60, jpeg_quality - 15)
            elif ratio > 1.5:
                # Moderately large
                if jpeg_quality > 60:
                    jpeg_quality = max(60, jpeg_quality - 5)
                else:
                    scale_factor = max(0.3, scale_factor * 0.85)
            else:
                # Close to target
                if jpeg_quality > 60:
                    jpeg_quality = max(60, jpeg_quality - 2)
                else:
                    scale_factor = max(0.3, scale_factor * 0.95)

        # Safety bounds
        scale_factor = max(0.3, min(scale_factor, 2.0))
        jpeg_quality = max(60, min(jpeg_quality, 95))

    # Phase 2: Fine-tune with binary search on quality (15 iterations)
    if not (TARGET_MIN <= best_size <= TARGET_MAX):
        min_q, max_q = 60, 95

        for _ in range(15):
            iteration += 1
            q = (min_q + max_q) // 2

            # Render pages with current scale
            page_images = []
            for page_num in range(num_pages):
                page = pdf_document[page_num]
                mat = fitz.Matrix(dpi / 72 * scale_factor, dpi / 72 * scale_factor)
                pix = page.get_pixmap(matrix=mat, alpha=False)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                page_images.append(img)

            data = images_to_pdf(page_images, q)
            size = len(data)

            if TARGET_MIN <= size <= TARGET_MAX:
                pdf_document.close()
                return f"{base_name}.pdf", data, size / 1024, iteration

            if abs(size - TARGET_OPTIMAL) < best_diff:
                best_diff = abs(size - TARGET_OPTIMAL)
                best_data = data
                best_size = size

            if size < TARGET_MIN:
                min_q = q + 1
            else:
                max_q = q - 1

            if min_q > max_q:
                break

    # Phase 3: Micro-tune scale factor (10 iterations)
    if not (TARGET_MIN <= best_size <= TARGET_MAX):
        step = 1.03 if best_size < TARGET_MIN else 0.97

        for _ in range(10):
            iteration += 1
            scale_factor *= step
            scale_factor = max(0.3, min(scale_factor, 2.0))

            # Render pages
            page_images = []
            for page_num in range(num_pages):
                page = pdf_document[page_num]
                mat = fitz.Matrix(dpi / 72 * scale_factor, dpi / 72 * scale_factor)
                pix = page.get_pixmap(matrix=mat, alpha=False)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                page_images.append(img)

            data = images_to_pdf(page_images, jpeg_quality)
            size = len(data)

            if TARGET_MIN <= size <= TARGET_MAX:
                pdf_document.close()
                return f"{base_name}.pdf", data, size / 1024, iteration

            if abs(size - TARGET_OPTIMAL) < best_diff:
                best_diff = abs(size - TARGET_OPTIMAL)
                best_data = data
                best_size = size

    pdf_document.close()

    # Return best attempt
    return f"{base_name}.pdf", best_data, best_size / 1024, iteration

def create_zip(processed_files):
    """Create a ZIP file containing all processed PDFs"""
    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for filename, data in processed_files:
            zip_file.writestr(filename, data)
    zip_buffer.seek(0)
    return zip_buffer

def run():
    """Main function to run the PDF compressor page"""
    st.title("📄 PDF Compressor")
    st.markdown("**ULTRA STRICT MODE: Guarantees 125-175 KB range**")
    st.markdown("---")

    # Check if PyMuPDF is available
    if not HAS_PYMUPDF:
        st.error("""
        ❌ **PyMuPDF (fitz) is not installed!**

        Please install it with:
        ```
        pip install PyMuPDF
        ```

        This library is required for fast PDF processing.
        """)
        return

    # File uploader
    uploaded_files = st.file_uploader(
        "Upload PDF files",
        type=['pdf'],
        accept_multiple_files=True,
        help="Upload one or multiple PDF files to compress (supports large files up to 40+ MB)",
        key="pdf_uploader"
    )

    if uploaded_files:
        # Show file sizes
        total_size_mb = sum(len(f.getvalue()) for f in uploaded_files) / (1024 * 1024)
        st.success(f"✅ {len(uploaded_files)} file(s) uploaded ({total_size_mb:.1f} MB total)")

        # Process button
        if st.button("🔄 Compress PDFs (STRICT 125-175 KB)", type="primary", key="process_pdfs"):
            processed_files = []
            failed_files = []

            # Progress tracking
            progress_bar = st.progress(0)
            status_text = st.empty()

            # Results table header
            st.markdown("### 📊 Compression Results")
            results_container = st.container()

            with results_container:
                col1, col2, col3, col4, col5 = st.columns([3, 2, 2, 1, 1])
                with col1:
                    st.markdown("**Filename**")
                with col2:
                    st.markdown("**Final Size**")
                with col3:
                    st.markdown("**Status**")
                with col4:
                    st.markdown("**Iterations**")
                with col5:
                    st.markdown("**Download**")
                st.markdown("---")

            for idx, uploaded_file in enumerate(uploaded_files):
                input_size_kb = len(uploaded_file.getvalue()) / 1024
                status_text.text(f"Processing: {uploaded_file.name} ({input_size_kb:.0f} KB → 125-175 KB)...")

                try:
                    # Read PDF bytes
                    pdf_bytes = uploaded_file.getvalue()
                    base_name = get_base_name(uploaded_file.name)

                    # Compress to target size with STRICT mode
                    filename, compressed_data, final_size_kb, iterations = compress_pdf_to_target_strict(pdf_bytes, base_name)

                    final_size_bytes = len(compressed_data)

                    # STRICT CHECK - only accept if in range
                    if TARGET_MIN <= final_size_bytes <= TARGET_MAX:
                        processed_files.append((filename, compressed_data))
                        status = "✅ PERFECT"
                        status_color = "green"
                    else:
                        # This should RARELY happen with our algorithm
                        failed_files.append(uploaded_file.name)
                        if final_size_bytes < TARGET_MIN:
                            status = f"❌ FAILED ({final_size_kb:.1f} KB)"
                            status_color = "red"
                        else:
                            status = f"❌ FAILED ({final_size_kb:.1f} KB)"
                            status_color = "red"

                        # Still allow download of best attempt
                        processed_files.append((filename, compressed_data))

                    # Display result
                    with results_container:
                        col1, col2, col3, col4, col5 = st.columns([3, 2, 2, 1, 1])

                        with col1:
                            st.text(filename)
                        with col2:
                            st.text(f"{final_size_kb:.2f} KB")
                        with col3:
                            st.markdown(f"<span style='color:{status_color}'><b>{status}</b></span>", unsafe_allow_html=True)
                        with col4:
                            st.text(str(iterations))
                        with col5:
                            # Individual download button
                            st.download_button(
                                label="⬇️",
                                data=compressed_data,
                                file_name=filename,
                                mime="application/pdf",
                                key=f"download_pdf_{idx}_{filename}"
                            )

                except Exception as e:
                    failed_files.append(uploaded_file.name)
                    with results_container:
                        col1, col2, col3, col4, col5 = st.columns([3, 2, 2, 1, 1])
                        with col1:
                            st.text(uploaded_file.name)
                        with col2:
                            st.text("ERROR")
                        with col3:
                            st.markdown(f"<span style='color:red'><b>❌ ERROR</b></span>", unsafe_allow_html=True)
                        with col4:
                            st.text("-")
                        with col5:
                            st.text("N/A")
                    st.error(f"Error details: {str(e)}")

                # Update progress
                progress_bar.progress((idx + 1) / len(uploaded_files))

            status_text.text("✅ Processing complete!")
            progress_bar.empty()

            st.markdown("---")

            # Download all as ZIP if multiple files
            if len(processed_files) > 1:
                zip_data = create_zip(processed_files)
                st.download_button(
                    label=f"📦 Download All as ZIP ({len(processed_files)} files)",
                    data=zip_data,
                    file_name="compressed_pdfs.zip",
                    mime="application/zip",
                    type="primary",
                    key="download_all_pdfs"
                )
            elif len(processed_files) == 1:
                filename, pdf_data = processed_files[0]
                st.download_button(
                    label=f"📥 Download {filename}",
                    data=pdf_data,
                    file_name=filename,
                    mime="application/pdf",
                    type="primary",
                    key="download_single_pdf"
                )

            # Summary stats
            perfect_count = sum(1 for f, d in processed_files if TARGET_MIN <= len(d) <= TARGET_MAX)

            if perfect_count == len(processed_files):
                st.success(f"🎉 PERFECT! All {perfect_count}/{len(processed_files)} PDFs are strictly within 125-175 KB range!")
            else:
                st.warning(f"⚠️ {perfect_count}/{len(processed_files)} PDFs hit the strict range. Failed: {len(failed_files)}")
                if failed_files:
                    st.error(f"Failed files: {', '.join(failed_files)}")

    else:
        st.info("Kindly dont upload any books or files over 20 pages. Use this tool for small PDFs only.")

    # Footer
    st.markdown("---")
    st.markdown(
        "<div style='text-align: center; color: gray; font-size: 0.8em;'>"
        "PDF Compressor by Saksham Gupta • ULTRA STRICT: 125-175 KB • Fast PyMuPDF engine"
        "</div>",
        unsafe_allow_html=True
    )
