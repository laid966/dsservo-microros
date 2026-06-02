#!/usr/bin/env python3
"""Convert project_doc.md to .docx using python-docx"""

import re, os
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

MD = r"D:\servo_1\dsservo2\project_doc.md"
DOCX = r"D:\servo_1\ESP32_Servo_Control_Technical_Document.docx"

doc = Document()
# Set default font
style = doc.styles['Normal']
style.font.name = 'Arial'
style.font.size = Pt(11)

with open(MD, 'r', encoding='utf-8') as f:
    content = f.read()

lines = content.split('\n')

# Track state
code_block = False
list_items = []
in_table = False
table_rows = []

def flush_list():
    global list_items
    for item in list_items:
        p = doc.add_paragraph(item, style='List Bullet')
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.space_before = Pt(2)
    list_items = []

def flush_table():
    global table_rows, in_table
    if not table_rows:
        return
    try:
        # Count max cols
        max_cols = max(len(row.split('|')) for row in table_rows)
        max_cols = max(2, min(max_cols, 8))
        tbl = doc.add_table(rows=len(table_rows), cols=max_cols, style='Light Grid Accent 1')
        for i, row_text in enumerate(table_rows):
            cells = [c.strip() for c in row_text.split('|') if c.strip()]
            for j, cell_text in enumerate(cells[:max_cols]):
                if j < max_cols:
                    tbl.cell(i, j).text = cell_text
                    # Bold header
                    if ':---' in row_text or i == 0:
                        for para in tbl.cell(i, j).paragraphs:
                            for run in para.runs:
                                run.bold = True
        doc.add_paragraph()  # space after table
    except:
        pass
    table_rows = []
    in_table = False

i = 0
while i < len(lines):
    line = lines[i].rstrip()

    # Code block toggle
    if line.startswith('```'):
        code_block = not code_block
        i += 1
        continue

    # Table line
    if '|' in line and not code_block:
        if line.strip().startswith('|'):
            flush_list()
            table_rows.append(line.strip())
            in_table = True
            # Check if next line is separator or data
            if i + 1 < len(lines) and '|' in lines[i + 1] and '---' in lines[i + 1]:
                pass  # keep collecting
            elif i + 1 < len(lines) and '|' in lines[i + 1]:
                pass
            else:
                flush_table()
            i += 1
            continue
        elif in_table:
            flush_table()

    # Heading
    if line.startswith('# ') and not code_block:
        flush_list()
        flush_table()
        heading = line[2:].strip()
        p = doc.add_heading(heading, level=1)
        doc.add_page_break()
    elif line.startswith('## ') and not code_block:
        flush_list()
        flush_table()
        heading = line[3:].strip()
        doc.add_heading(heading, level=2)
    elif line.startswith('### ') and not code_block:
        flush_list()
        flush_table()
        heading = line[4:].strip()
        doc.add_heading(heading, level=3)
    elif line.startswith('- ') and not code_block:
        list_items.append(line[2:])
    elif line.startswith('  - ') and not code_block:
        list_items.append('  ' + line[4:])
    elif line.strip() == '':
        flush_list()
    elif code_block:
        p = doc.add_paragraph()
        run = p.add_run(line)
        run.font.name = 'Consolas'
        run.font.size = Pt(9)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
    elif line.strip() and not code_block:
        flush_list()
        flush_table()
        # Bold indicators
        if line.startswith('**') and '**' in line[2:]:
            p = doc.add_paragraph()
            bold_end = line.index('**', 2)
            run1 = p.add_run(line[2:bold_end])
            run1.bold = True
            if bold_end + 2 < len(line):
                p.add_run(line[bold_end + 2:])
        else:
            doc.add_paragraph(line)
    i += 1

flush_list()
flush_table()

doc.save(DOCX)
print(f"Done: {DOCX}")
