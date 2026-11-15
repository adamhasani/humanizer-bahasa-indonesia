#!/usr/bin/env python3
"""Template DOCX makalah resmi kampus — fix semua bug rendering model.

Jalankan: python3.12 template-makalah-resmi.py input.md output.docx --title "..." --author-file authors.txt
input.md pakai struktur: '# Judul' (cover), '## BAB I ...', '### 1.1 ...', tabel markdown.
authors.txt: satu 'Nama|NIM' per baris.
"""
import argparse, re, sys
from docx import Document
from docx.shared import Pt, Cm, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT

SERIF = 'Times New Roman'

def set_font(run, size=12, bold=False):
    run.font.name = SERIF
    run.font.size = Pt(size)
    run.bold = bold

def add_toc_placeholder(doc):
    """TOC dot-leader: pakai field TOC Word (update saat user buka: F9)."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run('DAFTAR ISI'), 14, True)
    # field TOC asli Word — render dot-leader + nomor halaman otomatis
    fld = doc.add_paragraph()._p
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    fldChar1 = OxmlElement('w:fldChar'); fldChar1.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText'); instr.text = 'TOC \\o "1-3" \\h \\z \\u'
    fldChar2 = OxmlElement('w:fldChar'); fldChar2.set(qn('w:fldCharType'), 'separate')
    t = OxmlElement('w:t'); t.text = 'Tekan F9 untuk update daftar isi'
    fldChar3 = OxmlElement('w:fldChar'); fldChar3.set(qn('w:fldCharType'), 'end')
    run = doc.paragraphs[-1].add_run()._r
    run.append(fldChar1); run.append(instr); run.append(fldChar2); run.append(t); run.append(fldChar3)

def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

def md_table(doc, rows):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = 'Table Grid'  # full grid — bukan garis lurus
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            c = t.cell(i, j)
            c.text = ''
            r = c.paragraphs[0].add_run(cell.strip())
            set_font(r, 11, bold=(i == 0))

def render(md_path, out_path, authors, meta):
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Cm(4); sec.bottom_margin = Cm(3)
    sec.left_margin = Cm(4); sec.right_margin = Cm(3)

    # ---- cover: terpusat ----
    for txt, size, bold, before in [
        (meta['title'], 14, True, 0), ('MAKALAH', 14, True, 12),
        (meta['subtitle'], 12, False, 0)]:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(txt), size, bold)
        p.paragraph_format.space_before = Pt(before)
    logo = doc.add_paragraph(); logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if meta.get('logo'):
        logo.add_run().add_picture(meta['logo'], width=Inches(1.2))
    for txt in ['Disusun oleh:'] + [f'{n} ({nim})' for n, nim in authors]:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(txt), 12)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run(f"{meta['prodi']}\n{meta['univ']}\n{meta['tahun']}"), 12, True)
    page_break(doc)
    add_toc_placeholder(doc)   # daftar isi dot-leader (update F9 di Word)
    page_break(doc)

    # ---- parse markdown body ----
    lines = open(md_path, encoding='utf-8').read().splitlines()
    i, in_table, tbl_rows = 0, False, []
    def flush():
        nonlocal tbl_rows, in_table
        if tbl_rows: md_table(doc, tbl_rows); tbl_rows = []; in_table = False
    while i < len(lines):
        ln = lines[i]
        if ln.startswith('|'):
            in_table = True
            cells = [c for c in ln.strip('|').split('|')]
            if not set(ln.strip()) <= set('|-: '):
                tbl_rows.append(cells)
            i += 1; continue
        flush()
        m = re.match(r'^(#{1,3})\s+(.*)', ln)
        if m:
            level, txt = len(m.group(1)), m.group(2)
            if level == 2 and re.match(r'BAB\s+[IVX]', txt):
                page_break(doc)  # BAB selalu halaman baru
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if level == 2 else WD_ALIGN_PARAGRAPH.LEFT
            set_font(p.add_run(txt), 14 if level <= 2 else 12, True)
        elif ln.startswith('KATA PENGANTAR'):
            page_break(doc)
            p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_font(p.add_run('KATA PENGANTAR'), 14, True)
        elif ln.strip():
            p = doc.add_paragraph(ln.strip())
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.first_line_indent = Cm(1)
            for r in p.runs: set_font(r)
        i += 1
    flush()
    doc.save(out_path)
    # self-check
    d2 = Document(out_path)
    n_grid = sum(1 for t in d2.tables if t.style.name == 'Table Grid')
    assert n_grid == len(d2.tables), 'ada tabel tanpa grid'
    n_breaks = sum(1 for p in d2.paragraphs if 'type="page"' in p._p.xml)
    assert n_breaks >= 2, 'page break kurang'
    print(f'OK {out_path}: {len(d2.paragraphs)} paragraf, {len(d2.tables)} tabel (semua grid), {n_breaks} page break')

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('md'); ap.add_argument('out')
    ap.add_argument('--authors', required=True, help='authors.txt: Nama|NIM per baris')
    ap.add_argument('--title', required=True); ap.add_argument('--subtitle', default='')
    ap.add_argument('--prodi', default='Program Studi Sains Data')
    ap.add_argument('--univ', default='Universitas Harkat Negeri')
    ap.add_argument('--tahun', default='2026'); ap.add_argument('--logo', default='')
    a = ap.parse_args()
    authors = [l.split('|') for l in open(a.authors, encoding='utf-8').read().splitlines() if '|' in l]
    render(a.md, a.out, authors, vars(a))
