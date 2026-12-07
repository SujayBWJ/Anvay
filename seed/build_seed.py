from __future__ import annotations
import json, shutil
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas
from question_data import DBMS, OS

ROOT=Path(__file__).resolve().parent.parent
SEED=Path(__file__).resolve().parent
PDFS=SEED/"pdfs"
FIX=ROOT/"fixtures"
MARK="DEMO DATA - not a real exam paper"
SPECS=[(2021,"May 2021","internal"),(2022,"Nov 2022","semester_end"),(2023,"Nov 2023","semester_end"),(2024,"May 2024","supplementary")]
SUBJECTS=[
{"id":"subject-dbms","slug":"dbms","code":"CSE501","name":"Database Management Systems","programme":"programme-cse","semester":5,"units":[("Database Foundations",[("relational-model","Relational model"),("relational-algebra","Relational algebra")]),("SQL and Design",[("sql","SQL queries"),("normalization","Normalization")]),("Transactions and Storage",[("transactions","Transactions"),("indexing","Indexing and query planning")])]},
{"id":"subject-os","slug":"os","code":"CSE502","name":"Operating Systems","programme":"programme-cse","semester":5,"units":[("Process Management",[("processes","Processes and threads"),("scheduling","CPU scheduling")]),("Concurrency",[("synchronization","Synchronization"),("deadlocks","Deadlocks")]),("Memory and Storage",[("paging","Paging"),("virtual-memory","Virtual memory"),("file-systems","File systems")])]},
{"id":"subject-cn","slug":"cn","code":"CSE503","name":"Computer Networks","programme":"programme-cse","semester":5,"units":[("Network Models",[("layers","Layered network models"),("addressing","Addressing and subnetting")]),("Routing",[("routing","Routing algorithms"),("congestion","Congestion control")]),("Transport and Applications",[("tcp","TCP and UDP"),("dns","DNS and application protocols")])]},
{"id":"subject-se","slug":"se","code":"CSE601","name":"Software Engineering","programme":"programme-cse","semester":6,"units":[("Requirements",[("requirements","Requirements analysis"),("use-cases","Use-case modelling")]),("Design and Construction",[("architecture","Software architecture"),("testing","Software testing")]),("Delivery",[("agile","Agile development"),("configuration","Configuration management")])]},
{"id":"subject-signals","slug":"signals","code":"ECE501","name":"Signals and Systems","programme":"programme-ece","semester":5,"units":[("Signal Basics",[("discrete-signals","Discrete-time signals"),("systems","Linear systems")]),("Analysis",[("convolution","Convolution"),("fourier","Fourier analysis")]),("Sampling",[("sampling","Sampling and reconstruction"),("transforms","Signal transforms")])]},
{"id":"subject-microprocessors","slug":"microprocessors","code":"ECE601","name":"Microprocessors and Interfacing","programme":"programme-ece","semester":6,"units":[("Processor Architecture",[("architecture","Processor architecture"),("instructions","Instruction sets")]),("Interfacing",[("memory-interfacing","Memory interfacing"),("io-interfacing","I/O interfacing")]),("Peripherals",[("interrupts","Interrupts"),("timers","Timers and serial communication")])]},]

def write_json(path,data):
 path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(data,indent=2,ensure_ascii=True)+"\n",encoding="utf-8")
def copy_guarded(src,dst):
 dst.parent.mkdir(parents=True,exist_ok=True); b=src.read_bytes()
 if dst.exists() and dst.read_bytes()!=b: raise RuntimeError(f"Refusing to overwrite changed copy: {dst}")
 if not dst.exists(): shutil.copyfile(src,dst)
def catalogue():
 inst={"id":"institution-demo","name":"ANVAY Synthetic Demo Institution","code":"DEMO"}
 progs=[{"id":"programme-cse","institution_id":inst["id"],"name":"Computer Science and Engineering","code":"CSE"},{"id":"programme-ece","institution_id":inst["id"],"name":"Electronics and Communication Engineering","code":"ECE"}]
 scheme={"id":"scheme-demo-2024","institution_id":inst["id"],"name":"Synthetic Demo Scheme 2024","year":2024}
 units=[]; topics=[]; offerings=[]
 for s in SUBJECTS:
  offerings.append({"id":"offering-"+s["slug"],"programme_id":s["programme"],"semester_no":s["semester"],"subject_id":s["id"],"kind":"core"})
  for n,(title,items) in enumerate(s["units"],1):
   uid=f"unit-{s['slug']}-{n}"; units.append({"id":uid,"subject_id":s["id"],"number":n,"title":title})
   for slug,t in items: topics.append({"id":f"topic-{s['slug']}-{slug}","subject_id":s["id"],"unit_id":uid,"title":t,"source_version":"demo-v1"})
 subs=[{"id":s["id"],"scheme_id":scheme["id"],"code":s["code"],"name":s["name"]} for s in SUBJECTS]
 return {"institution":inst,"programmes":progs,"schemes":[scheme],"subjects":subs,"subject_offerings":offerings,"units":units,"topics":topics}
