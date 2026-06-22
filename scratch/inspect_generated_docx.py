import docx

doc = docx.Document('baocao_btl.docx')

print("Inspecting generated docx equations & formatting:")
math_count = 0
for idx, p in enumerate(doc.paragraphs):
    # Check if this paragraph has mathematical characteristics or special formatting
    has_math = False
    for r in p.runs:
        if r.font.subscript or r.font.superscript or r.italic or any(c in r.text for c in '≤≥←→·×𝔼̂Â'):
            has_math = True
            break
            
    # Also check if it's center-aligned (block math) or part of a cases list
    if p.alignment == docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER and len(p.text) > 0 and idx > 15: # Skip cover page center text
        has_math = True
        
    if has_math:
        math_count += 1
        print(f"\n[Paragraph {idx}] (Alignment: {p.alignment})")
        run_details = []
        for r in p.runs:
            style = []
            if r.bold: style.append("BOLD")
            if r.italic: style.append("ITALIC")
            if r.font.subscript: style.append("SUB")
            if r.font.superscript: style.append("SUP")
            
            style_str = f"({','.join(style)})" if style else ""
            run_details.append(f"'{r.text}'{style_str}")
            
        print("Runs: " + " | ".join(run_details))
        
        if math_count >= 30: # Limit output
            print("\n... and more math paragraphs found.")
            break
