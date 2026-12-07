from __future__ import annotations
import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; SEED=Path(__file__).resolve().parent; FIX=ROOT/"fixtures"
MARK=b"DEMO DATA - not a real exam paper"
def j(path): return json.loads(path.read_text(encoding="utf-8"))
def page_streams(path):
 raw=path.read_bytes()
 if not raw.startswith(b"%PDF-"): raise AssertionError(f"Bad PDF signature: {path}")
 objs={int(m.group(1)):m.group(2) for m in re.finditer(rb"(?ms)^(\d+)\s+\d+\s+obj\b(.*?)\bendobj\b",raw)}
 root=next((v for v in objs.values() if re.search(rb"/Type\s*/Pages\b",v)),None)
 if root is None: raise AssertionError(f"Page tree missing: {path}")
 kids=re.search(rb"/Kids\s*\[(.*?)\]",root,re.S)
 if kids is None: raise AssertionError(f"Page refs missing: {path}")
 ids=[int(x) for x in re.findall(rb"(\d+)\s+\d+\s+R",kids.group(1))]; out=[]
 for pid in ids:
  page=objs.get(pid); ref=re.search(rb"/Contents\s+(\d+)\s+\d+\s+R",page or b"")
  if ref is None: raise AssertionError(f"Page stream ref missing: {path}")
  obj=objs.get(int(ref.group(1)),b"")
  if b"/Filter" in obj: raise AssertionError(f"Expected uncompressed page stream: {path}")
  m=re.search(rb"\bstream\r?\n(.*?)\r?\nendstream\b",obj,re.S)
  if m is None: raise AssertionError(f"Page stream missing: {path}")
  out.append(m.group(1))
 return out
def norm(s): return " ".join(s.split())
def verify():
 c=j(SEED/"catalogue.json"); rs=j(SEED/"resources.json"); qs=j(SEED/"pyq_questions.json"); mf=j(SEED/"pdf_manifest.json")
 assert len(c["programmes"])==2 and {x["code"] for x in c["programmes"]}=={"CSE","ECE"}
 assert len(c["schemes"])==1 and {x["semester_no"] for x in c["subject_offerings"]}=={5,6}
 assert len(c["subjects"])==6 and len(c["units"])>=18 and len(c["topics"])>=36
 assert len(rs)==30 and sum(x["type"]=="pyq" for x in rs)==24 and sum(x["type"]=="notes" for x in rs)==6
 assert all(x["demo"] is True and x["provenance"]=="admin_seeded" for x in rs)
 byid={x["id"]:x for x in rs}; manifests={x["resource_id"]:x for x in mf["pdfs"]}; assert set(byid)==set(manifests)
 for r in rs:
  p=SEED/r["file"]
  if not p.is_file() or p.stat().st_size>=300*1024: raise AssertionError(f"Missing/large PDF: {p}")
  streams=page_streams(p); m=manifests[r["id"]]
  if len(streams)!=m["page_count"] or len(streams)!=len(m["pages"]): raise AssertionError(f"Page count mismatch: {p}")
  for n,rec in enumerate(m["pages"],1):
   stream=streams[n-1]
   if rec["page_ref"]!=n or MARK not in stream: raise AssertionError(f"Watermark/page order error: {p}, page {n}")
   for text in rec["text_items"]:
    if text.encode("ascii") not in stream: raise AssertionError(f"Manifest text missing on page {n}: {text}")
   for item in rec["questions"]:
    expected=norm(f"Q{item['question_number']}. {item['question_text']}")
    if norm(" ".join(item["drawn_lines"]))!=expected: raise AssertionError("Question line manifest differs")
    if any(line.encode("ascii") not in stream for line in item["drawn_lines"]): raise AssertionError(f"Question not visible on page {n}: {p}")
 assert len(qs)==60
 topic_by_id={x["id"]:x["subject_id"] for x in c["topics"]}; resource_subject={x["id"]:x["subject_id"] for x in rs}; grouped={}
 for q in qs:
  sid=resource_subject.get(q["resource_id"])
  if sid not in {"subject-dbms","subject-os"}: raise AssertionError("Question subject is outside the two selected subjects")
  if topic_by_id.get(q["topic_id"])!=sid: raise AssertionError("Question topic belongs to another subject")
  if q["review_status"] not in {"reviewed","extracted"}: raise AssertionError("Bad review_status")
  m=manifests[q["resource_id"]]; page=q["page_ref"]
  if page<1 or page>m["page_count"]: raise AssertionError("page_ref out of range")
  items=m["pages"][page-1]["questions"]
  if not any(x["question_text"]==q["question_text"] for x in items): raise AssertionError(f"Question absent from page_ref {page}")
  grouped.setdefault(sid,[]).append(q)
 if set(grouped)!={"subject-dbms","subject-os"}: raise AssertionError(f"Expected exactly two subjects: {set(grouped)}")
 for sid,items in grouped.items():
  if len(items)!=30 or len({x["resource_id"] for x in items})<4: raise AssertionError(f"Bad question count/paper coverage: {sid}")
 reviewed=sum(x["review_status"]=="reviewed" for x in qs); extracted=len(qs)-reviewed
 if extracted<4: raise AssertionError("Expected a handful of extracted questions")
 src=FIX/"profile.final-year.json"; dst=SEED/"profiles"/"final-year-project.v1.json"
 if src.read_bytes()!=dst.read_bytes(): raise AssertionError("Profile copy differs from fixture")
 for src in sorted((FIX/"guide_comments").glob("comments_*.txt")):
  dst=SEED/"guide_comments_samples"/src.name
  if not dst.exists() or src.read_bytes()!=dst.read_bytes(): raise AssertionError(f"Comment copy differs: {src.name}")
 return len(c["subjects"]),len(rs),len(qs),reviewed,extracted
if __name__=="__main__":
 a,b,c,d,e=verify(); print(f"Seed verification passed: {a} subjects; {b} PDFs/resources under 300 KB; {c} questions across exactly two subjects; {d} reviewed, {e} extracted.")
