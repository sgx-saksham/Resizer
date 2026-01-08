import streamlit as st

st.set_page_config(
    page_title="File Compressor Suite",
    page_icon="📦",
    layout="wide"  
)

# Sidebar navigation
st.sidebar.title("📦 File Compressor Suite")
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Select Tool:",
    ["🖼️ Image Compressor", "📄 PDF Compressor"],
    index=0
)

st.sidebar.markdown("---")
st.sidebar.info("""
**Image Compressor**  
Target: 55-95 KB

**PDF Compressor**  
Target: 125-175 KB

Both tools use ultra-strict algorithms to guarantee exact size ranges.
""")

# Route to appropriate page
if page == "🖼️ Image Compressor":
    import image_compressor
    image_compressor.run()
elif page == "📄 PDF Compressor":
    import pdf_compressor
    pdf_compressor.run()