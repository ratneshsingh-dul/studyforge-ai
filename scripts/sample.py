"""Regenerate the original three-page interview handout."""
from pathlib import Path
from textwrap import wrap
from reportlab.pdfgen.canvas import Canvas

target = Path(__file__).resolve().parents[1] / "app" / "static" / "retrieval-notes.pdf"
target.parent.mkdir(exist_ok=True)
pages = [
    ("Retrieval", "Retrieval selects passages from a collection before an answer is written. BM25 ranks passages by the words they share with the question. Rare terms carry more weight than common terms."),
    ("Recall", "Recall measures the fraction of relevant passages that a search returns. If four passages are relevant and the first three results contain two of them, recall at three is one half."),
    ("Grounding", "Grounding connects an answer to evidence from the selected passages. A citation identifies the document and page. When the evidence is insufficient, the assistant should abstain.")
]
pdf = Canvas(str(target), invariant=1)
pdf.setTitle("Retrieval field notes")
for number, (title, body) in enumerate(pages, 1):
    pdf.setFillColorRGB(.12,.25,.22)
    pdf.setFont("Helvetica",12)
    pdf.drawString(54,760,"STUDYFORGE   /   FIELD NOTES")
    pdf.setFont("Times-Bold",36)
    pdf.drawString(54,690,title)
    pdf.setFont("Helvetica",14)
    for idx, line in enumerate(wrap(body,62)):
        pdf.drawString(54,630-idx*24,line)
    pdf.drawString(54,70,f"Information retrieval   /   {number}")
    pdf.showPage()
pdf.save()
