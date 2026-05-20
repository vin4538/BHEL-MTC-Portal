import os
import random
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

def generate_synthetic_data(num_files=5):
    # Ensure a directory exists to save our synthetic PDFs
    os.makedirs("synthetic_vendor_pdfs", exist_ok=True)
    
    # Pool of realistic mock data matching the screenshot structure
    customers = ["Flowsource Process Fittings", "Apex Piping Systems", "Matrix Valve Components"]
    producers = ["Qili Metal Corp", "SteelCraft Industries", "Apex Forge Ltd"]
    inspectors = ["Tera Li", "John Doe", "A. Kumar"]
    
    for i in range(num_files):
        po_number = f"PO-{random.randint(1000, 1999)}"
        heat_number = f"QL{random.randint(200000, 299999)}"
        day = f"{random.randint(1, 28):02d}"
        month = f"{random.randint(1, 12):02d}"
        shipping_date = f"{day}.{month}.2025"
        
        # Randomize values within realistic 316L bounds to test your extraction logic
        val_c = round(random.uniform(0.015, 0.028), 3)
        val_mn = round(random.uniform(1.00, 1.80), 2)
        val_si = round(random.uniform(0.30, 0.70), 2)
        val_s = round(random.uniform(0.010, 0.025), 3)
        val_p = round(random.uniform(0.020, 0.040), 3)
        val_ni = round(random.uniform(10.50, 13.00), 2)
        val_cr = round(random.uniform(16.00, 17.50), 2)
        val_mo = round(random.uniform(2.10, 2.80), 2)
        
        val_yield = random.randint(250, 310)
        val_tensile = random.randint(550, 620)
        val_elong = random.randint(45, 60)
        
        # Setup PDF document
        pdf_path = f"synthetic_vendor_pdfs/{po_number}_{heat_number}.pdf"
        doc = SimpleDocTemplate(pdf_path, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        story = []
        
        styles = getSampleStyleSheet()
        green_text_style = ParagraphStyle('GreenText', parent=styles['Normal'], textColor=colors.HexColor("#2E7D32"), fontSize=10, leading=12)
        bold_label_style = ParagraphStyle('BoldLabel', parent=styles['Normal'], fontName='Helvetica-Bold', alignment=2, fontSize=10, leading=12)
        
        # --- TABLE 1: HEADER METADATA ---
        header_data = [
            [Paragraph("Customer :", bold_label_style), Paragraph(random.choice(customers), green_text_style),
             Paragraph("Producer :", bold_label_style), Paragraph(random.choice(producers), green_text_style),
             Paragraph("Material :", bold_label_style), Paragraph("316L / 1.4404", green_text_style)],
            [Paragraph("Order No. :", bold_label_style), Paragraph(po_number, green_text_style),
             Paragraph("Shipping Date :", bold_label_style), Paragraph(shipping_date, green_text_style),
             Paragraph("According To :", bold_label_style), Paragraph("ASTM A182/A276", green_text_style)],
            [Paragraph("Product :", bold_label_style), Paragraph("1/2\" BPE Ferrule", green_text_style),
             Paragraph("Inspector :", bold_label_style), Paragraph(random.choice(inspectors), green_text_style),
             Paragraph("Heat Number :", bold_label_style), Paragraph(heat_number, green_text_style)]
        ]
        
        t1 = Table(header_data, colWidths=[70, 110, 80, 100, 80, 100])
        t1.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('TOPPADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(t1)
        story.append(Spacer(1, 20))
        
        # --- TABLE 2: CHEMICAL & MECHANICAL PROPERTIES ---
        def g_par(val): return Paragraph(str(val), green_text_style)
        
        composition_data = [
            ["Chemical Composition %", "", "", "", "", "", "", "", "Mechanical Properties", "", ""],
            ["", "C", "Mn", "Si", "S", "P", "Ni", "Cr", "Mo", "Yield\nStrength", "Tensile\nStrength", "Elongation"],
            ["Min", "0.000", "0.00", "0.00", "0.000", "0.000", "10.00", "16.00", "2.00", "", "", ""],
            ["Max", "0.030", "2.00", "1.00", "0.030", "0.045", "14.00", "18.00", "3.00", "Mpa", "", "%"],
            ["Value", g_par(val_c), g_par(val_mn), g_par(val_si), g_par(val_s), g_par(val_p), g_par(val_ni), g_par(val_cr), g_par(val_mo), g_par(val_yield), g_par(val_tensile), g_par(val_elong)]
        ]
        
        t2 = Table(composition_data, colWidths=[45, 38, 38, 38, 38, 38, 38, 38, 38, 55, 55, 55])
        t2.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('SPAN', (0,0), (7,0)),       
            ('SPAN', (8,0), (11,0)),      
            ('SPAN', (9,2), (9,3)),       
            ('SPAN', (10,2), (10,3)),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('FONTNAME', (0,0), (-1,1), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 9),
            ('TEXTCOLOR', (0,0), (-1,-1), colors.black),
        ]))
        story.append(t2)
        story.append(Spacer(1, 15))
        
        footer_text = "We certify that the chemical analysis and/or physical tests were determined by standard methods and are correct as contained in the technical records of the company."
        story.append(Paragraph(footer_text, styles['Normal']))
        
        doc.build(story)
        print(f"Generated: {pdf_path}")

if __name__ == "__main__":
    generate_synthetic_data(10)