import docx

doc = docx.Document('baocao_btl.docx')

print(f"Number of tables in baocao_btl.docx: {len(doc.tables)}")

for idx, t in enumerate(doc.tables):
    print(f"\n--- Table {idx} ---")
    headers = [cell.text for cell in t.rows[0].cells]
    print(f"Headers: {headers}")
    for r_idx in range(1, min(4, len(t.rows))):
        row_cells = t.rows[r_idx].cells
        print(f"Row {r_idx}: {[c.text for c in row_cells]}")
