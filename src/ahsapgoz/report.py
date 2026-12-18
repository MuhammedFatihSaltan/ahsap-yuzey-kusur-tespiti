import os
from io import BytesIO
from datetime import datetime
from pathlib import Path
import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


class PDFReportGenerator:
    """AhşapGöz analiz sonuçlarını QR doğrulamalı ve Türkçe karakter destekli PDF raporuna dönüştürür."""

    def __init__(self):
        self.font_name = "Helvetica"
        self.font_bold = "Helvetica-Bold"
        self._register_turkish_fonts()

    def _register_turkish_fonts(self):
        """Windows/Linux ortamında Türkçe karakter destekleyen TrueType fontu kaydeder."""
        font_candidates = [
            ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
            ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
        ]
        for regular_path, bold_path in font_candidates:
            if Path(regular_path).exists() and Path(bold_path).exists():
                try:
                    pdfmetrics.registerFont(TTFont("TRFont", regular_path))
                    pdfmetrics.registerFont(TTFont("TRFont-Bold", bold_path))
                    self.font_name = "TRFont"
                    self.font_bold = "TRFont-Bold"
                    return
                except Exception as e:
                    print(f"[UYARI] Font kaydedilemedi ({regular_path}): {e}")
                    continue
        print("[UYARI] Türkçe destekli TrueType font bulunamadı, Helvetica kullanılacak!")

    def _draw_qr_code(self, pdf_canvas, verify_url: str, x: float, y: float, size: float = 60.0):
        """PDF raporunun sağ üst köşesine doğrulama QR kodu basar."""
        if not verify_url:
            return
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=4,
            border=2,
        )
        qr.add_data(verify_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#2C1E16", back_color="white")

        buf = BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        pdf_canvas.drawImage(ImageReader(buf), x, y, width=size, height=size)
        pdf_canvas.setFont(self.font_name, 6.5)
        pdf_canvas.setFillColor(colors.HexColor("#FDE68A"))
        pdf_canvas.drawCentredString(x + size / 2, y - 8, "Rapor Doğrulama")

    def _draw_line_with_break(self, pdf_canvas, text: str, x: float, y: float, line_height: float, font_size: float) -> float:
        """Gerekirse yeni sayfaya geçerek tek bir satır çizer."""
        _, height = A4
        if y < 55:
            pdf_canvas.showPage()
            y = height - 50
            pdf_canvas.setFont(self.font_name, font_size)
            pdf_canvas.setFillColor(colors.HexColor("#1F2937"))
        pdf_canvas.drawString(x, y, text)
        return y - line_height

    def _draw_paragraph(self, pdf_canvas, paragraph: str, x: float, y: float, max_width: float, line_height: float, font_size: float) -> float:
        """Tek bir paragrafı satırlara bölerek çizer."""
        clean_p = paragraph.replace("**", "").replace("### ", "").strip()
        if not clean_p:
            return y - (line_height * 0.6)

        if paragraph.strip().startswith("### "):
            pdf_canvas.setFont(self.font_bold, font_size + 1)
            pdf_canvas.setFillColor(colors.HexColor("#5B21B6"))
            y -= 4
        else:
            pdf_canvas.setFont(self.font_name, font_size)
            pdf_canvas.setFillColor(colors.HexColor("#1F2937"))

        current_line = ""
        for word in clean_p.split(" "):
            test_line = f"{current_line} {word}".strip()
            if pdfmetrics.stringWidth(test_line, pdf_canvas._fontname, pdf_canvas._fontsize) <= max_width:
                current_line = test_line
            else:
                y = self._draw_line_with_break(pdf_canvas, current_line, x, y, line_height, font_size)
                current_line = word

        if current_line:
            y = self._draw_line_with_break(pdf_canvas, current_line, x, y, line_height, font_size)
        return y

    def _draw_wrapped_text(
        self,
        pdf_canvas,
        text: str,
        x: float,
        y: float,
        max_width: float,
        line_height: float = 13.0,
        font_size: float = 9.0,
    ) -> float:
        """Uzun metinleri sayfa genişliğine göre satırlara böler ve sayfa sonu taşmasını yönetir."""
        pdf_canvas.setFont(self.font_name, font_size)
        pdf_canvas.setFillColor(colors.HexColor("#1F2937"))
        for paragraph in text.split("\n"):
            y = self._draw_paragraph(pdf_canvas, paragraph, x, y, max_width, line_height, font_size)
        return y

    def _draw_header(self, c, width: float, height: float, verify_url: str = None):
        """Raporun üst başlık bandını ve QR kodunu çizer."""
        c.setFillColor(colors.HexColor("#2C1E16"))
        c.rect(0, height - 95, width, 95, fill=1, stroke=0)

        c.setFillColor(colors.white)
        c.setFont(self.font_bold, 18)
        c.drawString(35, height - 42, "AhşapGöz AI — Kalite Kontrol Raporu")

        c.setFillColor(colors.HexColor("#E5DDD5"))
        c.setFont(self.font_name, 9.5)
        now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
        c.drawString(35, height - 62, f"Tarih: {now_str} | Sistem: Endüstriyel Yüzey Analiz Platformu")

        if verify_url:
            c.drawString(35, height - 78, f"Doğrulama Linki: {verify_url}")
            self._draw_qr_code(c, verify_url, width - 92, height - 80, size=56.0)

    def _draw_summary_box(self, c, width: float, y: float, analysis_result: dict) -> float:
        """Kalite sınıfı ve toplam kusur özet kutusunu çizer."""
        grade = analysis_result.get("grade", "Belirsiz")
        total_defects = analysis_result.get("total_defects", 0)
        ratio = analysis_result.get("total_defect_ratio_pct", 0.0)
        calibrated = analysis_result.get("calibrated", False)

        c.setFillColor(colors.HexColor("#F8F5F2"))
        c.setStrokeColor(colors.HexColor("#E5DDD5"))
        c.roundRect(35, y - 54, width - 70, 58, 6, fill=1, stroke=1)

        c.setFillColor(colors.HexColor("#2C1E16"))
        c.setFont(self.font_bold, 11)
        c.drawString(48, y - 20, f"Kalite Sınıfı: {grade}")
        c.setFont(self.font_name, 9.5)
        c.drawString(48, y - 38, f"Açıklama: {analysis_result.get('grade_explanation', '-')}")

        c.setFont(self.font_bold, 10)
        c.drawRightString(width - 48, y - 20, f"Toplam Kusur: {total_defects} adet")
        area_text = f"Kusurlu Alan: %{ratio}"
        if calibrated:
            area_text += f" ({analysis_result.get('total_defect_area_cm2', 0)} cm²)"
        c.drawRightString(width - 48, y - 38, area_text)

        return y - 78

    def _draw_images(self, c, width: float, y: float, annotated_img_path: str, heatmap_img_path: str) -> float:
        """YOLO ve ısı haritası görsellerini yan yana çizer."""
        img_w = (width - 86) / 2
        img_h = 165

        c.setFont(self.font_bold, 10)
        c.setFillColor(colors.HexColor("#2C1E16"))
        c.drawString(35, y, "İşaretlenmiş Kusurlar (YOLO)")
        c.drawString(35 + img_w + 16, y, "Anomali Isı Haritası (Heatmap)")
        y -= img_h + 6

        if annotated_img_path and os.path.exists(annotated_img_path):
            c.drawImage(annotated_img_path, 35, y, width=img_w, height=img_h, preserveAspectRatio=True, mask="auto")
        if heatmap_img_path and os.path.exists(heatmap_img_path):
            c.drawImage(heatmap_img_path, 35 + img_w + 16, y, width=img_w, height=img_h, preserveAspectRatio=True, mask="auto")

        return y - 26

    def _draw_defect_row(self, c, width: float, y: float, defect: dict, calibrated: bool) -> float:
        """Tablodaki tek bir kusur satırını çizer."""
        details = defect.get("details", {})
        conf_pct = round(defect.get("confidence", 0.0) * 100, 1)
        c.drawString(42, y, str(details.get("ad", defect.get("label", "-")))[:22])
        c.drawString(165, y, f"%{conf_pct}")
        c.drawString(215, y, f"%{defect.get('surface_ratio_pct', 0)}")

        if calibrated:
            size_str = f"{defect.get('width_mm', 0)}x{defect.get('height_mm', 0)}mm ({defect.get('area_cm2', 0)}cm²)"
            c.drawString(270, y, size_str)
            c.drawString(375, y, str(defect.get("severity", "-")))
            c.drawString(430, y, str(details.get("onerilen_islem", "-"))[:24])
        else:
            c.drawString(275, y, str(defect.get("severity", "-")))
            c.drawString(340, y, str(details.get("onerilen_islem", "-"))[:38])

        c.setStrokeColor(colors.HexColor("#E5DDD5"))
        c.line(35, y - 4, width - 35, y - 4)
        return y - 16

    def _draw_defects_table(self, c, width: float, height: float, y: float, analysis_result: dict) -> float:
        """Kusur detay tablosunun başlığını ve satırlarını çizer."""
        calibrated = analysis_result.get("calibrated", False)
        c.setFont(self.font_bold, 11)
        c.setFillColor(colors.HexColor("#2C1E16"))
        c.drawString(35, y, "Tespit Edilen Kusur Detayları")
        y -= 18

        c.setFillColor(colors.HexColor("#5D4037"))
        c.rect(35, y - 4, width - 70, 18, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont(self.font_bold, 8.5)
        c.drawString(42, y + 2, "Kusur Türü")
        c.drawString(165, y + 2, "Güven")
        c.drawString(215, y + 2, "Yüzey %")
        if calibrated:
            c.drawString(270, y + 2, "Boyut (mm / cm²)")
            c.drawString(375, y + 2, "Şiddet")
            c.drawString(430, y + 2, "Önerilen İşlem")
        else:
            c.drawString(275, y + 2, "Şiddet")
            c.drawString(340, y + 2, "Önerilen İşlem")
        y -= 16

        defects = analysis_result.get("defects", [])
        c.setFont(self.font_name, 8.5)
        c.setFillColor(colors.HexColor("#1F2937"))
        if not defects:
            c.drawString(42, y, "Yüzeyde herhangi bir kusur tespit edilmedi (Temiz Yüzey).")
            return y - 18

        for defect in defects[:10]:
            if y < 90:
                c.showPage()
                y = height - 50
                c.setFont(self.font_name, 8.5)
                c.setFillColor(colors.HexColor("#1F2937"))
            y = self._draw_defect_row(c, width, y, defect, calibrated)
        return y

    def _draw_ai_section(self, c, width: float, height: float, y: float, ai_text: str):
        """Yapay zekâ mühendislik değerlendirmesi bölümünü çizer."""
        y -= 18
        if y < 120:
            c.showPage()
            y = height - 50
        c.setFont(self.font_bold, 11)
        c.setFillColor(colors.HexColor("#5B21B6"))
        c.drawString(35, y, "Yapay Zekâ Detaylı Mühendislik Değerlendirmesi")
        y -= 16
        self._draw_wrapped_text(c, ai_text, 35, y, width - 70, line_height=12.5, font_size=8.8)

    def generate_report(
        self,
        analysis_result: dict,
        annotated_img_path: str,
        heatmap_img_path: str,
        output_pdf_path: str,
        ai_text: str = None,
        verify_url: str = None,
    ):
        """QR kodlu, kalibrasyon verili ve AI değerlendirmeli tam PDF raporu oluşturur."""
        width, height = A4
        c = canvas.Canvas(output_pdf_path, pagesize=A4)

        self._draw_header(c, width, height, verify_url)
        y = self._draw_summary_box(c, width, height - 122, analysis_result)
        y = self._draw_images(c, width, y, annotated_img_path, heatmap_img_path)
        y = self._draw_defects_table(c, width, height, y, analysis_result)

        if ai_text:
            self._draw_ai_section(c, width, height, y, ai_text)

        c.save()
