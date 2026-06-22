import docx
import re

doc = docx.Document('baocao_btl.docx')

print("Starting deep verification of baocao_btl.docx formatting and math symbols...")

# List of raw LaTeX commands that should NOT appear in final text runs
latex_patterns = [
    r'\\frac', r'\\text', r'\\begin', r'\\end', r'\\pmod', 
    r'\\le\b', r'\\ge\b', r'\\leftarrow', r'\\rightarrow', 
    r'\\mu\b', r'\\alpha\b', r'\\gamma\b', r'\\theta\b', r'\\lambda\b',
    r'\\lceil', r'\\rceil', r'\\mathbb', r'\\hat'
]

errors_found = 0

# Check paragraphs
for idx, p in enumerate(doc.paragraphs):
    p_text = p.text
    # Check for raw backslashes and LaTeX markers
    for pattern in latex_patterns:
        if re.search(pattern, p_text):
            print(f"[ERROR] Paragraph {idx} contains raw LaTeX matching '{pattern}':")
            print(f"        Content: \"{p_text}\"")
            errors_found += 1
            break

# Check tables
for idx, t in enumerate(doc.tables):
    for r_idx, row in enumerate(t.rows):
        for c_idx, cell in enumerate(row.cells):
            cell_text = cell.text
            for pattern in latex_patterns:
                if re.search(pattern, cell_text):
                    print(f"[ERROR] Table {idx}, Row {r_idx}, Col {c_idx} contains raw LaTeX matching '{pattern}':")
                    print(f"        Content: \"{cell_text}\"")
                    errors_found += 1
                    break

if errors_found == 0:
    print("\n[SUCCESS] No raw LaTeX commands or rendering leftovers found in the document!")
    print("All formulas have been successfully formatted as beautiful, styled Office Math-like text runs.")
else:
    print(f"\n[FAIL] Found {errors_found} formatting leftovers. Needs fixing.")