def generic_questions(s,pi):
 topics=[x for u in s["units"] for x in u[1]]
 forms=[("Explain the key idea of {t} and give a short computing example.",5),("Compare two approaches to {t} and state a trade-off.",5),("Work through an example involving {t} and show the steps.",10),("Define {t} and describe a situation where it is useful.",2),("Identify a design mistake related to {t} and suggest a remedy.",5),("Explain how {t} affects system reliability.",5),("Apply {t} to a short scenario and justify the result.",10),("State two properties of {t} and explain their effect.",5)]
 return [(form.format(t=topics[(i+pi)%len(topics)][1]),f"topic-{s['slug']}-{topics[(i+pi)%len(topics)][0]}",marks) for i,(form,marks) in enumerate(forms)]
def draw_lines(c,x,y,text,font,size,width):
 lines=simpleSplit(text,font,size,width); c.setFont(font,size)
 for line in lines: c.drawString(x,y,line); y-=size+3
 return lines
def render_pdf(path,title,qs=None,notes=None):
 path.parent.mkdir(parents=True,exist_ok=True); c=canvas.Canvas(str(path),pagesize=A4,pageCompression=0,invariant=1); c.setTitle(title); c.setAuthor("ANVAY synthetic demo data")
 w,h=A4; pages=[]
 groups=[qs[i:i+4] for i in range(0,len(qs),4)] if qs is not None else [None,None]
 for page_no,group in enumerate(groups,1):
  visible=[]; c.setFont("Helvetica-Bold",9); c.drawString(48,h-34,MARK); visible.append(MARK); c.setStrokeColorRGB(.65,.2,.2); c.line(48,h-42,w-48,h-42)
  title_lines=draw_lines(c,48,h-68,title,"Helvetica-Bold",14,w-96); visible.extend(title_lines); items=[]
  if group is not None:
   extra="Synthetic practice questions written for this demo; not an official paper."; c.setFont("Helvetica",9); c.drawString(48,h-99,extra); visible.append(extra)
   for slot,(text,topic,marks) in enumerate(group):
    n=(page_no-1)*4+slot+1; lines=draw_lines(c,52,h-137-slot*145,f"Q{n}. {text}","Helvetica",9.2,w-108); visible.extend(lines); items.append({"question_text":text,"question_number":n,"drawn_lines":lines})
  else:
   subtitle="Synthetic revision notes - for demonstration only"; c.setFont("Helvetica",10); c.drawString(48,h-104,subtitle); visible.append(subtitle); y=h-145
   for item in notes[(page_no-1)*4:page_no*4]:
    lines=draw_lines(c,52,y,"- "+item,"Helvetica",11,w-108); visible.extend(lines); y-=len(lines)*14+20
   extra="All examples on this page are original synthetic material."; c.setFont("Helvetica-Oblique",9); c.drawString(48,58,extra); visible.append(extra)
  footer=f"Synthetic demo material | Page {page_no} of {len(groups)}"; c.setFont("Helvetica-Oblique",8); c.drawString(48,28,footer); visible.append(footer)
  pages.append({"page_ref":page_no,"text_items":visible,"questions":items}); c.showPage()
 c.save()
 if path.stat().st_size>=300*1024: raise ValueError(f"PDF at or above 300 KB: {path}")
 return pages

