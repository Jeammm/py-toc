import streamlit as st
import fitz  # PyMuPDF
import io
import re

# Set up page config
st.set_page_config(page_title="PDF TOC Generator", page_icon="📄", layout="centered")

st.title("📄 Thai PDF TOC Generator")
st.write("Upload your PDF. The app will automatically find sections starting with **'หมวด'**, generate a clickable Table of Contents, and insert it as the first page.")

# Font Configuration 
# Note: When deploying publicly, ensure 'Sarabun-Regular.ttf' is uploaded to your GitHub repository.
FONT_PATH = "./Sarabun/Sarabun-Regular.ttf"

def extract_toc_candidates(doc):
    """Scans the PDF to find categories like 'หมวด ก' and maps them to 1-based page numbers."""
    extracted_toc = []
    # Regular expression to match 'หมวด' followed by Thai characters
    pattern = re.compile(r"หมวด\s+([ก-ฮ])")

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        
        match = pattern.search(text)
        if match:
            category = match.group(1)
            # PDF page index is 0-based, human reader page is 1-based.
            # Since we will add 1 new page at the beginning later, the original page 'X' will become 'X + 1'
            actual_future_page = page_num + 2 
            
            # Prevent duplicates if the category appears multiple times
            if not any(item['category'] == category for item in extracted_toc):
                extracted_toc.append({"category": category, "page": actual_future_page})
                
    # Sort categories alphabetically by Thai character order if needed
    return extracted_toc

def generate_pdf_toc(uploaded_file, toc_pages):
    """Processes the PDF in memory and returns a bytes object."""
    # Open PDF from bytes stream
    file_bytes = uploaded_file.read()
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    
    original_first_page = doc[0]
    page_rect = original_first_page.rect
    page_width = page_rect.width
    page_height = page_rect.height
    
    # Insert new blank page at index 0
    doc.insert_page(0, width=page_width, height=page_height)
    toc_page = doc[0]
    
    try:
        my_font = fitz.Font(fontname="sarabun", fontfile=FONT_PATH)
        toc_page.insert_font(fontname="sarabun", fontfile=FONT_PATH)
    except Exception:
        st.error("Font file not found! Please ensure Sarabun-Regular.ttf is in the correct directory.")
        return None

    # Title
    toc_page.insert_text((50, 40), "สารบัญ (Table of Contents)", fontsize=12, fontname="sarabun")

    # Layout
    start_y = 70
    line_spacing = 22
    col_x = 70
    
    current_y = start_y
    for item in toc_pages:
        # Dynamically calculate dots based on length to make it look clean
        dots = "." * (80 - len(item['category']) - len(str(item['page'])))
        display_text = f"หมวด {item['category']} {dots} {item['page']}"
        
        # Draw text
        toc_page.insert_text((col_x, current_y), display_text, fontsize=12, fontname="sarabun", color=(0, 0, 0.8))
        
        # Clickable Link Box
        text_width = my_font.text_length(display_text, fontsize=12)
        link_rect = fitz.Rect(col_x, current_y - 12, col_x + text_width, current_y + 3)
        
        link_action = {
            "kind": fitz.LINK_GOTO,
            "page": item['page'] - 1, # Points to the 0-indexed page in the new PDF structure
            "from": link_rect
        }
        toc_page.insert_link(link_action)
        current_y += line_spacing

    # Save to a bytes buffer instead of a local file path
    output_buffer = io.BytesIO()
    doc.save(output_buffer)
    doc.close()
    output_buffer.seek(0)
    return output_buffer

# --- UI Flow ---

uploaded_file = st.file_uploader("Choose a PDF file", type=["pdf"])

if uploaded_file is not None:
    # Read file temporarily to parse contents
    with st.spinner("Analyzing PDF structure..."):
        file_bytes = uploaded_file.getvalue()
        temp_doc = fitz.open(stream=file_bytes, filetype="pdf")
        detected_toc = extract_toc_candidates(temp_doc)
        temp_doc.close()

    if not detected_toc:
        st.warning("No 'หมวด' markers detected in this PDF. Check your text format.")
    else:
        st.success(f"Successfully detected {len(detected_toc)} chapters!")
        
        # Display preview table to user
        st.write("### Preview of Found Chapters")
        st.dataframe(detected_toc, use_container_width=True)
        
        # Generate Button
        if st.button("Generate Clickable PDF", type="primary"):
            with st.spinner("Embedding clickable Table of Contents..."):
                # Reset file pointer and process
                uploaded_file.seek(0)
                final_pdf_buffer = generate_pdf_toc(uploaded_file, detected_toc)
                
                if final_pdf_buffer:
                    st.balloons()
                    # Download Button appears only after successful generation
                    st.download_button(
                        label="⬇️ Download PDF with TOC",
                        data=final_pdf_buffer,
                        file_name=f"TOC_{uploaded_file.name}",
                        mime="application/pdf"
                    )