from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from services.diff_service import DiffService
from utils.file_utils import save_temp_file
import tempfile
import os
import shutil
from pathlib import Path

app = FastAPI(
    title="Diff-Checker 2.0 API",
    description="AI-Powered PDF Comparison API",
    version="2.0.0"
)

# CORS middleware for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],  # Vite default port
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Store for temporary files (in production, use proper storage)
TEMP_DIR = Path(tempfile.gettempdir()) / "diff_checker"
TEMP_DIR.mkdir(exist_ok=True)

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Diff-Checker 2.0 API",
        "version": "2.0.0",
        "docs": "/docs"
    }

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "Diff-Checker 2.0"}

@app.post("/api/compare")
async def compare_pdfs(
    file_before: UploadFile = File(..., description="BEFORE PDF document"),
    file_after: UploadFile = File(..., description="AFTER PDF document")
):
    """
    Compare two PDF documents and return differences with highlighted PDFs.
    
    Args:
        file_before: The baseline/older PDF document
        file_after: The modified/newer PDF document
    
    Returns:
        JSON response with comparison results and paths to highlighted PDFs
    """
    # Validate file types
    if not file_before.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="file_before must be a PDF")
    if not file_after.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="file_after must be a PDF")
    
    try:
        # Save uploaded files temporarily
        temp_before = TEMP_DIR / f"before_{file_before.filename}"
        temp_after = TEMP_DIR / f"after_{file_after.filename}"
        
        with open(temp_before, "wb") as f:
            shutil.copyfileobj(file_before.file, f)
        
        with open(temp_after, "wb") as f:
            shutil.copyfileobj(file_after.file, f)
        
        # Run comparison using existing service
        service = DiffService()
        result = service.compare_pdfs(str(temp_before), str(temp_after))
        
        # Convert file paths to downloadable URLs
        if result.get("highlighted_before_pdf"):
            result["highlighted_before_url"] = f"/api/download/before/{Path(result['highlighted_before_pdf']).name}"
        
        if result.get("highlighted_after_pdf"):
            result["highlighted_after_url"] = f"/api/download/after/{Path(result['highlighted_after_pdf']).name}"
        
        # Remove absolute paths from response (keep URLs only)
        result.pop("highlighted_before_pdf", None)
        result.pop("highlighted_after_pdf", None)
        result.pop("original_before_pdf", None)
        result.pop("original_after_pdf", None)
        
        return JSONResponse(content=result)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Comparison failed: {str(e)}")
    
    finally:
        # Cleanup uploaded files
        if temp_before.exists():
            temp_before.unlink()
        if temp_after.exists():
            temp_after.unlink()

@app.get("/api/download/{file_type}/{filename}")
async def download_pdf(file_type: str, filename: str):
    """
    Download highlighted PDF files.
    
    Args:
        file_type: Either 'before' or 'after'
        filename: Name of the file to download
    
    Returns:
        PDF file for download
    """
    # Security: validate file_type
    if file_type not in ["before", "after"]:
        raise HTTPException(status_code=400, detail="Invalid file_type. Must be 'before' or 'after'")
    
    # Look for the file in temp directory
    file_path = Path(tempfile.gettempdir()) / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    # Security: ensure file is a PDF
    if not filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Invalid file type")
    
    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=f"diff_checker_{file_type}_{filename}"
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
