import sys
import uuid
import cv2
import numpy as np
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Request, Form
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, FileResponse, Response, JSONResponse, StreamingResponse

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR / "src"))

from ahsapgoz.detector import YOLODetector
from ahsapgoz.anomaly import AnomalyDetector
from ahsapgoz.analysis import DefectAnalyzer
from ahsapgoz.report import PDFReportGenerator
from ahsapgoz.ai_report import AIReportGenerator

app = FastAPI(title="AhşapGöz Web Uygulaması")

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")
app.mount("/outputs", StaticFiles(directory=str(BASE_DIR / "outputs")), name="outputs")
templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))

yolo_detector = YOLODetector(conf_threshold=0.03)
anomaly_detector = AnomalyDetector()
analyzer = DefectAnalyzer()
pdf_generator = PDFReportGenerator()
ai_generator = AIReportGenerator()

LATEST_ANALYSIS = {}


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return Response(status_code=204)


@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.post("/analyze", response_class=HTMLResponse)
async def analyze_image(
    request: Request,
    file: UploadFile = File(...),
    plate_width_cm: Optional[float] = Form(None),
    plate_height_cm: Optional[float] = Form(None),
):
    global LATEST_ANALYSIS
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if image is None:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"error": "Geçersiz görsel dosyası!"},
        )

    file_id = str(uuid.uuid4())[:8]
    img_h, img_w = image.shape[:2]

    yolo_res = yolo_detector.predict(image)
    anomaly_res = anomaly_detector.compute_heatmap(image)
    surface_area = img_h * img_w
    analysis_res = analyzer.calculate_quality_grade(
        yolo_res["detections"], surface_area, anomaly_res
    )

    # Fiziksel Kalibrasyon Hesabı (px -> mm / cm²)
    calibrated = bool(
        plate_width_cm and plate_height_cm and plate_width_cm > 0 and plate_height_cm > 0
    )
    analysis_res["calibrated"] = calibrated
    if calibrated:
        px_per_mm_x = img_w / (plate_width_cm * 10.0)
        px_per_mm_y = img_h / (plate_height_cm * 10.0)
        total_area_cm2 = round(plate_width_cm * plate_height_cm, 2)
        analysis_res["plate_size_label"] = f"{plate_width_cm} x {plate_height_cm} cm"
        analysis_res["total_defect_area_cm2"] = round(
            total_area_cm2 * (analysis_res["total_defect_ratio_pct"] / 100.0), 2
        )

        for det in analysis_res.get("defects", []):
            _, _, bw, bh = det["bbox"]
            w_mm = round(bw / px_per_mm_x, 1)
            h_mm = round(bh / px_per_mm_y, 1)
            area_cm2 = round((w_mm * h_mm) / 100.0, 2)
            det["width_mm"] = w_mm
            det["height_mm"] = h_mm
            det["area_cm2"] = area_cm2

    uploads_dir = BASE_DIR / "outputs" / "uploads"
    results_dir = BASE_DIR / "outputs" / "results"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)

    ann_path = results_dir / f"annotated_{file_id}.jpg"
    heat_path = results_dir / f"heatmap_{file_id}.jpg"

    final_ann_img = image.copy()
    for det in analysis_res.get("filtered_detections", []):
        x, y, w, h = [int(v) for v in det["bbox"]]
        label_text = f"{det['label']} %{round(det['confidence'] * 100, 1)}"
        color = (0, 200, 0) if det["label"] != "anomali_kusur" else (0, 215, 255)
        cv2.rectangle(final_ann_img, (x, y), (x + w, y + h), color, 2)
        cv2.putText(
            final_ann_img,
            label_text,
            (x, max(y - 8, 15)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            color,
            2,
        )

    cv2.imwrite(str(ann_path), final_ann_img)
    cv2.imwrite(str(heat_path), anomaly_res["overlay"])

    base_url = str(request.base_url).rstrip("/")
    verify_url = f"{base_url}/verify/{file_id}"

    LATEST_ANALYSIS = {
        "id": file_id,
        "result": analysis_res,
        "ann_path": str(ann_path),
        "heat_path": str(heat_path),
        "ai_report": None,
        "verify_url": verify_url,
    }

    context = {
        "result": analysis_res,
        "annotated_image_url": f"/outputs/results/annotated_{file_id}.jpg",
        "heatmap_image_url": f"/outputs/results/heatmap_{file_id}.jpg",
        "file_id": file_id,
    }

    return templates.TemplateResponse(request=request, name="result.html", context=context)


@app.get("/verify/{file_id}", response_class=HTMLResponse)
async def verify_report(file_id: str):
    """QR kod okutulduğunda açılan dijital rapor doğrulama sayfası."""
    if LATEST_ANALYSIS.get("id") == file_id:
        res = LATEST_ANALYSIS["result"]
        cal_html = (
            f"<p><strong>Plaka Ölçüsü:</strong> {res.get('plate_size_label')}</p>"
            f"<p><strong>Kusurlu Alan:</strong> {res.get('total_defect_area_cm2')} cm²</p>"
            if res.get("calibrated")
            else ""
        )
        return f"""
        <div style="font-family:Inter,sans-serif; max-width:520px; margin:60px auto; padding:28px; border:2px solid #16A34A; border-radius:14px; background:#F0FDF4;">
            <h2 style="color:#166534; margin-top:0;">✅ Doğrulanmış Rapor</h2>
            <p><strong>Rapor ID:</strong> #{file_id}</p>
            <p><strong>Kalite Sınıfı:</strong> {res.get('grade')}</p>
            <p><strong>Toplam Kusur:</strong> {res.get('total_defects')} adet</p>
            <p><strong>Kusurlu Alan Oranı:</strong> %{res.get('total_defect_ratio_pct')}</p>
            {cal_html}
            <p style="font-size:0.85rem; color:#4B5563; margin-top:16px;">Bu kayıt AhşapGöz AI Vision sistemi tarafından üretilmiştir.</p>
        </div>
        """
    return HTMLResponse(
        content=f"<div style='font-family:Inter,sans-serif; text-align:center; margin-top:60px;'><h2>⚠️ Kayıt Bulunamadı</h2><p>#{file_id} kodlu rapor doğrulanamadı veya oturum süresi doldu.</p></div>",
        status_code=404,
    )


@app.post("/ai-analyze-stream/{file_id}")
def run_ai_analysis_stream(file_id: str):
    if LATEST_ANALYSIS.get("id") != file_id:
        return JSONResponse(status_code=404, content={"error": "Analiz verisi bulunamadı."})

    if LATEST_ANALYSIS.get("ai_report"):
        def cached_gen():
            yield LATEST_ANALYSIS["ai_report"]
        return StreamingResponse(cached_gen(), media_type="text/plain; charset=utf-8")

    def event_generator():
        full_chunks = []
        for chunk in ai_generator.generate_ai_analysis_stream(LATEST_ANALYSIS["result"]):
            full_chunks.append(chunk)
            yield chunk
        final_text = "".join(full_chunks)
        if final_text.strip() and not final_text.strip().startswith(("[Sistem Uyarısı", "HATA:")):
            LATEST_ANALYSIS["ai_report"] = final_text

    return StreamingResponse(event_generator(), media_type="text/plain; charset=utf-8")


@app.post("/ai-analyze/{file_id}")
def run_ai_analysis(file_id: str):
    if LATEST_ANALYSIS.get("id") != file_id:
        return JSONResponse(status_code=404, content={"success": False, "error": "Analiz verisi bulunamadı."})

    if LATEST_ANALYSIS.get("ai_report"):
        return {"success": True, "report_text": LATEST_ANALYSIS["ai_report"]}

    res = ai_generator.generate_ai_analysis(LATEST_ANALYSIS["result"])
    if res.get("success"):
        LATEST_ANALYSIS["ai_report"] = res.get("report_text")
        return {"success": True, "report_text": res.get("report_text")}
    return JSONResponse(status_code=500, content={"success": False, "error": res.get("error")})


@app.get("/report/{file_id}.pdf")
async def download_pdf_report(file_id: str):
    reports_dir = BASE_DIR / "outputs" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = str(reports_dir / f"rapor_{file_id}.pdf")

    if LATEST_ANALYSIS.get("id") == file_id:
        pdf_generator.generate_report(
            LATEST_ANALYSIS["result"],
            LATEST_ANALYSIS["ann_path"],
            LATEST_ANALYSIS["heat_path"],
            pdf_path,
            ai_text=LATEST_ANALYSIS.get("ai_report"),
            verify_url=LATEST_ANALYSIS.get("verify_url"),
        )
        return FileResponse(
            pdf_path,
            media_type="application/pdf",
            filename=f"AhsapGoz_Rapor_{file_id}.pdf",
        )

    return {"error": "Rapor bulunamadı veya süresi doldu."}
