import os
import sys
from fpdf import FPDF
from fpdf.enums import XPos, YPos

def clean_text(text):
    replacements = {
        "—": "-",
        "–": "-",
        "•": "*",
        "₹": "Rs.",
        "🚀": "Launch: ",
        "🌐": "Web: ",
        "🔑": "Credentials: ",
        "📐": "Architecture: ",
        "📁": "Directory: ",
        "🌟": "Features: ",
        "💻": "Setup: ",
        "🟢": "[Best Value]",
        "🟡": "[Highest Rated]",
        "🔵": "[Fastest Delivery]",
        "🛠️": "Updates: ",
        "⚙️": "Setup: ",
        "🎈": "Access: ",
        "🧪": "Test Results: ",
        "👉": "Link: ",
        "★": "Star",
        "✔️": "Yes",
        "✓": "Yes",
        "┌": "|", "─": "-", "┐": "|", "│": "|", "├": "|", "└": "|", "┘": "|", "▲": "^", "▼": "v"
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    
    # Keep only latin1 characters to prevent FPDF unicode crash
    cleaned = []
    for char in text:
        try:
            char.encode('latin1')
            cleaned.append(char)
        except UnicodeEncodeError:
            cleaned.append('?')
    return "".join(cleaned)

class DocPDF(FPDF):
    def header(self):
        # Helvetica bold 8
        self.set_font('helvetica', 'B', 8)
        self.set_text_color(120, 110, 180)
        self.cell(0, 10, 'PriceVision AI - Complete System Documentation & Guide', 
                  new_x=XPos.RIGHT, new_y=YPos.TOP, align='L')
        self.set_draw_color(220, 220, 220)
        self.line(15, 17, 195, 17)
        self.ln(10)

    def footer(self):
        # Position at 1.5 cm from bottom
        self.set_y(-15)
        # Helvetica italic 8
        self.set_font('helvetica', 'I', 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f'Page {self.page_no()}/{{nb}}', 
                  new_x=XPos.RIGHT, new_y=YPos.TOP, align='C')

def build_pdf(md_path, pdf_path):
    pdf = DocPDF()
    pdf.alias_nb_pages()
    
    # Set margins BEFORE calling add_page
    pdf.set_margins(15, 20, 15)
    pdf.add_page()
    
    pdf.ln(5)
    
    with open(md_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
        
    in_code_block = False
    
    for line in lines:
        raw_line = line.strip('\n')
        line_str = clean_text(raw_line)
        
        # Handle code blocks
        if line_str.strip().startswith('```'):
            in_code_block = not in_code_block
            continue
            
        if in_code_block:
            pdf.set_font('courier', '', 9)
            pdf.set_text_color(80, 80, 80)
            pdf.set_fill_color(245, 245, 245)
            # Ensure multi_cell moves cursor to next line using new_x and new_y
            pdf.multi_cell(0, 5, line_str, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            continue
            
        # Standard headings and formatting
        if line_str.startswith('# '):
            pdf.ln(8)
            pdf.set_font('helvetica', 'B', 18)
            pdf.set_text_color(90, 60, 180)
            pdf.cell(0, 10, line_str[2:], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(2)
        elif line_str.startswith('## '):
            pdf.ln(6)
            pdf.set_font('helvetica', 'B', 14)
            pdf.set_text_color(50, 50, 50)
            pdf.cell(0, 8, line_str[3:], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(2)
        elif line_str.startswith('### '):
            pdf.ln(4)
            pdf.set_font('helvetica', 'B', 11)
            pdf.set_text_color(80, 80, 80)
            pdf.cell(0, 6, line_str[4:], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(1)
        elif line_str.startswith('---'):
            pdf.ln(4)
            pdf.set_draw_color(230, 230, 230)
            pdf.line(15, pdf.get_y(), 195, pdf.get_y())
            pdf.ln(4)
        elif line_str.strip() == '':
            pdf.ln(3)
        else:
            pdf.set_font('helvetica', '', 10)
            pdf.set_text_color(60, 60, 60)
            
            # Formatting lists using standard single multi_cell with next-line cursor resets
            text = line_str.strip()
            if text.startswith('* ') or text.startswith('- '):
                pdf.multi_cell(0, 5, '  *  ' + text[2:], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            elif text.startswith('1. ') or text.startswith('2. ') or text.startswith('3. ') or text.startswith('4. ') or text.startswith('5. '):
                pdf.multi_cell(0, 5, '  ' + text[:3] + ' ' + text[3:], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            else:
                pdf.multi_cell(0, 5, line_str, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                
    pdf.output(pdf_path)
    print(f"PDF generated successfully at {pdf_path}!")

if __name__ == "__main__":
    md_file = "DOCUMENTATION.md"
    pdf_file = "DOCUMENTATION.pdf"
    if os.path.exists(md_file):
        build_pdf(md_file, pdf_file)
    else:
        print("DOCUMENTATION.md not found!")