def main():
 SEED.mkdir(parents=True,exist_ok=True); PDFS.mkdir(parents=True,exist_ok=True)
 copy_guarded(FIX/"profile.final-year.json",SEED/"profiles"/"final-year-project.v1.json")
 for src in sorted((FIX/"guide_comments").glob("comments_*.txt")): copy_guarded(src,SEED/"guide_comments_samples"/src.name)
 cat=catalogue(); write_json(SEED/"catalogue.json",cat); banks={"subject-dbms":DBMS,"subject-os":OS}; counts=[8,8,7,7]; rows=[]; manifest=[]; tagged=[]; known={t["id"] for t in cat["topics"]}
 for s in SUBJECTS:
  offset=0
  for pi,(year,session,exam) in enumerate(SPECS):
   rid=f"resource-{s['slug']}-pyq-{year}"
   if s["id"] in banks: qs=banks[s["id"]][offset:offset+counts[pi]]; offset+=len(qs)
   else: qs=generic_questions(s,pi)
   label="DBMS" if s["slug"]=="dbms" else s["name"]
   title=f"{label} {year} - {session} {exam.replace('_',' ').title()} - Synthetic Demo"
   fn=f"{s['slug']}_pyq_{year}_{session.split()[0].lower()}_synthetic.pdf"
   pages=render_pdf(PDFS/fn,title,qs=qs)
   rows.append({"id":rid,"subject_id":s["id"],"type":"pyq","title":title,"description":"Original synthetic practice material; not an official or copied examination paper.","exam_session":session,"exam_type":exam,"academic_year":year,"source_label":"ANVAY synthetic demo material","tags":[s["code"],str(year),"demo"],"file":f"pdfs/{fn}","provenance":"admin_seeded","demo":True})
   manifest.append({"resource_id":rid,"file":f"pdfs/{fn}","page_count":len(pages),"pages":pages})
   if s["id"] in banks:
    start=offset-len(qs)
    for local,(text,slug,marks) in enumerate(qs):
     topic=f"topic-{s['slug']}-{slug}"
     if topic not in known: raise ValueError(f"Unknown topic: {topic}")
     tagged.append({"resource_id":rid,"page_ref":local//4+1,"question_text":text,"marks":marks,"topic_id":topic,"review_status":"extracted" if start+local in {6,14,22,28} else "reviewed"})
  rid=f"resource-{s['slug']}-notes-2024"; fn=f"{s['slug']}_revision_notes_2024_synthetic.pdf"; title=f"{s['name']} Unit Revision Notes - Synthetic Demo"
  topic_names=[t[1] for u in s["units"] for t in u[1]]; notes=[f"{t}: review the definition, a worked example, and one design limitation." for t in topic_names]+["Check assumptions before applying a formula.","Show intermediate steps so another student can follow the reasoning."]
  pages=render_pdf(PDFS/fn,title,notes=notes)
  rows.append({"id":rid,"subject_id":s["id"],"type":"notes","title":title,"description":"Original synthetic revision notes for demo navigation.","exam_session":"N/A","exam_type":"N/A","academic_year":2024,"source_label":"ANVAY synthetic demo material","tags":[s["code"],"notes","demo"],"file":f"pdfs/{fn}","provenance":"admin_seeded","demo":True})
  manifest.append({"resource_id":rid,"file":f"pdfs/{fn}","page_count":len(pages),"pages":pages})
 if len(rows)!=30 or len(tagged)!=60: raise AssertionError((len(rows),len(tagged)))
 write_json(SEED/"resources.json",rows); write_json(SEED/"pyq_questions.json",tagged); write_json(SEED/"pdf_manifest.json",{"format":"anvay-demo-pdf-manifest-v1","watermark":MARK,"pdfs":manifest})
 (SEED/"PROVENANCE.md").write_text("# Seed data provenance\n\nAll 30 PDFs are original synthetic ANVAY demonstration material. No real question papers, student reports, university exam content, or copyrighted notes were copied. Each resource has `demo: true`, and every PDF page carries the `DEMO DATA - not a real exam paper` header.\n\nNo permission to distribute real papers has been asserted or recorded. If permission is obtained later, record the owner, permitted use, source, date, and limits here before adding any real resource. Do not replace these examples without documented permission and review.\n",encoding="utf-8")
 (SEED/"README.md").write_text("# ANVAY demo seed data\n\nEverything here is synthetic. The institution and scheme are explicitly labelled demo data and do not assert real college values. The report profile is copied byte-for-byte from `fixtures/profile.final-year.json`, including `_placeholder` and `_todo`; keep those placeholders until the department handbook is transcribed and confirmed.\n\n## Generate and verify\n\nFrom the repository root run `python seed/build_seed.py` then `python seed/verify_seed.py`. The generator uses ReportLab and Python's standard library. The verifier uses only the standard library and reads uncompressed PDF page streams to check watermarks and question locations; it does not depend on pypdf or PyMuPDF. `pdf_manifest.json` records page text created by the generator.\n\n## Contents\n\n- One synthetic institution, CSE and ECE programmes, one demo scheme, semester 5 and 6 offerings, and six subjects with units and topics.\n- Thirty PDFs: four synthetic PYQ papers and one notes PDF for each subject. Every page is labelled, and each file is under 300 KB. Search includes `DBMS 2023`.\n- Sixty hand-tagged questions for exactly DBMS and Operating Systems: 30 each across four papers. `reviewed` rows are checked against the page content; some remain `extracted` for exclusion checks.\n- A guarded copy of the existing profile and the three comment samples from `fixtures/`.\n\nAll resource entries have `demo: true` and `provenance: admin_seeded`. Do not present these examples as official exams or institutional policy.\n",encoding="utf-8")
 print(f"Generated {len(cat['subjects'])} subjects, {len(rows)} PDF resources, and {len(tagged)} questions.")
if __name__=="__main__": main()
