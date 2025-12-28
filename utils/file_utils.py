import tempfile

def save_temp_file(uploaded_file) -> str:
    """
    Save a Streamlit uploaded file to a temp path and return path.
    uploaded_file should be the Streamlit UploadedFile-like object.
    """
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    tmp.write(uploaded_file.getbuffer())
    tmp.close()
    return tmp.name
